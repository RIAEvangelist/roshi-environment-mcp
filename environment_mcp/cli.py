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
from .tracker import EnvironmentTracker


def _build_services():
    store = ConfigStore()
    db = RegistryDB(store.db_path)
    cat = CatalogManager(store, db)
    trk = EnvironmentTracker(store, db, cat)
    inst = PluginInstaller(store, db, cat, trk)
    return store, db, cat, trk, inst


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

    p_inst = sub.add_parser("install", help="Install a Roshi MCP plugin")
    p_inst.add_argument("plugin_id")
    p_inst.add_argument("--hosts", default="antigravity", help="Comma-separated hosts (antigravity,hermes,codex,claude_code,openclaw,cursor,vscode,all)")
    p_inst.add_argument("--source", default="", help="Optional local source repo path override")
    p_inst.add_argument("--warm-venv", action="store_true")
    p_inst.add_argument("--pull", action="store_true")
    p_inst.add_argument("--dry-run", action="store_true")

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

    p_upd = sub.add_parser("update", help="Check or update outdated/drifted Roshi MCPs")
    p_upd.add_argument("plugin_id", nargs="?", default="")
    p_upd.add_argument("--all", dest="update_all", action="store_true")
    p_upd.add_argument("--no-pull", action="store_true")
    p_upd.add_argument("--dry-run", action="store_true")

    p_sync = sub.add_parser("sync-catalog", help="Refresh marketplace feeds & scan local repos")
    p_sync.add_argument("--local-only", action="store_true")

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

    p_run = sub.add_parser("daemon-run", help="Run Marketplace Dashboard daemon in foreground")
    p_run.add_argument("--host", default=None)
    p_run.add_argument("--port", type=int, default=None)

    args = parser.parse_args(argv)
    store, db, cat, trk, inst = _build_services()

    if args.cmd == "daemon-run":
        serve_forever(host=args.host, port=args.port)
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
    if args.cmd == "update":
        res = inst.update_plugins(
            plugin_id=args.plugin_id or None,
            update_all=args.update_all,
            pull_remote=not args.no_pull,
            dry_run=args.dry_run,
        )
        _print_json(res)
        return 0
    if args.cmd == "sync-catalog":
        _print_json(cat.sync_all_feeds(include_remote=not args.local_only))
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
