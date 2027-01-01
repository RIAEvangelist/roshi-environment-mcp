"""Comprehensive test suite for Roshi's Environment MCP (unittest & pytest compatible)."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

from environment_mcp.catalog import CatalogManager, load_bundled_catalog
from environment_mcp.config import ConfigStore
from environment_mcp.daemon import EnvironmentDaemonContext, create_http_server
from environment_mcp.db import RegistryDB
from environment_mcp.hosts import (
    export_unified_marketplace_manifests,
    inspect_host_registrations,
    register_in_codex,
    register_in_hermes,
    register_in_json_host,
    unregister_from_codex,
    unregister_from_hermes,
    unregister_from_json_host,
)
from environment_mcp.installer import PluginInstaller
from environment_mcp.tracker import EnvironmentTracker, compare_versions, compute_plugin_manifest_hash


def _create_fake_roshi_repo(root: Path, plugin_id: str, version: str = "0.1.0", extra_py: str = "x = 1\n") -> Path:
    repo = root / plugin_id
    pkg_name = plugin_id.replace("roshi-", "").replace("-", "_")
    (repo / pkg_name).mkdir(parents=True, exist_ok=True)
    (repo / "assets").mkdir(parents=True, exist_ok=True)
    (repo / "rules").mkdir(parents=True, exist_ok=True)
    (repo / "skills" / plugin_id).mkdir(parents=True, exist_ok=True)

    (repo / "plugin.json").write_text(
        json.dumps(
            {
                "name": plugin_id,
                "displayName": f"Test {plugin_id}",
                "version": version,
                "description": f"Synthetic Roshi MCP {plugin_id} for automated tests.",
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
    (repo / "bootstrap_mcp.py").write_text("print('bootstrap')\n", encoding="utf-8")
    (repo / "run_mcp.py").write_text("print('mcp')\n", encoding="utf-8")
    (repo / "rules" / "AGENTS.md").write_text("# Test rules\n", encoding="utf-8")
    (repo / "skills" / plugin_id / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")
    (repo / pkg_name / "__init__.py").write_text(extra_py, encoding="utf-8")
    # Minimal 1x1 PNG header bytes
    (repo / "assets" / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return repo


class TestRoshiEnvironmentMCP(unittest.TestCase):
    def test_bundled_catalog_has_official_roshi_mcps(self) -> None:
        plugins = load_bundled_catalog()
        ids = {p["id"] for p in plugins}
        self.assertIn("roshi-environment-mcp", ids)
        self.assertIn("roshi-agent-board-mcp", ids)
        self.assertIn("roshi-server-manager-mcp", ids)
        self.assertIn("roshi-model-manager-mcp", ids)
        self.assertIn("roshi-speech-mcp", ids)
        self.assertIn("roshi-transcription-mcp", ids)
        self.assertIn("roshi-recorder-mcp", ids)
        self.assertIn("roshi-signal-mcp", ids)
        self.assertIn("roshi-google-chat-mcp", ids)
        self.assertIn("roshi-google-messages-mcp", ids)
        self.assertIn("roshi-google-analytics-mcp", ids)
        self.assertNotIn("roshi-echoaction-mcp", ids)
        self.assertIn("roshi-audio-sentiment-mcp", ids)
        self.assertIn("roshi-food-ordering-mcp", ids)
        self.assertIn("roshi-ev-charging-mcp", ids)
        self.assertIn("roshi-vw-mcp", ids)
        by_id = {p["id"]: p for p in plugins}
        self.assertEqual(by_id["roshi-kempo-mcp"]["repository"], "https://github.com/RIAEvangelist/roshi-kempo-mcp")
        self.assertEqual(by_id["roshi-kempo-mcp"]["git_ssh"], "git@github.com:RIAEvangelist/roshi-kempo-mcp.git")
        self.assertEqual(by_id["roshi-kempo-mcp"]["homepage"], "https://kempo.thewizardnexus.com/")

    def test_semver_comparison(self) -> None:
        self.assertEqual(compare_versions("0.1.0", "0.2.0"), -1)
        self.assertEqual(compare_versions("0.2.0", "0.2.0"), 0)
        self.assertEqual(compare_versions("1.0.0", "0.9.9"), 1)
        self.assertEqual(compare_versions("v0.1.0-beta", "0.1.0"), -1)

    def test_codex_hermes_and_json_host_surgical_edits(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            backups = root / "backups"
            bootstrap = root / "plugins" / "roshi-signal-mcp" / "bootstrap_mcp.py"
            bootstrap.parent.mkdir(parents=True, exist_ok=True)
            bootstrap.write_text("# boot\n", encoding="utf-8")

            # Codex TOML
            codex_toml = root / ".codex" / "config.toml"
            codex_toml.parent.mkdir(parents=True, exist_ok=True)
            codex_toml.write_text('model = "gpt-6"\n\n[mcp_servers.other]\ncommand = "node"\n', encoding="utf-8")
            res = register_in_codex(
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                bootstrap_path=bootstrap,
                config_file=codex_toml,
                backups_dir=backups,
            )
            self.assertEqual(res["status"], "ok")
            text = codex_toml.read_text(encoding="utf-8")
            self.assertIn("[mcp_servers.other]", text)
            self.assertIn("[mcp_servers.roshi-signal]", text)
            self.assertTrue(Path(res["backup"]).exists())

            unreg = unregister_from_codex(
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                config_file=codex_toml,
                backups_dir=backups,
            )
            self.assertEqual(unreg["status"], "ok")
            text_after = codex_toml.read_text(encoding="utf-8")
            self.assertIn("[mcp_servers.other]", text_after)
            self.assertNotIn("[mcp_servers.roshi-signal]", text_after)

            # Hermes YAML
            hermes_yaml = root / ".hermes" / "config.yaml"
            hermes_yaml.parent.mkdir(parents=True, exist_ok=True)
            hermes_yaml.write_text("theme: zen\nmcp_servers:\n  keep_me:\n    command: uv\n", encoding="utf-8")
            h_res = register_in_hermes(
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                bootstrap_path=bootstrap,
                config_file=hermes_yaml,
                backups_dir=backups,
            )
            self.assertEqual(h_res["status"], "ok")
            htext = hermes_yaml.read_text(encoding="utf-8")
            self.assertIn("keep_me:", htext)
            self.assertIn("roshi-signal:", htext)

            h_un = unregister_from_hermes(
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                config_file=hermes_yaml,
                backups_dir=backups,
            )
            self.assertEqual(h_un["status"], "ok")
            htext_after = hermes_yaml.read_text(encoding="utf-8")
            self.assertIn("keep_me:", htext_after)
            self.assertNotIn("roshi-signal:", htext_after)

            # JSON host (Claude Code / VS Code)
            vscode_json = root / "vscode" / "mcp.json"
            v_res = register_in_json_host(
                host_id="vscode",
                root_key="servers",
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                bootstrap_path=bootstrap,
                config_file=vscode_json,
                backups_dir=backups,
            )
            self.assertEqual(v_res["status"], "ok")
            vdata = json.loads(vscode_json.read_text(encoding="utf-8"))
            self.assertEqual(vdata["servers"]["roshi-signal"]["type"], "stdio")

            v_un = unregister_from_json_host(
                host_id="vscode",
                root_key="servers",
                short_id="roshi-signal",
                plugin_id="roshi-signal-mcp",
                config_file=vscode_json,
                backups_dir=backups,
            )
            self.assertEqual(v_un["status"], "ok")
            vdata2 = json.loads(vscode_json.read_text(encoding="utf-8"))
            self.assertNotIn("roshi-signal", vdata2["servers"])

    def test_full_install_drift_reinstall_update_uninstall_lifecycle(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "home"
            fake_state = root / "state"
            fake_repos = root / "repos"
            ag_plugins = fake_home / ".gemini" / "config" / "plugins"
            ag_plugins.mkdir(parents=True, exist_ok=True)
            (fake_home / ".codex").mkdir(parents=True, exist_ok=True)
            (fake_home / ".hermes").mkdir(parents=True, exist_ok=True)

            # Create a user data vault that must NEVER be deleted on uninstall
            user_vault = fake_home / "RoshiDemoVault"
            user_vault.mkdir(parents=True, exist_ok=True)
            vault_file = user_vault / "important.db"
            vault_file.write_text("precious-data", encoding="utf-8")

            # Create synthetic local Roshi MCP repo
            repo_dir = _create_fake_roshi_repo(fake_repos, "roshi-demo-mcp", version="0.1.0", extra_py="VAL = 1\n")

            store = ConfigStore(state_dir=fake_state)
            store.update(repo_scan_dirs=[str(fake_repos)], announce_to_agent_board=False, register_with_server_manager=False)
            db = RegistryDB(store.db_path)
            cat = CatalogManager(store, db)
            trk = EnvironmentTracker(store, db, cat, home_dir=fake_home, antigravity_plugins_dir=ag_plugins)
            inst = PluginInstaller(store, db, cat, trk, home_dir=fake_home, antigravity_plugins_dir=ag_plugins)

            # 1. Local repo auto-discovered as not_installed
            p0 = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertIsNotNone(p0)
            self.assertFalse(p0["installed"])
            self.assertEqual(p0["install_state"], "not_installed")

            # 2. Dry-run install changes nothing
            dry = inst.install_plugin("roshi-demo-mcp", hosts=["antigravity", "codex", "hermes"], dry_run=True)
            self.assertEqual(dry["status"], "dry_run")
            self.assertFalse((ag_plugins / "roshi-demo-mcp").exists())

            # 3. Real install to Antigravity + Codex + Hermes
            res = inst.install_plugin("roshi-demo-mcp", hosts=["antigravity", "codex", "hermes"], dry_run=False)
            self.assertEqual(res["status"], "ok")
            self.assertTrue((ag_plugins / "roshi-demo-mcp" / "plugin.json").exists())
            self.assertFalse((fake_home / ".gemini" / "config" / "config.json").exists())

            p1 = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertTrue(p1["installed"])
            self.assertEqual(p1["install_state"], "up_to_date")
            self.assertEqual(set(p1["installed_hosts"]), {"antigravity", "codex", "hermes"})

            # 4. Introduce code drift in source repo -> tracker detects 'drifted'
            (repo_dir / "demo_mcp" / "__init__.py").write_text("VAL = 2\n", encoding="utf-8")
            p_drift = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertTrue(p_drift["files_drifted"])
            self.assertEqual(p_drift["install_state"], "drifted")

            # 5. Bump version in source repo -> tracker detects 'update_available'
            pjson = json.loads((repo_dir / "plugin.json").read_text(encoding="utf-8"))
            pjson["version"] = "0.2.0"
            (repo_dir / "plugin.json").write_text(json.dumps(pjson), encoding="utf-8")
            p_upd = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertEqual(p_upd["install_state"], "update_available")

            # 6. Update all brings it back to up_to_date v0.2.0
            upd_res = inst.update_plugins(update_all=True, pull_remote=False)
            self.assertEqual(upd_res["updated_count"], 1)
            p_after = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertEqual(p_after["installed_version"], "0.2.0")
            self.assertEqual(p_after["install_state"], "up_to_date")

            # 7. Reinstall works cleanly
            re_res = inst.reinstall_plugin("roshi-demo-mcp", pull_remote=False)
            self.assertEqual(re_res["status"], "ok")

            # 8. Self-uninstall protection for roshi-environment-mcp
            blocked = inst.uninstall_plugin("roshi-environment-mcp", dry_run=False)
            self.assertEqual(blocked["status"], "blocked")

            # 9. Uninstall removes plugin & host registrations but preserves user vault
            un_res = inst.uninstall_plugin("roshi-demo-mcp", dry_run=False)
            self.assertEqual(un_res["status"], "ok")
            self.assertFalse((ag_plugins / "roshi-demo-mcp").exists())
            self.assertTrue(vault_file.exists())
            p_final = trk.get_plugin("roshi-demo-mcp", probe_daemons=False)
            self.assertFalse(p_final["installed"])
            self.assertEqual(p_final["installed_hosts"], [])

            # 10. History recorded everything
            hist = db.get_history(plugin_id="roshi-demo-mcp", limit=20)
            actions = {h["action"] for h in hist}
            self.assertTrue({"install", "update", "reinstall", "uninstall"}.issubset(actions))

            # 11. Export unified marketplace manifests
            exp = export_unified_marketplace_manifests(trk.get_snapshot(probe_daemons=False)["plugins"], root / "export")
            self.assertTrue(Path(exp["claude_marketplace_json"]).exists())
            self.assertTrue(Path(exp["catalog_json"]).exists())

    def test_http_dashboard_and_rest_api(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "home"
            fake_state = root / "state"
            fake_repos = root / "repos"
            ag_plugins = fake_home / ".gemini" / "config" / "plugins"
            ag_plugins.mkdir(parents=True, exist_ok=True)
            _create_fake_roshi_repo(fake_repos, "roshi-api-test-mcp", version="0.1.0")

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

            # Non-loopback without token must be rejected
            with self.assertRaises(ValueError):
                create_http_server(ctx, host="0.0.0.0", port=0, bearer_token="")

            server = create_http_server(ctx, host="127.0.0.1", port=0)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                # Health
                with opener.open(f"http://127.0.0.1:{port}/api/v1/health", timeout=3) as r:
                    health = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(health["status"], "ok")
                    self.assertEqual(health["dashboard_url"], "https://roshi.env.local/")

                # HEAD support on / and /api/v1/health
                head_req = urllib.request.Request(f"http://127.0.0.1:{port}/", method="HEAD")
                with opener.open(head_req, timeout=3) as r:
                    self.assertEqual(r.status, 200)
                head_h = urllib.request.Request(f"http://127.0.0.1:{port}/api/v1/health", method="HEAD")
                with opener.open(head_h, timeout=3) as r:
                    self.assertEqual(r.status, 200)

                # Connect snippets use canonical HTTPS URLs
                with opener.open(f"http://127.0.0.1:{port}/api/v1/connect", timeout=3) as r:
                    conn = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(conn["dashboard_url"], "https://roshi.env.local/")
                    self.assertEqual(conn["api_base_url"], "https://roshi.env.local/api/v1")

                # HF OAuth status
                with opener.open(f"http://127.0.0.1:{port}/auth/hf/status", timeout=3) as r:
                    hf = json.loads(r.read().decode("utf-8"))
                    self.assertFalse(hf["authenticated"])

                # Dashboard HTML
                with opener.open(f"http://127.0.0.1:{port}/", timeout=3) as r:
                    html = r.read().decode("utf-8")
                    self.assertIn("Roshi's Environment MCP", html)

                # Marketplace snapshot
                with opener.open(f"http://127.0.0.1:{port}/api/v1/marketplace?probe_daemons=0", timeout=5) as r:
                    snap = json.loads(r.read().decode("utf-8"))
                    ids = {p["id"] for p in snap["plugins"]}
                    self.assertIn("roshi-api-test-mcp", ids)

                # Install via POST
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/plugins/roshi-api-test-mcp/install",
                    data=json.dumps({"hosts": ["antigravity"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req, timeout=5) as r:
                    inst_res = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(inst_res["status"], "ok")
                    self.assertTrue((ag_plugins / "roshi-api-test-mcp" / "plugin.json").exists())

                # Uninstall via POST
                req2 = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/plugins/roshi-api-test-mcp/uninstall",
                    data=json.dumps({"hosts": ["antigravity"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req2, timeout=5) as r:
                    un_res = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(un_res["status"], "ok")
                    self.assertFalse((ag_plugins / "roshi-api-test-mcp").exists())
            finally:
                server.shutdown()
                server.server_close()


class ProcessIdentityAndCoreBootTests(unittest.TestCase):
    def test_vs_version_info_and_ico_frames(self) -> None:
        from environment_mcp.process_identity import (
            build_ico_frames_from_png,
            build_vs_version_info_bytes,
            compact_launcher_env,
        )

        ver = build_vs_version_info_bytes(
            file_description="Roshi's Environment MCP",
            product_name="Roshi's Environment MCP",
            original_filename="roshi-environment-mcp.exe",
            internal_name="roshi-environment-mcp",
            version="0.2.0",
        )
        self.assertGreater(len(ver), 128)
        self.assertIn("VS_VERSION_INFO".encode("utf-16-le"), ver)
        self.assertIn("Roshi's Environment MCP".encode("utf-16-le"), ver)
        self.assertIn("roshi-environment-mcp.exe".encode("utf-16-le"), ver)

        logo = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
        frames = build_ico_frames_from_png(logo)
        self.assertTrue(len(frames) >= 1)
        for w, h, data in frames:
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)
            self.assertTrue(data.startswith(b"\x89PNG"))

        import tempfile
        with tempfile.TemporaryDirectory() as td:
            cenv = compact_launcher_env(Path(td), Path(td))
            self.assertEqual(cenv["PYTHONPATH"], str(Path(td)))

    def test_core_boot_quartet_catalog_and_specs(self) -> None:
        from environment_mcp.roshi_ecosystem import CORE_BOOT_QUARTET

        quartet_ids = {s["server_id"] for s in CORE_BOOT_QUARTET}
        self.assertEqual(
            quartet_ids,
            {"roshi-environment-mcp", "roshi-model-manager-mcp", "roshi-agent-board-mcp"},
        )
        cat_path = Path(__file__).resolve().parent.parent / "registry" / "catalog.json"
        cat = json.loads(cat_path.read_text(encoding="utf-8"))
        by_id = {p["id"]: p for p in cat.get("plugins", [])}
        for qid in ("roshi-server-manager-mcp", "roshi-environment-mcp", "roshi-model-manager-mcp", "roshi-agent-board-mcp"):
            self.assertTrue(by_id[qid].get("auto_start"), f"{qid} should have auto_start=True in catalog.json")
        for on_demand in ("roshi-speech-mcp", "roshi-signal-mcp", "roshi-recorder-mcp"):
            if on_demand in by_id:
                self.assertFalse(by_id[on_demand].get("auto_start", False), f"{on_demand} should remain on-demand")

    def test_auto_waking_app_launcher_specs_and_shortcut_parser(self) -> None:
        from environment_mcp.app_launcher import ROSHI_APP_SPECS, _extract_plugin_from_shortcut

        for req_id in (
            "roshi-server-manager-mcp",
            "roshi-environment-mcp",
            "roshi-model-manager-mcp",
            "roshi-agent-board-mcp",
            "roshi-recorder-mcp",
            "roshi-disk-space-mcp",
            "roshi-one-legal-mcp",
            "roshi-tyler-tech-mcp",
        ):
            self.assertIn(req_id, ROSHI_APP_SPECS)
            self.assertTrue(ROSHI_APP_SPECS[req_id]["hostname"].endswith(".local"))
            self.assertTrue(ROSHI_APP_SPECS[req_id]["daemon_args"])

        pid, browser, prof, wsize = _extract_plugin_from_shortcut(
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r'--app=https://roshi.recorder.local/ --user-data-dir="C:\Users\demo\.roshi-recorder-mcp\desktop_app_profile" --window-size=1120,840',
        )
        self.assertEqual(pid, "roshi-recorder-mcp")
        self.assertTrue(browser.endswith("msedge.exe"))
        self.assertEqual(wsize, "1120,840")
        self.assertIn("desktop_app_profile", prof)

    def test_root_os_service_and_dynamic_plugin_json_discovery(self) -> None:
        import tempfile
        from environment_mcp.app_launcher import resolve_roshi_app_spec
        from environment_mcp.services import install_root_os_service, stop_mcp_service

        dry = install_root_os_service(dry_run=True)
        self.assertEqual(dry["status"], "dry_run")
        self.assertIn("daemon-run", dry.get("content", ""))

        prot = stop_mcp_service("roshi-environment-mcp")
        self.assertEqual(prot["status"], "protected")

        # Verify zero-code scalability: a brand-new MCP declaring daemon metadata in plugin.json resolves cleanly
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td) / "roshi-future-mcp"
            pdir.mkdir(parents=True)
            (pdir / "plugin.json").write_text(
                json.dumps(
                    {
                        "id": "roshi-future-mcp",
                        "display_name": "Roshi's Future MCP",
                        "daemon": {
                            "port": 8899,
                            "hostname": "roshi.future.local",
                            "health_path": "/api/v1/health",
                            "args": ["-m", "future_mcp.cli", "serve", "--port", "8899"],
                        },
                    }
                ),
                encoding="utf-8",
            )
            spec = resolve_roshi_app_spec("roshi-future-mcp", plugins_dir=Path(td))
            self.assertIsNotNone(spec)
            self.assertEqual(spec["port"], 8899)
            self.assertEqual(spec["hostname"], "roshi.future.local")
            self.assertEqual(spec["daemon_args"][0], "-m")

    def test_smart_app_control_bypasses_branded_exe_stamping(self) -> None:
        import os
        import tempfile
        from unittest import mock
        from environment_mcp.process_identity import (
            ensure_branded_launcher,
            is_windows_smart_app_control_enabled,
        )

        with mock.patch.dict(os.environ, {"ROSHI_DISABLE_BRANDED_LAUNCHER": "1"}, clear=False):
            os.environ.pop("ROSHI_FORCE_BRANDED_LAUNCHER", None)
            self.assertTrue(is_windows_smart_app_control_enabled())

        with mock.patch.dict(
            os.environ,
            {"ROSHI_DISABLE_BRANDED_LAUNCHER": "1", "ROSHI_FORCE_BRANDED_LAUNCHER": "1"},
            clear=False,
        ):
            self.assertFalse(is_windows_smart_app_control_enabled())

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            venv_dir = root / "venv"
            if os.name == "nt":
                sdir = venv_dir / "Scripts"
                py_name = "python.exe"
                stamped_name = "roshi-sample-mcp.exe"
            else:
                sdir = venv_dir / "bin"
                py_name = "python"
                stamped_name = "roshi-sample-mcp"
            sdir.mkdir(parents=True)
            signed_py = sdir / py_name
            signed_py.write_bytes(b"signed-python")
            stale_stamped = sdir / stamped_name
            stale_stamped.write_bytes(b"unsigned-stamped")

            with mock.patch("sys.platform", "win32"), mock.patch(
                "environment_mcp.process_identity.is_windows_smart_app_control_enabled",
                return_value=True,
            ):
                exe, _extra = ensure_branded_launcher(
                    plugin_id="roshi-sample-mcp",
                    display_name="Roshi's Sample MCP",
                    venv_dir=venv_dir,
                )
            self.assertEqual(exe, signed_py)
            self.assertFalse((sdir / ".brand_roshi-sample-mcp.json").exists())

    def test_offline_qr_and_lan_cookie_pairing(self) -> None:
        import http.client
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        from environment_mcp.lan_share import (
            SESSION_COOKIE_NAME,
            bind_http_server_with_fallback,
            build_lan_share_payload,
            compute_session_cookie_value,
            detect_mdns_hostname,
            render_qr_svg,
            verify_session_cookie_header,
            wrap_handler_with_lan_share,
        )

        # 0. Automatic random free-port fallback when preferred port is already busy (EADDRINUSE)
        blocker = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        busy_port = int(blocker.server_address[1])
        try:
            fb_srv, actual_port, fell_back = bind_http_server_with_fallback(
                ThreadingHTTPServer, "127.0.0.1", busy_port, BaseHTTPRequestHandler
            )
            try:
                self.assertTrue(fell_back)
                self.assertGreater(actual_port, 0)
                self.assertNotEqual(actual_port, busy_port)
            finally:
                fb_srv.server_close()
        finally:
            blocker.server_close()

        # 1. Pure offline SVG QR generation (zero network, zero query strings, single-label mDNS default)
        self.assertTrue(detect_mdns_hostname("roshi.env.local").endswith("-roshi-env.local"))
        svg = render_qr_svg("http://192.168.1.50:8788/#pair=tok_example_12345")
        self.assertIn("<svg ", svg)
        self.assertIn("<path ", svg)
        self.assertNotIn("src=", svg)
        self.assertNotIn("href=", svg)
        self.assertNotIn("https://", svg)

        payload = build_lan_share_payload(
            service_name="Roshi's Environment",
            local_hostname="roshi.env.local",
            port=8788,
            lan_ips=["192.168.1.50"],
            bearer_token="tok_example_12345",
            intranet_enabled=True,
            mdns_hostname="demo-box-roshi-env.local",
            port_80_active=True,
        )
        self.assertEqual(payload["default_mode"], "mdns")
        self.assertEqual(payload["mdns_hostname"], "demo-box-roshi-env.local")
        self.assertEqual(payload["mdns_base_url"], "http://demo-box-roshi-env.local/")
        self.assertEqual(payload["mdns_share_url"], "http://demo-box-roshi-env.local/#pair=tok_example_12345")
        self.assertEqual(payload["ip_share_url"], "http://192.168.1.50:8788/#pair=tok_example_12345")
        self.assertEqual(payload["share_url"], "http://demo-box-roshi-env.local/#pair=tok_example_12345")
        self.assertEqual(payload["canonical_share_url"], "https://roshi.env.local/#pair=tok_example_12345")
        self.assertTrue(payload["trust_url"].endswith("/trust"))
        self.assertIn("<svg ", payload["trust_qr_svg"])
        self.assertNotIn("?token=", payload["share_url"])
        self.assertIn("<svg ", payload["mdns_qr_svg"])
        self.assertIn("<svg ", payload["ip_qr_svg"])
        self.assertIn("<svg ", payload["qr_svg"])
        self.assertIn("<svg ", payload["canonical_qr_svg"])

        # 2. HMAC cookie derivation & instant revocation on token rotation
        cval = compute_session_cookie_value("tok_a")
        self.assertTrue(verify_session_cookie_header(f"{SESSION_COOKIE_NAME}={cval}", "tok_a"))
        self.assertFalse(verify_session_cookie_header(f"{SESSION_COOKIE_NAME}={cval}", "tok_b"))

        # 3. End-to-end HTTP wrapper verification
        state = {
            "intranet_enabled": True,
            "require_auth": True,
            "bearer_token": "tok_live_secret_001",
            "port": 0,
            "lan_ips": ["192.168.1.50"],
        }

        class _DemoHandler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: object) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/":
                    body = b"<!doctype html><html><body><div id='hosting-card'></div></body></html>"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path == "/api/secret":
                    if self.headers.get("Authorization") != f"Bearer {state['bearer_token']}":
                        self.send_response(401)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    body = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        wrapped = wrap_handler_with_lan_share(
            _DemoHandler,
            service_name="Roshi Demo",
            local_hostname="roshi.demo.local",
            get_state_fn=lambda _h: state,
        )
        srv = ThreadingHTTPServer(("127.0.0.1", 0), wrapped)
        port = srv.server_address[1]
        state["port"] = port
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # Loopback share payload succeeds with offline QR SVG
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/v1/hosting/share")
            r = c.getresponse()
            data = json.loads(r.read().decode("utf-8"))
            self.assertEqual(r.status, 200)
            self.assertIn("<svg ", data["qr_svg"])
            self.assertIn("#pair=tok_live_secret_001", data["share_url"])
            c.close()

            # LAN client is blocked from reading /api/v1/hosting/share
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/v1/hosting/share", headers={"X-Forwarded-For": "192.168.1.44"})
            r = c.getresponse()
            r.read()
            self.assertEqual(r.status, 403)
            c.close()

            # Unauthenticated LAN browser on GET / receives HTML Sign-In Gate (not raw 401 JSON)
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/", headers={"X-Forwarded-For": "192.168.1.44"})
            r = c.getresponse()
            gate_html = r.read().decode("utf-8")
            self.assertEqual(r.status, 200)
            self.assertIn("/api/v1/hosting/session", gate_html)
            self.assertIn("history.replaceState", gate_html)
            c.close()

            # POST /api/v1/hosting/session sets HttpOnly cookie
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            body = json.dumps({"token": "tok_live_secret_001"}).encode("utf-8")
            c.request(
                "POST",
                "/api/v1/hosting/session",
                body=body,
                headers={"Content-Type": "application/json", "X-Forwarded-For": "192.168.1.44"},
            )
            r = c.getresponse()
            r.read()
            self.assertEqual(r.status, 200)
            set_cookie = r.getheader("Set-Cookie") or ""
            self.assertIn(f"{SESSION_COOKIE_NAME}=", set_cookie)
            self.assertIn("HttpOnly", set_cookie)
            cookie_pair = set_cookie.split(";", 1)[0]
            c.close()

            # Cookie grants access to protected API endpoint
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/secret", headers={"Cookie": cookie_pair, "X-Forwarded-For": "192.168.1.44"})
            r = c.getresponse()
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(r.read().decode("utf-8"))["ok"], True)
            c.close()

            # Token rotation immediately invalidates old phone session cookie
            state["bearer_token"] = "tok_live_secret_002"
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/secret", headers={"Cookie": cookie_pair, "X-Forwarded-For": "192.168.1.44"})
            r = c.getresponse()
            r.read()
            self.assertEqual(r.status, 401)
            c.close()

            # DELETE /api/v1/hosting/session clears cookie
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("DELETE", "/api/v1/hosting/session")
            r = c.getresponse()
            r.read()
            self.assertEqual(r.status, 200)
            self.assertIn("Max-Age=0", r.getheader("Set-Cookie") or "")
            c.close()

            # Loopback GET / injects offline QR widget script
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/")
            r = c.getresponse()
            html_out = r.read().decode("utf-8")
            self.assertEqual(r.status, 200)
            self.assertIn("roshi-lan-qr-widget", html_out)
            c.close()
        finally:
            srv.shutdown()
            srv.server_close()

    def test_localize_mcp_config_and_zero_false_drift(self) -> None:
        from environment_mcp.hosts import resolve_base_python
        from environment_mcp.installer import (
            _detect_venv_markers,
            _extract_plugin_requirements,
            _localize_plugin_mcp_config,
        )

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = _create_fake_roshi_repo(root / "src", "roshi-sample-mcp", version="0.1.0")
            dst = _create_fake_roshi_repo(root / "dst", "roshi-sample-mcp", version="0.1.0")

            # Simulate legacy broken ${plugin_dir} placeholder in dst
            (dst / "mcp_config.json").write_text(
                json.dumps(
                    {
                        "mcpServers": {
                            "roshi-sample-mcp": {
                                "command": "python",
                                "args": ["${plugin_dir}/bootstrap_mcp.py"],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            base_py = resolve_base_python()
            self.assertTrue(bool(base_py))

            patch = _localize_plugin_mcp_config(dst, base_py)
            self.assertTrue(patch["patched"])
            patched_cfg = json.loads((dst / "mcp_config.json").read_text(encoding="utf-8"))
            srv = patched_cfg["mcpServers"]["roshi-sample-mcp"]
            self.assertEqual(srv["command"], base_py)
            self.assertTrue(srv["args"][0].endswith("/bootstrap_mcp.py"))
            self.assertNotIn("${plugin_dir}", srv["args"][0])

            # Manifest hash must match source repo despite localized python & absolute path
            self.assertEqual(
                compute_plugin_manifest_hash(src),
                compute_plugin_manifest_hash(dst),
            )

            # Marker & requirements extraction handles v2 markers, extras [cli], # ] comments, and Py 3.10 fallback
            from unittest import mock

            (dst / "bootstrap_mcp.py").write_text(
                'REQUIREMENTS = [\n'
                '    # Keep extras brackets [cli] and comment ] intact\n'
                '    "mcp[cli]>=2.0.0",\n'
                '    "httpx>=0.27.0",\n'
                '    "colorama>=0.4.6; sys_platform == \'win32\'",\n'
                ']\n'
                'marker = cache / ".deps_ready_v2"\n',
                encoding="utf-8",
            )
            (dst / "pyproject.toml").write_text(
                '[project]\ndependencies = [\n'
                '  # Comment with ] bracket should not truncate\n'
                '  "mcp>=1.6.0",\n'
                '  "uvicorn[standard]>=0.30.0",\n'
                '  "cryptography>=42.0.0",\n'
                '  "tzdata>=2024.1; sys_platform == \'win32\'",\n'
                ']\n',
                encoding="utf-8",
            )
            self.assertEqual(_detect_venv_markers(dst), [".deps_ready_v2"])
            expected_reqs = [
                "mcp[cli]>=2.0.0",
                "httpx>=0.27.0",
                "colorama>=0.4.6; sys_platform == 'win32'",
                "uvicorn[standard]>=0.30.0",
                "cryptography>=42.0.0",
                "tzdata>=2024.1; sys_platform == 'win32'",
            ]
            reqs, editable = _extract_plugin_requirements(dst)
            self.assertFalse(editable)
            self.assertEqual(reqs, expected_reqs)

            # Verify Python 3.10 fallback path (without tomllib) also preserves extras & ] comments
            with mock.patch("environment_mcp.installer.tomllib", None):
                reqs_310, editable_310 = _extract_plugin_requirements(dst)
            self.assertFalse(editable_310)
            self.assertEqual(reqs_310, expected_reqs)

            # inspect_venv_health recognizes both .deps_ready* and .installed_* markers (e.g., roshi-voice-id-mcp)
            import os
            from environment_mcp.tracker import inspect_venv_health

            fake_home = root / "fake_home"
            vid_venv = fake_home / ".cache" / "roshi-voice-id-mcp" / "venv"
            vid_sdir = vid_venv / ("Scripts" if os.name == "nt" else "bin")
            vid_sdir.mkdir(parents=True)
            (vid_sdir / ("python.exe" if os.name == "nt" else "python")).write_bytes(b"py")
            (vid_venv / ".installed_voice_id_0_1_0").write_text("ok", encoding="utf-8")
            vh = inspect_venv_health("roshi-voice-id-mcp", home_dir=fake_home)
            self.assertTrue(vh["ready"])
            self.assertEqual(vh["markers"], [".installed_voice_id_0_1_0"])

    def test_win11_silent_daemon_flags_and_pythonw_preference(self) -> None:
        import subprocess
        import sys
        import tempfile
        from unittest import mock
        from environment_mcp import app_launcher, daemon, models_boss, process_identity, services

        class FakeStartupInfo:
            def __init__(self) -> None:
                self.dwFlags = 0
                self.wShowWindow = 1

        with mock.patch("sys.platform", "win32"), mock.patch.object(
            subprocess, "STARTUPINFO", FakeStartupInfo, create=True
        ), mock.patch.object(subprocess, "STARTF_USESHOWWINDOW", 1, create=True):
            kw = process_identity.silent_daemon_popen_kwargs(redirect_stdio=True)
            flags = kw["creationflags"]
            self.assertEqual(flags & 0x00000008, 0, "DETACHED_PROCESS must NOT be combined with CREATE_NO_WINDOW")
            self.assertNotEqual(flags & 0x08000000, 0)
            self.assertNotEqual(flags & 0x00000200, 0)
            self.assertEqual(kw["startupinfo"].wShowWindow, 0)
            self.assertEqual(kw["stdin"], subprocess.DEVNULL)
            self.assertEqual(kw["stdout"], subprocess.DEVNULL)
            self.assertEqual(kw["stderr"], subprocess.DEVNULL)

            with tempfile.TemporaryDirectory() as td:
                vdir = Path(td) / "venv"
                sdir = vdir / "Scripts"
                sdir.mkdir(parents=True)
                py_exe = sdir / "python.exe"
                pyw_exe = sdir / "pythonw.exe"
                py_exe.write_bytes(b"py")
                pyw_exe.write_bytes(b"pyw")
                self.assertEqual(process_identity.prefer_windowless_python(py_exe, vdir), pyw_exe)

        repo_pkg = Path(app_launcher.__file__).resolve().parent
        for mod_file in ("daemon.py", "models_boss.py", "services.py"):
            src = (repo_pkg / mod_file).read_text(encoding="utf-8")
            self.assertNotIn("DETACHED_PROCESS", src, f"{mod_file} must not combine DETACHED_PROCESS with CREATE_NO_WINDOW")

        # Keep app_launcher daemon paths & embedded _spawn_service free of DETACHED_PROCESS | CREATE_NO_WINDOW
        al_src = Path(app_launcher.__file__).read_text(encoding="utf-8")
        daemon_block_end = al_src.index("def _find_browser(")
        self.assertNotIn("DETACHED_PROCESS", al_src[:daemon_block_end])
        launch_app_src = al_src[al_src.index("def launch_roshi_app(") : al_src.index("def _extract_plugin_from_shortcut(")]
        self.assertNotIn("DETACHED_PROCESS", launch_app_src)
        self.assertNotIn("DETACHED_PROCESS", daemon.serve_forever.__code__.co_names)
        _ = (models_boss, services, sys)


if __name__ == "__main__":
    unittest.main()
