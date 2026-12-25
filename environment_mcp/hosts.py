"""Cross-AI host detection & safe MCP registration manager.

Supports first-class integration with:
- Antigravity (~/.gemini/config/plugins/<id>/ auto-discovery; NEVER mutates ~/.gemini/config/config.json)
- Hermes Agent (~/.hermes/config.yaml or ~/.hermes/mcp_servers.yaml)
- OpenAI Codex (~/.codex/config.toml [mcp_servers.<short_id>])
- Claude Code (~/.claude.json mcpServers)
- OpenClaw (~/.openclaw/mcp.json)
- Cursor (~/.cursor/mcp.json)
- VS Code / GitHub Copilot (User/mcp.json)
- Generic MCP / CLI / HTTP snippets
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from .config import default_antigravity_plugins_dir

SUPPORTED_HOSTS = (
    "antigravity",
    "hermes",
    "codex",
    "claude_code",
    "openclaw",
    "cursor",
    "vscode",
)


def _norm_path(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/")


def _is_windows_store_stub(path_str: str) -> bool:
    norm = path_str.replace("\\", "/").lower()
    return "/microsoft/windowsapps/" in norm


def resolve_base_python() -> str:
    """Resolve a real, verified base Python 3.10+ interpreter on this host.

    Avoids nested ~/.cache/roshi-*/venv launchers and Windows Store alias stubs
    so freshly installed MCP configs and venv builds work reliably on Windows,
    macOS, and Linux even when bare `python` is missing from GUI PATH.
    """
    candidates: list[str] = []
    base_exe = getattr(sys, "_base_executable", "") or getattr(sys, "base_executable", "")
    if base_exe:
        candidates.append(base_exe)
    base_prefix = getattr(sys, "base_prefix", "")
    if base_prefix:
        bp = Path(base_prefix)
        if sys.platform == "win32":
            candidates.append(str(bp / "python.exe"))
        else:
            candidates.extend([str(bp / "bin" / "python3"), str(bp / "bin" / "python")])
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    if sys.executable:
        candidates.append(sys.executable)

    seen: set[str] = set()
    for raw in candidates:
        if not raw:
            continue
        p = Path(raw)
        key = str(p).lower()
        if key in seen:
            continue
        seen.add(key)
        if _is_windows_store_stub(str(p)):
            continue
        norm_lower = str(p).replace("\\", "/").lower()
        # Avoid nesting new venvs inside a cached Roshi MCP venv when a base interpreter exists
        if "/.cache/roshi-" in norm_lower and raw != sys.executable:
            continue
        if p.exists() and p.is_file():
            return _norm_path(p)

    return _norm_path(Path(sys.executable)) if sys.executable else ("python" if sys.platform == "win32" else "python3")


def _vscode_user_dir() -> Path:
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "Code" / "User"
        return Path.home() / "AppData" / "Roaming" / "Code" / "User"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Code" / "User"
    return Path.home() / ".config" / "Code" / "User"


def get_host_paths(
    *,
    home_dir: Path | None = None,
    antigravity_plugins_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Return canonical config/plugin paths for every supported AI host."""
    home = (home_dir or Path.home()).resolve()
    ag_plugins = (
        antigravity_plugins_dir.resolve()
        if antigravity_plugins_dir is not None
        else (home / ".gemini" / "config" / "plugins" if home_dir else default_antigravity_plugins_dir())
    )
    ag_config = ag_plugins.parent / "config.json"
    vscode_dir = (home / ".config" / "Code" / "User") if home_dir else _vscode_user_dir()

    hermes_dir = home / ".hermes"
    hermes_cfg = hermes_dir / "config.yaml"
    if not hermes_cfg.exists() and (hermes_dir / "mcp_servers.yaml").exists():
        hermes_cfg = hermes_dir / "mcp_servers.yaml"

    return {
        "antigravity": {
            "id": "antigravity",
            "name": "Antigravity",
            "kind": "plugin_dir",
            "plugins_dir": ag_plugins,
            "config_file": ag_config,
            "detected": ag_plugins.parent.exists() or ag_plugins.exists(),
        },
        "hermes": {
            "id": "hermes",
            "name": "Hermes Agent",
            "kind": "yaml",
            "root_dir": hermes_dir,
            "config_file": hermes_cfg,
            "detected": hermes_dir.exists() or shutil.which("hermes") is not None,
        },
        "codex": {
            "id": "codex",
            "name": "OpenAI Codex",
            "kind": "toml",
            "root_dir": home / ".codex",
            "config_file": home / ".codex" / "config.toml",
            "detected": (home / ".codex").exists() or shutil.which("codex") is not None,
        },
        "claude_code": {
            "id": "claude_code",
            "name": "Claude Code",
            "kind": "json_mcp_servers",
            "root_dir": home / ".claude",
            "config_file": home / ".claude.json",
            "detected": (home / ".claude").exists()
            or (home / ".claude.json").exists()
            or shutil.which("claude") is not None,
        },
        "openclaw": {
            "id": "openclaw",
            "name": "OpenClaw",
            "kind": "json_mcp_servers",
            "root_dir": home / ".openclaw",
            "config_file": home / ".openclaw" / "mcp.json",
            "detected": (home / ".openclaw").exists() or shutil.which("openclaw") is not None,
        },
        "cursor": {
            "id": "cursor",
            "name": "Cursor",
            "kind": "json_mcp_servers",
            "root_dir": home / ".cursor",
            "config_file": home / ".cursor" / "mcp.json",
            "detected": (home / ".cursor").exists(),
        },
        "vscode": {
            "id": "vscode",
            "name": "VS Code / GitHub Copilot",
            "kind": "json_servers",
            "root_dir": vscode_dir,
            "config_file": vscode_dir / "mcp.json",
            "detected": vscode_dir.exists() or shutil.which("code") is not None,
        },
    }


