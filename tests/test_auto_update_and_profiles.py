"""Tests for ETag main/release auto-update feed, install_profile packs, and zero runtime PE .exe mutation."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import pytest

from environment_mcp import app_launcher, cli, hosting, process_identity, server
from environment_mcp.catalog import (
    CORE_PROFILE_PLUGINS,
    FINANCE_PROFILE_PLUGINS,
    LEGAL_PROFILE_PLUGINS,
    VALID_INSTALL_PROFILES,
    load_bundled_catalog,
    resolve_profile_plugins,
)
from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.tracker import commits_match
from environment_mcp.updater import AutoUpdateChecker, parse_github_owner_repo


def _make_synthetic_repo(root: Path, plugin_id: str, version: str = "0.1.0", py_body: str = "V = 1\n") -> Path:
    repo = root / plugin_id
    pkg = plugin_id.replace("roshi-", "").replace("-", "_")
    (repo / pkg).mkdir(parents=True, exist_ok=True)
    (repo / "assets").mkdir(parents=True, exist_ok=True)
    (repo / "plugin.json").write_text(
        json.dumps(
            {
                "name": plugin_id,
                "displayName": plugin_id,
                "version": version,
                "description": f"Synthetic {plugin_id}",
                "repository": f"https://github.com/RIAEvangelist/{plugin_id}",
                "logo": "assets/logo.png",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (repo / "mcp_config.json").write_text(
        json.dumps({"mcpServers": {plugin_id: {"command": "python", "args": ["bootstrap_mcp.py"]}}}),
        encoding="utf-8",
    )
    (repo / "bootstrap_mcp.py").write_text("REQUIREMENTS = ['mcp>=2.0.0']\n", encoding="utf-8")
    (repo / pkg / "__init__.py").write_text(py_body, encoding="utf-8")
    (repo / "assets" / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return repo


def test_install_profile_packs_keep_legal_and_finance_strictly_opt_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundled = {p["id"]: p for p in load_bundled_catalog()}
    assert set(VALID_INSTALL_PROFILES) == {"core", "standard", "legal", "finance", "full"}

    core_ids = {p["id"] for p in resolve_profile_plugins("core", bundled)}
    standard_ids = {p["id"] for p in resolve_profile_plugins("standard", bundled)}
    legal_ids = {p["id"] for p in resolve_profile_plugins("legal", bundled)}
    finance_ids = {p["id"] for p in resolve_profile_plugins("finance", bundled)}
    full_ids = {p["id"] for p in resolve_profile_plugins("full", bundled)}

    assert core_ids == set(CORE_PROFILE_PLUGINS)
    assert legal_ids == set(LEGAL_PROFILE_PLUGINS)
    assert finance_ids == set(FINANCE_PROFILE_PLUGINS)

    # Strictly opt-in: Court/Legal and Finance MUST NOT appear in core or standard
    assert not (core_ids & legal_ids)
    assert not (core_ids & finance_ids)
    assert not (standard_ids & legal_ids)
    assert not (standard_ids & finance_ids)
    assert core_ids.issubset(standard_ids)
    assert "roshi-diarization-mcp" not in full_ids
    assert (standard_ids | legal_ids | finance_ids) == full_ids

    # End-to-end profile installation with synthetic repos
    fake_home = tmp_path / "home"
    fake_state = tmp_path / "state"
    fake_repos = tmp_path / "repos"
    ag_plugins = fake_home / ".gemini" / "config" / "plugins"
    ag_plugins.mkdir(parents=True, exist_ok=True)

    for pid in (
        "roshi-environment-mcp",
        "roshi-server-manager-mcp",
        "roshi-model-manager-mcp",
        "roshi-agent-board-mcp",
        "roshi-speech-mcp",
        "roshi-one-legal-mcp",
        "roshi-chase-mcp",
    ):
        _make_synthetic_repo(fake_repos, pid, version="0.1.0")

    ctx = EnvironmentDaemonContext(
        state_dir=fake_state,
        home_dir=fake_home,
        antigravity_plugins_dir=ag_plugins,
    )
    ctx.config_store.update(
        repo_scan_dirs=[str(fake_repos)],
        announce_to_agent_board=False,
        register_with_server_manager=False,
    )

    # Installing 'core' installs only core quartet (not speech, legal, or chase)
    res_core = ctx.installer.install_profile("core", hosts=["antigravity"], warm_venv=False, dry_run=False)
    assert set(res_core["plugin_ids"]) == set(CORE_PROFILE_PLUGINS)
    assert (ag_plugins / "roshi-environment-mcp").is_dir()
    assert not (ag_plugins / "roshi-speech-mcp").exists()
    assert not (ag_plugins / "roshi-one-legal-mcp").exists()
    assert not (ag_plugins / "roshi-chase-mcp").exists()

    # Installing 'standard' adds speech but NEVER legal or chase
    res_std = ctx.installer.install_profile("standard", hosts=["antigravity"], warm_venv=False, dry_run=False)
    assert "roshi-speech-mcp" in res_std["plugin_ids"]
    assert "roshi-one-legal-mcp" not in res_std["plugin_ids"]
    assert "roshi-chase-mcp" not in res_std["plugin_ids"]
    assert (ag_plugins / "roshi-speech-mcp").is_dir()
    assert not (ag_plugins / "roshi-one-legal-mcp").exists()
    assert not (ag_plugins / "roshi-chase-mcp").exists()

    # Explicit opt-in 'legal' installs legal pack (still not finance)
    res_leg = ctx.installer.install_profile("legal", hosts=["antigravity"], warm_venv=False, dry_run=False)
    assert set(res_leg["plugin_ids"]) == set(LEGAL_PROFILE_PLUGINS)
    assert (ag_plugins / "roshi-one-legal-mcp").is_dir()
    assert not (ag_plugins / "roshi-chase-mcp").exists()

    # Explicit opt-in 'finance' installs chase
    res_fin = ctx.installer.install_profile("finance", hosts=["antigravity"], warm_venv=False, dry_run=False)
    assert set(res_fin["plugin_ids"]) == set(FINANCE_PROFILE_PLUGINS)
    assert (ag_plugins / "roshi-chase-mcp").is_dir()


def test_conditional_etag_main_head_and_release_feed_with_plugins_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert parse_github_owner_repo("https://github.com/RIAEvangelist/roshi-environment-mcp.git") == (
        "RIAEvangelist",
        "roshi-environment-mcp",
    )
    assert commits_match("63d4421", "63d4421abcdef0123456789abcdef0123456789a")
    assert not commits_match("1111111", "63d4421abcdef0123456789abcdef0123456789a")

    feed_state = {
        "main_sha": "aaaa111122223333444455556666777788889999",
        "main_etag": '"etag-main-v1"',
        "rel_tag": "v0.2.4",
        "rel_etag": '"etag-rel-v1"',
        "cat_etag": '"etag-cat-v1"',
        "if_none_match_seen": [],
        "requests": 0,
        "304_count": 0,
    }

    class _MockGitHub(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            feed_state["requests"] += 1
            inm = self.headers.get("If-None-Match", "")
            if inm:
                feed_state["if_none_match_seen"].append((self.path, inm))

            if self.path.endswith("/commits/main"):
                if inm == feed_state["main_etag"]:
                    feed_state["304_count"] += 1
                    self.send_response(304)
                    self.send_header("ETag", feed_state["main_etag"])
                    self.end_headers()
                    return
                body = json.dumps({"sha": feed_state["main_sha"]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("ETag", feed_state["main_etag"])
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path.endswith("/releases/latest"):
                if inm == feed_state["rel_etag"]:
                    feed_state["304_count"] += 1
                    self.send_response(304)
                    self.send_header("ETag", feed_state["rel_etag"])
                    self.end_headers()
                    return
                body = json.dumps(
                    {
                        "tag_name": feed_state["rel_tag"],
                        "html_url": "https://github.com/RIAEvangelist/roshi-demo-mcp/releases/tag/" + feed_state["rel_tag"],
                        "published_at": "2026-12-24T00:00:00Z",
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("ETag", feed_state["rel_etag"])
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == "/catalog.json":
                if inm == feed_state["cat_etag"]:
                    feed_state["304_count"] += 1
                    self.send_response(304)
                    self.send_header("ETag", feed_state["cat_etag"])
                    self.end_headers()
                    return
                body = json.dumps({"plugins": []}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("ETag", feed_state["cat_etag"])
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _MockGitHub)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        fake_home = tmp_path / "home"
        fake_state = tmp_path / "state"
        fake_repos = tmp_path / "repos"
        ag_plugins = fake_home / ".gemini" / "config" / "plugins"
        ag_plugins.mkdir(parents=True, exist_ok=True)
        _make_synthetic_repo(fake_repos, "roshi-demo-mcp", version="0.2.4")

        ctx = EnvironmentDaemonContext(
            state_dir=fake_state,
            home_dir=fake_home,
            antigravity_plugins_dir=ag_plugins,
        )
        ctx.config_store.update(
            repo_scan_dirs=[str(fake_repos)],
            remote_catalog_urls=[f"http://127.0.0.1:{port}/catalog.json"],
            github_owners=[],
            announce_to_agent_board=False,
            register_with_server_manager=False,
        )
        # Re-register feed for the test remote catalog URL
        ctx.catalog._ensure_default_feeds()
        ctx.installer.install_plugin("roshi-demo-mcp", hosts=["antigravity"], warm_venv=False)

        # Populate a sibling plugins.db with installed source_commit to test cross-DB source_commit lookup
        plugins_db_path = fake_state / "plugins.db"
        pconn = sqlite3.connect(str(plugins_db_path))
        pconn.execute(
            "CREATE TABLE install_records (plugin_id TEXT, host TEXT, source_commit TEXT, installed_version TEXT)"
        )
        pconn.execute(
            "INSERT INTO install_records VALUES (?, ?, ?, ?)",
            ("roshi-demo-mcp", "antigravity", "aaaa111", "0.2.4"),
        )
        pconn.commit()
        pconn.close()

        updater = AutoUpdateChecker(
            ctx.config_store,
            ctx.db,
            ctx.catalog,
            ctx.tracker,
            github_api_base=f"http://127.0.0.1:{port}",
        )

        # Pass 1: 200 OK caches ETag & commit; installed_commit 'aaaa111' matches remote main -> up_to_date!
        r1 = updater.check_updates(plugin_id="roshi-demo-mcp", include_catalog=True)
        assert r1["status"] == "ok"
        assert r1["active_sessions_restarted"] is False
        assert r1["updates_available_count"] == 0
        p1 = ctx.tracker.get_plugin("roshi-demo-mcp", probe_daemons=False)
        assert p1["install_state"] == "up_to_date"
        assert p1["installed_commit"] == "aaaa111"
        assert p1["remote_commit"] == feed_state["main_sha"]
        assert p1["remote_etag"] == '"etag-main-v1"'

        # Pass 2: unchanged remote -> sends If-None-Match & receives 304 Not Modified!
        r2 = updater.check_updates(plugin_id="roshi-demo-mcp", include_catalog=True)
        assert r2["not_modified_count"] == 2
        assert feed_state["304_count"] >= 3  # main_head + release_latest + catalog.json
        assert any(inm == '"etag-main-v1"' for _p, inm in feed_state["if_none_match_seen"])

        # Pass 3: remote main advances & new release tag drops -> Update Available!
        feed_state["main_sha"] = "bbbb999988887777666655554444333322221111"
        feed_state["main_etag"] = '"etag-main-v2"'
        feed_state["rel_tag"] = "v0.3.0"
        feed_state["rel_etag"] = '"etag-rel-v2"'

        r3 = updater.check_updates(plugin_id="roshi-demo-mcp", include_catalog=True)
        assert r3["updates_available_count"] == 1
        assert r3["updates_available"][0]["id"] == "roshi-demo-mcp"
        assert r3["updates_available"][0]["install_state"] == "update_available"
        p3 = ctx.tracker.get_plugin("roshi-demo-mcp", probe_daemons=False)
        assert p3["update_available"] is True
        assert p3["commit_behind"] is True
        assert p3["install_state"] == "update_available"
        assert p3["remote_release_tag"] == "v0.3.0"
    finally:
        srv.shutdown()
        srv.server_close()


def test_http_cli_mcp_updates_and_profiles_preserve_active_sessions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(hosting, "register_with_server_manager", lambda **kw: {"registered": False})
    monkeypatch.setattr(hosting, "detect_lan_ipv4_addresses", lambda: ["192.168.1.20"])

    fake_home = tmp_path / "home"
    fake_state = tmp_path / "state"
    fake_repos = tmp_path / "repos"
    ag_plugins = fake_home / ".gemini" / "config" / "plugins"
    ag_plugins.mkdir(parents=True, exist_ok=True)
    repo = _make_synthetic_repo(fake_repos, "roshi-update-demo-mcp", version="0.1.0")

    ctx = EnvironmentDaemonContext(
        state_dir=fake_state,
        home_dir=fake_home,
        antigravity_plugins_dir=ag_plugins,
    )
    ctx.config_store.update(
        repo_scan_dirs=[str(fake_repos)],
        announce_to_agent_board=False,
        register_with_server_manager=False,
    )
    ctx.installer.install_plugin("roshi-update-demo-mcp", hosts=["antigravity"], warm_venv=False)

    # Bump version in repo to create an update_available plugin
    pjson = json.loads((repo / "plugin.json").read_text(encoding="utf-8"))
    pjson["version"] = "0.2.0"
    (repo / "plugin.json").write_text(json.dumps(pjson), encoding="utf-8")

    httpd = create_http_server(ctx, host="127.0.0.1", port=0)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"

    try:
        # Dashboard HTML exposes update controls and install profiles UI
        html_doc = opener.open(f"{base}/", timeout=5).read().decode("utf-8")
        assert "Check Updates (ETag)" in html_doc
        assert "Install Profile Packs" in html_doc
        assert "/api/v1/updates/check" in html_doc
        assert "/api/v1/profiles/" in html_doc

        # GET /api/v1/profiles
        profs = json.loads(opener.open(f"{base}/api/v1/profiles", timeout=5).read().decode("utf-8"))
        assert profs["status"] == "ok"
        by_id = {p["id"]: p for p in profs["profiles"]}
        assert by_id["legal"]["opt_in_required"] is True
        assert by_id["finance"]["opt_in_required"] is True
        assert by_id["core"]["opt_in_required"] is False
        assert by_id["standard"]["opt_in_required"] is False

        # POST /api/v1/profiles/standard/install dry_run=True
        req_p = urllib.request.Request(
            f"{base}/api/v1/profiles/standard/install",
            data=json.dumps({"dry_run": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        p_dry = json.loads(opener.open(req_p, timeout=5).read().decode("utf-8"))
        assert p_dry["status"] == "dry_run"
        assert "roshi-one-legal-mcp" not in p_dry["plugin_ids"]
        assert "roshi-chase-mcp" not in p_dry["plugin_ids"]

        # GET /api/v1/updates reports outdated plugin without restarting anything
        upd_info = json.loads(opener.open(f"{base}/api/v1/updates", timeout=5).read().decode("utf-8"))
        assert upd_info["updates_available_count"] == 1
        assert upd_info["active_sessions_restarted"] is False
        assert upd_info["outdated_plugins"][0]["id"] == "roshi-update-demo-mcp"

        # POST /api/v1/plugins/update-all updates cleanly & preserves active sessions
        req_u = urllib.request.Request(
            f"{base}/api/v1/plugins/update-all",
            data=json.dumps({"pull_remote": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        upd_res = json.loads(opener.open(req_u, timeout=5).read().decode("utf-8"))
        assert upd_res["status"] == "ok"
        assert upd_res["updated_count"] == 1
        assert upd_res["active_sessions_preserved"] is True
        assert upd_res["active_sessions_restarted"] is False

        after = ctx.tracker.get_plugin("roshi-update-demo-mcp", probe_daemons=False)
        assert after["installed_version"] == "0.2.0"
        assert after["install_state"] == "up_to_date"
    finally:
        httpd.shutdown()
        httpd.server_close()

    # CLI & MCP profile/update actions
    monkeypatch.setenv("ROSHI_ENVIRONMENT_STATE_DIR", str(fake_state))
    assert cli.main(["profiles"]) == 0
    cli_profs = json.loads(capsys.readouterr().out)
    assert any(p["id"] == "legal" and p["opt_in_required"] for p in cli_profs["profiles"])

    assert cli.main(["install-profile", "core", "--dry-run"]) == 0
    cli_core = json.loads(capsys.readouterr().out)
    assert set(cli_core["plugin_ids"]) == set(CORE_PROFILE_PLUGINS)

    assert cli.main(["update", "--dry-run"]) == 0
    cli_upd = json.loads(capsys.readouterr().out)
    assert cli_upd["status"] == "check_only"

    # MCP server tool checks
    mcp_profs = server.manage_profiles(action="list")
    assert mcp_profs["status"] == "ok"
    assert len(mcp_profs["profiles"]) == 5


def test_zero_runtime_pe_exe_mutation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    venv_dir = tmp_path / "venv"
    if sys.platform == "win32":
        sdir = venv_dir / "Scripts"
        py_name = "python.exe"
        pyw_name = "pythonw.exe"
    else:
        sdir = venv_dir / "bin"
        py_name = "python"
        pyw_name = "python"
    sdir.mkdir(parents=True)
    signed_py = sdir / py_name
    signed_pyw = sdir / pyw_name
    signed_py.write_bytes(b"MZ-SIGNED-PYTHON-BYTES")
    signed_pyw.write_bytes(b"MZ-SIGNED-PYTHONW-BYTES")

    # Even if ROSHI_FORCE_BRANDED_LAUNCHER=1 and SAC is off, zero PE .exe mutation occurs at runtime
    with mock.patch.dict(os.environ, {"ROSHI_FORCE_BRANDED_LAUNCHER": "1"}, clear=False):
        with mock.patch("sys.platform", "win32"), mock.patch(
            "environment_mcp.process_identity.is_windows_smart_app_control_enabled",
            return_value=False,
        ):
            exe, _ = process_identity.ensure_branded_launcher(
                plugin_id="roshi-sample-mcp",
                display_name="Roshi's Sample MCP",
                venv_dir=venv_dir,
                logo_png_path=Path(__file__).resolve().parent.parent / "assets" / "logo.png",
                version="0.2.4",
            )
            gui_exe = app_launcher.ensure_gui_app_launcher_exe(
                plugin_id="roshi-sample-mcp",
                app_name="Roshi's Sample",
                venv_dir=venv_dir,
                logo_png_path=Path(__file__).resolve().parent.parent / "assets" / "logo.png",
            )
            stamped = process_identity.stamp_windows_exe_identity(
                signed_py,
                display_name="Should Not Mutate",
            )

    assert stamped is False
    assert exe == signed_py
    assert gui_exe == signed_pyw
    assert signed_py.read_bytes() == b"MZ-SIGNED-PYTHON-BYTES"
    assert signed_pyw.read_bytes() == b"MZ-SIGNED-PYTHONW-BYTES"
    assert not (sdir / "roshi-sample-mcp.exe").exists()
    assert not (sdir / "roshi-sample-mcp-app.exe").exists()
    assert not (sdir / ".brand_roshi-sample-mcp.json").exists()
