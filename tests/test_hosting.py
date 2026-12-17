"""Thorough tests for Local-Only / Intranet (LAN) Hosting in Roshi's Environment MCP."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from environment_mcp import cli, hosting, server
from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server


def _http_json(
    opener: urllib.request.OpenerDirector,
    url: str,
    *,
    method: str = "GET",
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    hdrs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with opener.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        return err.code, json.loads(raw) if raw.strip() else {}


def test_hosting_module_persistence_masking_and_server_manager_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict] = []

    def fake_register(**kwargs):
        calls.append(kwargs)
        return {"registered": True, "server_manager_online": True}

    monkeypatch.setattr(hosting, "register_with_server_manager", fake_register)
    monkeypatch.setattr(hosting, "detect_lan_ipv4_addresses", lambda: ["192.168.1.42", "10.0.0.15"])

    # Default state is strict local_only
    info0 = hosting.get_hosting_info(state_dir=tmp_path)
    assert info0["service"] == "roshi-environment-mcp"
    assert info0["mode"] == "local_only"
    assert info0["intranet_enabled"] is False
    assert info0["canonical_url"] == "https://roshi.env.local/"
    assert info0["lan_ips"] == ["192.168.1.42", "10.0.0.15"]
    assert info0["intranet_urls"] == []
    assert info0["auth_required"] is False
    assert info0["token_configured"] is False
    assert info0["token_preview"] == ""
    assert "bearer_token" not in info0
    assert isinstance(info0["connect_instructions"], dict)

    # RFC 1918 detection helper
    assert hosting.is_rfc1918_ipv4("10.1.2.3") is True
    assert hosting.is_rfc1918_ipv4("172.16.5.9") is True
    assert hosting.is_rfc1918_ipv4("192.168.50.10") is True
    assert hosting.is_rfc1918_ipv4("127.0.0.1") is False
    assert hosting.is_rfc1918_ipv4("169.254.1.2") is False
    assert hosting.is_rfc1918_ipv4("8.8.8.8") is False

    # Enable intranet -> persists hosting.json, auto-generates rsh_ token, syncs Server Manager
    info1 = hosting.set_hosting_mode(mode="intranet", require_auth=True, state_dir=tmp_path)
    assert info1["mode"] == "intranet"
    assert info1["intranet_enabled"] is True
    assert info1["auth_required"] is True
    assert info1["token_configured"] is True
    assert info1["token_preview"].startswith("rsh_...")
    assert info1["server_manager_synced"] is True
    assert "https://roshi.env.local/" in info1["intranet_urls"]
    assert "http://192.168.1.42:8795/" in info1["intranet_urls"]
    assert "http://10.0.0.15:8795/" in info1["intranet_urls"]
    assert calls[-1]["expected_exposure"] == "intranet"
    assert calls[-1]["bind_host"] == "0.0.0.0"

    # Raw token is persisted in hosting.json but NEVER returned by get_hosting_info / set_hosting_mode
    persisted = json.loads((tmp_path / "hosting.json").read_text(encoding="utf-8"))
    raw_token = persisted["bearer_token"]
    assert raw_token.startswith("rsh_")
    assert raw_token not in json.dumps(info1)
    assert info1["token_preview"] == f"{raw_token[:4]}...{raw_token[-4:]}"

    # Rotate token generates a brand new secret
    info2 = hosting.set_hosting_mode(mode="intranet", rotate_token=True, state_dir=tmp_path)
    raw_token2 = json.loads((tmp_path / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
    assert raw_token2.startswith("rsh_")
    assert raw_token2 != raw_token
    assert raw_token2 not in json.dumps(info2)

    # Reveal is loopback-only
    revealed = hosting.reveal_bearer_token(state_dir=tmp_path, client_ip="127.0.0.1")
    assert revealed["bearer_token"] == raw_token2
    with pytest.raises(PermissionError):
        hosting.reveal_bearer_token(state_dir=tmp_path, client_ip="192.168.1.99")
    with pytest.raises(PermissionError):
        hosting.reveal_bearer_token(
            state_dir=tmp_path,
            client_ip="127.0.0.1",
            headers={"X-Forwarded-For": "192.168.1.99"},
        )

    # Disable intranet -> switches back to local_only and syncs Server Manager
    info3 = hosting.set_hosting_mode(mode="local_only", state_dir=tmp_path)
    assert info3["mode"] == "local_only"
    assert info3["intranet_enabled"] is False
    assert info3["intranet_urls"] == []
    assert calls[-1]["expected_exposure"] == "local_only"
    assert calls[-1]["bind_host"] == "127.0.0.1"


def test_http_hosting_endpoints_auth_and_loopback_reveal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hosting, "register_with_server_manager", lambda **kw: {"registered": False})
    monkeypatch.setattr(hosting, "detect_lan_ipv4_addresses", lambda: ["192.168.88.10"])

    ctx = EnvironmentDaemonContext(
        state_dir=tmp_path / "state",
        home_dir=tmp_path / "home",
        antigravity_plugins_dir=tmp_path / "home" / ".gemini" / "config" / "plugins",
    )
    ctx.config_store.update(register_with_server_manager=False, announce_to_agent_board=False)

    httpd = create_http_server(ctx, host="127.0.0.1", port=0)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    try:
        # Dashboard renders Hosting & Intranet card without raw 127.0.0.1 URLs
        with opener.open(f"{base}/", timeout=5) as r:
            html_doc = r.read().decode("utf-8")
            assert "Hosting &amp; Intranet (LAN) Access" in html_doc
            assert "toggleHostingMode()" in html_doc
            assert "http://127.0.0.1:" not in html_doc

        # GET /api/v1/hosting starts in local_only
        st, data = _http_json(opener, f"{base}/api/v1/hosting")
        assert st == 200
        assert data["mode"] == "local_only"
        assert "bearer_token" not in data

        # Non-loopback blocked with 403 while in local_only mode
        st_lan_block, _ = _http_json(
            opener, f"{base}/api/v1/hosting", headers={"X-Forwarded-For": "192.168.88.99"}
        )
        assert st_lan_block == 403

        # POST /api/v1/hosting enable_intranet
        st, enabled = _http_json(
            opener,
            f"{base}/api/v1/hosting",
            method="POST",
            body={"action": "enable_intranet", "require_auth": True},
        )
        assert st == 200
        assert enabled["mode"] == "intranet"
        assert enabled["intranet_enabled"] is True
        assert enabled["token_configured"] is True
        assert "bearer_token" not in enabled

        # Loopback reveal returns raw token
        st, rev = _http_json(
            opener, f"{base}/api/v1/hosting", method="POST", body={"action": "reveal_token"}
        )
        assert st == 200
        raw_tok = rev["bearer_token"]
        assert raw_tok.startswith("rsh_")
        assert raw_tok not in json.dumps(enabled)

        # Non-loopback without Bearer token -> 401
        st_unauth, _ = _http_json(
            opener, f"{base}/api/v1/hosting", headers={"X-Forwarded-For": "192.168.88.99"}
        )
        assert st_unauth == 401

        # Non-loopback WITH valid Bearer token -> 200 (secret-masked)
        st_ok, lan_data = _http_json(
            opener,
            f"{base}/api/v1/hosting",
            headers={
                "X-Forwarded-For": "192.168.88.99",
                "Authorization": f"Bearer {raw_tok}",
            },
        )
        assert st_ok == 200
        assert lan_data["mode"] == "intranet"
        assert raw_tok not in json.dumps(lan_data)

        # Non-loopback reveal_token MUST be 403 even WITH valid Bearer token!
        st_rev_post, _ = _http_json(
            opener,
            f"{base}/api/v1/hosting",
            method="POST",
            body={"action": "reveal_token"},
            headers={
                "X-Forwarded-For": "192.168.88.99",
                "Authorization": f"Bearer {raw_tok}",
            },
        )
        assert st_rev_post == 403

        st_rev_get, _ = _http_json(
            opener,
            f"{base}/api/v1/hosting?reveal_token=1",
            headers={
                "X-Forwarded-For": "192.168.88.99",
                "Authorization": f"Bearer {raw_tok}",
            },
        )
        assert st_rev_get == 403
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_mcp_tool_and_cli_hosting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ROSHI_ENVIRONMENT_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(hosting, "register_with_server_manager", lambda **kw: {"registered": True})
    monkeypatch.setattr(hosting, "detect_lan_ipv4_addresses", lambda: ["192.168.1.50"])

    # MCP tool manage_hosting
    st0 = server.manage_hosting(action="status")
    assert st0["mode"] == "local_only"
    assert st0["canonical_url"] == "https://roshi.env.local/"

    st1 = server.manage_hosting(action="enable_intranet", require_auth=True)
    assert st1["mode"] == "intranet"
    assert st1["token_configured"] is True
    assert "bearer_token" not in st1
    raw_tok = json.loads((tmp_path / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
    assert raw_tok not in json.dumps(st1)

    st2 = server.manage_hosting(action="rotate_token")
    raw_tok2 = json.loads((tmp_path / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
    assert raw_tok2 != raw_tok
    assert raw_tok2 not in json.dumps(st2)

    # CLI hosting subcommands
    assert cli.main(["hosting", "status"]) == 0
    cli_st = json.loads(capsys.readouterr().out)
    assert cli_st["mode"] == "intranet"
    assert raw_tok2 not in json.dumps(cli_st)

    assert cli.main(["hosting", "disable-intranet"]) == 0
    cli_off = json.loads(capsys.readouterr().out)
    assert cli_off["mode"] == "local_only"

    assert cli.main(["hosting", "enable-intranet"]) == 0
    cli_on = json.loads(capsys.readouterr().out)
    assert cli_on["mode"] == "intranet"

    assert cli.main(["hosting", "rotate-token"]) == 0
    cli_rot = json.loads(capsys.readouterr().out)
    raw_tok3 = json.loads((tmp_path / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
    assert raw_tok3 != raw_tok2
    assert raw_tok3 not in json.dumps(cli_rot)