def _backup_file(path: Path, backups_dir: Path | None) -> str:
    if not backups_dir or not path.exists():
        return ""
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", path.name)
    dst = backups_dir / f"{safe_name}.{ts}.bak"
    shutil.copy2(path, dst)
    return str(dst)


def _read_antigravity_disabled_map(config_file: Path) -> dict[str, bool]:
    """Read-only check of disabled state in ~/.gemini/config/config.json (never writes)."""
    if not config_file.exists():
        return {}
    try:
        data = json.loads(config_file.read_text(encoding="utf-8"))
        plugins = data.get("plugins") if isinstance(data, dict) else {}
        if not isinstance(plugins, dict):
            return {}
        out: dict[str, bool] = {}
        for k, v in plugins.items():
            if isinstance(v, dict):
                out[k] = bool(v.get("disabled", False))
        return out
    except Exception:
        return {}


def _extract_codex_mcp_servers(toml_path: Path) -> dict[str, dict[str, Any]]:
    """Parse [mcp_servers.<name>] sections from ~/.codex/config.toml safely without external deps."""
    if not toml_path.exists():
        return {}
    text = toml_path.read_text(encoding="utf-8", errors="replace")
    servers: dict[str, dict[str, Any]] = {}
    current: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m_sec = re.match(r"^\[mcp_servers\.([A-Za-z0-9_.\-\"']+)\]\s*$", line)
        if m_sec:
            key = m_sec.group(1).strip("\"'")
            # Ignore nested sub-tables like mcp_servers.foo.env
            if "." not in key:
                current = key
                servers[current] = {}
            else:
                current = None
            continue
        if line.startswith("["):
            current = None
            continue
        if current is not None and "=" in line:
            k, v = line.split("=", 1)
            servers[current][k.strip()] = v.strip()
    return servers


