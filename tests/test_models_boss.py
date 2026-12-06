"""Unit & HTTP integration tests for Roshi Environment MCP's Model Workday Boss CRUD."""

from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path

from environment_mcp.config import ConfigStore
from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.models_boss import ModelWorkdayBoss


def test_workday_stacks_crud(tmp_path: Path) -> None:
    store = ConfigStore(state_dir=tmp_path / "env_state")
    boss = ModelWorkdayBoss(store)

    stacks = boss.list_workday_stacks()
    names = {s["name"] for s in stacks}
    assert {"daily-dev", "voice-studio", "multimodal-studio"}.issubset(names)

    saved = boss.save_workday_stack(
        name="Night Research",
        items=["coding", "embeddings", "vlm"],
        description="Late night research stack",
    )
    assert saved["status"] == "saved"
    assert saved["stack"]["name"] == "night-research"
    assert any(s["name"] == "night-research" for s in boss.list_workday_stacks())

    deleted = boss.delete_workday_stack(name="night-research")
    assert deleted["status"] == "deleted"
    assert not any(s["name"] == "night-research" for s in boss.list_workday_stacks())


def test_http_models_boss_endpoints_and_dashboard_tab(tmp_path: Path) -> None:
    ctx = EnvironmentDaemonContext(
        state_dir=tmp_path / "env_state",
        home_dir=tmp_path / "home",
        antigravity_plugins_dir=tmp_path / "plugins",
    )
    httpd = create_http_server(ctx, host="127.0.0.1", port=0)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        dash = opener.open(f"http://127.0.0.1:{port}/", timeout=5).read().decode("utf-8")
        assert "Models (Workday Boss)" in dash
        assert "tab-models" in dash
        assert "/assets/mokugyo.png" in dash

        stacks_resp = json.loads(
            opener.open(f"http://127.0.0.1:{port}/api/v1/models/stacks", timeout=5).read().decode("utf-8")
        )
        assert stacks_resp["status"] == "ok"
        assert len(stacks_resp["workday_stacks"]) >= 3

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/v1/models/stacks",
            data=json.dumps({
                "action": "save",
                "name": "coding-day",
                "items": ["coding", "embeddings"],
                "description": "Test coding day",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        post_resp = json.loads(opener.open(req, timeout=5).read().decode("utf-8"))
        assert post_resp["status"] == "saved"
        assert any(s["name"] == "coding-day" for s in post_resp["workday_stacks"])
    finally:
        httpd.shutdown()
        httpd.server_close()
