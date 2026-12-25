"""Roshi's Environment MCP — FastMCP Server for Roshi MCP Marketplace & Multi-Host Plugin Management."""

from __future__ import annotations

import json
import webbrowser
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - fallback for mcp 1.x environments
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[assignment]

from mcp.types import ToolAnnotations

from . import __version__
from .catalog import CatalogManager
from .config import ConfigStore, PLUGIN_ROOT
from .daemon import daemon_status, start_daemon_background, stop_daemon
from .db import RegistryDB
from .desktop_app import (
    APP_NAME,
    APP_SHORT_NAME,
    open_dashboard_window,
)
from .hf_oauth import HuggingFaceOAuthManager
from .hf_setup_window import spawn_hf_setup_window
from .hosting import handle_hosting_action
from .hosts import export_unified_marketplace_manifests, generate_connect_snippets
from .installer import PluginInstaller
from .models_boss import ModelWorkdayBoss
from .taxonomy import filter_plugins, summarize_catalog_facets
from .roshi_ecosystem import (
    is_agent_board_running,
    is_model_manager_running,
    is_server_manager_running,
    register_async,
    register_with_server_manager,
)
from .tracker import EnvironmentTracker
from .updater import AutoUpdateChecker

config_store = ConfigStore()
db = RegistryDB(config_store.db_path)
catalog = CatalogManager(config_store, db)
tracker = EnvironmentTracker(config_store, db, catalog)
installer = PluginInstaller(config_store, db, catalog, tracker)
updater = AutoUpdateChecker(config_store, db, catalog, tracker)
models_boss = ModelWorkdayBoss(config_store, installer=installer)
hf_oauth = HuggingFaceOAuthManager(
    config_store.state_dir,
    client_id=config_store.load().hf_oauth_client_id,
)

MCP_INSTRUCTIONS = (
    "Unified Roshi MCP Environment Manager, Marketplace & Boss of the Model Work Day. "
    "Browse all official, local, and custom Roshi MCPs, inspect what is installed across "
    "Antigravity, Hermes, Codex, Claude Code, OpenClaw, Cursor, and VS Code, check drift/updates, "
    "install/reinstall/update/uninstall Roshi MCP plugins safely, AND exercise full CRUD + workday "
    "orchestration over local AI models (ensure/start/stop/restart/install/reinstall/update/remove/search/"
    "workday stacks) via Roshi's Model Manager (https://roshi.models.local/)."
)

mcp = MCPServer(
    name="roshi-environment-mcp",
    instructions=MCP_INSTRUCTIONS,
)


