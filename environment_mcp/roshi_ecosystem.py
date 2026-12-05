"""Zero-dependency Roshi / TWiN ecosystem discovery & sibling MCP integration.

Behavior:
  - Automatically detects if `roshi-server-manager-mcp` (http://127.0.0.1:8790) is running and
    self-registers `roshi-environment-mcp` on `roshi.env.local` (port 8795).
  - Publishes plugin install/reinstall/update/uninstall events to `roshi-agent-board-mcp`
    (http://127.0.0.1:8785) when running.
  - Degrades cleanly with zero errors if optional siblings are not installed or offline.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.request
from pathlib import Path
from typing import Any

SERVER_MANAGER_URL = os.environ.get("ROSHI_SERVER_MANAGER_URL", "http://127.0.0.1:8790").rstrip("/")
MODEL_MANAGER_URL = os.environ.get("ROSHI_MODEL_MANAGER_URL", "http://127.0.0.1:8780").rstrip("/")
SPEECH_DAEMON_URL = os.environ.get("ROSHI_SPEECH_DAEMON_URL", "http://127.0.0.1:8765").rstrip("/")
AGENT_BOARD_URL = os.environ.get("ROSHI_AGENT_BOARD_URL", "http://127.0.0.1:8785").rstrip("/")
ENVIRONMENT_URL = os.environ.get("ROSHI_ENVIRONMENT_URL", "http://127.0.0.1:8795").rstrip("/")

_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CANONICAL_HOSTNAMES: dict[str, str] = {
    "roshi-environment-mcp": "roshi.env.local",
    "roshi-server-manager-mcp": "roshi.servers.local",
    "roshi-model-manager-mcp": "roshi.models.local",
    "roshi-agent-board-mcp": "roshi.board.local",
    "roshi-speech-mcp": "roshi.speech.local",
    "roshi-recorder-mcp": "roshi.recorder.local",
    "roshi-signal-mcp": "roshi.signal.local",
    "roshi-google-chat-mcp": "roshi.chat.local",
    "roshi-google-messages-mcp": "roshi.messages.local",
    "roshi-transcription-mcp": "roshi.transcription.local",
}


def _http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 0.6,
) -> dict[str, Any] | None:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _LOCAL_OPENER.open(req, timeout=timeout) as resp:
            if 200 <= resp.status < 300:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                if not raw:
                    return {"status": "ok"}
                return json.loads(raw)
    except Exception:
        return None
    return None


def probe_daemon(port: int | None, health_path: str = "/api/v1/health", host: str = "127.0.0.1") -> dict[str, Any]:
    """Probe a localhost daemon health endpoint quickly without hanging."""
    if not port:
        return {"online": False, "url": "", "health_url": ""}
    path = health_path if health_path.startswith("/") else f"/{health_path}"
    base = f"http://{host}:{port}"
    url = f"{base}{path}"
    res = _http_json("GET", url, timeout=0.35)
    if res is not None:
        return {"online": True, "url": base, "health_url": url, "response": res}
    # Fallback probe on /health or /api/health
    for fallback in ("/api/v1/health", "/api/health", "/health"):
        if fallback == path:
            continue
        fb_url = f"{base}{fallback}"
        fb_res = _http_json("GET", fb_url, timeout=0.25)
        if fb_res is not None:
            return {"online": True, "url": base, "health_url": fb_url, "response": fb_res}
    return {"online": False, "url": base, "health_url": url}


def is_server_manager_running() -> bool:
    res = _http_json("GET", f"{SERVER_MANAGER_URL}/api/v1/health", timeout=0.4)
    return bool(isinstance(res, dict) and res.get("status") == "ok")


def is_agent_board_running() -> bool:
    res = _http_json("GET", f"{AGENT_BOARD_URL}/api/health", timeout=0.4)
    return bool(isinstance(res, dict) and (res.get("status") == "ok" or res.get("ok") is True))


def is_model_manager_running() -> bool:
    res = _http_json("GET", f"{MODEL_MANAGER_URL}/api/v1/health", timeout=0.4)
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
    res = _http_json(
        "POST",
        f"{AGENT_BOARD_URL}/api/messages",
        payload={
            "sender_id": "roshi-environment-mcp",
            "scope": "channel",
            "channel_name": channel_name,
            "topic": topic,
            "priority": priority,
            "subject": subject,
            "body": body,
        },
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
    category: str = "mcp",
    avatar_preset: str = "mcp-bridge",
    health_url: str = "http://127.0.0.1:8795/api/v1/health",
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

    payload: dict[str, Any] = {
        "server_id": server_id,
        "name": name,
        "blurb": blurb,
        "local_hostname": local_hostname,
        "port": port,
        "bind_host": bind_host,
        "expected_exposure": "local_only",
        "category": category,
        "avatar_kind": "preset",
        "avatar_value": avatar_preset,
        "health_url": health_url,
        "tags": list(tags or ["roshi-mcp", "marketplace", "twin"]),
        "managed": False,
        "allow_port_conflict": True,
    }
    res = _http_json("POST", f"{SERVER_MANAGER_URL}/api/v1/servers", payload=payload, timeout=1.2)
    return {
        "registered": bool(res and res.get("status") == "ok"),
        "server_manager_online": True,
        "server_manager_url": SERVER_MANAGER_URL,
        "local_hostname": local_hostname,
        "localhost_alias": alias,
    }


def register_async(**kwargs: Any) -> None:
    threading.Thread(
        target=lambda: register_with_server_manager(**kwargs),
        daemon=True,
        name="roshi-env-reg",
    ).start()


def is_sibling_installed(plugin_name: str, plugins_dir: Path | None = None) -> bool:
    base = plugins_dir or (Path.home() / ".gemini" / "config" / "plugins")
    return (base / plugin_name).exists()
