---
title: Roshi's Environment MCP
emoji: 🏯
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Unified Roshi MCP Marketplace & Hugging Face OAuth Hub
hf_oauth: true
hf_oauth_expiration_minutes: 43200
hf_oauth_scopes:
  - openid
  - profile
  - read-repos
---

# Roshi's Environment MCP — Hosted Marketplace & OAuth Hub

This Hugging Face Space hosts the public **Roshi MCP Marketplace** catalog and **Sign in with Hugging Face (`hf_oauth: true`)** hub for the Roshi & TWiN local-first MCP ecosystem.

- **Source & Issues**: [github.com/RIAEvangelist/roshi-environment-mcp](https://github.com/RIAEvangelist/roshi-environment-mcp)
- **Docs**: [riaevangelist.github.io/roshi-environment-mcp/](https://riaevangelist.github.io/roshi-environment-mcp/)
- **Local Installer**: `.\setup.ps1 -InstallPlugin -StartDaemon` (Windows) or `bash ./setup.sh --install-plugin --start-daemon` (macOS/Linux)