def register_tools(
    mcp_instance: MCPServer,
    *,
    config_store: ConfigStore,
    db: RegistryDB,
    catalog: CatalogManager,
    tracker: EnvironmentTracker,
    installer: PluginInstaller,
    updater: AutoUpdateChecker,
    models_boss: ModelWorkdayBoss,
    hf_oauth: HuggingFaceOAuthManager,
    dynamic_config_store: bool = True,
) -> dict[str, Any]:
    """Register all Roshi Environment MCP tools onto *mcp_instance* and return {name: callable}."""

    @mcp_instance.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    def environment_doctor() -> dict[str, Any]:
        """Run a full diagnostic across the Roshi MCP ecosystem: marketplace inventory, installed plugins, drift, AI hosts, daemons, and sibling services."""
        cfg = config_store.load()
        snap = tracker.get_snapshot(probe_daemons=True, compute_drift=True)
        d_status = daemon_status(config_store)
        sm_reg = (
            register_with_server_manager(
                port=cfg.daemon_port,
                bind_host=cfg.daemon_host,
                local_hostname=cfg.local_hostname,
                health_url=f"{cfg.canonical_base_url}/api/v1/health",
            )
            if cfg.register_with_server_manager
            else {"registered": False, "opted_out_ok": True}
        )

        outdated = [
            {
                "id": p["id"],
                "installed_version": p["installed_version"],
                "latest_version": p["latest_version"],
                "install_state": p["install_state"],
            }
            for p in snap["plugins"]
            if p["needs_update"]
        ]
        legacy = [p["id"] for p in snap["plugins"] if p["install_state"] == "legacy_installed"]

        return {
            "status": "ok",
            "version": __version__,
            "state_dir": str(config_store.state_dir),
            "db_path": str(config_store.db_path),
            "daemon": d_status,
            "summary": snap["summary"],
            "outdated_or_drifted": outdated,
            "legacy_installed": legacy,
            "hosts": {
                hid: {
                    "name": h["name"],
                    "detected": h["detected"],
                    "registered_count": h["count"],
                    "registered_plugins": sorted(h["registered_plugins"].keys()),
                }
                for hid, h in snap["hosts"].items()
            },
            "ecosystem": {
                "server_manager_online": is_server_manager_running(),
                "server_manager_registration": sm_reg,
                "agent_board_online": is_agent_board_running(),
                "model_manager_online": is_model_manager_running(),
                "local_hostname": cfg.local_hostname,
            },
        }


    @mcp_instance.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    def list_marketplace(
        status: str = "all",
        category: str = "",
        practice_area: str = "",
        jurisdiction_scope: str = "",
        jurisdiction: str = "",
        query: str = "",
        host: str = "",
        profile: str = "",
        probe_daemons: bool = True,
    ) -> dict[str, Any]:
        """Browse and filter all Roshi MCP plugins in the marketplace alongside live installed status on this system.

        Args:
            status: Filter by 'all', 'installed', 'available', 'updates', 'daemons', 'core', or 'legacy'.
            category: Optional category name (e.g. 'Legal & Courts', 'Audio & Voice', 'Core Infrastructure').
            practice_area: Optional practice area substring (e.g. 'Court eFiling', 'Family Law', 'CSR').
            jurisdiction_scope: Optional scope tier ('county', 'state', 'national', 'federal', 'international', 'local_device', 'cross_jurisdiction').
            jurisdiction: Optional specific jurisdiction substring (e.g. 'California', 'Michigan', 'Georgia').
            query: Optional case-insensitive search term matched against id, display_name, description, tags, skills, practice_areas, and jurisdictions.
            host: Optional host filter ('antigravity', 'hermes', 'codex', 'claude_code', 'openclaw', 'cursor', 'vscode').
            profile: Optional install profile filter ('core', 'standard', 'legal', 'finance', 'full').
            probe_daemons: Whether to probe live localhost daemon ports for running status.
        """
        snap = tracker.get_snapshot(probe_daemons=probe_daemons, compute_drift=True)
        plugins = filter_plugins(
            snap["plugins"],
            status=status,
            category=category,
            practice_area=practice_area,
            jurisdiction_scope=jurisdiction_scope,
            jurisdiction=jurisdiction,
            profile=profile,
            host=host,
            query=query,
        )
        st = (status or "all").strip().lower()

        cards = [
            {
                "id": p["id"],
                "display_name": p["display_name"],
                "category": p["category"],
                "practice_areas": p.get("practice_areas", []),
                "jurisdiction_scope": p.get("jurisdiction_scope", ""),
                "jurisdiction_tiers": p.get("jurisdiction_tiers", []),
                "jurisdictions": p.get("jurisdictions", []),
                "tagline": p["tagline"],
                "status": p["status"],
                "install_profile": p.get("install_profile", "standard"),
                "opt_in_required": bool(p.get("opt_in_required", False)),
                "installed": p["installed"],
                "install_state": p["install_state"],
                "update_available": bool(p.get("update_available", False)),
                "update_reason": p.get("update_reason", ""),
                "installed_version": p["installed_version"],
                "latest_version": p["latest_version"],
                "installed_commit": p.get("installed_commit", ""),
                "remote_commit": p.get("remote_commit", ""),
                "needs_update": p["needs_update"],
                "installed_hosts": p["installed_hosts"],
                "local_hostname": p["local_hostname"],
                "daemon_online": p["daemon_online"],
                "daemon_url": p["daemon_url"],
                "repository": p["repository"],
                "homepage": p["homepage"],
                "antigravity_link": p["antigravity_link"],
            }
            for p in plugins
        ]

        return {
            "summary": snap["summary"],
            "facets": summarize_catalog_facets(plugins),
            "filter": {
                "status": st,
                "category": category,
                "practice_area": practice_area,
                "jurisdiction_scope": jurisdiction_scope,
                "jurisdiction": jurisdiction,
                "query": query,
                "host": host,
                "profile": profile,
            },
            "count": len(cards),
            "plugins": cards,
        }


    @mcp_instance.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    def get_plugin_details(plugin_id: str) -> dict[str, Any]:
        """Get full details for a single Roshi MCP: catalog metadata, per-host registration, drift hashes, venv health, daemon status, skills, and install history."""
        plugin = tracker.get_plugin(plugin_id, probe_daemons=True)
        if not plugin:
            return {"error": f"Plugin '{plugin_id}' not found in catalog or local repositories."}
        return plugin


    @mcp_instance.tool(
        annotations=ToolAnnotations(destructiveHint=False, openWorldHint=True),
    )
    def install_plugin(
        plugin_id: str,
        hosts: list[str] | None = None,
        source_override: str = "",
        warm_venv: bool = True,
        pull_remote: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Install a Roshi MCP plugin from its local repository or GitHub into one or more AI hosts.

        Args:
            plugin_id: Plugin ID (e.g. 'roshi-agent-board-mcp') or short ID (e.g. 'roshi-agent-board').
            hosts: List of target hosts: 'antigravity', 'hermes', 'codex', 'claude_code', 'openclaw', 'cursor', 'vscode', or ['all']. Defaults to ['antigravity'].
            source_override: Optional local directory path to install from instead of auto-resolved source.
            warm_venv: If True (default), pre-creates and installs dependencies in ~/.cache/<plugin_id>/venv so MCP startup never times out.
            pull_remote: If True, runs `git pull --ff-only` on the source repo before copying.
            dry_run: If True, previews all file & host config changes without modifying disk.
        """
        return installer.install_plugin(
            plugin_id,
            hosts=hosts,
            source_override=source_override,
            warm_venv=warm_venv,
            pull_remote=pull_remote,
            dry_run=dry_run,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(destructiveHint=False, openWorldHint=True),
    )
    def reinstall_plugin(
        plugin_id: str,
        hosts: list[str] | None = None,
        source_override: str = "",
        rebuild_venv: bool = False,
        pull_remote: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Reinstall or repair an installed Roshi MCP plugin from latest source, optionally rebuilding its isolated Python venv.

        Args:
            plugin_id: Plugin ID or short ID.
            hosts: Target hosts (defaults to all hosts where this plugin is currently registered).
            source_override: Optional local directory path.
            rebuild_venv: If True, deletes and rebuilds ~/.cache/<plugin_id>/venv cleanly.
            pull_remote: If True, pulls latest commits before reinstalling.
            dry_run: If True, previews changes without writing to disk.
        """
        return installer.reinstall_plugin(
            plugin_id,
            hosts=hosts,
            source_override=source_override,
            rebuild_venv=rebuild_venv,
            pull_remote=pull_remote,
            dry_run=dry_run,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(destructiveHint=True, openWorldHint=False),
    )
    def uninstall_plugin(
        plugin_id: str,
        hosts: list[str] | None = None,
        purge_venv: bool = False,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Uninstall a Roshi MCP plugin from selected AI host(s). User data vaults (~/Roshi*, ~/.roshi-*-mcp/) are ALWAYS preserved.

        Args:
            plugin_id: Plugin ID or short ID to uninstall.
            hosts: Hosts to remove from (defaults to all hosts where this plugin is currently registered).
            purge_venv: If True, also deletes ~/.cache/<plugin_id>/ cached Python venv.
            dry_run: Defaults to True for safety — pass dry_run=False after confirming the target plugin & hosts.
        """
        return installer.uninstall_plugin(
            plugin_id,
            hosts=hosts,
            purge_venv=purge_venv,
            dry_run=dry_run,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True),
    )
    def check_updates(
        plugin_id: str = "",
        include_catalog: bool = True,
        force: bool = False,
    ) -> dict[str, Any]:
        """Run a lightweight conditional ETag/If-None-Match check on main head & latest releases against installed source_commit.

        Never restarts active daemon or MCP sessions.

        Args:
            plugin_id: Optional single plugin ID to check (defaults to all installed/managed tools).
            include_catalog: Also conditionally refresh remote catalog feeds using If-None-Match.
            force: Bypass cached ETag headers and force fresh fetch.
        """
        return updater.check_updates(
            plugin_id=plugin_id or None,
            include_catalog=include_catalog,
            force=force,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(destructiveHint=False, openWorldHint=True),
    )
    def update_plugins(
        plugin_id: str = "",
        plugin_ids: list[str] | None = None,
        update_all: bool = False,
        check_remote: bool = False,
        pull_remote: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Check for updates/drift across installed Roshi MCPs, or update one / selected / all outdated plugins.

        Active sessions are preserved (never silently restarted).

        Args:
            plugin_id: Optional specific plugin ID to update.
            plugin_ids: Optional list of plugin IDs for selective bulk update.
            update_all: If True (and plugin_id/plugin_ids empty), updates every installed plugin that is outdated or drifted.
            check_remote: If True, runs conditional ETag/If-None-Match remote check first.
            pull_remote: Pull latest git commits when updating.
            dry_run: Preview updates without modifying disk.
        """
        if check_remote:
            updater.check_updates(plugin_id=plugin_id or None, include_catalog=True, force=False)
        return installer.update_plugins(
            plugin_id=plugin_id or None,
            plugin_ids=plugin_ids,
            update_all=update_all,
            pull_remote=pull_remote,
            dry_run=dry_run,
            probe_daemons=True,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(destructiveHint=False, openWorldHint=True),
    )
    def manage_profiles(
        action: str = "list",
        profile: str = "core",
        hosts: list[str] | None = None,
        warm_venv: bool = True,
        pull_remote: bool = False,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """List or install explicit `install_profile` packs (`core`, `standard`, `legal`, `finance`, `full`).

        Court/Legal and Finance MCPs remain strictly opt-in outside `core` and `standard` installs.

        Args:
            action: 'list' or 'install'.
            profile: One of 'core', 'standard', 'legal', 'finance', or 'full'.
            hosts: Target AI hosts (defaults to ['antigravity']).
            warm_venv: Pre-warm isolated Python venvs when installing.
            pull_remote: Pull latest remote commits before installing.
            dry_run: Defaults to True for install previews; pass dry_run=False to execute installation.
        """
        act = (action or "list").strip().lower()
        if act == "list":
            cfg = config_store.load()
            snap = tracker.get_snapshot(probe_daemons=False, compute_drift=False)
            return {
                "status": "ok",
                "active_install_profile": cfg.install_profile,
                "profiles": snap.get("profiles", []),
            }
        if act == "install":
            return installer.install_profile(
                profile,
                hosts=hosts,
                warm_venv=warm_venv,
                pull_remote=pull_remote,
                dry_run=dry_run,
            )
        raise ValueError("action must be 'list' or 'install'.")


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=True),
    )
    def sync_catalog(
        action: str = "refresh",
        include_remote: bool = True,
        feed_id: str = "",
        feed_name: str = "",
        feed_kind: str = "remote_json",
        feed_target: str = "",
        custom_plugin_json: str = "",
    ) -> dict[str, Any]:
        """Refresh or manage the Roshi MCP marketplace catalog, remote feeds, local repo scan dirs, and custom plugins.

        Args:
            action: One of 'refresh', 'list_feeds', 'add_feed', 'remove_feed', 'register_custom', 'remove_custom'.
            include_remote: For 'refresh', also fetch remote JSON catalogs and GitHub owner repos (gracefully handles offline).
            feed_id: Feed identifier for add_feed / remove_feed.
            feed_name: Display name for add_feed.
            feed_kind: 'remote_json' or 'github_owner'.
            feed_target: URL (for remote_json) or GitHub username/org (for github_owner).
            custom_plugin_json: JSON object string for 'register_custom' (requires 'id'; optional display_name, description, repository, version, category) or plugin_id for 'remove_custom'.
        """
        act = (action or "refresh").strip().lower()
        if act == "refresh":
            return catalog.sync_all_feeds(include_remote=include_remote)
        if act == "list_feeds":
            cfg = config_store.load()
            return {"feeds": db.list_feeds(), "repo_scan_dirs": cfg.repo_scan_dirs}
        if act == "add_feed":
            if not feed_id or not feed_target:
                raise ValueError("add_feed requires feed_id and feed_target.")
            feed = db.upsert_feed(
                feed_id=feed_id,
                name=feed_name or feed_id,
                kind=feed_kind,
                target=feed_target,
                enabled=True,
            )
            return {"status": "ok", "feed": feed}
        if act == "remove_feed":
            if not feed_id:
                raise ValueError("remove_feed requires feed_id.")
            return {"status": "ok", "removed": db.remove_feed(feed_id), "feed_id": feed_id}
        if act == "register_custom":
            payload = json.loads(custom_plugin_json)
            entry = catalog.register_custom_plugin(payload)
            return {"status": "ok", "plugin": entry}
        if act == "remove_custom":
            pid = custom_plugin_json.strip() or feed_id.strip()
            if not pid:
                raise ValueError("Provide plugin ID in custom_plugin_json or feed_id.")
            return {"status": "ok", "removed": db.remove_custom_plugin(pid), "plugin_id": pid}
        raise ValueError(f"Unknown sync_catalog action '{action}'.")


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=False),
    )
    def manage_hosts(
        action: str = "list",
        host: str = "",
        export_dir: str = "",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Inspect detected AI hosts (Antigravity, Hermes, Codex, Claude Code, OpenClaw, Cursor, VS Code), sync all installed Roshi MCPs to a host, export unified marketplace manifests, or get connect snippets.

        Args:
            action: 'list', 'sync_host', 'export_manifests', or 'connect_snippets'.
            host: Target host for 'sync_host' (e.g. 'codex', 'hermes', 'claude_code', 'openclaw', 'cursor', 'vscode').
            export_dir: Optional destination directory for 'export_manifests'.
            dry_run: Preview mode for 'sync_host'.
        """
        act = (action or "list").strip().lower()
        if act == "list":
            snap = tracker.get_snapshot(probe_daemons=False, compute_drift=False)
            return {"hosts": snap["hosts"], "detected_hosts": snap["summary"]["detected_hosts"]}
        if act == "sync_host":
            if not host:
                raise ValueError("sync_host requires 'host' (e.g. 'codex', 'hermes', 'claude_code').")
            return installer.sync_installed_to_host(host, dry_run=dry_run)
        if act == "export_manifests":
            snap = tracker.get_snapshot(probe_daemons=False, compute_drift=False)
            dest = Path(export_dir).expanduser().resolve() if export_dir else (config_store.state_dir / "exported-marketplace")
            return export_unified_marketplace_manifests(snap["plugins"], dest)
        if act == "connect_snippets":
            cfg = config_store.load()
            return generate_connect_snippets(
                plugin_root=PLUGIN_ROOT,
                daemon_host=cfg.daemon_host,
                daemon_port=cfg.daemon_port,
            )
        raise ValueError(f"Unknown manage_hosts action '{action}'.")


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=False),
    )
    def open_dashboard(start_path: str = "/") -> dict[str, Any]:
        """Open Roshi's Environment Marketplace Dashboard (https://roshi.env.local/) as an installed local PWA/Desktop App (preferred) or native chromeless app window.

        Automatically starts the local daemon if needed and delegates across isolated Windows desktops.
        """
        store = ConfigStore() if dynamic_config_store else config_store
        cfg = store.load()
        return open_dashboard_window(
            app_name=APP_NAME,
            short_name=APP_SHORT_NAME,
            canonical_hostname=cfg.local_hostname,
            port=cfg.daemon_port,
            state_dir=store.state_dir,
            ensure_daemon_fn=lambda: start_daemon_background(store),
            start_path=start_path or "/",
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=False),
    )
    def manage_hosting(action: str = "status", require_auth: bool = True) -> dict[str, Any]:
        """Inspect or toggle Local-Only vs Intranet (LAN) hosting for Roshi's Environment MCP (https://roshi.env.local/).

        Defaults strictly to `local_only`. Enabling `intranet` auto-generates a Bearer token and syncs
        exposure policy to Roshi's Server Manager (`https://roshi.servers.local/`). Never returns raw tokens.

        Args:
            action: One of 'status', 'enable_intranet', 'disable_intranet', or 'rotate_token'.
            require_auth: Require Bearer token authentication on non-loopback requests (default True).
        """
        store = ConfigStore() if dynamic_config_store else config_store
        cfg = store.load()
        return handle_hosting_action(
            action=action,
            require_auth=require_auth,
            state_dir=store.state_dir,
            port=cfg.daemon_port,
            local_hostname=cfg.local_hostname,
            sync_server_manager=cfg.register_with_server_manager,
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=False),
    )
    def manage_daemon(
        action: str = "status",
        plugin_id: str = "",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Start, stop, open, or check Roshi's Environment Root Service and any installed Roshi MCP service.

        Args:
            action:
              - Self daemon: 'status', 'start', 'stop', 'restart'
              - Root OS boot service & Core Boot Quartet: 'service_status', 'install_root_service', 'ensure_core'
              - Any Roshi MCP service: 'start_service', 'stop_service', 'open_service' (pass plugin_id)
            plugin_id: Target Roshi MCP ID (e.g. 'roshi-recorder-mcp') for start_service / stop_service / open_service.
            dry_run: Preview mode for install_root_service / ensure_core.
        """
        from .services import (
            ensure_core_quartet_installed,
            ensure_core_quartet_running,
            install_root_os_service,
            list_roshi_mcp_services,
            open_mcp_app,
            start_mcp_service,
            stop_mcp_service,
        )

        act = (action or "status").strip().lower()
        if act == "status":
            return {**daemon_status(config_store), **list_roshi_mcp_services()}
        if act == "start":
            return start_daemon_background(config_store)
        if act == "stop":
            return stop_daemon(config_store)
        if act == "restart":
            stop_daemon(config_store)
            return start_daemon_background(config_store)
        if act == "service_status":
            return list_roshi_mcp_services()
        if act == "install_root_service":
            return install_root_os_service(dry_run=dry_run)
        if act == "ensure_core":
            root_res = install_root_os_service(dry_run=dry_run)
            inst_res = ensure_core_quartet_installed(installer, dry_run=dry_run)
            run_res = ensure_core_quartet_running(wait_seconds=5.0) if not dry_run else {}
            return {"status": "ok", "root_os_service": root_res, "core_install": inst_res, "core_running": run_res}
        if act == "start_service":
            if not plugin_id:
                raise ValueError("start_service requires plugin_id (e.g. 'roshi-recorder-mcp').")
            return start_mcp_service(plugin_id)
        if act == "stop_service":
            if not plugin_id:
                raise ValueError("stop_service requires plugin_id (e.g. 'roshi-recorder-mcp').")
            return stop_mcp_service(plugin_id)
        if act == "open_service":
            if not plugin_id:
                raise ValueError("open_service requires plugin_id (e.g. 'roshi-recorder-mcp').")
            return open_mcp_app(plugin_id)
        raise ValueError(
            "action must be one of 'status', 'start', 'stop', 'restart', 'service_status', "
            "'install_root_service', 'ensure_core', 'start_service', 'stop_service', or 'open_service'."
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=False),
    )
    def manage_hf_auth(action: str = "status", open_browser: bool = True) -> dict[str, Any]:
        """Check Hugging Face PKCE OAuth status, launch 1-click browser Sign-In via https://roshi.env.local/, or sign out locally.

        Never returns raw access or refresh tokens — only public profile, scopes, and auth state.

        Args:
            action: 'status', 'login', 'login_url', or 'logout'.
            open_browser: When action='login', opens the default browser to https://roshi.env.local/auth/hf/login automatically.
        """
        act = (action or "status").strip().lower()
        cfg = config_store.load()
        setup_url = f"{cfg.canonical_base_url}/setup/hf"
        login_url = f"{cfg.canonical_base_url}/auth/hf/login"
        if act == "status":
            status = hf_oauth.get_public_status()
            status["setup_url"] = setup_url
            status["login_url"] = login_url
            return status
        if act in ("login", "login_url"):
            d = start_daemon_background(config_store)
            opened = False
            browser_name = ""
            if act == "login" and open_browser:
                ok, detail, _ = spawn_hf_setup_window(
                    state_dir=config_store.state_dir,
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
            return {
                "status": "ok",
                "daemon_running": bool(d.get("running")),
                "setup_url": setup_url,
                "login_url": login_url,
                "dashboard_url": cfg.dashboard_url,
                "browser_opened": opened,
                "browser": browser_name,
                "client_id": hf_oauth.get_client_id(),
            }
        if act == "logout":
            return hf_oauth.logout()
        raise ValueError("action must be 'status', 'login', 'login_url', or 'logout'.")


    @mcp_instance.tool(
        annotations=ToolAnnotations(openWorldHint=True),
    )
    def manage_models(
        action: str = "status",
        task_or_model: str = "",
        source_uri: str = "",
        modality: str = "",
        runner_id: str = "",
        filename: str = "",
        owner: str = "roshi-environment-mcp",
        strategy: str = "check",
        auto_install: bool = False,
        auto_start: bool = True,
        pinned: bool = False,
        idle_ttl_sec: int | None = None,
        delete_file: bool = False,
        target_quant: str = "Q4_K_M",
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
        quality_tier: str = "",
        notes: str = "",
        stack_name: str = "daily-dev",
        items: list[str] | None = None,
        description: str = "",
        include_online: bool = True,
        only_compatible: bool = True,
        max_vram_mb: int | None = None,
        limit: int = 15,
        force: bool = False,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Boss of the Model Work Day — full CRUD & lifecycle orchestration for local AI models via Roshi's Model Manager (https://roshi.models.local/).

        Automatically ensures Roshi's Model Manager daemon is running (or starts/installs it if needed),
        and lets any AI host, MCP, or user discover, install, reinstall, update, start, stop, restart,
        quantize, deduplicate, remove, or launch full Workday Model Stacks.

        Args:
            action: One of:
                - Read/Discover: 'status', 'list', 'search', 'resolve', 'runners', 'logs', 'ensure_daemon'
                - Create/Install: 'install' (or 'pull'), 'install_runner', 'scan'
                - Update/Lifecycle: 'ensure', 'start', 'stop', 'restart', 'reinstall', 'update' (or 'tag'), 'quantize', 'deduplicate'
                - Delete: 'remove' (or 'uninstall'), 'uninstall_runner'
                - Workday Stacks: 'workday_start', 'workday_stop', 'stacks', 'save_stack', 'delete_stack'
            task_or_model: Task/modality ('coding', 'asr', 'tts', 'vlm', 'embeddings', 'decision') or model ID/name/instance ID.
            source_uri: Download source for install/reinstall (e.g. 'ollama://qwen2.5-coder:7b', 'hf://owner/repo', GGUF URL).
            modality: Optional modality filter or override ('llm', 'vlm', 'embedding', 'asr', 'tts', 'diarization', 'image', 'video', 'music', 'decision').
            runner_id: Optional runner ID ('ollama', 'llama.cpp', 'vllm', 'diffusers', etc.).
            auto_install: When action='ensure' or 'workday_start', automatically pull missing model (requires dry_run=False).
            dry_run: Safety default True for heavy/destructive actions ('install', 'reinstall', 'remove', 'quantize', 'deduplicate', 'install_runner', 'uninstall_runner'). Set False after confirmation.
        """
        act = (action or "status").strip().lower().replace("-", "_")
        if act == "ensure_daemon":
            return models_boss.ensure_model_manager_ready(auto_start=True, auto_install=auto_install and not dry_run)
        if act == "status":
            return models_boss.status(auto_start=auto_start)
        if act == "list":
            return models_boss.list_models(modality=modality, runner=runner_id, query=task_or_model, auto_start=auto_start)
        if act == "search":
            return models_boss.search_models(
                need=task_or_model or source_uri,
                modality=modality,
                include_online=include_online,
                only_compatible=only_compatible,
                max_vram_mb=max_vram_mb,
                limit=limit,
                auto_start=auto_start,
            )
        if act == "resolve":
            return models_boss.resolve_task(
                task=task_or_model or modality or "llm",
                runner=runner_id,
                max_vram_mb=max_vram_mb,
                auto_start=auto_start,
            )
        if act == "runners":
            return models_boss.list_runners(auto_start=auto_start)
        if act == "logs":
            return models_boss.get_logs(instance_id=task_or_model, lines=limit or 80)
        if act == "scan":
            return models_boss.scan_models(prune_missing=True)
        if act in ("install", "pull"):
            return models_boss.install_model(
                source_uri=source_uri or task_or_model,
                modality=modality,
                filename=filename,
                auto_start_model=auto_start and not dry_run,
                owner=owner,
                strategy=strategy,
                dry_run=dry_run,
            )
        if act == "reinstall":
            return models_boss.reinstall_model(
                model_id_or_name=task_or_model or source_uri,
                source_uri=source_uri,
                modality=modality,
                filename=filename,
                delete_file=True,
                restart_if_running=True,
                dry_run=dry_run,
            )
        if act == "ensure":
            return models_boss.ensure_model(
                task_or_model=task_or_model or source_uri or modality,
                owner=owner,
                runner_id=runner_id,
                auto_install=auto_install,
                auto_start=auto_start,
                strategy=strategy,
                pinned=pinned,
                idle_ttl_sec=idle_ttl_sec,
                dry_run=dry_run if auto_install else False,
            )
        if act == "start":
            return models_boss.start_model(
                model_id_or_name=task_or_model or source_uri,
                runner_id=runner_id,
                pinned=pinned,
                idle_ttl_sec=idle_ttl_sec,
                strategy=strategy,
                owner=owner,
            )
        if act == "stop":
            return models_boss.stop_model(instance_id_or_model=task_or_model, force=force)
        if act == "restart":
            return models_boss.restart_model(instance_id_or_model=task_or_model, strategy=strategy)
        if act in ("update", "tag"):
            return models_boss.update_model(
                model_id=task_or_model,
                modality=modality,
                add_tags=add_tags,
                remove_tags=remove_tags,
                quality_tier=quality_tier,
                notes=notes,
            )
        if act == "quantize":
            return models_boss.quantize_model(model_id=task_or_model, target_quant=target_quant, dry_run=dry_run)
        if act in ("dedup", "deduplicate"):
            return models_boss.deduplicate_models(dry_run=dry_run)
        if act in ("remove", "uninstall", "delete"):
            return models_boss.remove_model(model_id=task_or_model, delete_file=delete_file, dry_run=dry_run)
        if act == "install_runner":
            return models_boss.install_runner(runner_id=runner_id or task_or_model, dry_run=dry_run)
        if act == "uninstall_runner":
            return models_boss.uninstall_runner(runner_id=runner_id or task_or_model, dry_run=dry_run)
        if act in ("stacks", "list_stacks"):
            return {"status": "ok", "workday_stacks": models_boss.list_workday_stacks()}
        if act == "save_stack":
            return models_boss.save_workday_stack(
                name=stack_name,
                items=items or ([task_or_model] if task_or_model else []),
                description=description,
                auto_install=auto_install,
            )
        if act == "delete_stack":
            return models_boss.delete_workday_stack(name=stack_name)
        if act == "workday_start":
            return models_boss.start_workday(
                stack_name=stack_name,
                items=items,
                owner=owner,
                auto_install=auto_install,
                strategy=strategy,
                dry_run=dry_run if auto_install else False,
            )
        if act == "workday_stop":
            return models_boss.stop_workday(force=force)
        raise ValueError(
            "Unsupported action. Use one of: status, list, search, resolve, runners, logs, ensure_daemon, "
            "install, reinstall, ensure, start, stop, restart, update, quantize, deduplicate, remove, "
            "install_runner, uninstall_runner, stacks, save_stack, delete_stack, workday_start, workday_stop."
        )


    @mcp_instance.tool(
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    def get_history(plugin_id: str = "", limit: int = 50) -> dict[str, Any]:
        """Return the SQLite audit log of all plugin installs, reinstalls, updates, uninstalls, host syncs, and catalog refreshes."""
        rows = db.get_history(plugin_id=plugin_id or None, limit=limit)
        return {"count": len(rows), "history": rows}


    return {
        "environment_doctor": environment_doctor,
        "list_marketplace": list_marketplace,
        "get_plugin_details": get_plugin_details,
        "install_plugin": install_plugin,
        "reinstall_plugin": reinstall_plugin,
        "uninstall_plugin": uninstall_plugin,
        "check_updates": check_updates,
        "update_plugins": update_plugins,
        "manage_profiles": manage_profiles,
        "sync_catalog": sync_catalog,
        "manage_hosts": manage_hosts,
        "open_dashboard": open_dashboard,
        "manage_hosting": manage_hosting,
        "manage_daemon": manage_daemon,
        "manage_hf_auth": manage_hf_auth,
        "manage_models": manage_models,
        "get_history": get_history,
    }


_REGISTERED_TOOLS = register_tools(
    mcp,
    config_store=config_store,
    db=db,
    catalog=catalog,
    tracker=tracker,
    installer=installer,
    updater=updater,
    models_boss=models_boss,
    hf_oauth=hf_oauth,
    dynamic_config_store=True,
)
globals().update(_REGISTERED_TOOLS)


def main() -> None:
    from .process_identity import apply_current_process_identity

    apply_current_process_identity("roshi-environment-mcp", "Roshi's Environment MCP")
    cfg = config_store.load()
    if cfg.register_with_server_manager:
        register_async(
            port=cfg.daemon_port,
            bind_host=cfg.daemon_host,
            local_hostname=cfg.local_hostname,
            health_url=f"{cfg.canonical_base_url}/api/v1/health",
        )
    mcp.run()


if __name__ == "__main__":
    main()
