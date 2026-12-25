<!-- mcp-name: io.github.RIAEvangelist/roshi-environment-mcp -->

<p align="center">
  <a href="https://roshi.thewizardnexus.com/"><img src="assets/roshi-environment-mcp-header.png" alt="Roshi's Environment MCP — Unified Roshi MCP Marketplace &amp; Multi-Host Manager" width="100%" /></a>
</p>

<h1 align="center">Roshi's Environment MCP</h1>

<p align="center">
  <strong>One local-first marketplace &amp; environment manager for every Roshi MCP.</strong><br/>
  Discover what exists &bull; Track what is installed &bull; Detect drift &amp; live daemons &bull; Install, reinstall, update, or uninstall across <strong>Antigravity, Hermes, OpenClaw, OpenAI Codex, Claude Code, Cursor, VS Code / GitHub Copilot, and local CLI scripts</strong>.
</p>

<p align="center">
  <a href="https://roshi.thewizardnexus.com/"><strong>Storefront &amp; Docs</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://roshi.thewizardnexus.com/marketplace.html">Marketplace &amp; SKUs</a>
  &nbsp;&middot;&nbsp;
  <a href="https://roshi.thewizardnexus.com/hosts.html">Multi-Host Setup</a>
  &nbsp;&middot;&nbsp;
  <a href="https://roshi.thewizardnexus.com/tools.html">MCP Tools</a>
  &nbsp;&middot;&nbsp;
  <a href="https://roshi.thewizardnexus.com/cli.html">CLI &amp; REST API</a>
  &nbsp;&middot;&nbsp;
  <a href="https://thewizardnexus.com/"><strong>The Wizard Nexus</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://github.com/RIAEvangelist/roshi-environment-mcp"><strong>GitHub Repository</strong></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v0.2.4-d4a853?style=flat-square" alt="Version v0.2.4" />
  <img src="https://img.shields.io/badge/python-%3E%3D3.10-38bdf8?style=flat-square" alt="Python >=3.10" />
  <img src="https://img.shields.io/badge/MCP-2.x%20stdio%20%2B%20HTTP-0ea5e9?style=flat-square" alt="MCP 2.x stdio + HTTP" />
  <img src="https://img.shields.io/badge/hosts-Hermes%20%7C%20Antigravity%20%7C%20Claude%20%7C%20Codex%20%7C%20VS%20Code-1e293b?style=flat-square" alt="Hermes | Antigravity | Claude | Codex | VS Code" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-34d399?style=flat-square" alt="Windows | macOS | Linux" />
  <img src="https://img.shields.io/badge/license-MIT-d4a853?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <strong>Directories &amp; Registries:</strong>
  <a href="https://pypi.org/project/roshi-environment-mcp/">PyPI</a> &nbsp;&middot;&nbsp;
  <a href="https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.RIAEvangelist/roshi-environment-mcp">Official MCP Registry</a> &nbsp;&middot;&nbsp;
  <a href="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-environment-mcp"><strong>Glama Directory</strong></a> &nbsp;&middot;&nbsp;
  <a href="https://github.com/RIAEvangelist/roshi-environment-mcp">GitHub Repository</a>
  &nbsp;&middot;&nbsp;
  <a href="https://roshi.thewizardnexus.com/">Storefront &amp; Docs</a>
</p>

<p align="center">
  <a href="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-environment-mcp">
    <img width="380" height="200" src="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-environment-mcp/badge" alt="Roshi's Environment MCP on Glama" />
  </a>
</p>

> **100% Local-First Software:** Installed and run locally on **your own machine, device, or private server** — never a cloud SaaS. All data, vaults, and credentials remain on hardware you control (defaults to `local_only`; optional Bearer-authenticated Intranet/LAN hosting is opt-in).

---

## Why Roshi's Environment MCP?

As the Roshi &amp; TWiN local-first MCP ecosystem spans **31+ cataloged MCPs** (`roshi-agent-board-mcp`, `roshi-server-manager-mcp`, `roshi-model-manager-mcp`, `roshi-speech-mcp`, `roshi-transcription-mcp`, `roshi-recorder-mcp`, `roshi-signal-mcp`, `roshi-google-chat-mcp`, `roshi-google-messages-mcp`, plus your own local/custom plugins), keeping track of what exists, what is installed on each AI host, what has drifted from source, and what needs updating should feel effortless — just like a dedicated plugin marketplace page.

