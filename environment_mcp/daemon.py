"""Zero-Node localhost HTTP REST API & Marketplace Dashboard Daemon for Roshi's Environment MCP."""

from __future__ import annotations

import json
import mimetypes
import os
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import __version__
from .catalog import CatalogManager
from .config import ConfigStore, PLUGIN_ROOT
from .dashboard import DASHBOARD_HTML
from .db import RegistryDB
from .desktop_app import (
    APP_DESCRIPTION,
    APP_NAME,
    APP_SHORT_NAME,
    SERVICE_WORKER_JS,
    build_manifest_json,
    dismiss_app_install_prompt,
    get_app_install_status,
    install_local_desktop_app,
    open_dashboard_window,
)
from .hf_oauth import HuggingFaceOAuthManager
from .hf_setup_window import render_hf_setup_html, spawn_hf_setup_window
from .hosting import (
    get_effective_bearer_token,
    get_hosting_info,
    handle_hosting_action,
    is_loopback_request,
    load_hosting_config,
    reveal_bearer_token,
    set_hosting_mode,
    verify_bearer_token,
)
from .hosts import export_unified_marketplace_manifests, generate_connect_snippets
from .installer import PluginInstaller
from .mcp_http import StreamableHttpMcpHandler, is_mcp_http_enabled
from .models_boss import ModelWorkdayBoss
from .roshi_ecosystem import http_json_with_fallback, register_async
from .tracker import EnvironmentTracker
from .updater import AutoUpdateChecker, BackgroundUpdateCheckLoop


class EnvironmentDaemonContext:
    def __init__(
        self,
        *,
        state_dir: Path | None = None,
        home_dir: Path | None = None,
        antigravity_plugins_dir: Path | None = None,
    ) -> None:
        self.antigravity_plugins_dir = antigravity_plugins_dir
        self.config_store = ConfigStore(state_dir=state_dir)
        self.db = RegistryDB(self.config_store.db_path)
        self.catalog = CatalogManager(self.config_store, self.db)
        self.tracker = EnvironmentTracker(
            self.config_store,
            self.db,
            self.catalog,
            home_dir=home_dir,
            antigravity_plugins_dir=antigravity_plugins_dir,
        )
        self.installer = PluginInstaller(
            self.config_store,
            self.db,
            self.catalog,
            self.tracker,
            home_dir=home_dir,
            antigravity_plugins_dir=antigravity_plugins_dir,
        )
        self.updater = AutoUpdateChecker(
            self.config_store,
            self.db,
            self.catalog,
            self.tracker,
        )
        cfg = self.config_store.load()
        self.hf_oauth = HuggingFaceOAuthManager(
            self.config_store.state_dir,
            client_id=cfg.hf_oauth_client_id,
        )
        self.models_boss = ModelWorkdayBoss(
            self.config_store,
            installer=self.installer,
        )


