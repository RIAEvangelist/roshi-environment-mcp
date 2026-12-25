"""Tests for opt-in Streamable HTTP /mcp JSON-RPC 2.0 endpoint & Harvey BYOMCP security."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.hosting import set_hosting_mode
from environment_mcp.hosts import generate_connect_snippets


def _mcp_http(
    port: int,
    method: str,
    path: str = "/mcp",
    *,
    headers: dict[str, str] | None = None,
    payload: dict | list | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10.0)
    try:
        hdrs = {"Host": f"127.0.0.1:{port}", "Connection": "close", **dict(headers or {})}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
            hdrs.setdefault("Accept", "application/json, text/event-stream")
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, raw
    finally:
        conn.close()


def test_streamable_http_mcp_disabled_by_default(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("environment_mcp.hosting.register_with_server_manager", lambda **kw: {"registered": False})
    monkeypatch.delenv("ROSHI_ENVIRONMENT_MCP_HTTP", raising=False)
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
        st_post, _, raw_post = _mcp_http(
            port,
            "POST",
            payload={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )
        assert st_post == 403
        assert "opt-in" in json.loads(raw_post)["error"].lower()

        st_get, _, _ = _mcp_http(port, "GET")
        assert st_get == 403
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_streamable_http_mcp_lifecycle_and_fail_closed_remote_auth(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("environment_mcp.hosting.register_with_server_manager", lambda **kw: {"registered": False})
    monkeypatch.delenv("ROSHI_ENVIRONMENT_MCP_HTTP", raising=False)
    ctx = EnvironmentDaemonContext(
        state_dir=tmp_path / "state",
        home_dir=tmp_path / "home",
        antigravity_plugins_dir=tmp_path / "home" / ".gemini" / "config" / "plugins",
    )
    ctx.config_store.update(
        repo_scan_dirs=[],
        register_with_server_manager=False,
        announce_to_agent_board=False,
        mcp_http_enabled=True,
    )

    httpd = create_http_server(ctx, host="127.0.0.1", port=0)
    port = int(httpd.server_address[1])
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        # 1. Loopback initialize -> Mcp-Session-Id issued
        st_init, hdr_init, raw_init = _mcp_http(
            port,
            "POST",
            payload={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "harvey-test"}},
            },
        )
        assert st_init == 200
        sid = hdr_init.get("mcp-session-id")
        assert sid
        init_res = json.loads(raw_init)["result"]
        assert init_res["serverInfo"]["name"] == "roshi-environment-mcp"
        assert init_res["protocolVersion"] == "2025-03-26"

        # 2. Notification -> 202 Accepted
        st_notif, _, raw_notif = _mcp_http(
            port,
            "POST",
            headers={"Mcp-Session-Id": sid},
            payload={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert st_notif == 202
        assert raw_notif == b""

        # 3. tools/list -> exposes all 17 tools
        st_list, _, raw_list = _mcp_http(
            port,
            "POST",
            headers={"Mcp-Session-Id": sid},
            payload={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        assert st_list == 200
        tools = json.loads(raw_list)["result"]["tools"]
        names = {t["name"] for t in tools}
        assert "list_marketplace" in names
        assert "get_plugin_details" in names
        assert "manage_models" in names
        assert "manage_hosts" in names
        assert len(names) == 17

        # 4. tools/call -> isolated ctx invocation
        st_call, _, raw_call = _mcp_http(
            port,
            "POST",
            headers={"Mcp-Session-Id": sid},
            payload={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "list_marketplace",
                    "arguments": {"category": "Legal & Courts", "probe_daemons": False},
                },
            },
        )
        assert st_call == 200
        call_res = json.loads(raw_call)["result"]
        assert call_res["isError"] is False
        assert call_res["structuredContent"]["count"] >= 4

        # 5. GET /mcp -> 405 Method Not Allowed with Allow header
        st_get, hdr_get, _ = _mcp_http(port, "GET", headers={"Mcp-Session-Id": sid})
        assert st_get == 405
        assert "POST" in hdr_get.get("allow", "")

        # 6. Non-loopback in local_only mode -> 403
        st_rem_local, _, _ = _mcp_http(
            port,
            "POST",
            headers={"X-Forwarded-For": "203.0.113.50"},
            payload={"jsonrpc": "2.0", "id": 4, "method": "ping"},
        )
        assert st_rem_local == 403

        # 7. Intranet mode + non-loopback MUST still fail closed without Bearer token
        set_hosting_mode(mode="intranet", require_auth=False, state_dir=ctx.config_store.state_dir)
        raw_tok = json.loads((ctx.config_store.state_dir / "hosting.json").read_text(encoding="utf-8"))["bearer_token"]
        assert raw_tok

        st_no_tok, hdr_no_tok, _ = _mcp_http(
            port,
            "POST",
            headers={"X-Forwarded-For": "192.168.1.99"},
            payload={"jsonrpc": "2.0", "id": 5, "method": "ping"},
        )
        assert st_no_tok == 401
        assert hdr_no_tok.get("www-authenticate") == "Bearer"

        st_bad_tok, _, _ = _mcp_http(
            port,
            "POST",
            headers={"X-Forwarded-For": "192.168.1.99", "Authorization": "Bearer wrong-token"},
            payload={"jsonrpc": "2.0", "id": 6, "method": "ping"},
        )
        assert st_bad_tok == 401

        st_ok_tok, _, raw_ok_tok = _mcp_http(
            port,
            "POST",
            headers={"X-Forwarded-For": "192.168.1.99", "Authorization": f"Bearer {raw_tok}"},
            payload={"jsonrpc": "2.0", "id": 7, "method": "ping"},
        )
        assert st_ok_tok == 200
        assert json.loads(raw_ok_tok)["result"] == {}

        # 8. DELETE /mcp closes session
        st_del, _, raw_del = _mcp_http(port, "DELETE", headers={"Mcp-Session-Id": sid})
        assert st_del == 200
        assert json.loads(raw_del)["status"] == "closed"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_connect_snippets_include_harvey_byomcp_canonical_url(tmp_path: Path) -> None:
    snippets = generate_connect_snippets(plugin_root=tmp_path)
    harvey = snippets["clients"]["harvey_byomcp"]
    assert harvey["endpoint"] == "https://roshi.env.local/mcp"
    assert "127.0.0.1" not in json.dumps(harvey)
