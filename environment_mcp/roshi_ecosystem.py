"""Zero-dependency Roshi / TWiN ecosystem discovery & sibling MCP integration.

Behavior:
  - Automatically detects if `roshi-server-manager-mcp` (https://roshi.servers.local) is running and
    self-registers `roshi-environment-mcp` on `roshi.env.local` (internal port 8795).
  - Publishes plugin install/reinstall/update/uninstall events to `roshi-agent-board-mcp`
    (https://roshi.board.local) when running.
  - Bypasses HTTP proxies, trusts the shared Roshi Local Root CA (`~/.roshi-server-manager-mcp/certs/roshi-local-ca.crt`)
    when present, and falls back silently to loopback only if HTTPS hostname routing isn't active yet.
  - Degrades cleanly with zero errors if optional siblings are not installed or offline.
"""

from __future__ import annotations

import json
import os
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SERVER_MANAGER_URL = os.environ.get("ROSHI_SERVER_MANAGER_URL", "https://roshi.servers.local").rstrip("/")
MODEL_MANAGER_URL = os.environ.get("ROSHI_MODEL_MANAGER_URL", "https://roshi.models.local").rstrip("/")
SPEECH_DAEMON_URL = os.environ.get("ROSHI_SPEECH_DAEMON_URL", "https://roshi.speech.local").rstrip("/")
AGENT_BOARD_URL = os.environ.get("ROSHI_AGENT_BOARD_URL", "https://roshi.board.local").rstrip("/")
ENVIRONMENT_URL = os.environ.get("ROSHI_ENVIRONMENT_URL", "https://roshi.env.local").rstrip("/")

_SERVER_MANAGER_FALLBACK = "http://127.0.0.1:8790"
_MODEL_MANAGER_FALLBACK = "http://127.0.0.1:8780"
_SPEECH_DAEMON_FALLBACK = "http://127.0.0.1:8765"
_AGENT_BOARD_FALLBACK = "http://127.0.0.1:8785"
_ENVIRONMENT_FALLBACK = "http://127.0.0.1:8795"

CANONICAL_HOSTNAMES: dict[str, str] = {
    "roshi-environment-mcp": "roshi.env.local",
    "roshi-server-manager-mcp": "roshi.servers.local",
    "roshi-model-manager-mcp": "roshi.models.local",
    "roshi-agent-board-mcp": "roshi.board.local",
    "roshi-speech-mcp": "roshi.speech.local",
    "roshi-one-legal-mcp": "roshi.onelegal.local",
    "roshi-recorder-mcp": "roshi.recorder.local",
    "roshi-signal-mcp": "roshi.signal.local",
    "roshi-google-chat-mcp": "roshi.chat.local",
    "roshi-google-messages-mcp": "roshi.messages.local",
    "roshi-transcription-mcp": "roshi.transcription.local",
    "roshi-ftr-mcp": "roshi.ftr.local",
}

_PORT_TO_HOSTNAME: dict[int, str] = {
    8795: "roshi.env.local",
    8790: "roshi.servers.local",
    8780: "roshi.models.local",
    8785: "roshi.board.local",
    8765: "roshi.speech.local",
    8794: "roshi.onelegal.local",
    8801: "roshi.ftr.local",
}


def build_local_ssl_context() -> ssl.SSLContext:
    """Create an SSLContext trusting system CAs plus Roshi's Local Ecosystem Root CA if present."""
    ctx = ssl.create_default_context()
    ca_path = Path.home() / ".roshi-server-manager-mcp" / "certs" / "roshi-local-ca.crt"
    if ca_path.exists():
        try:
            ctx.load_verify_locations(cafile=str(ca_path))
        except Exception:
            pass
    return ctx


def build_local_opener() -> urllib.request.OpenerDirector:
    """Build a urllib opener that bypasses HTTP proxies and trusts the Roshi Local Root CA."""
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=build_local_ssl_context()),
    )


