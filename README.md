# Roshi's Environment MCP

<p align="center">
  <img src="assets/roshi-environment-mcp-header.png" alt="Roshi's Environment MCP — Unified Roshi MCP Marketplace & Multi-Host Manager" width="100%" />
</p>

<p align="center">
  <strong>One local-first marketplace &amp; environment manager for every Roshi MCP.</strong><br/>
  Discover what exists &bull; Track what is installed &bull; Detect drift &amp; live daemons &bull; Install, reinstall, update, or uninstall across <strong>Antigravity, Hermes, OpenClaw, OpenAI Codex, Claude Code, Cursor, VS Code / GitHub Copilot, and local CLI scripts</strong>.
</p>

---

## Why Roshi's Environment MCP?

As the Roshi &amp; TWiN local-first MCP ecosystem grows (`roshi-agent-board-mcp`, `roshi-server-manager-mcp`, `roshi-model-manager-mcp`, `roshi-speech-mcp`, `roshi-transcription-mcp`, `roshi-recorder-mcp`, `roshi-signal-mcp`, `roshi-google-chat-mcp`, `roshi-google-messages-mcp`, plus your own local/custom plugins), keeping track of what exists, what is installed on each AI host, what has drifted from source, and what needs updating should feel effortless — just like a dedicated plugin marketplace page.

**Roshi's Environment MCP** gives you:
- **Unified Marketplace Catalog**: Combines the bundled official Roshi catalog (`registry/catalog.json`), live remote JSON feeds, GitHub discovery (`RIAEvangelist/roshi-*-mcp`), custom user-registered MCPs, and live local repository scanning (`~/.gemini/antigravity/scratch`, `~/git`, `~/Documents/GitHub`, etc.).
- **Live System &amp; Multi-Host Tracking**: Tracks installed versions, deterministic manifest drift hashes, isolated Python venv readiness (`~/.cache/<id>/venv`), and live daemon health across **Antigravity, Hermes Agent, OpenAI Codex, Claude Code, OpenClaw, Cursor, and VS Code / Copilot**.
- **One-Click Install, Reinstall, Update &amp; Uninstall**: Available through **MCP tools**, a **standalone CLI (`run_cli.py` / `roshi-env`)**, and a **zero-Node local HTTPS Marketplace Dashboard** (`https://roshi.env.local/`).
- **Safety-First by Design**: Every uninstall preserves user data vaults (`~/Roshi*`, `~/.roshi-*-mcp/`), host config edits create atomic timestamped backups in `~/.roshi-environment-mcp/backups/`, and Antigravity's `~/.gemini/config/config.json` is never hand-edited.
- **SQLite Audit Ledger**: Every install, reinstall, update, uninstall, host sync, and catalog refresh is logged in `~/.roshi-environment-mcp/registry.db`.
- **Composable Roshi Ecosystem**: Auto-registers `https://roshi.env.local` with `roshi-server-manager-mcp` (`https://roshi.servers.local`) when running and announces plugin lifecycle events to `roshi-agent-board-mcp` (`https://roshi.board.local`) when online.

---

## Quick Install

### Windows (PowerShell)
```powershell
git clone https://github.com/RIAEvangelist/roshi-environment-mcp.git
cd roshi-environment-mcp
.\setup.ps1 -InstallPlugin -StartDaemon
# Optional: also wire up Hermes and Codex immediately
.\setup.ps1 -InstallPlugin -ConfigureHermes -ConfigureCodex -StartDaemon
```

### macOS / Linux
```bash
git clone https://github.com/RIAEvangelist/roshi-environment-mcp.git
cd roshi-environment-mcp
bash ./setup.sh --install-plugin --start-daemon
# Optional: --configure-hermes --configure-codex
```

Open the live Marketplace Dashboard at **`https://roshi.env.local/`** (routed automatically over trusted local HTTPS via `roshi-server-manager-mcp`).

---

## First-Class Multi-Host Support

Roshi's Environment MCP treats **Hermes, OpenClaw, goose, Cline, Continue, VS Code / GitHub Copilot, Ollama / local open-source stacks, and CLI scripts** as first-class citizens alongside **Antigravity, OpenAI Codex, and Claude Code**:

- **Antigravity**: Installs bundles into `~/.gemini/config/plugins/<name>/` (zero-config auto-discovery).
- **Hermes Agent**: Surgically manages `mcp_servers:` entries in `~/.hermes/config.yaml`.
- **OpenAI Codex**: Surgically manages `[mcp_servers.<short_id>]` entries in `~/.codex/config.toml`.
- **Claude Code**: Manages `~/.claude.json` `mcpServers` + exports unified `.claude-plugin/marketplace.json`.
- **OpenClaw / Cursor / VS Code Copilot**: Safely reads &amp; updates `mcp.json` or generates copy-paste configs.
- **Standalone CLI &amp; REST API**: Zero vendor lock-in — run `python run_cli.py list` or `curl https://roshi.env.local/api/v1/marketplace` from any script or local agent framework.

---

## MCP Tools

| Tool | Purpose |
| :--- | :--- |
| `environment_doctor` | Full ecosystem diagnostic: catalog counts, installed plugins, drift, detected AI hosts, running daemons, sibling MCPs |
| `list_marketplace` | Browse &amp; filter all Roshi MCPs (`all`, `installed`, `available`, `updates`, `daemons`, `legacy`, category, search, host) |
| `get_plugin_details` | Deep inspection of one Roshi MCP: versions, drift hashes, per-host state, venv health, skills, and install history |
| `install_plugin` | Install a Roshi MCP from local repo or GitHub into one or more AI hosts (`dry_run`, `warm_venv`, `pull_remote`) |
| `reinstall_plugin` | Reinstall / repair from latest source with optional `rebuild_venv=True` |
| `uninstall_plugin` | Safely uninstall from selected host(s) while preserving user data vaults (`dry_run=True` default) |
| `update_plugins` | Check or upgrade one / all outdated or drifted Roshi MCPs |
| `sync_catalog` | Refresh remote feeds, GitHub `RIAEvangelist` discovery, local repo scans, or register custom Roshi MCPs |
| `manage_hosts` | Inspect detected AI hosts, sync all installed Roshi MCPs to a host, export unified manifests, or get connect snippets |
| `manage_daemon` | Start, stop, restart, or inspect the local HTTPS Marketplace Dashboard (`https://roshi.env.local/`) |
| `get_history` | Read the SQLite audit trail of all install/reinstall/update/uninstall operations |

---

## Standalone CLI Examples

```bash
python run_cli.py list
python run_cli.py list --status updates
python run_cli.py install roshi-agent-board-mcp --hosts antigravity,hermes,codex
python run_cli.py reinstall roshi-server-manager-mcp --rebuild-venv
python run_cli.py update --all
python run_cli.py uninstall roshi-diarization-mcp --dry-run
python run_cli.py hosts --sync hermes
python run_cli.py daemon-start
```

---

## License

MIT — © 2026 RIAEvangelist (Roshi)
