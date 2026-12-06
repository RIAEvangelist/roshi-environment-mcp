---
name: roshi-environment-mcp
description: Unified Roshi MCP Environment Manager, Marketplace & Boss of the Model Work Day — browse every official, local, and custom Roshi MCP, track installed versions, file drift, venv health, and running daemons across Antigravity, Hermes, Codex, Claude Code, OpenClaw, Cursor, and VS Code, install/reinstall/update/uninstall Roshi MCP plugins, AND exercise full CRUD + workday stack orchestration over local AI models via Roshi's Model Manager (https://roshi.models.local/) from MCP tools, CLI, or the local HTTPS Marketplace Dashboard (https://roshi.env.local/). Use when managing Roshi MCP plugins, checking what starts with the machine (Core Boot Trio vs on-demand), or starting, installing, reinstalling, stopping, updating, or removing local AI models and workday model stacks.
---

# Roshi's Environment MCP

Manage the entire **Roshi & TWiN Local MCP Ecosystem** from one marketplace, system tracker, and multi-host installer.

## Quick Workflow

1. **Check the ecosystem (`environment_doctor`)**:
   - Inspects every detected AI host (`antigravity`, `hermes`, `codex`, `claude_code`, `openclaw`, `cursor`, `vscode`), installed Roshi MCPs, outdated/drifted bundles, running daemons, and Server Manager / Agent Board connectivity.
2. **Browse the marketplace (`list_marketplace`)**:
   - Filter with `status="all" | "installed" | "available" | "updates" | "daemons" | "legacy"`, `category`, `query`, or `host`.
   - Shows both what exists in the Roshi catalog (bundled + remote feeds + GitHub `RIAEvangelist` + local repo scans) and what is currently installed on the machine.
3. **Inspect a specific plugin (`get_plugin_details`)**:
   - Returns per-host registration status, installed vs catalog vs local repo version, manifest drift hash, venv readiness, daemon health, bundled skills/rules/hooks, and SQLite install history.
4. **Install, reinstall, update, or uninstall**:
   - **Install**: `install_plugin(plugin_id="roshi-agent-board-mcp", hosts=["antigravity", "codex", "hermes"], warm_venv=True)` (supports `dry_run=True` preview).
   - **Reinstall / Repair**: `reinstall_plugin(plugin_id="...", rebuild_venv=True)` — re-copies from latest source/git pull, optionally rebuilds `~/.cache/<plugin_id>/venv`, and re-syncs registered host entries.
   - **Update**: `update_plugins(update_all=True)` — updates all outdated or drifted Roshi MCPs cleanly.
   - **Uninstall**: Preview first with `uninstall_plugin(plugin_id="...", dry_run=True)`, confirm target hosts with the user, then run with `dry_run=False`. User data vaults (`~/Roshi*`, `~/.roshi-*-mcp/`) are always preserved.
5. **Open the live Marketplace Web Dashboard (`manage_daemon`)**:
   - Run `manage_daemon(action="start")` to launch the zero-Node Marketplace UI at [https://roshi.env.local/](https://roshi.env.local/).
6. **Sync across AI hosts & registries (`manage_hosts`, `sync_catalog`)**:
   - Sync all installed Roshi MCPs into Hermes, Codex, Claude Code, OpenClaw, Cursor, or VS Code with `manage_hosts(action="sync_host", host="hermes")`.
   - Export unified Claude/Codex marketplace manifests with `manage_hosts(action="export_manifests")`.
   - Refresh remote feeds/GitHub or register custom team Roshi MCPs with `sync_catalog(...)`.
7. **Local-Only / Intranet (LAN) hosting (`manage_hosting`)**:
   - Defaults strictly to `local_only` at [https://roshi.env.local/](https://roshi.env.local/).
   - Call `manage_hosting(action="status"|"enable_intranet"|"disable_intranet"|"rotate_token")` (or toggle via the dashboard card / `roshi-env hosting ...`). Intranet mode enforces Bearer token auth on non-loopback requests, syncs to [https://roshi.servers.local/](https://roshi.servers.local/), and never leaks raw tokens in status calls.
8. **Boss of the Model Work Day — Full Model CRUD (`manage_models` / `roshi-env models ...`)**:
   - **Core Boot Trio**: `roshi-server-manager-mcp` (OS login startup) automatically boots `roshi-environment-mcp` (`https://roshi.env.local/`) and `roshi-model-manager-mcp` (`https://roshi.models.local/`) with the machine; all other Roshi MCPs start on demand (`auto_start=False`).
   - **Get any model going**: `manage_models(action="ensure", task_or_model="coding"|"asr"|"tts"|"vlm"|"embeddings"|"ollama://...", auto_install=True, dry_run=False)` automatically ensures Model Manager is running, installs the model if missing, and starts it with a shared VRAM lease.
   - **Full CRUD**: `status`, `list`, `search` (local + curated + live Hugging Face Hub), `resolve`, `install`/`pull`, `reinstall`, `update`/`tag`, `start`, `stop`, `restart`, `quantize`, `deduplicate`, `remove`, `runners`, `install_runner`, `uninstall_runner`.
   - **Workday Stacks**: `workday_start(stack_name="daily-dev"|"voice-studio"|"multimodal-studio")`, `workday_stop` (free all GPU VRAM at end of day), `stacks`, `save_stack`, `delete_stack` — also available in the **Models (Workday Boss)** tab at [https://roshi.env.local/](https://roshi.env.local/).
