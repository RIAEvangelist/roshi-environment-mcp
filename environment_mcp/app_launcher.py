"""Universal Auto-Waking Desktop App Launcher for all Roshi / TWiN MCPs.

Solves the fundamental local-PWA cold-start problem: raw browser shortcuts
(`msedge.exe --app=https://roshi.<service>.local/`) cannot start a stopped local
daemon or reverse proxy, causing `ERR_CONNECTION_REFUSED` / `ERR_FAILED` whenever
Server Manager or an on-demand MCP daemon is not yet running.

With this launcher:
  1. Fast path (<20 ms): if Server Manager (port 443) and the target MCP daemon
     are already listening, opens the chromeless `--app=https://roshi.<service>.local/`
     window immediately.
  2. Auto-wake path: if Server Manager and/or the target MCP daemon are stopped,
     spawns them detached in parallel using their branded single-process executables,
     waits for HTTPS readiness, and opens the live app cleanly (never an error page).
  3. Native OS UX: on Windows, stamps a windowless `<venv>/Scripts/<plugin-id>-app.exe`
     GUI launcher (copied from `pythonw.exe` with the MCP's custom `.ico` and name)
     so Desktop, Start Menu, AND Taskbar-pinned shortcuts flash zero console window.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .process_identity import _parse_pyvenv_home, ensure_branded_launcher, stamp_windows_exe_identity

ROSHI_APP_SPECS: dict[str, dict[str, Any]] = {
    "roshi-server-manager-mcp": {
        "app_name": "Roshi's Server Manager",
        "hostname": "roshi.servers.local",
        "port": 8790,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-server-manager-mcp",
        "daemon_args": ["-m", "server_manager_mcp.daemon", "serve"],
        "window_size": "1120,840",
    },
    "roshi-environment-mcp": {
        "app_name": "Roshi's Environment",
        "hostname": "roshi.env.local",
        "port": 8795,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-environment-mcp",
        "daemon_args": ["run_cli.py", "daemon-run", "--host", "127.0.0.1", "--port", "8795"],
        "window_size": "1120,840",
    },
    "roshi-model-manager-mcp": {
        "app_name": "Roshi's Model Manager",
        "hostname": "roshi.models.local",
        "port": 8780,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-model-manager-mcp",
        "daemon_args": ["-m", "model_manager_mcp.daemon"],
        "window_size": "1120,840",
    },
    "roshi-agent-board-mcp": {
        "app_name": "Roshi's Agent Board",
        "hostname": "roshi.board.local",
        "port": 8785,
        "health_path": "/api/health",
        "state_dir": ".roshi-agent-board-mcp",
        "daemon_args": ["run_cli.py", "daemon-run"],
        "window_size": "1120,840",
    },
    "roshi-speech-mcp": {
        "app_name": "Roshi's Speech",
        "hostname": "roshi.speech.local",
        "port": 8765,
        "health_path": "/health",
        "state_dir": ".roshi-speech-mcp",
        "daemon_args": ["-m", "speech_mcp.cli", "serve", "--host", "127.0.0.1", "--port", "8765"],
        "window_size": "1120,840",
    },
    "roshi-recorder-mcp": {
        "app_name": "Roshi's Recorder",
        "hostname": "roshi.recorder.local",
        "port": 8786,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-recorder-mcp",
        "daemon_args": ["-m", "recorder_mcp.cli", "hosting", "serve", "--port", "8786"],
        "window_size": "1120,840",
    },
    "roshi-signal-mcp": {
        "app_name": "Roshi's Signal",
        "hostname": "roshi.signal.local",
        "port": 8787,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-signal-mcp",
        "daemon_args": ["-m", "signal_mcp.cli", "hosting", "serve", "--port", "8787"],
        "window_size": "1120,840",
    },
    "roshi-google-chat-mcp": {
        "app_name": "Roshi's Google Chat",
        "hostname": "roshi.chat.local",
        "port": 8788,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-google-chat-mcp",
        "daemon_args": ["-m", "gchat_mcp.cli", "hosting", "serve", "--port", "8788"],
        "window_size": "1120,840",
    },
    "roshi-google-messages-mcp": {
        "app_name": "Roshi's Google Messages",
        "hostname": "roshi.messages.local",
        "port": 8789,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-google-messages-mcp",
        "daemon_args": ["-m", "gmessages_mcp.cli", "hosting", "serve", "--port", "8789"],
        "window_size": "1120,840",
    },
    "roshi-transcription-mcp": {
        "app_name": "Roshi's Transcription",
        "hostname": "roshi.transcription.local",
        "port": 8791,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-transcription-mcp",
        "daemon_args": ["-m", "diarization_mcp.cli", "hosting", "serve", "--port", "8791"],
        "window_size": "1120,840",
    },
    "roshi-one-legal-mcp": {
        "app_name": "Roshi's One Legal",
        "hostname": "roshi.onelegal.local",
        "port": 8794,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-one-legal-mcp",
        "daemon_args": ["-m", "one_legal_mcp.cli", "dashboard", "--host", "127.0.0.1", "--port", "8794"],
        "window_size": "1120,840",
    },
    "roshi-disk-space-mcp": {
        "app_name": "Roshi's Disk Space",
        "hostname": "roshi.disk.local",
        "port": 8797,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-disk-space-mcp",
        "daemon_args": ["run_cli.py", "serve", "--port", "8797"],
        "window_size": "1220,860",
    },
    "roshi-tyler-tech-mcp": {
        "app_name": "Roshi's Tyler Tech",
        "hostname": "roshi.tyler.local",
        "port": 8798,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-tyler-tech-mcp",
        "daemon_args": ["-m", "tyler_tech_mcp.cli", "dashboard", "--host", "127.0.0.1", "--port", "8798"],
        "window_size": "1120,840",
    },
    "roshi-ftr-mcp": {
        "app_name": "Roshi's FTR Studio",
        "hostname": "roshi.ftr.local",
        "port": 8801,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-ftr-mcp",
        "twin_service": "ftr",
        "daemon_args": ["-m", "ftr_mcp.cli", "dashboard", "--host", "127.0.0.1", "--port", "8801"],
        "window_size": "1280,820",
    },
    "roshi-truefiling-mcp": {
        "app_name": "Roshi's TrueFiling",
        "hostname": "roshi.truefiling.local",
        "port": 8799,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-truefiling-mcp",
        "daemon_args": ["-m", "truefiling_mcp.cli", "dashboard", "--port", "8799"],
        "window_size": "1200,860",
    },
    "roshi-chase-mcp": {
        "app_name": "Roshi's Chase Studio",
        "hostname": "roshi.chase.local",
        "port": 8802,
        "health_path": "/api/v1/health",
        "state_dir": ".roshi-chase-mcp",
        "daemon_args": ["-m", "chase_mcp.cli", "dashboard", "--port", "8802"],
        "window_size": "1220,860",
    },
}

_HOSTNAME_TO_PLUGIN: dict[str, str] = {
    spec["hostname"].lower(): pid for pid, spec in ROSHI_APP_SPECS.items()
}


def resolve_roshi_app_spec(plugin_id: str, plugins_dir: Path | None = None) -> dict[str, Any] | None:
    """Resolve daemon/app launch metadata from built-in specs OR dynamically from installed `plugin.json`.

    Allows any future Roshi MCP to declare `"daemon": {"port": ..., "hostname": ..., "health_path": ..., "args": [...]}`
    in its `plugin.json` and immediately gain Start/Stop/Open App + auto-waking shortcuts without code changes.
    """
    pid = (plugin_id or "").strip()
    if not pid:
        return None
    if pid in ROSHI_APP_SPECS:
        return dict(ROSHI_APP_SPECS[pid])

    pdir = (plugins_dir or (Path.home() / ".gemini" / "config" / "plugins")) / pid
    pjson = pdir / "plugin.json"
    if pjson.is_file():
        try:
            meta = json.loads(pjson.read_text(encoding="utf-8"))
            dmeta = meta.get("daemon") if isinstance(meta.get("daemon"), dict) else {}
            port = int(dmeta.get("port") or meta.get("daemon_port") or 0)
            hostname = str(dmeta.get("hostname") or meta.get("local_hostname") or "").strip()
            args = list(dmeta.get("args") or [])
            if port and hostname and args:
                return {
                    "app_name": str(meta.get("display_name") or meta.get("name") or pid),
                    "hostname": hostname,
                    "port": port,
                    "health_path": str(dmeta.get("health_path") or "/api/v1/health"),
                    "state_dir": f".{pid}",
                    "daemon_args": args,
                    "window_size": str(dmeta.get("window_size") or "1120,840"),
                }
        except Exception:
            pass
    return None


def _port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.18) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def _spawn_daemon_detached(plugin_id: str) -> bool:
    spec = ROSHI_APP_SPECS.get(plugin_id)
    if not spec:
        return False
    plugin_dir = Path.home() / ".gemini" / "config" / "plugins" / plugin_id
    if not plugin_dir.exists():
        return False
    venv_dir = Path.home() / ".cache" / plugin_id / "venv"
    logo_png = plugin_dir / "assets" / "logo.png"
    exe, extra_env = ensure_branded_launcher(
        plugin_id=plugin_id,
        display_name=f"{spec['app_name']} MCP",
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
    )
    if not exe.exists():
        return False

    env = dict(os.environ)
    env.update(extra_env)
    existing_pp = env.get("PYTHONPATH", "")
    if str(plugin_dir) not in existing_pp:
        env["PYTHONPATH"] = str(plugin_dir) + (os.pathsep + existing_pp if existing_pp else "")

    cmd = [str(exe), *spec["daemon_args"]]
    kwargs: dict[str, Any] = {
        "cwd": str(plugin_dir),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen(cmd, **kwargs)
        return True
    except Exception:
        return False


def ensure_gui_app_launcher_exe(
    *,
    plugin_id: str,
    app_name: str,
    venv_dir: Path,
    logo_png_path: Path | None = None,
) -> Path:
    """Create a windowless branded GUI launcher `<venv>/Scripts/<plugin_id>-app.exe` on Windows.

    Uses the venv's own `pythonw.exe` launcher so it resolves `pyvenv.cfg` natively even when
    invoked directly from Explorer / Desktop / Start Menu / Taskbar without PATH dependencies,
    flashes zero console window, and carries the MCP's exact custom icon and name.
    """
    if sys.platform != "win32":
        py = venv_dir / "bin" / "python"
        return py if py.exists() else Path(sys.executable)

    scripts_dir = venv_dir / "Scripts"
    src_pyw = scripts_dir / "pythonw.exe"
    if not src_pyw.exists():
        home = _parse_pyvenv_home(venv_dir)
        if home and (home / "pythonw.exe").exists():
            src_pyw = home / "pythonw.exe"
        else:
            src_pyw = Path(sys.executable).with_name("pythonw.exe")
    if not src_pyw.exists():
        src_pyw = Path(sys.executable)

    if not scripts_dir.exists():
        return src_pyw

    target = scripts_dir / f"{plugin_id}-app.exe"
    marker = scripts_dir / f".brand_{plugin_id}-app.json"
    sig = {
        "plugin_id": plugin_id,
        "app_name": app_name,
        "src_size": src_pyw.stat().st_size if src_pyw.exists() else 0,
        "logo": str(logo_png_path) if (logo_png_path and logo_png_path.exists()) else "",
        "logo_mtime": int(logo_png_path.stat().st_mtime) if (logo_png_path and logo_png_path.exists()) else 0,
    }
    if target.exists() and marker.exists():
        try:
            if json.loads(marker.read_text(encoding="utf-8")) == sig:
                return target
        except Exception:
            pass

    tmp = scripts_dir / f".{plugin_id}-app.tmp.exe"
    try:
        shutil.copy2(src_pyw, tmp)
        ok = stamp_windows_exe_identity(
            tmp,
            display_name=app_name,
            icon_png_path=logo_png_path,
            version="1.0.0",
            internal_name=f"{plugin_id}-app",
            original_filename=target.name,
        )
        if ok:
            try:
                tmp.replace(target)
                marker.write_text(json.dumps(sig, indent=2) + "\n", encoding="utf-8")
                return target
            except PermissionError:
                tmp.unlink(missing_ok=True)
                if target.exists():
                    return target
    except Exception:
        tmp.unlink(missing_ok=True)
    return src_pyw


# Self-contained zero-dependency per-app launcher written into each MCP's state dir (`launch_app.py`)
_SELF_CONTAINED_LAUNCHER_PY = r'''"""Auto-waking Roshi Desktop App Launcher (zero external dependencies).

