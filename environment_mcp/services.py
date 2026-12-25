"""Cross-Platform Root OS Service & Roshi MCP Service Orchestrator.

Makes `roshi-environment-mcp` the sustainable, scalable root service for the entire
Roshi / TWiN MCP ecosystem across Windows, macOS, and Linux:
  1. Installs & self-heals `roshi-environment-mcp` as an OS login/boot service with
     automatic restart-on-failure:
       - Windows: Per-user Scheduled Task (`RoshiEnvironmentRootService`, ONLOGON +
         automatic restart-on-failure, zero admin UAC required) + Startup VBS fallback.
       - macOS: `~/Library/LaunchAgents/com.roshi.environment.plist` (`RunAtLoad` + `KeepAlive`).
       - Linux: `~/.config/systemd/user/roshi-environment.service` (`Restart=always`) +
         XDG `~/.config/autostart/roshi-environment.desktop` fallback.
  2. Supervises the Core Boot Quartet (`roshi-server-manager-mcp`, `roshi-model-manager-mcp`,
     `roshi-agent-board-mcp`) via a lightweight O(1) TCP loopback watchdog (0% idle CPU):
     if Server Manager or another core pillar ever stops, Environment restarts it automatically.
  3. Provides clean Start / Stop / Restart / Open App controls strictly for Roshi MCPs —
     delegating to `roshi-server-manager-mcp` when online and falling back cleanly to direct
     branded process control so the user can manage Roshi MCPs from EITHER Environment OR
     Server Manager with zero friction.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .app_launcher import (
    ROSHI_APP_SPECS,
    launch_roshi_app,
    resolve_roshi_app_spec,
    write_app_launcher_files,
)
from .config import PLUGIN_ROOT
from .process_identity import _parse_pyvenv_home, compact_launcher_env, ensure_branded_launcher
from .roshi_ecosystem import (
    SERVER_MANAGER_URL,
    _SERVER_MANAGER_FALLBACK,
    http_json_with_fallback,
    is_server_manager_running,
)

CORE_ROOT_PILLARS: tuple[str, ...] = (
    "roshi-server-manager-mcp",
    "roshi-model-manager-mcp",
    "roshi-agent-board-mcp",
)

CORE_BOOT_QUARTET_IDS: tuple[str, ...] = (
    "roshi-environment-mcp",
    "roshi-server-manager-mcp",
    "roshi-model-manager-mcp",
    "roshi-agent-board-mcp",
)

WINDOWS_TASK_NAME = "RoshiEnvironmentRootService"
MACOS_LAUNCH_LABEL = "com.roshi.environment"
LINUX_SERVICE_NAME = "roshi-environment.service"


def _port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.2) -> bool:
    if not port:
        return False
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def _run_quiet(cmd: list[str], timeout: float = 8.0) -> tuple[int, str, str]:
    try:
        kwargs: dict[str, Any] = {"capture_output": True, "text": True, "timeout": timeout}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.run(cmd, **kwargs)
        return (proc.returncode, proc.stdout or "", proc.stderr or "")
    except Exception as exc:
        return (-1, "", str(exc))


def _resolve_root_service_launcher() -> tuple[str, str, str]:
    """Return (branded_exe, plugin_dir, python_home) for the root Environment service."""
    inst_dir = Path.home() / ".gemini" / "config" / "plugins" / "roshi-environment-mcp"
    root_dir = inst_dir if inst_dir.is_dir() else PLUGIN_ROOT
    venv_dir = Path.home() / ".cache" / "roshi-environment-mcp" / "venv"
    logo_png = root_dir / "assets" / "logo.png"
    exe_str = sys.executable
    py_home = ""
    try:
        branded, _extra = ensure_branded_launcher(
            plugin_id="roshi-environment-mcp",
            display_name="Roshi's Environment MCP",
            venv_dir=venv_dir,
            logo_png_path=logo_png if logo_png.exists() else None,
        )
        if branded.exists():
            exe_str = str(branded)
        home_dir = _parse_pyvenv_home(venv_dir)
        if home_dir and home_dir.exists():
            py_home = str(home_dir)
    except Exception:
        pass
    return (exe_str, str(root_dir), py_home)


# ── Cross-Platform OS Root Boot Service (Windows / macOS / Linux) ─────────────


def get_root_os_service_status() -> dict[str, Any]:
    """Inspect whether `roshi-environment-mcp` is installed as an OS boot service on this platform."""
    sys_name = platform.system().lower()
    if sys_name == "windows":
        startup_vbs = (
            Path(os.environ.get("APPDATA", str(Path.home())))
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
            / "RoshiEnvironmentRootService.vbs"
        )
        rc, out, _ = _run_quiet(["schtasks", "/Query", "/TN", WINDOWS_TASK_NAME], timeout=4.0)
        task_ok = rc == 0 and WINDOWS_TASK_NAME.lower() in out.lower()
        vbs_ok = startup_vbs.is_file()
        return {
            "platform": "windows",
            "installed": bool(task_ok or vbs_ok),
            "scheduled_task_installed": task_ok,
            "scheduled_task_name": WINDOWS_TASK_NAME,
            "startup_vbs_installed": vbs_ok,
            "startup_vbs_path": str(startup_vbs),
        }
    if sys_name == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / f"{MACOS_LAUNCH_LABEL}.plist"
        return {
            "platform": "macos",
            "installed": plist.is_file(),
            "launch_agent_path": str(plist),
            "label": MACOS_LAUNCH_LABEL,
        }
    unit = Path.home() / ".config" / "systemd" / "user" / LINUX_SERVICE_NAME
    xdg = Path.home() / ".config" / "autostart" / "roshi-environment.desktop"
    return {
        "platform": "linux",
        "installed": bool(unit.is_file() or xdg.is_file()),
        "systemd_unit_path": str(unit),
        "systemd_installed": unit.is_file(),
        "xdg_desktop_path": str(xdg),
        "xdg_installed": xdg.is_file(),
    }


def install_root_os_service(*, dry_run: bool = False) -> dict[str, Any]:
    """Install `roshi-environment-mcp` as an always-on cross-platform OS boot service (zero admin required)."""
    sys_name = platform.system().lower()
    exe_str, root_dir, py_home = _resolve_root_service_launcher()
    state_dir = Path.home() / ".roshi-environment-mcp"
    state_dir.mkdir(parents=True, exist_ok=True)

    if sys_name == "windows":
        # Silent VBS runner sets PATH + PYTHONPATH + CurrentDirectory cleanly with zero console window
        env_lines = 'Set procEnv = WshShell.Environment("Process")\n'
        if py_home:
            env_lines += f'procEnv("PATH") = "{py_home};" & procEnv("PATH")\n'
        env_lines += f'procEnv("PYTHONPATH") = "{root_dir}"\n'
        vbs_content = (
            'Set WshShell = CreateObject("WScript.Shell")\n'
            f"{env_lines}"
            f'WshShell.CurrentDirectory = "{root_dir}"\n'
            f'WshShell.Run """{exe_str}"" run_cli.py daemon-run --host 127.0.0.1 --port 8795", 0, False\n'
        )
        runner_vbs = state_dir / "run_root_service.vbs"
        startup_dir = (
            Path(os.environ.get("APPDATA", str(Path.home())))
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
        )
        startup_vbs = startup_dir / "RoshiEnvironmentRootService.vbs"

        if dry_run:
            return {
                "status": "dry_run",
                "platform": "windows",
                "scheduled_task": WINDOWS_TASK_NAME,
                "startup_vbs": str(startup_vbs),
                "runner_vbs": str(runner_vbs),
                "content": vbs_content,
            }

        runner_vbs.write_text(vbs_content, encoding="utf-8")
        startup_dir.mkdir(parents=True, exist_ok=True)
        startup_vbs.write_text(vbs_content, encoding="utf-8")

        # Register zero-admin HKCU Run entry (works on every Windows account with no UAC)
        run_rc, _, _ = _run_quiet(
            [
                "reg",
                "add",
                r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run",
                "/v",
                WINDOWS_TASK_NAME,
                "/t",
                "REG_SZ",
                "/d",
                f'wscript.exe //B //Nologo "{runner_vbs}"',
                "/f",
            ],
            timeout=6.0,
        )
        # Also attempt per-user Scheduled Task with RestartOnFailure when account policy allows it
        ps_cmd = (
            f"$action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B //Nologo \"{runner_vbs}\"' -WorkingDirectory '{root_dir}'; "
            "$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; "
            "$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
            "-StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Seconds 0) "
            "-RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1); "
            f"Register-ScheduledTask -TaskName '{WINDOWS_TASK_NAME}' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null"
        )
        rc, _, _ = _run_quiet(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd], timeout=12.0)
        return {
            "status": "installed",
            "platform": "windows",
            "hkcu_run_installed": run_rc == 0,
            "scheduled_task_installed": rc == 0,
            "scheduled_task_name": WINDOWS_TASK_NAME,
            "startup_vbs_installed": True,
            "startup_vbs_path": str(startup_vbs),
            "launcher": exe_str,
        }

    if sys_name == "darwin":
        plist_path = Path.home() / "Library" / "LaunchAgents" / f"{MACOS_LAUNCH_LABEL}.plist"
        plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{MACOS_LAUNCH_LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>{exe_str}</string>
    <string>run_cli.py</string>
    <string>daemon-run</string>
    <string>--host</string>
    <string>127.0.0.1</string>
    <string>--port</string>
    <string>8795</string>
  </array>
  <key>WorkingDirectory</key><string>{root_dir}</string>
  <key>EnvironmentVariables</key>
  <dict><key>PYTHONPATH</key><string>{root_dir}</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>5</integer>
</dict>
</plist>
"""
        if dry_run:
            return {"status": "dry_run", "platform": "macos", "target": str(plist_path), "content": plist_content}
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        plist_path.write_text(plist_content, encoding="utf-8")
        _run_quiet(["launchctl", "unload", str(plist_path)], timeout=4.0)
        _run_quiet(["launchctl", "load", "-w", str(plist_path)], timeout=5.0)
        return {"status": "installed", "platform": "macos", "target": str(plist_path), "launcher": exe_str}

    # Linux: systemd --user with Restart=always + XDG autostart fallback
    if shutil.which("systemctl"):
        unit_dir = Path.home() / ".config" / "systemd" / "user"
        unit_path = unit_dir / LINUX_SERVICE_NAME
        unit_content = (
            "[Unit]\n"
            "Description=Roshi Environment Root MCP Service\n"
            "After=network.target\n\n"
            "[Service]\n"
            f"WorkingDirectory={root_dir}\n"
            f"Environment=PYTHONPATH={root_dir}\n"
            f"ExecStart={exe_str} run_cli.py daemon-run --host 127.0.0.1 --port 8795\n"
            "Restart=always\n"
            "RestartSec=3\n\n"
            "[Install]\n"
            "WantedBy=default.target\n"
        )
        if dry_run:
            return {"status": "dry_run", "platform": "linux_systemd", "target": str(unit_path), "content": unit_content}
        unit_dir.mkdir(parents=True, exist_ok=True)
        unit_path.write_text(unit_content, encoding="utf-8")
        _run_quiet(["systemctl", "--user", "daemon-reload"], timeout=5.0)
        rc_en, _, _ = _run_quiet(["systemctl", "--user", "enable", "--now", LINUX_SERVICE_NAME], timeout=5.0)
        if rc_en == 0:
            return {"status": "installed", "platform": "linux_systemd", "target": str(unit_path), "launcher": exe_str}

    xdg_dir = Path.home() / ".config" / "autostart"
    desktop_path = xdg_dir / "roshi-environment.desktop"
    desktop_content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Roshi Environment Root Service\n"
        f"Path={root_dir}\n"
        f"Exec=env PYTHONPATH={root_dir} {exe_str} run_cli.py daemon-run --host 127.0.0.1 --port 8795\n"
        "X-GNOME-Autostart-enabled=true\n"
        "NoDisplay=true\n"
    )
    if dry_run:
        return {"status": "dry_run", "platform": "linux_xdg", "target": str(desktop_path), "content": desktop_content}
    xdg_dir.mkdir(parents=True, exist_ok=True)
    desktop_path.write_text(desktop_content, encoding="utf-8")
    return {"status": "installed", "platform": "linux_xdg", "target": str(desktop_path), "launcher": exe_str}


def ensure_root_os_service_installed() -> dict[str, Any]:
    """Self-healing startup check: install or refresh the root OS service if missing/stale."""
    if os.environ.get("ROSHI_DISABLE_AUTOSTART", "").strip().lower() in ("1", "true", "yes"):
        return {"skipped": True, "reason": "ROSHI_DISABLE_AUTOSTART"}
    if os.environ.get("CI", "").strip().lower() in ("1", "true", "yes") or os.environ.get("PYTEST_CURRENT_TEST"):
        return {"skipped": True, "reason": "ci_or_test"}
    st = get_root_os_service_status()
    if st.get("installed"):
        # On Windows, also verify Startup VBS matches current branded launcher
        if st.get("platform") == "windows":
            preview = install_root_os_service(dry_run=True)
            vbs = Path(preview.get("startup_vbs", ""))
            expected = preview.get("content", "")
            if vbs.is_file() and vbs.read_text(encoding="utf-8", errors="replace").strip() == expected.strip():
                return {"status": "already_installed", **st}
        else:
            return {"status": "already_installed", **st}
    return install_root_os_service(dry_run=False)


# ── Roshi MCP Service Lifecycle Controls (Start / Stop / Open App) ────────────


def _find_installed_plugin_dir(
    plugin_id: str, antigravity_plugins_dir: Path | None = None
) -> Path | None:
    plugins_root = (
        Path(antigravity_plugins_dir)
        if antigravity_plugins_dir is not None
        else (Path.home() / ".gemini" / "config" / "plugins")
    )
    cand = plugins_root / plugin_id
    if cand.is_dir():
        return cand
    if plugin_id == "roshi-environment-mcp":
        return PLUGIN_ROOT
    return None


def _spawn_roshi_mcp_direct(plugin_id: str, spec: dict[str, Any], plugin_dir: Path) -> tuple[bool, int | None, str]:
    """Spawn a Roshi MCP daemon directly using its branded single-process launcher."""
    venv_dir = Path.home() / ".cache" / plugin_id / "venv"
    logo_png = plugin_dir / "assets" / "logo.png"
    exe, extra_env = ensure_branded_launcher(
        plugin_id=plugin_id,
        display_name=f"{spec['app_name']} MCP" if not spec["app_name"].endswith("MCP") else spec["app_name"],
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
    )
    if not exe.exists():
        return (False, None, f"Venv launcher not found at {exe}. Run bootstrap or reinstall {plugin_id}.")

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
        proc = subprocess.Popen(cmd, **kwargs)
        return (True, proc.pid, "")
    except Exception as exc:
        return (False, None, str(exc))


def _register_mcp_in_server_manager(plugin_id: str, spec: dict[str, Any], plugin_dir: Path) -> bool:
    if plugin_id == "roshi-server-manager-mcp" or not is_server_manager_running():
        return False
    venv_dir = Path.home() / ".cache" / plugin_id / "venv"
    logo_png = plugin_dir / "assets" / "logo.png"
    exe, _extra = ensure_branded_launcher(
        plugin_id=plugin_id,
        display_name=f"{spec['app_name']} MCP" if not spec["app_name"].endswith("MCP") else spec["app_name"],
        venv_dir=venv_dir,
        logo_png_path=logo_png if logo_png.exists() else None,
    )
    is_core = plugin_id in CORE_BOOT_QUARTET_IDS
    payload = {
        "server_id": plugin_id,
        "name": f"{spec['app_name']} MCP" if not spec["app_name"].endswith("MCP") else spec["app_name"],
        "blurb": f"Roshi MCP service ({spec['hostname']})",
        "local_hostname": spec["hostname"],
        "port": int(spec["port"]),
        "bind_host": "127.0.0.1",
        "expected_exposure": "local_only",
        "category": "ai" if plugin_id == "roshi-model-manager-mcp" else "mcp",
        "avatar_kind": "preset",
        "avatar_value": "ai-shrine" if plugin_id == "roshi-model-manager-mcp" else "mcp-bridge",
        "health_url": f"https://{spec['hostname']}{spec.get('health_path', '/api/v1/health')}",
        "command": str(exe),
        "args": list(spec["daemon_args"]),
        "cwd": str(plugin_dir),
        "env": compact_launcher_env(plugin_dir, venv_dir),
        "tags": ["roshi-mcp", "twin", "core-boot" if is_core else "on-demand"],
        "managed": True,
        "auto_start": is_core,
        "auto_restart": is_core,
        "allow_port_conflict": True,
    }
    res = http_json_with_fallback(
        "POST",
        f"{SERVER_MANAGER_URL}/api/v1/servers",
        f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers",
        payload=payload,
        timeout=1.5,
    )
    return bool(res and res.get("status") == "ok")


def start_mcp_service(plugin_id: str, *, wait_seconds: float = 6.0) -> dict[str, Any]:
    """Start a Roshi MCP daemon service cleanly (via Server Manager when online, or direct branded launcher)."""
    pid = (plugin_id or "").strip()
    spec = resolve_roshi_app_spec(pid)
    if not spec:
        return {"status": "error", "plugin_id": pid, "error": f"'{pid}' does not define a runnable Roshi MCP service."}

    plugin_dir = _find_installed_plugin_dir(pid)
    if not plugin_dir:
        return {"status": "error", "plugin_id": pid, "error": f"'{pid}' is not installed on this machine."}

    port = int(spec["port"])
    url = f"https://{spec['hostname']}/"
    if _port_open(port):
        return {
            "status": "already_running",
            "plugin_id": pid,
            "running": True,
            "port": port,
            "local_hostname": spec["hostname"],
            "url": url,
            "summary": f"{spec['app_name']} is already running at {url}",
        }

    # Ensure Server Manager is awake first so canonical https://roshi.<service>.local/ routes are live
    if pid != "roshi-server-manager-mcp" and not is_server_manager_running():
        sm_dir = _find_installed_plugin_dir("roshi-server-manager-mcp")
        if sm_dir:
            start_mcp_service("roshi-server-manager-mcp", wait_seconds=4.5)

    started_via = "direct"
    spawned_pid: int | None = None
    if pid != "roshi-server-manager-mcp" and is_server_manager_running():
        _register_mcp_in_server_manager(pid, spec, plugin_dir)
        sm_res = http_json_with_fallback(
            "POST",
            f"{SERVER_MANAGER_URL}/api/v1/servers/{pid}/start",
            f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers/{pid}/start",
            payload={},
            timeout=3.0,
        )
        if isinstance(sm_res, dict) and sm_res.get("status") in ("started", "already_running"):
            started_via = "server_manager"
            spawned_pid = sm_res.get("pid")

    if started_via == "direct" and not _port_open(port):
        ok, spawned_pid, err = _spawn_roshi_mcp_direct(pid, spec, plugin_dir)
        if not ok:
            return {"status": "error", "plugin_id": pid, "error": err}

    deadline = time.monotonic() + max(0.5, float(wait_seconds))
    while time.monotonic() < deadline:
        if _port_open(port):
            return {
                "status": "started",
                "plugin_id": pid,
                "running": True,
                "started_via": started_via,
                "pid": spawned_pid,
                "port": port,
                "local_hostname": spec["hostname"],
                "url": url,
                "summary": f"Started {spec['app_name']} ({url})",
            }
        time.sleep(0.15)

    return {
        "status": "starting",
        "plugin_id": pid,
        "running": False,
        "started_via": started_via,
        "pid": spawned_pid,
        "port": port,
        "local_hostname": spec["hostname"],
        "url": url,
        "summary": f"Launched {spec['app_name']}; still warming up on port {port}.",
    }


def _find_pids_listening_on_port(port: int) -> list[int]:
    """Return local PIDs listening on TCP `port` (zero external dependencies)."""
    pids: set[int] = set()
    if sys.platform == "win32":
        rc, out, _ = _run_quiet(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                f"Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess",
            ],
            timeout=5.0,
        )
        if rc == 0:
            for line in out.splitlines():
                line = line.strip()
                if line.isdigit() and int(line) > 0:
                    pids.add(int(line))
    else:
        for cmd in (["lsof", "-t", f"-iTCP:{int(port)}", "-sTCP:LISTEN"], ["fuser", f"{int(port)}/tcp"]):
            if shutil.which(cmd[0]):
                rc, out, _ = _run_quiet(cmd, timeout=4.0)
                if rc == 0:
                    for tok in out.replace("\n", " ").split():
                        if tok.isdigit() and int(tok) > 0:
                            pids.add(int(tok))
                    if pids:
                        break
    return sorted(pids)


def stop_mcp_service(plugin_id: str) -> dict[str, Any]:
    """Stop a running Roshi MCP daemon service cleanly (via Server Manager first, then port-PID fallback)."""
    pid = (plugin_id or "").strip()
    if pid == "roshi-environment-mcp":
        return {
            "status": "protected",
            "plugin_id": pid,
            "running": True,
            "summary": "Roshi's Environment MCP is the root service. Use CLI `roshi-env daemon-stop` if you intentionally want to shut it down.",
        }

    spec = resolve_roshi_app_spec(pid)
    if not spec:
        return {"status": "error", "plugin_id": pid, "error": f"'{pid}' does not define a Roshi MCP service."}

    port = int(spec["port"])
    stopped_via = "already_stopped"
    stopped_pids: list[int] = []

    if pid != "roshi-server-manager-mcp" and is_server_manager_running():
        sm_res = http_json_with_fallback(
            "POST",
            f"{SERVER_MANAGER_URL}/api/v1/servers/{pid}/stop",
            f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers/{pid}/stop",
            payload={},
            timeout=3.0,
        )
        if isinstance(sm_res, dict) and sm_res.get("status") == "stopped":
            stopped_via = "server_manager"
            if sm_res.get("stopped_pid"):
                stopped_pids.append(int(sm_res["stopped_pid"]))

    if _port_open(port):
        # Fallback: stop external process listening on this MCP's loopback port
        for lpid in _find_pids_listening_on_port(port):
            if lpid == os.getpid():
                continue
            try:
                if sys.platform == "win32":
                    _run_quiet(["taskkill", "/PID", str(lpid), "/T", "/F"], timeout=5.0)
                else:
                    os.kill(lpid, signal.SIGTERM)
                stopped_pids.append(lpid)
                stopped_via = "direct_port_pid"
            except Exception:
                pass
        time.sleep(0.35)

    still_open = _port_open(port)
    return {
        "status": "stopped" if not still_open else "stop_failed",
        "plugin_id": pid,
        "running": still_open,
        "stopped_via": stopped_via,
        "stopped_pids": sorted(set(stopped_pids)),
        "port": port,
        "summary": f"Stopped {spec['app_name']}" if not still_open else f"Could not stop {spec['app_name']} on port {port}",
    }


def open_mcp_app(plugin_id: str) -> dict[str, Any]:
    """Start the Roshi MCP service (and Server Manager if needed) and open its canonical desktop app window."""
    pid = (plugin_id or "").strip()
    spec = resolve_roshi_app_spec(pid)
    if not spec:
        return {"status": "error", "plugin_id": pid, "error": f"'{pid}' does not have a desktop app dashboard."}
    if pid != "roshi-environment-mcp":
        start_mcp_service(pid, wait_seconds=5.0)
    res = launch_roshi_app(pid)
    res["summary"] = f"Opening {spec['app_name']} (https://{spec['hostname']}/)"
    return res


def ensure_core_quartet_running(*, wait_seconds: float = 4.0) -> dict[str, Any]:
    """Root watchdog pass: ensure every installed Core Boot Quartet pillar is alive as a service."""
    results: list[dict[str, Any]] = []
    for pillar in CORE_ROOT_PILLARS:
        pdir = _find_installed_plugin_dir(pillar)
        if not pdir:
            results.append({"plugin_id": pillar, "installed": False, "running": False})
            continue
        spec = resolve_roshi_app_spec(pillar)
        if not spec:
            continue
        port = int(spec["port"])
        if _port_open(port):
            results.append({"plugin_id": pillar, "installed": True, "running": True, "status": "running", "port": port})
            continue
        st = start_mcp_service(pillar, wait_seconds=wait_seconds)
        results.append(
            {
                "plugin_id": pillar,
                "installed": True,
                "running": bool(st.get("running")),
                "status": st.get("status", "unknown"),
                "port": port,
            }
        )
    return {"status": "ok", "pillars": results}


def ensure_core_quartet_installed(
    installer: Any,
    *,
    hosts: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Ensure all 3 Core Boot Quartet pillars (Server Manager, Model Manager, Agent Board) are installed."""
    target_hosts = hosts or ["antigravity"]
    installed_now: list[dict[str, Any]] = []
    already_present: list[str] = []
    for pillar in CORE_ROOT_PILLARS:
        if _find_installed_plugin_dir(pillar):
            already_present.append(pillar)
            continue
        try:
            res = installer.install_plugin(
                pillar,
                hosts=target_hosts,
                warm_venv=True,
                pull_remote=False,
                dry_run=dry_run,
            )
            installed_now.append({"plugin_id": pillar, "status": res.get("status"), "summary": res.get("summary")})
        except Exception as exc:
            installed_now.append({"plugin_id": pillar, "status": "error", "error": str(exc)})
    return {
        "status": "ok",
        "already_installed": already_present,
        "installed": installed_now,
    }


def list_roshi_mcp_services(
    antigravity_plugins_dir: Path | None = None,
) -> dict[str, Any]:
    """Return a live status table of all installed Roshi MCP services (strictly Roshi MCPs)."""
    plugins_root = (
        Path(antigravity_plugins_dir)
        if antigravity_plugins_dir is not None
        else (Path.home() / ".gemini" / "config" / "plugins")
    )
    seen: set[str] = set()
    candidates = list(ROSHI_APP_SPECS.keys())
    if plugins_root.is_dir():
        for p in sorted(plugins_root.glob("roshi-*")):
            if p.is_dir() and p.name not in seen and p.name not in candidates:
                candidates.append(p.name)

    items: list[tuple[str, dict[str, Any], int]] = []
    for pid in candidates:
        if pid in seen:
            continue
        seen.add(pid)
        spec = resolve_roshi_app_spec(pid)
        if not spec:
            continue
        pdir = _find_installed_plugin_dir(pid, antigravity_plugins_dir=plugins_root)
        if not pdir:
            continue
        items.append((pid, spec, int(spec["port"])))

    def _probe_item(entry: tuple[str, dict[str, Any], int]) -> dict[str, Any]:
        pid, spec, port = entry
        return {
            "plugin_id": pid,
            "app_name": spec["app_name"],
            "local_hostname": spec["hostname"],
            "url": f"https://{spec['hostname']}/",
            "port": port,
            "running": _port_open(port),
            "core_boot": pid in CORE_BOOT_QUARTET_IDS,
            "can_stop": pid != "roshi-environment-mcp",
        }

    workers = min(12, max(2, len(items) + 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        root_fut = pool.submit(get_root_os_service_status)
        services = list(pool.map(_probe_item, items)) if items else []
        root_status = root_fut.result()

    return {
        "status": "ok",
        "root_os_service": root_status,
        "services": services,
    }


class CoreBootWatchdog:
    """Lightweight O(1) background watchdog keeping the Core Boot Quartet alive (0% idle CPU)."""

    def __init__(self, interval_seconds: float = 30.0) -> None:
        self.interval_seconds = max(10.0, float(interval_seconds))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if os.environ.get("ROSHI_DISABLE_AUTOSTART", "").strip().lower() in ("1", "true", "yes"):
            return
        if os.environ.get("CI", "").strip().lower() in ("1", "true", "yes") or os.environ.get("PYTEST_CURRENT_TEST"):
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="roshi-env-quartet-watchdog", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        # Initial boot pass: self-heal OS boot service & wake any offline Core Boot Quartet pillars
        try:
            ensure_root_os_service_installed()
            ensure_core_quartet_running(wait_seconds=5.0)
        except Exception:
            pass
        while not self._stop.wait(self.interval_seconds):
            try:
                ensure_core_quartet_running(wait_seconds=4.0)
            except Exception:
                pass
