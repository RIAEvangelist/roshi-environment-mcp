"""Standalone cross-platform CLI for Roshi's Environment MCP (works with any AI host or script)."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__
from .catalog import CatalogManager
from .config import ConfigStore, PLUGIN_ROOT
from .daemon import daemon_status, serve_forever, start_daemon_background, stop_daemon
from .db import RegistryDB
from .desktop_app import (
    APP_NAME,
    APP_SHORT_NAME,
    install_local_desktop_app,
    open_dashboard_window,
)
from .hf_oauth import HuggingFaceOAuthManager
from .hf_setup_window import spawn_hf_setup_window
from .hosting import handle_hosting_action
from .hosts import export_unified_marketplace_manifests, generate_connect_snippets
from .installer import PluginInstaller
from .models_boss import ModelWorkdayBoss
from .tracker import EnvironmentTracker
from .updater import AutoUpdateChecker


def _build_services():
    store = ConfigStore()
    db = RegistryDB(store.db_path)
    cat = CatalogManager(store, db)
    trk = EnvironmentTracker(store, db, cat)
    inst = PluginInstaller(store, db, cat, trk)
    upd = AutoUpdateChecker(store, db, cat, trk)
    return store, db, cat, trk, inst, upd


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


def _print_table(plugins: list[dict[str, Any]]) -> None:
    if not plugins:
        print("No Roshi MCP plugins matched.")
        return
    header = f"{'PLUGIN ID':<28} {'STATE':<18} {'INST':<8} {'LATEST':<8} {'HOSTS':<24} {'DAEMON'}"
    print(header)
    print("-" * len(header))
    for p in plugins:
        hosts = ",".join(p.get("installed_hosts") or []) or "-"
        daemon = (
            f"ONLINE ({p['local_hostname']})"
            if p.get("daemon_online") and p.get("local_hostname")
            else ("ONLINE" if p.get("daemon_online") else (p.get("local_hostname") or "stdio"))
        )
        print(
            f"{p['id']:<28} {p['install_state']:<18} "
            f"{(p['installed_version'] or '-'):<8} {(p['latest_version'] or '-'):<8} "
            f"{hosts[:23]:<24} {daemon}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="roshi-env",
        description="Roshi's Environment MCP — Marketplace, System Tracker & Multi-Host Plugin Manager",
    )
    parser.add_argument("--version", action="version", version=f"roshi-environment-mcp {__version__}")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")

    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Run full ecosystem & host diagnostic")

    p_list = sub.add_parser("list", help="List Roshi MCPs in marketplace & installed status")
    p_list.add_argument("--status", default="all", choices=["all", "installed", "available", "updates", "daemons", "legacy"])
    p_list.add_argument("--category", default="")
    p_list.add_argument("--query", default="")
    p_list.add_argument("--no-probe", action="store_true", help="Skip localhost daemon port probes")

    p_info = sub.add_parser("info", help="Show detailed info for a plugin")
    p_info.add_argument("plugin_id")

    p_inst = sub.add_parser("install", help="Install a Roshi MCP plugin or install_profile pack")
    p_inst.add_argument("plugin_id", nargs="?", default="")
    p_inst.add_argument("--profile", default="", help="Install profile pack (core, standard, legal, finance, full)")
    p_inst.add_argument("--hosts", default="antigravity", help="Comma-separated hosts (antigravity,hermes,codex,claude_code,openclaw,cursor,vscode,all)")
    p_inst.add_argument("--source", default="", help="Optional local source repo path override")
    p_inst.add_argument("--warm-venv", action="store_true", default=True, help="Pre-warm isolated Python venv (default: enabled)")
    p_inst.add_argument("--no-warm-venv", dest="warm_venv", action="store_false", help="Skip pre-warming isolated Python venv")
    p_inst.add_argument("--pull", action="store_true")
    p_inst.add_argument("--dry-run", action="store_true")

    p_prof = sub.add_parser("profiles", help="List available install_profile packs (Core vs Opt-In Legal/Finance)")
    p_prof.add_argument("--profile", default="", help="Show details for a specific profile")

    p_inst_prof = sub.add_parser("install-profile", help="Install an explicit install_profile pack (core, standard, legal, finance, full)")
    p_inst_prof.add_argument("profile", choices=["core", "standard", "legal", "finance", "full"])
    p_inst_prof.add_argument("--hosts", default="antigravity", help="Comma-separated hosts")
    p_inst_prof.add_argument("--warm-venv", action="store_true", default=True)
    p_inst_prof.add_argument("--no-warm-venv", dest="warm_venv", action="store_false")
    p_inst_prof.add_argument("--pull", action="store_true")
    p_inst_prof.add_argument("--dry-run", action="store_true")

    p_rep = sub.add_parser("repair-plugins", help="Repair all installed Antigravity Roshi plugins (patch mcp_config.json + warm missing/broken venvs)")
    p_rep.add_argument("--rebuild-venv", action="store_true", help="Force clean rebuild of every plugin's cached venv")
    p_rep.add_argument("--dry-run", action="store_true")

    p_reinst = sub.add_parser("reinstall", help="Reinstall / repair an installed Roshi MCP plugin")
    p_reinst.add_argument("plugin_id")
    p_reinst.add_argument("--hosts", default="", help="Comma-separated hosts (defaults to currently registered hosts)")
    p_reinst.add_argument("--source", default="")
    p_reinst.add_argument("--rebuild-venv", action="store_true")
    p_reinst.add_argument("--no-pull", action="store_true")
    p_reinst.add_argument("--dry-run", action="store_true")

    p_uninst = sub.add_parser("uninstall", help="Uninstall a Roshi MCP plugin (preserves user data vaults)")
    p_uninst.add_argument("plugin_id")
    p_uninst.add_argument("--hosts", default="", help="Comma-separated hosts (defaults to currently registered hosts)")
    p_uninst.add_argument("--purge-venv", action="store_true")
    p_uninst.add_argument("--allow-self", action="store_true")
    p_uninst.add_argument("--dry-run", action="store_true")

    p_chk = sub.add_parser("check-updates", help="Conditional ETag/If-None-Match check on main head & releases against installed source_commit")
    p_chk.add_argument("--plugin", default="", help="Optional single plugin ID to check")
    p_chk.add_argument("--force", action="store_true", help="Bypass cached ETag headers")
    p_chk.add_argument("--no-catalog", action="store_true", help="Skip refreshing remote catalog feeds")

    p_upd = sub.add_parser("update", help="Check or update outdated/drifted Roshi MCPs")
    p_upd.add_argument("plugin_id", nargs="?", default="")
    p_upd.add_argument("--all", dest="update_all", action="store_true")
    p_upd.add_argument("--check-remote", action="store_true", help="Run conditional ETag remote check first")
    p_upd.add_argument("--no-pull", action="store_true")
    p_upd.add_argument("--dry-run", action="store_true")

    p_sync = sub.add_parser("sync-catalog", help="Refresh marketplace feeds & scan local repos")
    p_sync.add_argument("--local-only", action="store_true")
    p_sync.add_argument("--force", action="store_true")

    p_hosts = sub.add_parser("hosts", help="Inspect detected AI hosts or sync plugins to a host")
    p_hosts.add_argument("--sync", dest="sync_host", default="", help="Sync all installed Roshi MCPs to this host")
    p_hosts.add_argument("--export", dest="export_dir", default="", help="Export unified marketplace manifests to directory")
    p_hosts.add_argument("--dry-run", action="store_true")

    p_hist = sub.add_parser("history", help="Show install/reinstall/uninstall audit log")
    p_hist.add_argument("--plugin", default="")
    p_hist.add_argument("--limit", type=int, default=30)

    sub.add_parser("connect", help="Show cross-AI connect snippets")
    p_hf = sub.add_parser("hf-login", help="Open browser to Sign in with Hugging Face (PKCE OAuth via https://roshi.env.local/)")
    p_hf.add_argument("--no-browser", action="store_true", help="Print login URL without opening browser")
    sub.add_parser("hf-status", help="Show Hugging Face OAuth sign-in status (secret-free)")
    sub.add_parser("hf-logout", help="Sign out of Hugging Face locally")
    sub.add_parser("daemon-start", help="Start background Marketplace Dashboard daemon (https://roshi.env.local/)")
    sub.add_parser("daemon-stop", help="Stop background Marketplace Dashboard daemon")
    sub.add_parser("daemon-status", help="Check Marketplace Dashboard daemon status")
    sub.add_parser("brand-processes", help="Stamp custom Task Manager icon + display name (or POSIX symlink) for all installed Roshi MCPs")
    sub.add_parser("ensure-boot", help="Ensure all installed Core Boot Quartet MCPs (Server Manager, Environment, Model Manager, Agent Board) are branded & set to auto-start")

    p_hosting = sub.add_parser("hosting", help="Manage Local-Only vs Intranet (LAN) hosting, Bearer auth, & Desktop App")
    h_sub = p_hosting.add_subparsers(dest="hosting_action", required=True)
    h_sub.add_parser("status", help="Show current Local-Only / Intranet (LAN) hosting status (secret-free)")
    h_en = h_sub.add_parser("enable-intranet", help="Enable opt-in Intranet (LAN) hosting with Bearer auth")
    h_en.add_argument("--no-auth", dest="require_auth", action="store_false", default=True, help="Disable Bearer auth (not recommended)")
    h_sub.add_parser("disable-intranet", help="Switch back to strict Local-Only (127.0.0.1) hosting")
    h_sub.add_parser("rotate-token", help="Rotate the Intranet (LAN) Bearer authentication token")
    h_sub.add_parser("open-dashboard", help="Open Marketplace Dashboard as an installed local PWA or chromeless desktop app")
    h_inst = h_sub.add_parser("install-app", help="Install OS-native Start Menu / Desktop shortcuts for Roshi's Environment")
    h_inst.add_argument("--no-desktop-shortcut", action="store_true", help="Skip creating a Desktop shortcut")

    p_models = sub.add_parser("models", help="Boss of the Model Work Day — full CRUD & workday stacks via Model Manager")
    m_sub = p_models.add_subparsers(dest="models_action", required=True)
    m_sub.add_parser("status", help="Live GPU/VRAM, running models, leases, runners, & workday stacks")
    m_list = m_sub.add_parser("list", help="List installed local models")
    m_list.add_argument("--modality", default="")
    m_list.add_argument("--runner", default="")
    m_list.add_argument("--query", default="")
    m_search = m_sub.add_parser("search", help="Hardware-aware search across local, curated, & Hugging Face Hub")
    m_search.add_argument("query", nargs="?", default="")
    m_search.add_argument("--modality", default="")
    m_search.add_argument("--offline", action="store_true")
    m_search.add_argument("--limit", type=int, default=15)
    m_ensure = m_sub.add_parser("ensure", help="Ensure a task or model is installed & running")
    m_ensure.add_argument("target", help="Task ('coding', 'asr', 'tts', 'vlm', 'embeddings') or model name/URI")
    m_ensure.add_argument("--auto-install", action="store_true")
    m_ensure.add_argument("--strategy", default="check")
    m_ensure.add_argument("--dry-run", action="store_true")
    m_start = m_sub.add_parser("start", help="Start a local model")
    m_start.add_argument("target", help="Model ID or name")
    m_start.add_argument("--runner", default="")
    m_start.add_argument("--strategy", default="check")
    m_stop = m_sub.add_parser("stop", help="Stop a running model")
    m_stop.add_argument("target", help="Instance ID or model name")
    m_stop.add_argument("--force", action="store_true")
    m_restart = m_sub.add_parser("restart", help="Restart a running model")
    m_restart.add_argument("target", help="Instance ID or model name")
    m_inst = m_sub.add_parser("install", help="Pull/install a model (ollama://..., hf://..., or search phrase)")
    m_inst.add_argument("source_uri")
    m_inst.add_argument("--modality", default="")
    m_inst.add_argument("--start", action="store_true", help="Start immediately after install")
    m_inst.add_argument("--dry-run", action="store_true")
    m_reinst = m_sub.add_parser("reinstall", help="Reinstall/repair an installed model")
    m_reinst.add_argument("target")
    m_reinst.add_argument("--source-uri", default="")
    m_reinst.add_argument("--dry-run", action="store_true")
    m_rm = m_sub.add_parser("remove", help="Remove a model from catalog (and optionally disk)")
    m_rm.add_argument("model_id")
    m_rm.add_argument("--delete-file", action="store_true")
    m_rm.add_argument("--execute", action="store_true", help="Actually delete (default is dry-run preview)")
    m_sub.add_parser("scan", help="Re-scan local model caches/disks")
    m_sub.add_parser("runners", help="List detected local runners")
    m_wd_start = m_sub.add_parser("workday-start", help="Start a saved Workday Model Stack")
    m_wd_start.add_argument("stack", nargs="?", default="daily-dev")
    m_wd_start.add_argument("--auto-install", action="store_true")
    m_wd_start.add_argument("--dry-run", action="store_true")
    m_wd_stop = m_sub.add_parser("workday-stop", help="Stop all managed running models to reclaim VRAM")
    m_wd_stop.add_argument("--force", action="store_true")
    m_sub.add_parser("stacks", help="List saved Workday Model Stacks")

    p_run = sub.add_parser("daemon-run", help="Run Marketplace Dashboard daemon in foreground")
    p_run.add_argument("--host", default=None)
    p_run.add_argument("--port", type=int, default=None)

    sub.add_parser("repair-apps", help="Upgrade all existing Roshi Desktop/Start Menu/Taskbar app shortcuts to auto-wake their daemons")
    p_launch = sub.add_parser("launch-app", help="Wake Server Manager + target MCP daemon on demand and open its canonical HTTPS desktop app")
    p_launch.add_argument("plugin_id", help="Roshi MCP plugin ID (e.g. roshi-recorder-mcp)")

    p_svc = sub.add_parser("service", help="Manage Roshi Environment OS boot service and start/stop/open Roshi MCP services")
    s_sub = p_svc.add_subparsers(dest="service_action", required=True)
    s_sub.add_parser("status", help="Show OS boot service status and all installed Roshi MCP service states")
    s_boot = s_sub.add_parser("install-boot", help="Install Roshi Environment as a cross-platform OS boot service")
    s_boot.add_argument("--dry-run", action="store_true")
    s_core = s_sub.add_parser("ensure-core", help="Install OS boot service, ensure Core Boot Quartet installed, and start core services")
    s_core.add_argument("--dry-run", action="store_true")
    s_start = s_sub.add_parser("start", help="Start a Roshi MCP service")
    s_start.add_argument("plugin_id")
    s_stop = s_sub.add_parser("stop", help="Stop a Roshi MCP service")
    s_stop.add_argument("plugin_id")
    s_open = s_sub.add_parser("open", help="Auto-wake and open a Roshi MCP desktop app")
    s_open.add_argument("plugin_id")

    args = parser.parse_args(argv)
    store, db, cat, trk, inst, upd = _build_services()

    if args.cmd == "models":
        boss = ModelWorkdayBoss(store, installer=inst)
        ma = args.models_action
        if ma == "status":
            _print_json(boss.status(auto_start=True))
        elif ma == "list":
            _print_json(boss.list_models(modality=args.modality, runner=args.runner, query=args.query))
        elif ma == "search":
            _print_json(boss.search_models(need=args.query, modality=args.modality, include_online=not args.offline, limit=args.limit))
        elif ma == "ensure":
            _print_json(boss.ensure_model(task_or_model=args.target, auto_install=args.auto_install, strategy=args.strategy, dry_run=args.dry_run))
        elif ma == "start":
            _print_json(boss.start_model(model_id_or_name=args.target, runner_id=args.runner, strategy=args.strategy))
        elif ma == "stop":
            _print_json(boss.stop_model(instance_id_or_model=args.target, force=args.force))
        elif ma == "restart":
            _print_json(boss.restart_model(instance_id_or_model=args.target))
        elif ma == "install":
            _print_json(boss.install_model(source_uri=args.source_uri, modality=args.modality, auto_start_model=args.start, dry_run=args.dry_run))
        elif ma == "reinstall":
            _print_json(boss.reinstall_model(model_id_or_name=args.target, source_uri=args.source_uri, dry_run=args.dry_run))
        elif ma == "remove":
            _print_json(boss.remove_model(model_id=args.model_id, delete_file=args.delete_file, dry_run=not args.execute))
        elif ma == "scan":
            _print_json(boss.scan_models())
        elif ma == "runners":
            _print_json(boss.list_runners())
        elif ma == "workday-start":
            _print_json(boss.start_workday(stack_name=args.stack, auto_install=args.auto_install, dry_run=args.dry_run))
        elif ma == "workday-stop":
            _print_json(boss.stop_workday(force=args.force))
        elif ma == "stacks":
            _print_json({"status": "ok", "workday_stacks": boss.list_workday_stacks()})
        return 0
    if args.cmd == "daemon-run":
        serve_forever(host=args.host, port=args.port)
        return 0
    if args.cmd == "repair-apps":
        from .app_launcher import upgrade_all_existing_roshi_shortcuts

        _print_json(upgrade_all_existing_roshi_shortcuts())
        return 0
    if args.cmd == "launch-app":
        from .app_launcher import launch_roshi_app

        _print_json(launch_roshi_app(args.plugin_id))
        return 0
    if args.cmd == "service":
        from .services import (
            ensure_core_quartet_installed,
            ensure_core_quartet_running,
            install_root_os_service,
            list_roshi_mcp_services,
            open_mcp_app,
            start_mcp_service,
            stop_mcp_service,
        )

        sa = args.service_action
        if sa == "status":
            _print_json(list_roshi_mcp_services())
        elif sa == "install-boot":
            _print_json(install_root_os_service(dry_run=args.dry_run))
        elif sa == "ensure-core":
            _print_json(
                {
                    "status": "ok",
                    "root_os_service": install_root_os_service(dry_run=args.dry_run),
                    "core_install": ensure_core_quartet_installed(inst, dry_run=args.dry_run),
                    "core_running": ensure_core_quartet_running(wait_seconds=5.0) if not args.dry_run else {},
                }
            )
        elif sa == "start":
            _print_json(start_mcp_service(args.plugin_id))
        elif sa == "stop":
            _print_json(stop_mcp_service(args.plugin_id))
        elif sa == "open":
            _print_json(open_mcp_app(args.plugin_id))
        return 0
    if args.cmd == "daemon-start":
        _print_json(start_daemon_background(store))
        return 0
    if args.cmd == "daemon-stop":
        _print_json(stop_daemon(store))
        return 0
    if args.cmd == "daemon-status":
        _print_json(daemon_status(store))
        return 0
    if args.cmd == "brand-processes":
        from .process_identity import brand_installed_roshi_plugins

        _print_json({"status": "ok", "results": brand_installed_roshi_plugins()})
        return 0
    if args.cmd == "ensure-boot":
        from .roshi_ecosystem import ensure_core_boot_quartet_autostart

        _print_json(ensure_core_boot_quartet_autostart())
        return 0
    if args.cmd == "hosting":
        cfg = store.load()
        if args.hosting_action == "open-dashboard":
            _print_json(
                open_dashboard_window(
                    app_name=APP_NAME,
                    short_name=APP_SHORT_NAME,
                    canonical_hostname=cfg.local_hostname,
                    port=cfg.daemon_port,
                    state_dir=store.state_dir,
                    ensure_daemon_fn=lambda: start_daemon_background(store),
                )
            )
            return 0
        if args.hosting_action == "install-app":
            _print_json(
                install_local_desktop_app(
                    app_name=APP_NAME,
                    short_name=APP_SHORT_NAME,
                    canonical_hostname=cfg.local_hostname,
                    port=cfg.daemon_port,
                    logo_path=PLUGIN_ROOT / "assets" / "logo.png",
                    state_dir=store.state_dir,
                    create_desktop_shortcut=not bool(getattr(args, "no_desktop_shortcut", False)),
                )
            )
            return 0
        _print_json(
            handle_hosting_action(
                action=args.hosting_action,
                require_auth=bool(getattr(args, "require_auth", True)),
                state_dir=store.state_dir,
                port=cfg.daemon_port,
                local_hostname=cfg.local_hostname,
                sync_server_manager=cfg.register_with_server_manager,
            )
        )
        return 0
    if args.cmd == "connect":
        cfg = store.load()
        _print_json(generate_connect_snippets(plugin_root=PLUGIN_ROOT, daemon_host=cfg.daemon_host, daemon_port=cfg.daemon_port))
        return 0
    if args.cmd == "hf-status":
        cfg = store.load()
        mgr = HuggingFaceOAuthManager(store.state_dir, client_id=cfg.hf_oauth_client_id)
        _print_json(mgr.get_public_status())
        return 0
    if args.cmd == "hf-logout":
        cfg = store.load()
        mgr = HuggingFaceOAuthManager(store.state_dir, client_id=cfg.hf_oauth_client_id)
        _print_json(mgr.logout())
        return 0
    if args.cmd == "hf-login":
        cfg = store.load()
        mgr = HuggingFaceOAuthManager(store.state_dir, client_id=cfg.hf_oauth_client_id)
        status = mgr.get_public_status()
        d = start_daemon_background(store)
        setup_url = f"{cfg.canonical_base_url}/setup/hf"
        login_url = f"{cfg.canonical_base_url}/auth/hf/login"
        opened = False
        browser_name = ""
        if not args.no_browser:
            ok, detail, _ = spawn_hf_setup_window(
                state_dir=store.state_dir,
                port=cfg.daemon_port,
                auto_redirect=False,
                prefer_https=True,
            )
            if ok:
                opened = True
                browser_name = detail
            else:
                try:
                    opened = bool(webbrowser.open(setup_url))
                    browser_name = "system_browser" if opened else detail
                except Exception:
                    opened = False
        _print_json({
            "status": "already_authenticated" if status.get("authenticated") else "login_started",
            "authenticated": bool(status.get("authenticated")),
            "username": status.get("username", ""),
            "daemon_running": bool(d.get("running")),
            "setup_url": setup_url,
            "login_url": login_url,
            "browser_opened": opened,
            "browser": browser_name,
        })
        return 0
    if args.cmd == "doctor":
        snap = trk.get_snapshot(probe_daemons=True, compute_drift=True)
        out = {
            "version": __version__,
            "daemon": daemon_status(store),
            "summary": snap["summary"],
            "hosts": {k: {"detected": v["detected"], "count": v["count"]} for k, v in snap["hosts"].items()},
        }
        _print_json(out)
        return 0
    if args.cmd == "list":
        snap = trk.get_snapshot(probe_daemons=not args.no_probe, compute_drift=True)
        plugins = snap["plugins"]
        if args.status == "installed":
            plugins = [p for p in plugins if p["installed"]]
        elif args.status == "available":
            plugins = [p for p in plugins if not p["installed"] and p["status"] != "legacy"]
        elif args.status == "updates":
            plugins = [p for p in plugins if p["needs_update"]]
        elif args.status == "daemons":
            plugins = [p for p in plugins if p["daemon_online"]]
        elif args.status == "legacy":
            plugins = [p for p in plugins if p["status"] == "legacy"]
        if args.category:
            plugins = [p for p in plugins if p["category"].lower() == args.category.lower()]
        if args.query:
            q = args.query.lower()
            plugins = [p for p in plugins if q in (p["id"] + " " + p["display_name"] + " " + p["description"]).lower()]
        if args.json:
            _print_json({"summary": snap["summary"], "plugins": plugins})
        else:
            _print_table(plugins)
        return 0
    if args.cmd == "info":
        p = trk.get_plugin(args.plugin_id, probe_daemons=True)
        if not p:
            print(f"Plugin '{args.plugin_id}' not found.", file=sys.stderr)
            return 1
        _print_json(p)
        return 0
    if args.cmd == "install":
        hosts = [h.strip() for h in args.hosts.split(",") if h.strip()]
        if args.profile:
            res = inst.install_profile(
                args.profile,
                hosts=hosts,
                warm_venv=args.warm_venv,
                pull_remote=args.pull,
                dry_run=args.dry_run,
            )
            _print_json(res)
            return 0
        if not args.plugin_id:
            print("Provide a plugin_id or --profile <core|standard|legal|finance|full>.", file=sys.stderr)
            return 2
        res = inst.install_plugin(
            args.plugin_id,
            hosts=hosts,
            source_override=args.source,
            warm_venv=args.warm_venv,
            pull_remote=args.pull,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0
    if args.cmd == "profiles":
        cfg = store.load()
        snap = trk.get_snapshot(probe_daemons=False, compute_drift=False)
        profs = snap.get("profiles", [])
        if args.profile:
            profs = [p for p in profs if p["id"] == args.profile.strip().lower()]
        _print_json({"status": "ok", "active_install_profile": cfg.install_profile, "profiles": profs})
        return 0
    if args.cmd == "install-profile":
        hosts = [h.strip() for h in args.hosts.split(",") if h.strip()]
        res = inst.install_profile(
            args.profile,
            hosts=hosts,
            warm_venv=args.warm_venv,
            pull_remote=args.pull,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0
    if args.cmd == "repair-plugins":
        res = inst.repair_installed_plugins(
            rebuild_venv=args.rebuild_venv,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0 if res.get("status") != "partial" else 1
    if args.cmd == "reinstall":
        hosts = [h.strip() for h in args.hosts.split(",") if h.strip()] if args.hosts else None
        res = inst.reinstall_plugin(
            args.plugin_id,
            hosts=hosts,
            source_override=args.source,
            rebuild_venv=args.rebuild_venv,
            pull_remote=not args.no_pull,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0
    if args.cmd == "uninstall":
        hosts = [h.strip() for h in args.hosts.split(",") if h.strip()] if args.hosts else None
        res = inst.uninstall_plugin(
            args.plugin_id,
            hosts=hosts,
            purge_venv=args.purge_venv,
            allow_self_uninstall=args.allow_self,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0
    if args.cmd == "check-updates":
        res = upd.check_updates(
            plugin_id=args.plugin or None,
            include_catalog=not args.no_catalog,
            force=args.force,
        )
        _print_json(res)
        return 0
    if args.cmd == "update":
        if args.check_remote:
            upd.check_updates(
                plugin_id=args.plugin_id or None,
                include_catalog=True,
                force=False,
            )
        res = inst.update_plugins(
            plugin_id=args.plugin_id or None,
            update_all=args.update_all,
            pull_remote=not args.no_pull,
            dry_run=args.dry_run,
            probe_daemons=True,
        )
        _print_json(res)
        return 0
    if args.cmd == "sync-catalog":
        _print_json(cat.sync_all_feeds(include_remote=not args.local_only, force=args.force))
        return 0
    if args.cmd == "hosts":
        if args.sync_host:
            _print_json(inst.sync_installed_to_host(args.sync_host, dry_run=args.dry_run))
            return 0
        if args.export_dir:
            snap = trk.get_snapshot(probe_daemons=False, compute_drift=False)
            _print_json(export_unified_marketplace_manifests(snap["plugins"], Path(args.export_dir).expanduser().resolve()))
            return 0
        snap = trk.get_snapshot(probe_daemons=False, compute_drift=False)
        _print_json(snap["hosts"])
        return 0
    if args.cmd == "history":
        _print_json(db.get_history(plugin_id=args.plugin or None, limit=args.limit))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
