"""HTTP/HTTPS security regression tests for Roshi's Environment MCP."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.hosting import set_hosting_mode


def _raw_http(
    port: int,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5.0)
    try:
        conn.request(method, path, body=body, headers=dict(headers or {}))
        resp = conn.getresponse()
        raw = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, raw
    finally:
        conn.close()


def test_environment_http_security_host_csrf_and_twin_pna(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("environment_mcp.hosting.register_with_server_manager", lambda **kw: {"registered": False})
    monkeypatch.setattr("environment_mcp.services.get_root_os_service_status", lambda: {"platform": "test", "installed": False})
    ctx = EnvironmentDaemonContext(
        state_dir=tmp_path / "state",
        home_dir=tmp_path / "home",
        antigravity_plugins_dir=tmp_path / "home" / ".gemini" / "config" / "plugins",
    )
    ctx.config_store.update(register_with_server_manager=False, announce_to_agent_board=False)

    httpd = create_http_server(ctx, host="127.0.0.1", port=0)
    port = int(httpd.server_address[1])
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        # 1. Host DNS-rebinding protection
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "evil.com:8795", "Connection": "close"})[0] == 403
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "attacker.local", "Connection": "close"})[0] == 403
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "roshi.env.local", "Connection": "close"})[0] == 200
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "roshi.env.localhost", "Connection": "close"})[0] == 200

        # 2. Cross-site CSRF & Content-Type guards
        assert (
            _raw_http(
                port,
                "GET",
                "/api/v1/services/status",
                headers={"Host": f"127.0.0.1:{port}", "Sec-Fetch-Site": "cross-site", "Connection": "close"},
            )[0]
            == 403
        )
        assert (
            _raw_http(
                port,
                "POST",
                "/api/v1/hosting/session",
                headers={"Host": f"127.0.0.1:{port}", "Content-Type": "text/plain", "Connection": "close"},
                body=b"{}",
            )[0]
            == 415
        )
        assert (
            _raw_http(
                port,
                "POST",
                "/api/v1/hosting/session",
                headers={
                    "Host": f"127.0.0.1:{port}",
                    "Origin": "https://evil.com",
                    "Sec-Fetch-Site": "cross-site",
                    "Content-Type": "application/json",
                    "Connection": "close",
                },
                body=b"{}",
            )[0]
            == 403
        )

        # 3. Trusted TWiN websites + PNA preflight + strict Origin reflection
        for origin in ("https://ai.precrisis.ai", "https://ai.bosslibraries.com", "https://sub.thewizardnexus.com"):
            st_opt, hdr_opt, _ = _raw_http(
                port,
                "OPTIONS",
                "/api/v1/services/status",
                headers={
                    "Host": f"127.0.0.1:{port}",
                    "Origin": origin,
                    "Access-Control-Request-Private-Network": "true",
                    "Connection": "close",
                },
            )
            assert st_opt == 204
            assert hdr_opt.get("access-control-allow-origin") == origin
            assert hdr_opt.get("access-control-allow-private-network") == "true"
            assert "Origin" in hdr_opt.get("vary", "")

            st_get, hdr_get, _ = _raw_http(
                port,
                "GET",
                "/api/v1/services/status",
                headers={
                    "Host": f"127.0.0.1:{port}",
                    "Origin": origin,
                    "Sec-Fetch-Site": "cross-site",
                    "Connection": "close",
                },
            )
            assert st_get == 200
            assert hdr_get.get("access-control-allow-origin") == origin

        for spoof in ("http://precrisis.ai", "https://precrisis.ai.evil.com", "https://evil-bosslibraries.com"):
            st_sp, hdr_sp, _ = _raw_http(
                port,
                "OPTIONS",
                "/api/v1/services/status",
                headers={"Host": f"127.0.0.1:{port}", "Origin": spoof, "Connection": "close"},
            )
            assert st_sp == 403
            assert "access-control-allow-origin" not in hdr_sp

        # 4. Host-only endpoints blocked for external web origins even when trusted (incl. trailing/dup slashes)
        for restricted in ("/api/v1/hosting/share", "/api/v1/hosting", "/api/v1/hosting/", "/api/v1//hosting", "/api/v1/app/open", "/api/v1/hf/token"):
            st_r, hdr_r, _ = _raw_http(
                port,
                "GET" if "share" in restricted else "POST",
                restricted,
                headers={
                    "Host": f"127.0.0.1:{port}",
                    "Origin": "https://ai.precrisis.ai",
                    "Content-Type": "application/json",
                    "Connection": "close",
                },
                body=None if "share" in restricted else b"{}",
            )
            assert st_r == 403, restricted
            assert "access-control-allow-origin" not in hdr_r

        # HEAD rejection returns Content-Length: 0 and empty body
        st_head, hdr_head, raw_head = _raw_http(
            port, "HEAD", "/api/v1/health", headers={"Host": "evil.com", "Connection": "close"}
        )
        assert st_head == 403
        assert hdr_head.get("content-length") == "0"
        assert raw_head == b""

        # Pairing session POST works for paired token from trusted TWiN origin + intranet NameError regression check
        info = set_hosting_mode(mode="intranet", require_auth=True, state_dir=ctx.config_store.state_dir)
        assert info["mode"] == "intranet"
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "evil.com", "Connection": "close"})[0] == 403
        assert _raw_http(port, "GET", "/api/v1/health", headers={"Host": "10.9.8.7:8795", "Connection": "close"})[0] == 200
        raw_tok = json.loads((ctx.config_store.state_dir / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
        st_pair, hdr_pair, _ = _raw_http(
            port,
            "POST",
            "/api/v1/hosting/session",
            headers={
                "Host": f"127.0.0.1:{port}",
                "Origin": "https://ai.precrisis.ai",
                "Sec-Fetch-Site": "cross-site",
                "Content-Type": "application/json",
                "Connection": "close",
            },
            body=json.dumps({"token": raw_tok}).encode("utf-8"),
        )
        assert st_pair == 200
        assert hdr_pair.get("access-control-allow-origin") == "https://ai.precrisis.ai"
    finally:
        httpd.shutdown()
        httpd.server_close()