def _http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 0.6,
) -> dict[str, Any] | None:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = build_local_opener()
    try:
        with opener.open(req, timeout=timeout) as resp:
            if 200 <= resp.status < 300:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                if not raw:
                    return {"status": "ok"}
                return json.loads(raw)
    except Exception:
        return None
    return None


def http_json_with_fallback(
    method: str,
    primary_url: str,
    fallback_url: str | None = None,
    payload: dict[str, Any] | None = None,
    timeout: float = 0.6,
) -> dict[str, Any] | None:
    """Attempt canonical HTTPS hostname first; silently fall back to loopback only if unreachable."""
    res = _http_json(method, primary_url, payload=payload, timeout=timeout)
    if res is not None:
        return res
    if fallback_url and fallback_url != primary_url:
        return _http_json(method, fallback_url, payload=payload, timeout=timeout)
    return None


def _tcp_port_open(host: str, port: int, timeout: float = 0.12) -> bool:
    """Fast non-blocking check whether a local TCP port is listening before attempting HTTP/HTTPS."""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def probe_daemon(
    port: int | None,
    health_path: str = "/api/v1/health",
    host: str = "127.0.0.1",
    local_hostname: str = "",
) -> dict[str, Any]:
    """Probe a local Roshi daemon health endpoint quickly via canonical HTTPS with fast TCP pre-check."""
    if not port:
        return {"online": False, "url": "", "health_url": ""}
    path = health_path if health_path.startswith("/") else f"/{health_path}"
    hn = (local_hostname or _PORT_TO_HOSTNAME.get(int(port), "")).strip()
    canonical_base = f"https://{hn}" if hn else ""
    loopback_base = f"http://{host}:{port}"
    public_url = f"{canonical_base}/" if canonical_base else ""

    # Fast TCP pre-check avoids 6x slow timeouts on stopped daemons (<5ms vs 2500ms)
    if not _tcp_port_open(host, int(port), timeout=0.12):
        return {
            "online": False,
            "url": public_url,
            "health_url": f"{canonical_base}{path}" if canonical_base else "",
        }

    paths_to_try = [path] + [fb for fb in ("/api/v1/health", "/api/health", "/health") if fb != path]
    for p in paths_to_try:
        primary = f"{canonical_base}{p}" if canonical_base else f"{loopback_base}{p}"
        fallback = f"{loopback_base}{p}" if canonical_base else None
        res = http_json_with_fallback("GET", primary, fallback_url=fallback, timeout=0.28)
        if res is not None:
            return {
                "online": True,
                "url": public_url,
                "health_url": f"{canonical_base}{p}" if canonical_base else "",
                "response": res,
            }
    return {
        "online": False,
        "url": public_url,
        "health_url": f"{canonical_base}{path}" if canonical_base else "",
    }


def check_canonical_https_viable(
    local_hostname: str,
    health_path: str = "/api/v1/health",
    timeout: float = 1.0,
) -> dict[str, Any]:
    """Verify DNS resolution + live HTTPS 200 response on https://<local_hostname><health_path>."""
    hn = (local_hostname or "").strip()
    if not hn:
        return {"viable": False, "dns_ok": False, "https_ok": False, "error": "Empty hostname"}
    try:
        socket.getaddrinfo(hn, 443)
        dns_ok = True
    except OSError as exc:
        return {"viable": False, "dns_ok": False, "https_ok": False, "error": f"DNS failed for {hn}: {exc}"}

    path = health_path if health_path.startswith("/") else f"/{health_path}"
    url = f"https://{hn}{path}"
    opener = build_local_opener()
    try:
        req = urllib.request.Request(url, method="GET")
        with opener.open(req, timeout=timeout) as resp:
            ok = 200 <= resp.status < 300
            return {
                "viable": ok,
                "dns_ok": dns_ok,
                "https_ok": ok,
                "status_code": resp.status,
                "url": f"https://{hn}/",
                "error": "" if ok else f"Unexpected HTTP {resp.status}",
            }
    except Exception as exc:
        return {
            "viable": False,
            "dns_ok": dns_ok,
            "https_ok": False,
            "url": f"https://{hn}/",
            "error": str(exc),
        }