def _make_handler(
    ctx: EnvironmentDaemonContext,
    bearer_token: str = "",
    enable_mcp_http: bool | None = None,
):
    mcp_http_handler = StreamableHttpMcpHandler(ctx)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_raw_response(
            self,
            status: int,
            headers: dict[str, str],
            data: bytes,
        ) -> None:
            self.send_response(status)
            for hk, hv in headers.items():
                self.send_header(hk, hv)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _check_mcp_http_access(self) -> bool:
            if not is_mcp_http_enabled(ctx, explicit_flag=enable_mcp_http):
                self._send_json(
                    {
                        "error": (
                            "Streamable HTTP /mcp endpoint is disabled by default (opt-in required). "
                            "Enable mcp_http_enabled in config or set ROSHI_ENVIRONMENT_MCP_HTTP=1."
                        )
                    },
                    status=403,
                )
                return False
            is_local = is_loopback_request(self.client_address[0], self.headers)
            h_cfg = load_hosting_config(ctx.config_store.state_dir)
            if not is_local:
                if h_cfg["mode"] != "intranet":
                    self._send_json(
                        {"error": "Service is in local_only mode; remote /mcp access is disabled."},
                        status=403,
                    )
                    return False
                expected = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
                if not expected or not verify_bearer_token(self.headers.get("Authorization", ""), expected):
                    self._send_json(
                        {
                            "error": (
                                "Unauthorized: valid Bearer token required for non-loopback "
                                "Streamable HTTP /mcp."
                            )
                        },
                        status=401,
                        extra_headers={"WWW-Authenticate": "Bearer"},
                    )
                    return False
                return True
            cfg = ctx.config_store.load()
            if bearer_token or cfg.require_auth:
                expected = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
                if not expected or not verify_bearer_token(self.headers.get("Authorization", ""), expected):
                    self._send_json(
                        {"error": "Unauthorized"},
                        status=401,
                        extra_headers={"WWW-Authenticate": "Bearer"},
                    )
                    return False
            return True

        def _check_auth(self) -> bool:
            from .lan_share import verify_bearer_or_cookie

            is_local = is_loopback_request(self.client_address[0], self.headers)
            h_cfg = load_hosting_config(ctx.config_store.state_dir)
            if not is_local:
                if h_cfg["mode"] != "intranet":
                    self._send_json(
                        {"error": "Service is in local_only mode; LAN access is disabled."},
                        status=403,
                    )
                    return False
                if h_cfg.get("require_auth", True):
                    expected = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
                    if not verify_bearer_or_cookie(self.headers, expected):
                        self._send_json(
                            {"error": "Unauthorized: valid Bearer token or Intranet session cookie required."},
                            status=401,
                            extra_headers={"WWW-Authenticate": "Bearer"},
                        )
                        return False
                return True
            if not bearer_token:
                return True
            if verify_bearer_or_cookie(self.headers, bearer_token):
                return True
            self._send_json(
                {"error": "Unauthorized"},
                status=401,
                extra_headers={"WWW-Authenticate": "Bearer"},
            )
            return False

        def _send_json(
            self,
            payload: Any,
            status: int = 200,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(
            self,
            data: bytes,
            content_type: str,
            status: int = 200,
            cache_control: str = "",
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            if cache_control:
                self.send_header("Cache-Control", cache_control)
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            if not raw.strip():
                return {}
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}

        def do_HEAD(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path in ("/api/v1/health", "/api/health", "/health"):
                cfg = ctx.config_store.load()
                raw = json.dumps(
                    {
                        "status": "ok",
                        "service": "roshi-environment-mcp",
                        "version": __version__,
                        "pid": os.getpid(),
                        "dashboard_url": cfg.dashboard_url,
                        "local_hostname": cfg.local_hostname,
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            if path in ("/", "/index.html"):
                data = DASHBOARD_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return
            if path == "/manifest.webmanifest":
                data = json.dumps(build_manifest_json(APP_NAME, APP_SHORT_NAME, APP_DESCRIPTION)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            if path == "/sw.js":
                data = SERVICE_WORKER_JS.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Service-Worker-Allowed", "/")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            # Health is always open on loopback
            if path in ("/api/v1/health", "/api/health", "/health"):
                cfg = ctx.config_store.load()
                self._send_json(
                    {
                        "status": "ok",
                        "service": "roshi-environment-mcp",
                        "version": __version__,
                        "pid": os.getpid(),
                        "dashboard_url": cfg.dashboard_url,
                        "local_hostname": cfg.local_hostname,
                    }
                )
                return

            if path == "/" or path == "/index.html":
                if not is_loopback_request(self.client_address[0], self.headers):
                    h_cfg = load_hosting_config(ctx.config_store.state_dir)
                    if h_cfg["mode"] != "intranet":
                        self._send_json(
                            {"error": "Service is in local_only mode; LAN access is disabled."},
                            status=403,
                        )
                        return
                    if h_cfg.get("require_auth", True):
                        from .lan_share import render_lan_signin_gate_html, verify_bearer_or_cookie

                        expected = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
                        if not verify_bearer_or_cookie(self.headers, expected):
                            cfg = ctx.config_store.load()
                            gate = render_lan_signin_gate_html(APP_NAME, canonical_hostname=cfg.local_hostname)
                            self._send_bytes(gate, "text/html; charset=utf-8", status=200, cache_control="no-store")
                            return
                self._send_bytes(DASHBOARD_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return

            if path == "/manifest.webmanifest":
                data = json.dumps(build_manifest_json(APP_NAME, APP_SHORT_NAME, APP_DESCRIPTION), indent=2).encode("utf-8")
                self._send_bytes(data, "application/manifest+json; charset=utf-8")
                return

            if path == "/sw.js":
                data = SERVICE_WORKER_JS.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Service-Worker-Allowed", "/")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(data)
                return

            if path == "/setup/hf":
                if not is_loopback_request(self.client_address[0], self.headers):
                    self._send_json({"error": "Hugging Face account setup is local-only."}, status=403)
                    return
                hf_res = qs.get("hf_auth", [""])[0]
                err_msg = qs.get("err", [""])[0]
                auto_flag = qs.get("auto", [""])[0] in ("1", "true", "yes")
                page = render_hf_setup_html(
                    status=ctx.hf_oauth.get_public_status(),
                    hf_auth_result=hf_res,
                    error_message=err_msg,
                    auto_redirect=auto_flag,
                )
                self._send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")
                return

            if path == "/auth/hf/status":
                self._send_json(ctx.hf_oauth.get_public_status())
                return

            if path == "/auth/hf/login":
                cfg = ctx.config_store.load()
                return_to = qs.get("return_to", ["dashboard"])[0]
                fwd_host = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").strip()
                fwd_proto = (self.headers.get("X-Forwarded-Proto") or "").strip().lower()
                if cfg.local_hostname in fwd_host or fwd_proto == "https":
                    redirect_uri = f"{cfg.canonical_base_url}/auth/hf/callback"
                elif fwd_host:
                    redirect_uri = f"http://{fwd_host}/auth/hf/callback"
                else:
                    redirect_uri = f"{cfg.canonical_base_url}/auth/hf/callback"
                flow = ctx.hf_oauth.build_authorize_url(redirect_uri=redirect_uri, return_to=return_to)
                if not flow.get("configured"):
                    self._send_json(flow, status=400)
                    return
                self.send_response(302)
                self.send_header("Location", flow["authorize_url"])
                self.end_headers()
                return

            if path == "/auth/hf/callback":
                err = qs.get("error", [""])[0]
                if err:
                    desc = qs.get("error_description", [""])[0]
                    msg = f"Hugging Face sign-in cancelled ({err}): {desc}".strip(": ")
                    self.send_response(302)
                    self.send_header("Location", "/setup/hf?" + urllib.parse.urlencode({"err": msg}))
                    self.end_headers()
                    return
                code = qs.get("code", [""])[0]
                state = qs.get("state", [""])[0]
                try:
                    res = ctx.hf_oauth.exchange_code(code=code, state=state)
                    dest = "/setup/hf?hf_auth=ok" if res.get("return_to") == "setup" else "/?hf_auth=ok"
                    self.send_response(302)
                    self.send_header("Location", dest)
                    self.end_headers()
                except Exception as exc:
                    self.send_response(302)
                    self.send_header("Location", "/setup/hf?" + urllib.parse.urlencode({"err": str(exc)}))
                    self.end_headers()
                return

            if path.startswith("/assets/"):
                rel = path[len("/assets/") :].lstrip("/")
                if ".." in rel:
                    self._send_json({"error": "Invalid asset path"}, status=400)
                    return
                asset = PLUGIN_ROOT / "assets" / rel
                if asset.exists() and asset.is_file():
                    ctype = mimetypes.guess_type(str(asset))[0] or "application/octet-stream"
                    self._send_bytes(
                        asset.read_bytes(),
                        ctype,
                        cache_control="public, max-age=3600",
                    )
                    return
                self._send_json({"error": "Asset not found"}, status=404)
                return

            if path in ("/mcp", "/mcp/"):
                if not self._check_mcp_http_access():
                    return
                self._send_json(
                    {"error": "Use POST /mcp for Streamable HTTP JSON-RPC 2.0 requests."},
                    status=405,
                    extra_headers={"Allow": "POST, DELETE, OPTIONS"},
                )
                return

            if not self._check_auth():
                return

            try:
                if path == "/api/v1/hosting":
                    cfg = ctx.config_store.load()
                    want_reveal = qs.get("reveal_token", ["0"])[0].strip().lower() in ("1", "true", "yes")
                    if want_reveal:
                        try:
                            info = reveal_bearer_token(
                                ctx.config_store.state_dir,
                                client_ip=self.client_address[0],
                                headers=self.headers,
                                port=cfg.daemon_port,
                                local_hostname=cfg.local_hostname,
                            )
                            self._send_json(info)
                        except PermissionError as exc:
                            self._send_json({"error": str(exc)}, status=403)
                        return
                    self._send_json(
                        get_hosting_info(
                            ctx.config_store.state_dir,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                        )
                    )
                    return

                if path == "/api/v1/app/status":
                    cfg = ctx.config_store.load()
                    self._send_json(
                        get_app_install_status(
                            app_name=APP_NAME,
                            short_name=APP_SHORT_NAME,
                            canonical_hostname=cfg.local_hostname,
                            state_dir=ctx.config_store.state_dir,
                        )
                    )
                    return

                if path == "/api/v1/hosting/share":
                    from .hosting import get_lan_share_info

                    cfg = ctx.config_store.load()
                    try:
                        info = get_lan_share_info(
                            ctx.config_store.state_dir,
                            client_ip=self.client_address[0],
                            headers=self.headers,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                        )
                        self._send_json(info)
                    except PermissionError as exc:
                        self._send_json({"error": str(exc)}, status=403)
                    return

                if path == "/api/v1/services/status":
                    from .services import list_roshi_mcp_services

                    self._send_json(list_roshi_mcp_services(antigravity_plugins_dir=ctx.antigravity_plugins_dir))
                    return

                if path == "/api/v1/marketplace":
                    from .taxonomy import filter_plugins

                    probe = qs.get("probe_daemons", ["1"])[0] != "0"
                    refresh = qs.get("refresh", ["0"])[0] in ("1", "true", "yes")
                    snap = ctx.tracker.get_snapshot(
                        probe_daemons=probe,
                        compute_drift=True,
                        force_refresh=refresh,
                    )
                    st = qs.get("status", ["all"])[0]
                    cat = qs.get("category", [""])[0]
                    pa = qs.get("practice_area", [""])[0]
                    js = qs.get("jurisdiction_scope", [""])[0]
                    jur = qs.get("jurisdiction", [""])[0]
                    prof = qs.get("profile", [""])[0]
                    host_f = qs.get("host", [""])[0]
                    q = qs.get("q", qs.get("query", [""]))[0]
                    if any([cat, pa, js, jur, prof, host_f, q]) or (st and st.lower() != "all"):
                        try:
                            filtered = filter_plugins(
                                snap["plugins"],
                                status=st,
                                category=cat,
                                practice_area=pa,
                                jurisdiction_scope=js,
                                jurisdiction=jur,
                                profile=prof,
                                host=host_f,
                                query=q,
                            )
                        except ValueError as exc:
                            self._send_json({"error": str(exc)}, status=400)
                            return
                        snap = {
                            **snap,
                            "plugins": filtered,
                            "count": len(filtered),
                            "filter": {
                                "status": st,
                                "category": cat,
                                "practice_area": pa,
                                "jurisdiction_scope": js,
                                "jurisdiction": jur,
                                "profile": prof,
                                "host": host_f,
                                "query": q,
                            },
                        }
                    self._send_json(snap)
                    return

                if path == "/api/v1/updates":
                    do_check = qs.get("check", ["0"])[0] in ("1", "true", "yes")
                    force_chk = qs.get("force", ["0"])[0] in ("1", "true", "yes")
                    pid = qs.get("plugin_id", [""])[0] or None
                    if do_check:
                        res = ctx.updater.check_updates(
                            plugin_id=pid,
                            include_catalog=True,
                            force=force_chk,
                        )
                        self._send_json(res)
                        return
                    snap = ctx.tracker.get_snapshot(probe_daemons=False, compute_drift=True)
                    outdated = [
                        {
                            "id": p["id"],
                            "display_name": p["display_name"],
                            "installed_version": p["installed_version"],
                            "latest_version": p["latest_version"],
                            "installed_commit": p.get("installed_commit", ""),
                            "remote_commit": p.get("remote_commit", ""),
                            "remote_release_tag": p.get("remote_release_tag", ""),
                            "remote_release_version": p.get("remote_release_version", ""),
                            "install_state": p["install_state"],
                            "update_available": p.get("update_available", False),
                            "update_reason": p.get("update_reason", ""),
                            "files_drifted": p["files_drifted"],
                            "installed_hosts": p["installed_hosts"],
                        }
                        for p in snap["plugins"]
                        if p["installed"] and p["needs_update"]
                    ]
                    self._send_json(
                        {
                            "status": "ok",
                            "updates_available_count": snap["summary"].get("updates_available_count", 0),
                            "updates_or_drift_count": snap["summary"].get("updates_or_drift_count", 0),
                            "last_update_check_at": snap["summary"].get("last_update_check_at"),
                            "active_sessions_restarted": False,
                            "outdated_plugins": outdated,
                        }
                    )
                    return

                if path == "/api/v1/profiles":
                    cfg = ctx.config_store.load()
                    snap = ctx.tracker.get_snapshot(probe_daemons=False, compute_drift=False)
                    self._send_json(
                        {
                            "status": "ok",
                            "active_install_profile": cfg.install_profile,
                            "profiles": snap.get("profiles", []),
                        }
                    )
                    return

                if path == "/api/v1/history":
                    limit = int(qs.get("limit", ["50"])[0])
                    pid = qs.get("plugin_id", [None])[0]
                    self._send_json({"history": ctx.db.get_history(plugin_id=pid, limit=limit)})
                    return

                if path == "/api/v1/models/status":
                    auto_st = qs.get("auto_start", ["0"])[0].lower() in ("1", "true", "yes")
                    self._send_json(ctx.models_boss.status(auto_start=auto_st))
                    return

                if path == "/api/v1/models":
                    self._send_json(
                        ctx.models_boss.list_models(
                            modality=qs.get("modality", [""])[0],
                            runner=qs.get("runner", [""])[0],
                            source=qs.get("source", [""])[0],
                            query=qs.get("query", [""])[0],
                            auto_start=False,
                        )
                    )
                    return

                if path == "/api/v1/models/search":
                    max_v = qs.get("max_vram_mb", [""])[0]
                    self._send_json(
                        ctx.models_boss.search_models(
                            need=qs.get("need", [""])[0] or qs.get("q", [""])[0],
                            modality=qs.get("modality", [""])[0],
                            include_online=qs.get("include_online", ["true"])[0].lower() not in ("0", "false", "no"),
                            only_compatible=qs.get("only_compatible", ["true"])[0].lower() not in ("0", "false", "no"),
                            max_vram_mb=int(max_v) if max_v.isdigit() else None,
                            limit=int(qs.get("limit", ["15"])[0]),
                            auto_start=True,
                        )
                    )
                    return

                if path == "/api/v1/models/stacks":
                    self._send_json({"status": "ok", "workday_stacks": ctx.models_boss.list_workday_stacks()})
                    return

                if path == "/api/v1/connect":
                    cfg = ctx.config_store.load()
                    self._send_json(
                        generate_connect_snippets(
                            plugin_root=PLUGIN_ROOT,
                            daemon_host=cfg.daemon_host,
                            daemon_port=cfg.daemon_port,
                        )
                    )
                    return

                if path.startswith("/api/v1/plugins/"):
                    parts = [p for p in path[len("/api/v1/plugins/") :].split("/") if p]
                    if len(parts) == 2 and parts[1] == "logo":
                        pid = urllib.parse.unquote(parts[0])
                        # O(1) instant filesystem lookup — never triggers full snapshot / git scans
                        logo_file = ctx.tracker.resolve_logo_file(pid)
                        if not logo_file or not logo_file.exists():
                            logo_file = PLUGIN_ROOT / "assets" / "logo.png"
                        if logo_file.exists():
                            ctype = mimetypes.guess_type(str(logo_file))[0] or "image/png"
                            self._send_bytes(
                                logo_file.read_bytes(),
                                ctype,
                                cache_control="public, max-age=3600",
                            )
                            return
                        self._send_json({"error": "Logo not found"}, status=404)
                        return
                    if len(parts) == 1:
                        pid = urllib.parse.unquote(parts[0])
                        plugin = ctx.tracker.get_plugin(pid, probe_daemons=True)
                        if not plugin:
                            self._send_json({"error": f"Plugin '{pid}' not found"}, status=404)
                            return
                        self._send_json(plugin)
                        return

                self._send_json({"error": "Not found"}, status=404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/mcp", "/mcp/"):
                if not self._check_mcp_http_access():
                    return
                status, hdrs, body_bytes = mcp_http_handler.handle_delete(self.headers)
                self._send_raw_response(status, hdrs, body_bytes)
                return
            if parsed.path == "/api/v1/hosting/session":
                from .lan_share import build_clear_session_cookie_header

                self._send_json(
                    {"status": "signed_out"},
                    extra_headers={"Set-Cookie": build_clear_session_cookie_header()},
                )
                return
            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            # Phone / LAN device cookie pairing endpoint (validates Bearer/JSON token itself)
            if path == "/api/v1/hosting/session":
                from .lan_share import build_session_set_cookie_header

                is_local = is_loopback_request(self.client_address[0], self.headers)
                h_cfg = load_hosting_config(ctx.config_store.state_dir)
                if not is_local and h_cfg["mode"] != "intranet":
                    self._send_json({"error": "Service is in local_only mode; LAN access is disabled."}, status=403)
                    return
                try:
                    body = self._read_json_body()
                except Exception:
                    body = {}
                expected = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
                auth_hdr = self.headers.get("Authorization", "")
                provided = str(body.get("token") or "").strip()
                if not provided and auth_hdr.lower().startswith("bearer "):
                    provided = auth_hdr[7:].strip()
                if not expected or not verify_bearer_token(f"Bearer {provided}", expected):
                    self._send_json({"error": "Invalid Intranet access token."}, status=401)
                    return
                is_https = (self.headers.get("X-Forwarded-Proto") or "").strip().lower() == "https"
                self._send_json(
                    {"status": "ok", "paired": True},
                    extra_headers={"Set-Cookie": build_session_set_cookie_header(expected, secure=is_https)},
                )
                return

            if path in ("/mcp", "/mcp/"):
                if not self._check_mcp_http_access():
                    return
                length = int(self.headers.get("Content-Length") or 0)
                raw_body = self.rfile.read(length) if length > 0 else b""
                status, hdrs, body_bytes = mcp_http_handler.handle_post(raw_body, self.headers)
                self._send_raw_response(status, hdrs, body_bytes)
                return

            if not self._check_auth():
                return
            try:
                body = self._read_json_body()

                if path == "/api/v1/hosting":
                    cfg = ctx.config_store.load()
                    action = str(body.get("action") or "").strip().lower().replace("-", "_")
                    want_reveal = action == "reveal_token" or bool(body.get("reveal_token", False))
                    if want_reveal:
                        try:
                            info = reveal_bearer_token(
                                ctx.config_store.state_dir,
                                client_ip=self.client_address[0],
                                headers=self.headers,
                                port=cfg.daemon_port,
                                local_hostname=cfg.local_hostname,
                            )
                            self._send_json(info)
                        except PermissionError as exc:
                            self._send_json({"error": str(exc)}, status=403)
                        return
                    if action:
                        res = handle_hosting_action(
                            action=action,
                            require_auth=bool(body.get("require_auth", True)),
                            state_dir=ctx.config_store.state_dir,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                            sync_server_manager=cfg.register_with_server_manager,
                        )
                    elif "mode" in body:
                        res = set_hosting_mode(
                            mode=str(body.get("mode") or "local_only"),
                            require_auth=bool(body.get("require_auth", True)),
                            rotate_token=bool(body.get("rotate_token", False)),
                            state_dir=ctx.config_store.state_dir,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                            sync_server_manager=cfg.register_with_server_manager,
                        )
                    elif body.get("rotate_token"):
                        res = handle_hosting_action(
                            action="rotate_token",
                            require_auth=bool(body.get("require_auth", True)),
                            state_dir=ctx.config_store.state_dir,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                            sync_server_manager=cfg.register_with_server_manager,
                        )
                    else:
                        res = get_hosting_info(
                            ctx.config_store.state_dir,
                            port=cfg.daemon_port,
                            local_hostname=cfg.local_hostname,
                        )
                    self._send_json(res)
                    return

                if path == "/api/v1/app/install":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json(
                            {"error": "Only local loopback requests may install the local desktop app."},
                            status=403,
                        )
                        return
                    cfg = ctx.config_store.load()
                    res = install_local_desktop_app(
                        app_name=APP_NAME,
                        short_name=APP_SHORT_NAME,
                        canonical_hostname=cfg.local_hostname,
                        port=cfg.daemon_port,
                        logo_path=PLUGIN_ROOT / "assets" / "logo.png",
                        state_dir=ctx.config_store.state_dir,
                        create_desktop_shortcut=bool(body.get("create_desktop_shortcut", True)),
                    )
                    self._send_json(res, status=200 if res.get("installed") else 400)
                    return

                if path == "/api/v1/app/dismiss-install":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json(
                            {"error": "Only local loopback requests may dismiss the local app install prompt."},
                            status=403,
                        )
                        return
                    res = dismiss_app_install_prompt(
                        ctx.config_store.state_dir,
                        dismissed=bool(body.get("dismissed", True)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/v1/app/open":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json(
                            {"error": "Only local loopback requests may launch the local desktop app window."},
                            status=403,
                        )
                        return
                    cfg = ctx.config_store.load()
                    res = open_dashboard_window(
                        app_name=APP_NAME,
                        short_name=APP_SHORT_NAME,
                        canonical_hostname=cfg.local_hostname,
                        port=cfg.daemon_port,
                        state_dir=ctx.config_store.state_dir,
                        start_path=str(body.get("path") or "/"),
                        prefer_https=bool(body.get("prefer_https", True)),
                        allow_daemon_delegate=False,
                        wait_for_promote=False,
                    )
                    self._send_json(res)
                    return

                if path == "/auth/hf/logout":
                    self._send_json(ctx.hf_oauth.logout())
                    return

                if path == "/api/v1/hf/open-setup":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json({"error": "Only local loopback requests may launch the desktop setup window."}, status=403)
                        return
                    cfg = ctx.config_store.load()
                    ok, detail, url = spawn_hf_setup_window(
                        state_dir=ctx.config_store.state_dir,
                        port=cfg.daemon_port,
                        auto_redirect=bool(body.get("auto_redirect", False)),
                        prefer_https=bool(body.get("prefer_https", True)),
                        wait_for_promote=False,
                    )
                    self._send_json({"status": "ok" if ok else "fallback", "launched": ok, "browser": detail, "setup_url": f"{cfg.canonical_base_url}/setup/hf"})
                    return

                if path == "/api/v1/hf/token":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json({"error": "Only local loopback requests may save a Hugging Face token."}, status=403)
                        return
                    res = ctx.hf_oauth.save_manual_token(str(body.get("token") or ""))
                    self._send_json(res)
                    return

                if path == "/api/v1/models/ensure-daemon":
                    self._send_json(
                        ctx.models_boss.ensure_model_manager_ready(
                            auto_start=True,
                            auto_install=bool(body.get("auto_install", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/ensure":
                    self._send_json(
                        ctx.models_boss.ensure_model(
                            task_or_model=str(body.get("task_or_model") or body.get("model_id") or body.get("task") or ""),
                            owner=str(body.get("owner") or "roshi-environment-dashboard"),
                            runner_id=str(body.get("runner_id") or ""),
                            auto_install=bool(body.get("auto_install", False)),
                            auto_start=bool(body.get("auto_start", True)),
                            strategy=str(body.get("strategy") or "check"),
                            pinned=bool(body.get("pinned", False)),
                            dry_run=bool(body.get("dry_run", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/start":
                    self._send_json(
                        ctx.models_boss.start_model(
                            model_id_or_name=str(body.get("model_id_or_name") or body.get("model_id") or ""),
                            runner_id=str(body.get("runner_id") or ""),
                            pinned=bool(body.get("pinned", False)),
                            strategy=str(body.get("strategy") or "check"),
                            owner=str(body.get("owner") or "roshi-environment-dashboard"),
                        )
                    )
                    return

                if path == "/api/v1/models/stop":
                    self._send_json(
                        ctx.models_boss.stop_model(
                            instance_id_or_model=str(body.get("instance_id") or body.get("model_id") or ""),
                            reason=str(body.get("reason") or "environment_dashboard_stop"),
                            force=bool(body.get("force", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/restart":
                    self._send_json(
                        ctx.models_boss.restart_model(
                            instance_id_or_model=str(body.get("instance_id") or body.get("model_id") or ""),
                            strategy=str(body.get("strategy") or "check"),
                        )
                    )
                    return

                if path == "/api/v1/models/install":
                    self._send_json(
                        ctx.models_boss.install_model(
                            source_uri=str(body.get("source_uri") or ""),
                            modality=str(body.get("modality") or ""),
                            filename=str(body.get("filename") or ""),
                            auto_start_model=bool(body.get("auto_start", False)),
                            owner=str(body.get("owner") or "roshi-environment-dashboard"),
                            strategy=str(body.get("strategy") or "check"),
                            dry_run=bool(body.get("dry_run", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/reinstall":
                    self._send_json(
                        ctx.models_boss.reinstall_model(
                            model_id_or_name=str(body.get("model_id") or body.get("model_id_or_name") or ""),
                            source_uri=str(body.get("source_uri") or ""),
                            modality=str(body.get("modality") or ""),
                            filename=str(body.get("filename") or ""),
                            delete_file=bool(body.get("delete_file", True)),
                            restart_if_running=bool(body.get("restart_if_running", True)),
                            dry_run=bool(body.get("dry_run", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/remove":
                    self._send_json(
                        ctx.models_boss.remove_model(
                            model_id=str(body.get("model_id") or ""),
                            delete_file=bool(body.get("delete_file", False)),
                            dry_run=bool(body.get("dry_run", True)),
                        )
                    )
                    return

                if path == "/api/v1/models/scan":
                    self._send_json(ctx.models_boss.scan_models(prune_missing=bool(body.get("prune_missing", True))))
                    return

                if path == "/api/v1/models/runners/install":
                    self._send_json(
                        ctx.models_boss.install_runner(
                            runner_id=str(body.get("runner_id") or ""),
                            dry_run=bool(body.get("dry_run", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/workday/start":
                    self._send_json(
                        ctx.models_boss.start_workday(
                            stack_name=str(body.get("stack_name") or "daily-dev"),
                            items=body.get("items"),
                            owner=str(body.get("owner") or "roshi-workday-boss"),
                            auto_install=bool(body.get("auto_install", False)),
                            strategy=str(body.get("strategy") or "check"),
                            dry_run=bool(body.get("dry_run", False)),
                        )
                    )
                    return

                if path == "/api/v1/models/workday/stop":
                    self._send_json(ctx.models_boss.stop_workday(force=bool(body.get("force", False))))
                    return

                if path == "/api/v1/models/stacks":
                    action = str(body.get("action") or "save").strip().lower()
                    if action == "delete":
                        self._send_json(ctx.models_boss.delete_workday_stack(name=str(body.get("name") or "")))
                    else:
                        self._send_json(
                            ctx.models_boss.save_workday_stack(
                                name=str(body.get("name") or ""),
                                items=list(body.get("items") or []),
                                description=str(body.get("description") or ""),
                                auto_install=bool(body.get("auto_install", False)),
                            )
                        )
                    return

                if path == "/api/v1/services/install-root":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json({"error": "Only local loopback requests may manage OS boot services."}, status=403)
                        return
                    from .services import ensure_core_quartet_running, install_root_os_service

                    res = install_root_os_service(dry_run=bool(body.get("dry_run", False)))
                    if not body.get("dry_run", False):
                        res["quartet"] = ensure_core_quartet_running(wait_seconds=4.0)
                    ctx.tracker.invalidate_cache()
                    self._send_json(res)
                    return

                if path == "/api/v1/services/ensure-core":
                    if not is_loopback_request(self.client_address[0], self.headers):
                        self._send_json({"error": "Only local loopback requests may ensure core services."}, status=403)
                        return
                    from .services import (
                        ensure_core_quartet_installed,
                        ensure_core_quartet_running,
                        ensure_root_os_service_installed,
                    )

                    root_res = ensure_root_os_service_installed()
                    inst_res = ensure_core_quartet_installed(
                        ctx.installer,
                        hosts=body.get("hosts"),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    run_res = ensure_core_quartet_running(wait_seconds=5.0) if not body.get("dry_run", False) else {}
                    ctx.tracker.invalidate_cache()
                    self._send_json(
                        {
                            "status": "ok",
                            "root_os_service": root_res,
                            "core_install": inst_res,
                            "core_running": run_res,
                            "summary": "Core Boot Quartet verified, boot service installed, and core services started.",
                        }
                    )
                    return

                if path == "/api/v1/catalog/sync":
                    res = ctx.catalog.sync_all_feeds(
                        include_remote=bool(body.get("include_remote", True)),
                        force=bool(body.get("force", False)),
                    )
                    ctx.tracker.invalidate_cache()
                    self._send_json(res)
                    return

                if path == "/api/v1/updates/check":
                    res = ctx.updater.check_updates(
                        plugin_id=str(body.get("plugin_id") or "") or None,
                        include_catalog=bool(body.get("include_catalog", True)),
                        force=bool(body.get("force", False)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/v1/catalog/custom":
                    entry = ctx.catalog.register_custom_plugin(body)
                    ctx.tracker.invalidate_cache()
                    self._send_json({"status": "ok", "plugin": entry})
                    return

                if path == "/api/v1/plugins/update-all":
                    raw_ids = body.get("plugin_ids")
                    pids = [str(x) for x in raw_ids] if isinstance(raw_ids, list) and raw_ids else None
                    res = ctx.installer.update_plugins(
                        plugin_ids=pids,
                        update_all=pids is None,
                        pull_remote=bool(body.get("pull_remote", False)),
                        dry_run=bool(body.get("dry_run", False)),
                        probe_daemons=True,
                    )
                    ctx.tracker.invalidate_cache()
                    self._send_json(res)
                    return

                if path.startswith("/api/v1/profiles/") and path.endswith("/install"):
                    prof_name = urllib.parse.unquote(path[len("/api/v1/profiles/") : -len("/install")].strip("/"))
                    warm_val = body.get("warm_venv")
                    res = ctx.installer.install_profile(
                        prof_name,
                        hosts=body.get("hosts"),
                        warm_venv=None if warm_val is None else bool(warm_val),
                        pull_remote=bool(body.get("pull_remote", False)),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    ctx.tracker.invalidate_cache()
                    self._send_json(res)
                    return

                if path == "/api/v1/hosts/export-manifests":
                    snap = ctx.tracker.get_snapshot(probe_daemons=False, compute_drift=False)
                    export_dir = Path(
                        body.get("export_dir") or (ctx.config_store.state_dir / "exported-marketplace")
                    )
                    res = export_unified_marketplace_manifests(snap["plugins"], export_dir)
                    self._send_json(res)
                    return

                if path.startswith("/api/v1/hosts/") and path.endswith("/sync"):
                    host_id = urllib.parse.unquote(path[len("/api/v1/hosts/") : -len("/sync")].strip("/"))
                    res = ctx.installer.sync_installed_to_host(
                        host_id,
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    ctx.tracker.invalidate_cache()
                    self._send_json(res)
                    return

                if path.startswith("/api/v1/plugins/"):
                    parts = [p for p in path[len("/api/v1/plugins/") :].split("/") if p]
                    if len(parts) == 2:
                        pid = urllib.parse.unquote(parts[0])
                        action = parts[1]
                        if action == "install":
                            warm_val = body.get("warm_venv")
                            res = ctx.installer.install_plugin(
                                pid,
                                hosts=body.get("hosts"),
                                source_override=str(body.get("source_override") or ""),
                                warm_venv=None if warm_val is None else bool(warm_val),
                                pull_remote=bool(body.get("pull_remote", False)),
                                dry_run=bool(body.get("dry_run", False)),
                            )
                            ctx.tracker.invalidate_cache()
                            self._send_json(res)
                            return
                        if action == "update":
                            res = ctx.installer.update_plugins(
                                plugin_id=pid,
                                pull_remote=bool(body.get("pull_remote", False)),
                                dry_run=bool(body.get("dry_run", False)),
                                probe_daemons=True,
                            )
                            ctx.tracker.invalidate_cache()
                            self._send_json(res)
                            return
                        if action == "reinstall":
                            res = ctx.installer.reinstall_plugin(
                                pid,
                                hosts=body.get("hosts"),
                                source_override=str(body.get("source_override") or ""),
                                rebuild_venv=bool(body.get("rebuild_venv", False)),
                                pull_remote=bool(body.get("pull_remote", False)),
                                dry_run=bool(body.get("dry_run", False)),
                            )
                            ctx.tracker.invalidate_cache()
                            self._send_json(res)
                            return
                        if action == "start":
                            if not is_loopback_request(self.client_address[0], self.headers):
                                self._send_json({"error": "Only local loopback requests may start Roshi MCP services."}, status=403)
                                return
                            from .services import start_mcp_service

                            res = start_mcp_service(pid)
                            ctx.tracker.invalidate_cache()
                            self._send_json(res, status=200 if res.get("status") != "error" else 400)
                            return
                        if action == "stop":
                            if not is_loopback_request(self.client_address[0], self.headers):
                                self._send_json({"error": "Only local loopback requests may stop Roshi MCP services."}, status=403)
                                return
                            from .services import stop_mcp_service

                            res = stop_mcp_service(pid)
                            ctx.tracker.invalidate_cache()
                            self._send_json(res, status=200 if res.get("status") != "error" else 400)
                            return
                        if action == "open":
                            if not is_loopback_request(self.client_address[0], self.headers):
                                self._send_json({"error": "Only local loopback requests may open Roshi MCP desktop apps."}, status=403)
                                return
                            from .services import open_mcp_app

                            res = open_mcp_app(pid)
                            ctx.tracker.invalidate_cache()
                            self._send_json(res, status=200 if res.get("status") != "error" else 400)
                            return
                        if action == "uninstall":
                            res = ctx.installer.uninstall_plugin(
                                pid,
                                hosts=body.get("hosts"),
                                purge_venv=bool(body.get("purge_venv", False)),
                                allow_self_uninstall=bool(body.get("allow_self_uninstall", False)),
                                dry_run=bool(body.get("dry_run", False)),
                            )
                            ctx.tracker.invalidate_cache()
                            self._send_json(res)
                            return

                self._send_json({"error": "Not found"}, status=404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)

    return Handler


def create_http_server(
    ctx: EnvironmentDaemonContext,
    host: str = "127.0.0.1",
    port: int = 8795,
    bearer_token: str = "",
    enable_mcp_http: bool | None = None,
) -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1") and not bearer_token:
        raise ValueError(
            "Binding to a non-loopback interface requires ROSHI_ENVIRONMENT_DAEMON_TOKEN for Bearer authentication."
        )
    handler_cls = _make_handler(ctx, bearer_token=bearer_token, enable_mcp_http=enable_mcp_http)
    from .hosting import CANONICAL_HOSTNAME as _LAN_CANON_HOST
    from .lan_share import bind_http_server_with_fallback, wrap_handler_with_lan_share

    def _lan_state(_h: Any) -> dict[str, Any]:
        h_cfg = load_hosting_config(ctx.config_store.state_dir)
        cfg = ctx.config_store.load()
        tok = get_effective_bearer_token(ctx.config_store.state_dir, bearer_token)
        return {
            "intranet_enabled": str(h_cfg.get("mode") or "local_only") == "intranet"
            or host not in ("127.0.0.1", "localhost", "::1"),
            "require_auth": bool(h_cfg.get("require_auth", True)),
            "bearer_token": tok,
            "port": int(cfg.daemon_port or port),
        }

    handler_cls = wrap_handler_with_lan_share(
        handler_cls,
        service_name="Roshi's Environment MCP",
        local_hostname=_LAN_CANON_HOST,
        get_state_fn=_lan_state,
    )
    srv, _actual_port, _fell_back = bind_http_server_with_fallback(ThreadingHTTPServer, host, port, handler_cls)
    return srv


def serve_forever(host: str | None = None, port: int | None = None, state_dir: Path | None = None) -> None:
    from .process_identity import apply_current_process_identity

    apply_current_process_identity("roshi-environment-mcp", "Roshi's Environment MCP")
    ctx = EnvironmentDaemonContext(state_dir=state_dir)
    ctx.config_store.ensure_dirs()
    # Guard against sys.stdout/sys.stderr is None when launched via windowless pythonw.exe
    if sys.stdout is None:
        sys.stdout = open(ctx.config_store.log_path, "a", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(ctx.config_store.log_path, "a", encoding="utf-8")
    cfg = ctx.config_store.load()
    h_cfg = load_hosting_config(ctx.config_store.state_dir)
    bind_host = host or ("0.0.0.0" if h_cfg["mode"] == "intranet" else cfg.daemon_host)
    bind_port = int(port or cfg.daemon_port)
    env_token = os.environ.get("ROSHI_ENVIRONMENT_DAEMON_TOKEN", "")
    token = get_effective_bearer_token(ctx.config_store.state_dir, env_token) if bind_host not in ("127.0.0.1", "localhost", "::1") else env_token
    if cfg.require_auth and not token:
        raise RuntimeError("require_auth=true but ROSHI_ENVIRONMENT_DAEMON_TOKEN is not set.")

    httpd = create_http_server(ctx, host=bind_host, port=bind_port, bearer_token=token)
    actual_port = int(httpd.server_address[1])
    if actual_port > 0:
        bind_port = actual_port
        cfg.daemon_port = actual_port
    ctx.config_store.ensure_dirs()
    ctx.config_store.pid_path.write_text(str(os.getpid()), encoding="utf-8")

    if cfg.register_with_server_manager:
        register_async(
            port=actual_port,
            bind_host=bind_host,
            expected_exposure=h_cfg["mode"],
            local_hostname=cfg.local_hostname,
            health_url=f"{cfg.canonical_base_url}/api/v1/health",
        )

    from .services import CoreBootWatchdog

    watchdog = CoreBootWatchdog(interval_seconds=30.0)
    watchdog.start()
    update_loop = BackgroundUpdateCheckLoop(ctx.updater, ctx.config_store)
    update_loop.start()

    def _shutdown(*_args: Any) -> None:
        watchdog.stop()
        update_loop.stop()
        try:
            ctx.config_store.pid_path.unlink(missing_ok=True)
        except Exception:
            pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        httpd.serve_forever()
    finally:
        watchdog.stop()
        update_loop.stop()
        try:
            ctx.config_store.pid_path.unlink(missing_ok=True)
        except Exception:
            pass


def daemon_status(config_store: ConfigStore | None = None) -> dict[str, Any]:
    store = config_store or ConfigStore()
    cfg = store.load()
    primary_health = f"{cfg.canonical_base_url}/api/v1/health"
    fallback_health = f"{cfg.loopback_base_url}/api/v1/health"
    data = http_json_with_fallback("GET", primary_health, fallback_health, timeout=0.6)
    if isinstance(data, dict) and data.get("status") == "ok":
        return {
            "running": True,
            "dashboard_url": cfg.dashboard_url,
            "api_base_url": f"{cfg.canonical_base_url}/api/v1",
            "local_hostname": cfg.local_hostname,
            "health": data,
        }
    return {
        "running": False,
        "dashboard_url": cfg.dashboard_url,
        "api_base_url": f"{cfg.canonical_base_url}/api/v1",
        "local_hostname": cfg.local_hostname,
    }


def start_daemon_background(config_store: ConfigStore | None = None) -> dict[str, Any]:
    store = config_store or ConfigStore()
    status = daemon_status(store)
    if status["running"]:
        return {**status, "already_running": True}

    store.ensure_dirs()
    cfg = store.load()
    run_cli = PLUGIN_ROOT / "run_cli.py"
    from .process_identity import (
        ensure_branded_launcher,
        prefer_windowless_python,
        silent_daemon_popen_kwargs,
    )

    venv_dir = Path.home() / ".cache" / "roshi-environment-mcp" / "venv"
    logo_png = PLUGIN_ROOT / "assets" / "logo.png"
    exe, extra_env = ensure_branded_launcher(
        plugin_id="roshi-environment-mcp",
        display_name="Roshi's Environment MCP",
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
        version=__version__,
    )
    exe = prefer_windowless_python(exe, venv_dir)
    cmd = [str(exe), str(run_cli), "daemon-run", "--host", cfg.daemon_host, "--port", str(cfg.daemon_port)]
    proc_env = {**os.environ, **extra_env}
    log_fh = open(store.log_path, "a", encoding="utf-8")
    kwargs: dict[str, Any] = {
        "stdout": log_fh,
        "stderr": log_fh,
        "stdin": subprocess.DEVNULL,
        "cwd": str(PLUGIN_ROOT),
        "env": proc_env,
        **silent_daemon_popen_kwargs(redirect_stdio=False),
    }

    proc = subprocess.Popen(cmd, **kwargs)
    log_fh.close()

    for _ in range(25):
        time.sleep(0.18)
        st = daemon_status(store)
        if st["running"]:
            return {**st, "started": True, "pid": proc.pid}

    return {
        "running": False,
        "started": False,
        "pid": proc.pid,
        "log_path": str(store.log_path),
        "error": "Daemon did not respond on health check within timeout.",
    }


def stop_daemon(config_store: ConfigStore | None = None) -> dict[str, Any]:
    store = config_store or ConfigStore()
    st = daemon_status(store)
    pid = None
    if st.get("running") and isinstance(st.get("health"), dict):
        pid = st["health"].get("pid")
    if not pid and store.pid_path.exists():
        try:
            pid = int(store.pid_path.read_text(encoding="utf-8").strip())
        except Exception:
            pid = None
    if not pid:
        return {"stopped": False, "running": False, "message": "Daemon is not running."}

    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=5)
        else:
            os.kill(int(pid), signal.SIGTERM)
        store.pid_path.unlink(missing_ok=True)
        return {"stopped": True, "pid": pid}
    except Exception as exc:
        return {"stopped": False, "pid": pid, "error": str(exc)}