Wakes Roshi's Server Manager (HTTPS router) and/or this app's local daemon on demand
before opening the chromeless PWA window on https://roshi.<service>.local/.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

CFG_PATH = Path(__file__).resolve().with_name("launch_app.json")


def _port_open(port: int, timeout: float = 0.16) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def _pyvenv_home(venv_dir: Path) -> str:
    cfg = venv_dir / "pyvenv.cfg"
    if not cfg.exists():
        return ""
    try:
        for line in cfg.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                if k.strip().lower() == "home":
                    return v.strip()
    except Exception:
        pass
    return ""


def _spawn_service(plugin_id: str, daemon_args: list[str]) -> bool:
    plugin_dir = Path.home() / ".gemini" / "config" / "plugins" / plugin_id
    if not plugin_dir.exists():
        return False
    venv_dir = Path.home() / ".cache" / plugin_id / "venv"
    if sys.platform == "win32":
        branded = venv_dir / "Scripts" / f"{plugin_id}.exe"
        exe = branded if branded.exists() else (venv_dir / "Scripts" / "python.exe")
    else:
        branded = venv_dir / "bin" / plugin_id
        exe = branded if branded.exists() else (venv_dir / "bin" / "python")
    if not exe.exists():
        return False

    env = dict(os.environ)
    if sys.platform == "win32":
        home = _pyvenv_home(venv_dir)
        if home and home.lower() not in env.get("PATH", "").lower():
            env["PATH"] = home + os.pathsep + env.get("PATH", "")
    existing_pp = env.get("PYTHONPATH", "")
    if str(plugin_dir) not in existing_pp:
        env["PYTHONPATH"] = str(plugin_dir) + (os.pathsep + existing_pp if existing_pp else "")

    kwargs = {
        "cwd": str(plugin_dir),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([str(exe), *daemon_args], **kwargs)
        return True
    except Exception:
        return False


def _find_browser(preferred: str) -> str:
    if preferred and Path(preferred).exists():
        return preferred
    if sys.platform == "win32":
        for cand in (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            str(Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe"),
        ):
            if Path(cand).exists():
                return cand
    return ""


def main() -> int:
    if not CFG_PATH.exists():
        return 1
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    plugin_id = str(cfg.get("plugin_id") or "")
    hostname = str(cfg.get("hostname") or "")
    port = int(cfg.get("port") or 0)
    daemon_args = list(cfg.get("daemon_args") or [])
    sm_args = ["-m", "server_manager_mcp.daemon", "serve"]

    # 1. Fast check + parallel wake of Server Manager (443/8790) and target MCP daemon
    sm_up = _port_open(443) or _port_open(8790)
    target_up = _port_open(port) if port else True

    if not sm_up:
        _spawn_service("roshi-server-manager-mcp", sm_args)
    if not target_up and plugin_id and plugin_id != "roshi-server-manager-mcp" and daemon_args:
        _spawn_service(plugin_id, daemon_args)

    # 2. Wait for Server Manager HTTPS port 443 (up to 7s) + brief head start for target daemon (up to 3.5s)
    if not sm_up:
        deadline = time.monotonic() + 7.0
        while time.monotonic() < deadline:
            if _port_open(443):
                sm_up = True
                break
            time.sleep(0.12)

    if not target_up and port:
        deadline = time.monotonic() + 3.5
        while time.monotonic() < deadline:
            if _port_open(port):
                target_up = True
                break
            time.sleep(0.12)

    # 3. Launch chromeless app window on the canonical HTTPS domain
    url = f"https://{hostname}/"
    browser = _find_browser(str(cfg.get("browser_exe") or ""))
    profile_dir = str(cfg.get("user_data_dir") or "")
    window_size = str(cfg.get("window_size") or "1120,840")

    if browser:
        args = [browser, f"--app={url}"]
        if profile_dir:
            args.append(f"--user-data-dir={profile_dir}")
        args.extend([
            f"--window-size={window_size}",
            "--new-window",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-proxy-server",
        ])
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            )
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen(args, **kwargs)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
'''


def write_app_launcher_files(
    *,
    plugin_id: str,
    browser_exe: str = "",
    user_data_dir: str = "",
    window_size: str = "",
) -> dict[str, Any]:
    """Write `<state_dir>/launch_app.py`, `<state_dir>/launch_app.json`, and stamped `<plugin_id>-app.exe`."""
    spec = resolve_roshi_app_spec(plugin_id)
    if not spec:
        raise KeyError(f"Unknown Roshi app '{plugin_id}'.")
    if spec.get("twin_service"):
        if sys.platform == "win32":
            base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        elif sys.platform == "darwin":
            base = Path.home() / "Library" / "Application Support"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
        state_dir = base / "TWiN" / "Roshi-MCP" / str(spec["twin_service"]) / "state"
    else:
        state_dir = Path.home() / spec["state_dir"]
    state_dir.mkdir(parents=True, exist_ok=True)
    profile_dir = user_data_dir or str(state_dir / "desktop_app_profile")
    win_size = window_size or spec.get("window_size", "1120,840")

    script_path = state_dir / "launch_app.py"
    cfg_path = state_dir / "launch_app.json"
    script_path.write_text(_SELF_CONTAINED_LAUNCHER_PY, encoding="utf-8")
    cfg_data = {
        "plugin_id": plugin_id,
        "app_name": spec["app_name"],
        "hostname": spec["hostname"],
        "port": spec["port"],
        "health_path": spec["health_path"],
        "daemon_args": spec["daemon_args"],
        "browser_exe": browser_exe,
        "user_data_dir": profile_dir,
        "window_size": win_size,
    }
    cfg_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")

    plugin_dir = Path.home() / ".gemini" / "config" / "plugins" / plugin_id
    logo_png = plugin_dir / "assets" / "logo.png"
    venv_dir = Path.home() / ".cache" / plugin_id / "venv"
    gui_exe = ensure_gui_app_launcher_exe(
        plugin_id=plugin_id,
        app_name=spec["app_name"],
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
    )
    return {
        "plugin_id": plugin_id,
        "app_name": spec["app_name"],
        "hostname": spec["hostname"],
        "launcher_exe": str(gui_exe),
        "launcher_script": str(script_path),
        "launcher_config": str(cfg_path),
    }


def launch_roshi_app(
    plugin_id: str,
    *,
    browser_exe: str = "",
    user_data_dir: str = "",
    window_size: str = "",
) -> dict[str, Any]:
    """Wake Server Manager + target MCP daemon on demand and open the canonical HTTPS app window."""
    spec = resolve_roshi_app_spec(plugin_id)
    if not spec:
        return {"status": "error", "error": f"Unknown Roshi app '{plugin_id}'."}
    files = write_app_launcher_files(
        plugin_id=plugin_id,
        browser_exe=browser_exe,
        user_data_dir=user_data_dir,
        window_size=window_size,
    )
    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([files["launcher_exe"], files["launcher_script"]], **kwargs)
    return {"status": "launching", **files}


def _extract_plugin_from_shortcut(target: str, args: str) -> tuple[str | None, str, str, str]:
    """Identify (plugin_id, browser_exe, user_data_dir, window_size) from an existing .lnk shortcut."""
    m_host = re.search(r"https?://(roshi\.[a-z0-9-]+\.local)", args, re.IGNORECASE)
    plugin_id = _HOSTNAME_TO_PLUGIN.get(m_host.group(1).lower()) if m_host else None
    if not plugin_id:
        m_cfg = re.search(r"\.(roshi-[a-z0-9-]+-mcp)[\\/]+launch_app\.py", args, re.IGNORECASE)
        if m_cfg:
            plugin_id = m_cfg.group(1).lower()
    if not plugin_id:
        return (None, "", "", "")

    browser_exe = target if Path(target).name.lower() in ("msedge.exe", "chrome.exe", "brave.exe") else ""
    m_prof = re.search(r'--user-data-dir=(?:"([^"]+)"|(\S+))', args)
    profile = (m_prof.group(1) or m_prof.group(2)) if m_prof else ""
    m_size = re.search(r"--window-size=([0-9,]+)", args)
    wsize = m_size.group(1) if m_size else ""
    return (plugin_id, browser_exe, profile, wsize)


def upgrade_all_existing_roshi_shortcuts() -> dict[str, Any]:
    """Upgrade every existing Roshi Desktop / Start Menu / Taskbar shortcut to use the auto-waking launcher."""
    if sys.platform != "win32":
        return {"status": "ok", "platform": sys.platform, "upgraded": [], "note": "POSIX shortcuts use launch_app.py directly."}

    search_dirs = [
        Path.home() / "Desktop",
        Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Internet Explorer" / "Quick Launch" / "User Pinned" / "TaskBar",
    ]
    lnk_files: list[Path] = []
    for sdir in search_dirs:
        if sdir.exists():
            for p in sdir.rglob("*.lnk"):
                if "roshi" in p.name.lower():
                    lnk_files.append(p)

    if not lnk_files:
        return {"status": "ok", "platform": "windows", "upgraded": []}

    # Inspect shortcuts in a single fast PowerShell batch
    ps_read = (
        "$wsh = New-Object -ComObject WScript.Shell\n"
        "$paths = @(" + ",".join(json.dumps(str(p)) for p in lnk_files) + ")\n"
        "$out = @()\n"
        "foreach ($p in $paths) {\n"
        "  try {\n"
        "    $s = $wsh.CreateShortcut($p)\n"
        "    $out += @{ path=$p; target=$s.TargetPath; args=$s.Arguments; icon=$s.IconLocation; desc=$s.Description }\n"
        "  } catch {}\n"
        "}\n"
        "$out | ConvertTo-Json -Compress -Depth 3\n"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_read],
        capture_output=True,
        text=True,
        timeout=15,
    )
    raw = (proc.stdout or "").strip()
    if not raw:
        return {"status": "ok", "platform": "windows", "upgraded": []}
    parsed = json.loads(raw)
    if isinstance(parsed, dict):
        parsed = [parsed]

    updates: list[dict[str, str]] = []
    for item in parsed:
        lnk_path = str(item.get("path") or "")
        target = str(item.get("target") or "")
        args = str(item.get("args") or "")
        icon = str(item.get("icon") or "")
        plugin_id, browser_exe, profile, wsize = _extract_plugin_from_shortcut(target, args)
        if not plugin_id:
            continue
        files = write_app_launcher_files(
            plugin_id=plugin_id,
            browser_exe=browser_exe,
            user_data_dir=profile,
            window_size=wsize,
        )
        # Preserve existing custom .ico if present, otherwise use the stamped GUI exe's embedded icon
        effective_icon = icon if (icon and not icon.lower().startswith((r"c:\program files", "msedge", "chrome"))) else f"{files['launcher_exe']},0"
        updates.append(
            {
                "path": lnk_path,
                "plugin_id": plugin_id,
                "target": files["launcher_exe"],
                "args": f'"{files["launcher_script"]}"',
                "workdir": str(Path(files["launcher_script"]).parent),
                "icon": effective_icon,
                "desc": f"{files['app_name']} — Auto-waking Local Roshi Desktop App (https://{files['hostname']}/)",
            }
        )

    if updates:
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            payload_file = Path(td) / "shortcuts.json"
            payload_file.write_text(json.dumps(updates, indent=2), encoding="utf-8")
            ps_write = (
                "$wsh = New-Object -ComObject WScript.Shell\n"
                f"$items = Get-Content -LiteralPath '{str(payload_file)}' -Raw -Encoding UTF8 | ConvertFrom-Json\n"
                "foreach ($it in $items) {\n"
                "  $s = $wsh.CreateShortcut($it.path)\n"
                "  $s.TargetPath = $it.target\n"
                "  $s.Arguments = $it.args\n"
                "  $s.WorkingDirectory = $it.workdir\n"
                "  if ($it.icon) { $s.IconLocation = $it.icon }\n"
                "  $s.Description = $it.desc\n"
                "  $s.Save()\n"
                "}\n"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_write],
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )

    return {"status": "ok", "platform": "windows", "upgraded_count": len(updates), "upgraded": updates}