def ensure_canonical_hostname_viable(
    *,
    local_hostname: str = "roshi.env.local",
    port: int = 8795,
    health_path: str = "/api/v1/health",
    timeout_seconds: float = 6.0,
    server_id: str = "roshi-environment-mcp",
    name: str = "Roshi's Environment MCP",
    blurb: str = "Unified Roshi MCP Marketplace, system tracker, and multi-host plugin installer.",
) -> dict[str, Any]:
    """Ensure https://<local_hostname>/ is live and responding before opening a PWA/desktop app window."""
    first = check_canonical_https_viable(local_hostname, health_path=health_path, timeout=0.9)
    if first["viable"]:
        return first

    # Attempt registration with Roshi's Server Manager so it activates the local HTTPS route
    reg = register_with_server_manager(
        server_id=server_id,
        name=name,
        blurb=blurb,
        local_hostname=local_hostname,
        port=port,
        health_url=f"https://{local_hostname}{health_path}",
    )

    deadline = time.monotonic() + max(0.5, float(timeout_seconds))
    last = first
    while time.monotonic() < deadline:
        time.sleep(0.35)
        last = check_canonical_https_viable(local_hostname, health_path=health_path, timeout=0.9)
        if last["viable"]:
            last["server_manager_registered"] = bool(reg.get("registered"))
            return last

    last["server_manager_registered"] = bool(reg.get("registered"))
    last["server_manager_online"] = bool(reg.get("server_manager_online"))
    return last


def is_server_manager_running() -> bool:
    res = http_json_with_fallback(
        "GET",
        f"{SERVER_MANAGER_URL}/api/v1/health",
        f"{_SERVER_MANAGER_FALLBACK}/api/v1/health",
        timeout=0.4,
    )
    return bool(isinstance(res, dict) and res.get("status") == "ok")


def is_agent_board_running() -> bool:
    res = http_json_with_fallback(
        "GET",
        f"{AGENT_BOARD_URL}/api/health",
        f"{_AGENT_BOARD_FALLBACK}/api/health",
        timeout=0.4,
    )
    return bool(isinstance(res, dict) and (res.get("status") == "ok" or res.get("ok") is True))


def is_model_manager_running() -> bool:
    res = http_json_with_fallback(
        "GET",
        f"{MODEL_MANAGER_URL}/api/v1/health",
        f"{_MODEL_MANAGER_FALLBACK}/api/v1/health",
        timeout=0.4,
    )
    return bool(isinstance(res, dict) and res.get("status") == "ok")


def publish_agent_board_event(
    *,
    subject: str,
    body: str,
    topic: str = "environment.plugin",
    channel_name: str = "announcements",
    priority: str = "normal",
) -> dict[str, Any]:
    if not is_agent_board_running():
        return {"published": False, "agent_board_online": False, "opted_out_ok": True}
    payload = {
        "sender_id": "roshi-environment-mcp",
        "scope": "channel",
        "channel_name": channel_name,
        "topic": topic,
        "priority": priority,
        "subject": subject,
        "body": body,
    }
    res = http_json_with_fallback(
        "POST",
        f"{AGENT_BOARD_URL}/api/messages",
        f"{_AGENT_BOARD_FALLBACK}/api/messages",
        payload=payload,
        timeout=1.0,
    )
    return {
        "published": bool(res),
        "agent_board_online": True,
        "url": AGENT_BOARD_URL,
        "local_hostname": "roshi.board.local",
    }