def _extract_hermes_mcp_servers(yaml_path: Path) -> dict[str, dict[str, Any]]:
    """Parse top-level `mcp_servers:` keys from Hermes YAML config without requiring PyYAML."""
    if not yaml_path.exists():
        return {}
    text = yaml_path.read_text(encoding="utf-8", errors="replace")
    servers: dict[str, dict[str, Any]] = {}
    in_mcp = False
    current_key: str | None = None
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent == 0:
            if stripped.startswith("mcp_servers:"):
                in_mcp = True
                current_key = None
            else:
                in_mcp = False
                current_key = None
            continue
        if not in_mcp:
            continue
        if indent == 2 and stripped.endswith(":"):
            current_key = stripped[:-1].strip().strip("\"'")
            servers[current_key] = {}
        elif indent >= 4 and current_key and ":" in stripped:
            k, v = stripped.split(":", 1)
            servers[current_key][k.strip()] = v.strip()
    return servers


def _extract_json_mcp_servers(json_path: Path, root_key: str = "mcpServers") -> dict[str, Any]:
    if not json_path.exists():
        return {}
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get(root_key), dict):
            return dict(data[root_key])
    except Exception:
        pass
    return {}


def inspect_host_registrations(
    *,
    home_dir: Path | None = None,
    antigravity_plugins_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Inspect all AI hosts on the system and return their detected Roshi MCP entries."""
    hosts = get_host_paths(home_dir=home_dir, antigravity_plugins_dir=antigravity_plugins_dir)
    out: dict[str, dict[str, Any]] = {}

    # Antigravity
    ag = hosts["antigravity"]
    ag_plugins_dir: Path = ag["plugins_dir"]
    ag_disabled = _read_antigravity_disabled_map(ag["config_file"])
    ag_entries: dict[str, dict[str, Any]] = {}
    if ag_plugins_dir.exists():
        for child in sorted(ag_plugins_dir.iterdir()):
            if not child.is_dir():
                continue
            pjson = child / "plugin.json"
            if not child.name.startswith("roshi-") and not pjson.exists():
                continue
            manifest: dict[str, Any] = {}
            if pjson.exists():
                try:
                    manifest = json.loads(pjson.read_text(encoding="utf-8"))
                except Exception:
                    manifest = {}
            pname = manifest.get("name") or child.name
            if not (child.name.startswith("roshi-") or str(pname).startswith("roshi-")):
                continue
            ag_entries[child.name] = {
                "dir_name": child.name,
                "name": pname,
                "display_name": manifest.get("displayName", pname),
                "version": manifest.get("version", ""),
                "path": str(child),
                "disabled": ag_disabled.get(child.name, bool(manifest.get("disabled", False))),
                "has_bootstrap": (child / "bootstrap_mcp.py").exists(),
                "has_mcp_config": (child / "mcp_config.json").exists(),
                "has_hooks": (child / "hooks.json").exists(),
                "skills": [
                    d.name
                    for d in (child / "skills").iterdir()
                    if d.is_dir() and (d / "SKILL.md").exists()
                ]
                if (child / "skills").exists()
                else [],
                "has_rules": (child / "rules" / "AGENTS.md").exists(),
                "manifest": manifest,
            }
    out["antigravity"] = {
        "id": "antigravity",
        "name": ag["name"],
        "detected": ag["detected"],
        "plugins_dir": str(ag_plugins_dir),
        "config_file": str(ag["config_file"]),
        "registered_plugins": ag_entries,
        "count": len(ag_entries),
    }

    # Codex
    codex = hosts["codex"]
    codex_servers = _extract_codex_mcp_servers(codex["config_file"])
    codex_roshi = {k: v for k, v in codex_servers.items() if k.startswith("roshi")}
    out["codex"] = {
        "id": "codex",
        "name": codex["name"],
        "detected": codex["detected"],
        "config_file": str(codex["config_file"]),
        "registered_plugins": codex_roshi,
        "count": len(codex_roshi),
    }

    # Hermes
    hermes = hosts["hermes"]
    hermes_servers = _extract_hermes_mcp_servers(hermes["config_file"])
    hermes_roshi = {k: v for k, v in hermes_servers.items() if k.startswith("roshi")}
    out["hermes"] = {
        "id": "hermes",
        "name": hermes["name"],
        "detected": hermes["detected"],
        "config_file": str(hermes["config_file"]),
        "registered_plugins": hermes_roshi,
        "count": len(hermes_roshi),
    }

    # JSON hosts: claude_code, openclaw, cursor, vscode
    for host_id, root_key in (
        ("claude_code", "mcpServers"),
        ("openclaw", "mcpServers"),
        ("cursor", "mcpServers"),
        ("vscode", "servers"),
    ):
        h = hosts[host_id]
        servers = _extract_json_mcp_servers(h["config_file"], root_key=root_key)
        roshi_only = {k: v for k, v in servers.items() if k.startswith("roshi")}
        out[host_id] = {
            "id": host_id,
            "name": h["name"],
            "detected": h["detected"],
            "config_file": str(h["config_file"]),
            "registered_plugins": roshi_only,
            "count": len(roshi_only),
        }

    return out


def _matches_plugin_key(key: str, plugin_id: str, short_id: str) -> bool:
    norm = key.lower().strip()
    candidates = {
        plugin_id.lower(),
        short_id.lower(),
        plugin_id.lower().replace("-", "_"),
        short_id.lower().replace("-", "_"),
    }
    return norm in candidates


def is_registered_in_host(host_info: dict[str, Any], plugin_id: str, short_id: str) -> bool:
    regs = host_info.get("registered_plugins", {})
    return any(_matches_plugin_key(k, plugin_id, short_id) for k in regs)


def register_in_codex(
    *,
    short_id: str,
    plugin_id: str,
    bootstrap_path: Path,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
    python_cmd: str | None = None,
) -> dict[str, Any]:
    """Safely add or update [mcp_servers.<short_id>] in ~/.codex/config.toml."""
    bootstrap_str = _norm_path(bootstrap_path)
    py_cmd = python_cmd or resolve_base_python()
    block = (
        f"[mcp_servers.{short_id}]\n"
        f'command = "{py_cmd}"\n'
        f'args = ["{bootstrap_str}"]\n'
        "startup_timeout_sec = 30\n"
    )
    if dry_run:
        return {
            "host": "codex",
            "action": "register",
            "dry_run": True,
            "config_file": str(config_file),
            "preview": block,
        }

    config_file.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup_file(config_file, backups_dir)
    existing = config_file.read_text(encoding="utf-8", errors="replace") if config_file.exists() else ""

    # Remove existing matching blocks for short_id or plugin_id before appending updated block
    cleaned = _remove_toml_mcp_section(existing, {short_id, plugin_id})
    sep = "\n\n" if cleaned and not cleaned.endswith("\n\n") else ("\n" if cleaned and not cleaned.endswith("\n") else "")
    new_text = cleaned + sep + block
    tmp = config_file.with_suffix(".toml.tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": "codex",
        "action": "register",
        "status": "ok",
        "config_file": str(config_file),
        "backup": backup,
        "server_key": short_id,
    }


def unregister_from_codex(
    *,
    short_id: str,
    plugin_id: str,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not config_file.exists():
        return {"host": "codex", "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    existing = config_file.read_text(encoding="utf-8", errors="replace")
    cleaned = _remove_toml_mcp_section(existing, {short_id, plugin_id})
    changed = cleaned != existing
    if dry_run:
        return {
            "host": "codex",
            "action": "unregister",
            "dry_run": True,
            "would_change": changed,
            "config_file": str(config_file),
        }
    if not changed:
        return {"host": "codex", "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    backup = _backup_file(config_file, backups_dir)
    tmp = config_file.with_suffix(".toml.tmp")
    tmp.write_text(cleaned, encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": "codex",
        "action": "unregister",
        "status": "ok",
        "config_file": str(config_file),
        "backup": backup,
    }


def _remove_toml_mcp_section(text: str, keys: set[str]) -> str:
    lower_keys = {k.lower() for k in keys}
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    for line in lines:
        stripped = line.strip()
        m = re.match(r"^\[mcp_servers\.([A-Za-z0-9_.\-\"']+)\]\s*$", stripped)
        if m:
            sec_key = m.group(1).strip("\"'").split(".")[0].lower()
            if sec_key in lower_keys:
                skipping = True
                continue
            skipping = False
        elif stripped.startswith("["):
            skipping = False
        if not skipping:
            out.append(line)
    return "".join(out).rstrip() + ("\n" if out else "")


def register_in_hermes(
    *,
    short_id: str,
    plugin_id: str,
    bootstrap_path: Path,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
    python_cmd: str | None = None,
) -> dict[str, Any]:
    """Safely add or update an entry under `mcp_servers:` in Hermes YAML."""
    bootstrap_str = _norm_path(bootstrap_path)
    py_cmd = python_cmd or resolve_base_python()
    entry_lines = (
        f"  {short_id}:\n"
        f'    command: "{py_cmd}"\n'
        f'    args: ["{bootstrap_str}"]\n'
    )
    if dry_run:
        return {
            "host": "hermes",
            "action": "register",
            "dry_run": True,
            "config_file": str(config_file),
            "preview": f"mcp_servers:\n{entry_lines}",
        }

    config_file.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup_file(config_file, backups_dir)
    existing = config_file.read_text(encoding="utf-8", errors="replace") if config_file.exists() else ""
    cleaned = _remove_hermes_yaml_entry(existing, {short_id, plugin_id})

    if re.search(r"^mcp_servers:\s*$", cleaned, flags=re.MULTILINE):
        new_text = re.sub(
            r"(^mcp_servers:\s*\n?)",
            lambda m: m.group(1).rstrip("\n") + "\n" + entry_lines,
            cleaned,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        sep = "\n" if cleaned and not cleaned.endswith("\n") else ""
        new_text = cleaned + sep + "mcp_servers:\n" + entry_lines

    tmp = config_file.with_suffix(".yaml.tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": "hermes",
        "action": "register",
        "status": "ok",
        "config_file": str(config_file),
        "backup": backup,
        "server_key": short_id,
    }


def unregister_from_hermes(
    *,
    short_id: str,
    plugin_id: str,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not config_file.exists():
        return {"host": "hermes", "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    existing = config_file.read_text(encoding="utf-8", errors="replace")
    cleaned = _remove_hermes_yaml_entry(existing, {short_id, plugin_id})
    changed = cleaned != existing
    if dry_run:
        return {
            "host": "hermes",
            "action": "unregister",
            "dry_run": True,
            "would_change": changed,
            "config_file": str(config_file),
        }
    if not changed:
        return {"host": "hermes", "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    backup = _backup_file(config_file, backups_dir)
    tmp = config_file.with_suffix(".yaml.tmp")
    tmp.write_text(cleaned, encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": "hermes",
        "action": "unregister",
        "status": "ok",
        "config_file": str(config_file),
        "backup": backup,
    }


def _remove_hermes_yaml_entry(text: str, keys: set[str]) -> str:
    lower_keys = {k.lower() for k in keys}
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    in_mcp = False
    skipping = False
    for line in lines:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if stripped and not stripped.startswith("#"):
            if indent == 0:
                in_mcp = stripped.startswith("mcp_servers:")
                skipping = False
            elif in_mcp and indent == 2 and stripped.endswith(":"):
                key = stripped[:-1].strip().strip("\"'").lower()
                skipping = key in lower_keys
        if not skipping:
            out.append(line)
    return "".join(out)


def register_in_json_host(
    *,
    host_id: str,
    root_key: str,
    short_id: str,
    plugin_id: str,
    bootstrap_path: Path,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
    python_cmd: str | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "command": python_cmd or resolve_base_python(),
        "args": [_norm_path(bootstrap_path)],
    }
    if host_id == "vscode":
        entry["type"] = "stdio"
    if dry_run:
        return {
            "host": host_id,
            "action": "register",
            "dry_run": True,
            "config_file": str(config_file),
            "preview": {root_key: {short_id: entry}},
        }

    config_file.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup_file(config_file, backups_dir)
    data: dict[str, Any] = {}
    if config_file.exists():
        try:
            loaded = json.loads(config_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    servers = data.setdefault(root_key, {})
    if not isinstance(servers, dict):
        servers = {}
        data[root_key] = servers
    # Clean legacy alias if present
    if plugin_id in servers and plugin_id != short_id:
        servers.pop(plugin_id, None)
    servers[short_id] = entry

    tmp = config_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": host_id,
        "action": "register",
        "status": "ok",
        "config_file": str(config_file),
        "backup": backup,
        "server_key": short_id,
    }


def unregister_from_json_host(
    *,
    host_id: str,
    root_key: str,
    short_id: str,
    plugin_id: str,
    config_file: Path,
    backups_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not config_file.exists():
        return {"host": host_id, "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    try:
        data = json.loads(config_file.read_text(encoding="utf-8"))
    except Exception:
        return {"host": host_id, "action": "unregister", "status": "error", "error": "Invalid JSON"}
    servers = data.get(root_key) if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return {"host": host_id, "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    keys_to_drop = [k for k in list(servers.keys()) if _matches_plugin_key(k, plugin_id, short_id)]
    if dry_run:
        return {
            "host": host_id,
            "action": "unregister",
            "dry_run": True,
            "would_remove": keys_to_drop,
            "config_file": str(config_file),
        }
    if not keys_to_drop:
        return {"host": host_id, "action": "unregister", "status": "not_present", "config_file": str(config_file)}
    backup = _backup_file(config_file, backups_dir)
    for k in keys_to_drop:
        servers.pop(k, None)
    tmp = config_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(config_file)
    return {
        "host": host_id,
        "action": "unregister",
        "status": "ok",
        "removed": keys_to_drop,
        "config_file": str(config_file),
        "backup": backup,
    }


def generate_connect_snippets(
    *,
    plugin_root: Path,
    daemon_host: str = "127.0.0.1",
    daemon_port: int = 8795,
) -> dict[str, Any]:
    """Generate first-class connect snippets for Antigravity, Hermes, Codex, Claude Code, OpenClaw, VS Code, CLI & REST."""
    bootstrap = _norm_path(plugin_root / "bootstrap_mcp.py")
    run_cli = _norm_path(plugin_root / "run_cli.py")
    _ = (daemon_host, daemon_port)
    base_url = "https://roshi.env.local"

    return {
        "dashboard_url": f"{base_url}/",
        "api_base_url": f"{base_url}/api/v1",
        "local_hostname": "roshi.env.local",
        "localhost_alias": "roshi.env.localhost",
        "clients": {
            "antigravity": {
                "install_dir": str(default_antigravity_plugins_dir() / "roshi-environment-mcp"),
                "setup_windows": f'powershell -ExecutionPolicy Bypass -File "{plugin_root / "setup.ps1"}" -InstallPlugin -StartDaemon',
                "setup_unix": f'bash "{plugin_root / "setup.sh"}" --install-plugin --start-daemon',
            },
            "hermes": {
                "config_file": str(Path.home() / ".hermes" / "config.yaml"),
                "yaml": (
                    "mcp_servers:\n"
                    "  roshi-environment:\n"
                    '    command: "python"\n'
                    f'    args: ["{bootstrap}"]\n'
                ),
            },
            "codex": {
                "config_file": str(Path.home() / ".codex" / "config.toml"),
                "toml": (
                    "[mcp_servers.roshi-environment]\n"
                    'command = "python"\n'
                    f'args = ["{bootstrap}"]\n'
                    "startup_timeout_sec = 30\n"
                ),
            },
            "claude_code": {
                "cli": f'claude mcp add --scope user roshi-environment -- python "{bootstrap}"',
                "mcp_json": json.dumps(
                    {"mcpServers": {"roshi-environment": {"command": "python", "args": [bootstrap]}}},
                    indent=2,
                ),
            },
            "openclaw": {
                "config_file": str(Path.home() / ".openclaw" / "mcp.json"),
                "mcp_json": json.dumps(
                    {"mcpServers": {"roshi-environment": {"command": "python", "args": [bootstrap]}}},
                    indent=2,
                ),
            },
            "vscode_copilot": {
                "mcp_json": json.dumps(
                    {
                        "servers": {
                            "roshi-environment": {
                                "type": "stdio",
                                "command": "python",
                                "args": [bootstrap],
                            }
                        }
                    },
                    indent=2,
                ),
            },
            "harvey_byomcp": {
                "transport": "streamable_http",
                "endpoint": f"{base_url}/mcp",
                "opt_in": "Set mcp_http_enabled=true in config.json or ROSHI_ENVIRONMENT_MCP_HTTP=1",
                "auth": "Bearer token required for non-loopback / remote gateway (Authorization: Bearer <token>) or OAuth 2.0",
                "json": json.dumps(
                    {
                        "mcpServers": {
                            "roshi-environment": {
                                "type": "http",
                                "url": f"{base_url}/mcp",
                                "headers": {"Authorization": "Bearer ${ROSHI_ENVIRONMENT_DAEMON_TOKEN}"},
                            }
                        }
                    },
                    indent=2,
                ),
            },
            "cli_and_rest": {
                "cli_list": f'python "{run_cli}" list',
                "cli_install": f'python "{run_cli}" install roshi-agent-board-mcp --hosts antigravity,codex,hermes',
                "cli_update_all": f'python "{run_cli}" update --all',
                "curl_marketplace": f"curl -sS {base_url}/api/v1/marketplace",
                "curl_install": (
                    f'curl -sS -X POST {base_url}/api/v1/plugins/roshi-agent-board-mcp/install '
                    '-H "Content-Type: application/json" -d \'{"hosts":["antigravity"]}\''
                ),
            },
        },
    }


def export_unified_marketplace_manifests(
    plugins: list[dict[str, Any]],
    export_dir: Path,
) -> dict[str, Any]:
    """Export unified Claude Code marketplace.json and Roshi catalog.json from current catalog."""
    export_dir.mkdir(parents=True, exist_ok=True)
    claude_dir = export_dir / ".claude-plugin"
    claude_dir.mkdir(parents=True, exist_ok=True)

    claude_marketplace = {
        "name": "roshi-ecosystem-marketplace",
        "owner": {
            "name": "RIAEvangelist (Roshi)",
            "url": "https://github.com/RIAEvangelist",
        },
        "metadata": {
            "description": "Unified Roshi & TWiN local-first MCP plugin marketplace.",
            "generated_by": "roshi-environment-mcp",
            "plugin_count": len(plugins),
        },
        "plugins": [
            {
                "name": p["id"],
                "description": p.get("tagline") or p.get("description", ""),
                "version": p.get("catalog_version") or p.get("version") or "0.1.0",
                "source": p.get("local_repo_path") or p.get("repository", ""),
                "homepage": p.get("homepage", ""),
                "repository": p.get("repository", ""),
            }
            for p in plugins
            if p.get("status") != "legacy"
        ],
    }

    claude_path = claude_dir / "marketplace.json"
    claude_path.write_text(json.dumps(claude_marketplace, indent=2) + "\n", encoding="utf-8")

    catalog_export_path = export_dir / "catalog.json"
    catalog_export_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "registry_id": "roshi-unified-export",
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "plugins": plugins,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "status": "ok",
        "export_dir": str(export_dir),
        "claude_marketplace_json": str(claude_path),
        "catalog_json": str(catalog_export_path),
        "plugin_count": len(plugins),
    }
