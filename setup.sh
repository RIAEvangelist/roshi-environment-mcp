#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_PLUGIN=0
CONFIGURE_CODEX=0
CONFIGURE_HERMES=0
START_DAEMON=0

for arg in "$@"; do
  case "$arg" in
    --install-plugin) INSTALL_PLUGIN=1 ;;
    --configure-codex) CONFIGURE_CODEX=1 ;;
    --configure-hermes) CONFIGURE_HERMES=1 ;;
    --start-daemon) START_DAEMON=1 ;;
    *) echo "Unknown option: $arg" >&2; exit 1 ;;
  esac
done

PYTHON_BIN="${PYTHON_BIN:-python3}"
command -v "$PYTHON_BIN" >/dev/null 2>&1 || PYTHON_BIN="python"

if [ "$INSTALL_PLUGIN" -eq 1 ]; then
  TARGET="$HOME/.gemini/config/plugins/roshi-environment-mcp"
  echo "==> Installing Roshi's Environment MCP plugin to $TARGET ..."
  mkdir -p "$TARGET"
  for item in plugin.json auth.json mcp_config.json .mcp.json pyproject.toml README.md LICENSE bootstrap_mcp.py run_mcp.py run_cli.py setup.ps1 setup.sh assets registry rules skills environment_mcp; do
    if [ -e "$REPO_ROOT/$item" ]; then
      rm -rf "$TARGET/$item"
      cp -R "$REPO_ROOT/$item" "$TARGET/$item"
    fi
  done
  find "$TARGET" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
fi

VENV_DIR="$HOME/.cache/roshi-environment-mcp/venv"
echo "==> Pre-warming isolated Python venv ($VENV_DIR)..."
if [ ! -x "$VENV_DIR/bin/python" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
"$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
"$VENV_DIR/bin/python" -m pip install --quiet "mcp>=2.0.0"
printf "ok\n" > "$VENV_DIR/.deps_ready_v1"

CLI_SCRIPT="$REPO_ROOT/run_cli.py"
if [ "$INSTALL_PLUGIN" -eq 1 ]; then
  CLI_SCRIPT="$HOME/.gemini/config/plugins/roshi-environment-mcp/run_cli.py"
fi

if [ "$CONFIGURE_CODEX" -eq 1 ]; then
  "$PYTHON_BIN" "$CLI_SCRIPT" install roshi-environment-mcp --hosts codex
fi
if [ "$CONFIGURE_HERMES" -eq 1 ]; then
  "$PYTHON_BIN" "$CLI_SCRIPT" install roshi-environment-mcp --hosts hermes
fi
if [ "$START_DAEMON" -eq 1 ]; then
  "$PYTHON_BIN" "$CLI_SCRIPT" daemon-start
fi

echo "All set! Live Marketplace: http://127.0.0.1:8795/ (roshi.env.local)"