def register_with_server_manager(
    *,
    server_id: str = "roshi-environment-mcp",
    name: str = "Roshi's Environment MCP",
    blurb: str = "Unified Roshi MCP Marketplace, system tracker, and multi-host plugin installer.",
    local_hostname: str = "roshi.env.local",
    port: int | None = 8795,
    bind_host: str = "127.0.0.1",
    expected_exposure: str = "local_only",
    category: str = "mcp",
    avatar_preset: str = "mcp-bridge",
    health_url: str = "https://roshi.env.local/api/v1/health",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    alias = local_hostname[:-6] + ".localhost" if local_hostname.endswith(".local") else f"{local_hostname}.localhost"
    if not is_server_manager_running():
        return {
            "registered": False,
            "server_manager_online": False,
            "opted_out_ok": True,
            "local_hostname": local_hostname,
            "localhost_alias": alias,
            "recommendation": (
                "Optional: install/start roshi-server-manager-mcp for centralized server/port management, "
                f"{local_hostname} hostname routing, traffic monitoring, and Keisaku security alerts."
            ),
        }

    import sys
    from .config import PLUGIN_ROOT
    from .process_identity import (
        compact_launcher_env,
        ensure_branded_launcher,
        prefer_windowless_python,
    )

    venv_dir = Path.home() / ".cache" / "roshi-environment-mcp" / "venv"
    logo_png = PLUGIN_ROOT / "assets" / "logo.png"
    exe, _extra_env = ensure_branded_launcher(
        plugin_id=server_id,
        display_name=name,
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
    )
    exe = prefer_windowless_python(exe, venv_dir)
    cmd_str = str(exe if exe.exists() else prefer_windowless_python(Path(sys.executable), venv_dir))
    launch_env = compact_launcher_env(PLUGIN_ROOT, venv_dir)

    payload: dict[str, Any] = {
        "server_id": server_id,
        "name": name,
        "blurb": blurb,
        "local_hostname": local_hostname,
        "port": port,
        "bind_host": bind_host,
        "expected_exposure": expected_exposure,
        "category": category,
        "avatar_kind": "preset",
        "avatar_value": avatar_preset,
        "health_url": health_url,
        "command": cmd_str,
        "args": ["run_cli.py", "daemon-run", "--host", bind_host, "--port", str(port or 8795)],
        "cwd": str(PLUGIN_ROOT),
        "env": launch_env,
        "tags": list(tags or ["roshi-mcp", "marketplace", "twin", "core-boot"]),
        "managed": True,
        "auto_start": True,
        "auto_restart": True,
        "allow_port_conflict": True,
    }
    res = http_json_with_fallback(
        "POST",
        f"{SERVER_MANAGER_URL}/api/v1/servers",
        f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers",
        payload=payload,
        timeout=1.2,
    )
    return {
        "registered": bool(res and res.get("status") == "ok"),
        "server_manager_online": True,
        "server_manager_url": SERVER_MANAGER_URL,
        "local_hostname": local_hostname,
        "localhost_alias": alias,
        "branded_command": cmd_str,
    }


CORE_BOOT_QUARTET: tuple[dict[str, Any], ...] = (
    {
        "server_id": "roshi-environment-mcp",
        "name": "Roshi's Environment MCP",
        "blurb": "Unified Roshi MCP Marketplace, system tracker, Boss of the Model Work Day, and multi-host plugin installer.",
        "local_hostname": "roshi.env.local",
        "port": 8795,
        "health_url": "https://roshi.env.local/api/v1/health",
        "args": ["run_cli.py", "daemon-run", "--host", "127.0.0.1", "--port", "8795"],
        "category": "mcp",
        "avatar_preset": "mcp-bridge",
    },
    {
        "server_id": "roshi-model-manager-mcp",
        "name": "Roshi's Model Manager MCP",
        "blurb": "Universal local AI model manager, weight deduplicator, and GPU VRAM lease orchestrator.",
        "local_hostname": "roshi.models.local",
        "port": 8780,
        "health_url": "https://roshi.models.local/api/v1/health",
        "args": ["-m", "model_manager_mcp.daemon"],
        "category": "ai",
        "avatar_preset": "ai-shrine",
    },
    {
        "server_id": "roshi-agent-board-mcp",
        "name": "Roshi's Agent Board MCP",
        "blurb": "100% local cross-project, cross-AI real-time message board and orchestration bus.",
        "local_hostname": "roshi.board.local",
        "port": 8785,
        "health_url": "https://roshi.board.local/api/health",
        "args": ["run_cli.py", "daemon-run"],
        "category": "mcp",
        "avatar_preset": "mcp-bridge",
    },
)


def ensure_core_boot_quartet_autostart(plugins_dir: Path | None = None) -> dict[str, Any]:
    """Self-healing check run on startup & install: ensure every installed Core Boot Quartet MCP has a
    branded launcher and is registered in Roshi's Server Manager with managed=True, auto_start=True, auto_restart=True.
    """
    from .process_identity import (
        compact_launcher_env,
        ensure_branded_launcher,
        prefer_windowless_python,
    )

    if not is_server_manager_running():
        return {"ok": False, "server_manager_online": False, "checked": []}

    pdir = (plugins_dir or (Path.home() / ".gemini" / "config" / "plugins")).resolve()
    checked: list[dict[str, Any]] = []
    for spec in CORE_BOOT_QUARTET:
        sid = spec["server_id"]
        inst_dir = pdir / sid
        if not inst_dir.exists():
            continue
        venv_dir = Path.home() / ".cache" / sid / "venv"
        logo_png = inst_dir / "assets" / "logo.png"
        version = "0.1.0"
        pjson = inst_dir / "plugin.json"
        if pjson.exists():
            try:
                version = str(json.loads(pjson.read_text(encoding="utf-8")).get("version") or version)
            except Exception:
                pass
        exe, _extra_env = ensure_branded_launcher(
            plugin_id=sid,
            display_name=spec["name"],
            venv_dir=venv_dir,
            logo_png_path=logo_png if logo_png.exists() else None,
            version=version,
        )
        exe = prefer_windowless_python(exe, venv_dir)
        launch_env = compact_launcher_env(inst_dir, venv_dir)
        payload = {
            "server_id": sid,
            "name": spec["name"],
            "blurb": spec["blurb"],
            "local_hostname": spec["local_hostname"],
            "port": spec["port"],
            "bind_host": "127.0.0.1",
            "expected_exposure": "local_only",
            "category": spec["category"],
            "avatar_kind": "preset",
            "avatar_value": spec["avatar_preset"],
            "health_url": spec["health_url"],
            "command": str(exe),
            "args": list(spec["args"]),
            "cwd": str(inst_dir),
            "env": launch_env,
            "tags": ["roshi-mcp", "twin", "core-boot"],
            "managed": True,
            "auto_start": True,
            "auto_restart": True,
            "allow_port_conflict": True,
        }
        res = http_json_with_fallback(
            "POST",
            f"{SERVER_MANAGER_URL}/api/v1/servers",
            f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers",
            payload=payload,
            timeout=1.2,
        )
        checked.append(
            {
                "server_id": sid,
                "auto_start": True,
                "registered": bool(res and res.get("status") == "ok"),
                "launcher": str(exe),
            }
        )
    return {"ok": True, "server_manager_online": True, "checked": checked}


def register_async(**kwargs: Any) -> None:
    def _worker() -> None:
        register_with_server_manager(**kwargs)
        try:
            ensure_core_boot_quartet_autostart()
        except Exception:
            pass

    threading.Thread(
        target=_worker,
        daemon=True,
        name="roshi-env-reg",
    ).start()


def is_sibling_installed(plugin_name: str, plugins_dir: Path | None = None) -> bool:
    base = plugins_dir or (Path.home() / ".gemini" / "config" / "plugins")
    return (base / plugin_name).exists()