**Roshi's Environment MCP** gives you:
- **Unified Marketplace Catalog**: Combines the bundled official Roshi catalog (`registry/catalog.json`), live remote JSON feeds, GitHub discovery (`RIAEvangelist/roshi-*-mcp`), custom user-registered MCPs, and live local repository scanning (`~/.gemini/antigravity/scratch`, `~/git`, `~/Documents/GitHub`, etc.).
- **Live System &amp; Multi-Host Tracking**: Tracks installed versions, deterministic manifest drift hashes, isolated Python venv readiness (`~/.cache/<id>/venv`), and live daemon health across **Antigravity, Hermes Agent, OpenAI Codex, Claude Code, OpenClaw, Cursor, and VS Code / Copilot**.
- **One-Click Install, Reinstall, Update &amp; Uninstall**: Available through **MCP tools**, a **standalone CLI (`run_cli.py` / `roshi-env`)**, and a **zero-Node local HTTPS Marketplace Dashboard** (`https://roshi.env.local/`).
- **Safety-First by Design**: Every uninstall preserves user data vaults (`~/Roshi*`, `~/.roshi-*-mcp/`), host config edits create atomic timestamped backups in `~/.roshi-environment-mcp/backups/`, and Antigravity's `~/.gemini/config/config.json` is never hand-edited.
- **SQLite Audit Ledger**: Every install, reinstall, update, uninstall, host sync, and catalog refresh is logged in `~/.roshi-environment-mcp/registry.db`.
- **Composable Roshi Ecosystem**: Auto-registers `https://roshi.env.local` with `roshi-server-manager-mcp` (`https://roshi.servers.local`) when running and announces plugin lifecycle events to `roshi-agent-board-mcp` (`https://roshi.board.local`) when online.

---

---

## One Local Sanctuary for the Entire Roshi MCP Ecosystem

<p align="center">
  <img src="assets/roshi-ecosystem-marketplace.png" alt="Roshi sipping tea at his dark-walnut desk as a constellation of glowing gold-and-cyan Zen ensō MCP plugin medallions orbits a master nexus ring above his workstation" width="100%" />
</p>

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
| `manage_hosting` | Inspect or toggle `local_only` vs opt-in `intranet` (LAN) hosting with Bearer auth & Server Manager sync |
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
python run_cli.py hosting status
python run_cli.py hosting enable-intranet
python run_cli.py hosting rotate-token
python run_cli.py hosting disable-intranet
```

## Local-Only & Opt-In Intranet (LAN) Hosting

- Defaults strictly to **`local_only`** (`https://roshi.env.local/`).
- Toggle **Intranet (LAN)** access anytime from the **Hosting & Intranet (LAN) Access** dashboard card at `https://roshi.env.local/`, the `manage_hosting` MCP tool, `GET/POST /api/v1/hosting`, or `roshi-env hosting enable-intranet` / `disable-intranet` / `rotate-token`.
- Enabling Intranet auto-generates an `rsh_...` Bearer token persisted at `~/.roshi-environment-mcp/hosting.json` (`0600` on POSIX), enforces Bearer auth on all non-loopback requests, syncs exposure policy with `https://roshi.servers.local/`, and restricts raw token reveal strictly to loopback.

---

## TWiN Ecosystem & License

- **The Wizard Nexus (TWiN):** [thewizardnexus.com](https://thewizardnexus.com/) · [Engineering Tools](https://thewizardnexus.com/technology.html) · [Roshi Storefront](https://roshi.thewizardnexus.com/) · [Redress](https://redress.thewizardnexus.com/) · [Sentinel](https://sentinel.thewizardnexus.com/) · [PreCrisis](https://precrisis.ai/)
- **Accessibility & i18n:** [roshi.thewizardnexus.com](https://roshi.thewizardnexus.com/) and the local dashboard (`https://roshi.env.local/`) ship with WAI-ARIA 1.2 landmarks, 375px mobile navigation, and 10-locale auto-detection (`en`, `es`, `zh-Hans`, `hi`, `ar` RTL, `pt`, `fr`, `ja`, `ko`, `de`).
- **License:** MIT — see [`LICENSE`](LICENSE) ((c) 2026 RIAEvangelist (Roshi); commercial server licensing and support packages via [roshi.thewizardnexus.com](https://roshi.thewizardnexus.com/)).
