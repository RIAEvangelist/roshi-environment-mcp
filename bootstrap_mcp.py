"""Zero-config stdlib bootstrapper for Roshi's Environment MCP server.

Creates a lightweight cached venv with only `mcp>=2.0.0`, stamps a branded per-MCP launcher
(`roshi-environment-mcp.exe` on Windows with custom Task Manager icon + FileDescription, or
`roshi-environment-mcp` symlink on POSIX for `htop`/`ps`), and launches in a single process
keeping stdout 100% clean for MCP JSON-RPC.
"""

from __future__ import annotations

import os
import subprocess
import sys
import venv
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
REQUIREMENTS = ["mcp>=2.0.0"]


def _venv_python(venv_dir: Path) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _find_or_create_venv() -> tuple[Path, Path]:
    local_venv = PLUGIN_DIR / ".venv"
    if _venv_python(local_venv).exists():
        return (local_venv, _venv_python(local_venv))

    cache_root = Path(
        os.environ.get("ROSHI_ENVIRONMENT_MCP_VENV_DIR")
        or (Path.home() / ".cache" / "roshi-environment-mcp" / "venv")
    )
    py = _venv_python(cache_root)
    marker = cache_root / ".deps_ready_v1"

    if not py.exists() or not marker.exists():
        sys.stderr.write(f"[roshi-environment-mcp] Initializing Python environment at {cache_root}...\n")
        sys.stderr.flush()
        cache_root.parent.mkdir(parents=True, exist_ok=True)
        if not py.exists():
            venv.create(cache_root, with_pip=True)
        subprocess.run(
            [str(py), "-m", "pip", "install", "--quiet", *REQUIREMENTS],
            stdout=sys.stderr,
            stderr=sys.stderr,
            check=True,
        )
        marker.write_text("ok\n", encoding="utf-8")
        sys.stderr.write("[roshi-environment-mcp] Environment ready.\n")
        sys.stderr.flush()

    return (cache_root, py)


def main() -> int:
    venv_dir, py = _find_or_create_venv()
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(PLUGIN_DIR) + (os.pathsep + existing_pp if existing_pp else "")

    launcher = py
    try:
        sys.path.insert(0, str(PLUGIN_DIR))
        from environment_mcp.process_identity import ensure_branded_launcher

        logo_png = PLUGIN_DIR / "assets" / "logo.png"
        branded, extra_env = ensure_branded_launcher(
            plugin_id="roshi-environment-mcp",
            display_name="Roshi's Environment MCP",
            venv_dir=venv_dir,
            logo_png_path=logo_png if logo_png.exists() else None,
        )
        launcher = branded
        env.update(extra_env)
    except Exception:
        pass

    cmd = [str(launcher), str(PLUGIN_DIR / "run_mcp.py")]
    if sys.platform != "win32":
        os.execve(cmd[0], cmd, env)
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
