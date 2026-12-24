<#
.SYNOPSIS
  Zero-friction setup helper for Roshi's Environment MCP (Unified Roshi MCP Marketplace & Multi-Host Plugin Manager).
.PARAMETER InstallPlugin
  Copy this plugin into ~/.gemini/config/plugins/roshi-environment-mcp for Antigravity auto-discovery.
.PARAMETER ConfigureCodex
  Also register roshi-environment in ~/.codex/config.toml for OpenAI Codex.
.PARAMETER ConfigureHermes
  Also register roshi-environment in ~/.hermes/config.yaml for Hermes Agent.
.PARAMETER StartDaemon
  Start the persistent local HTTPS Marketplace Web Dashboard (https://roshi.env.local/).
.PARAMETER InstallProfile
  Optional install profile pack to apply after setup ('core', 'standard', 'legal', 'finance', or 'full').
  Court/Legal and Finance MCPs remain strictly opt-in outside 'core' and 'standard'.
.PARAMETER CheckUpdates
  Run a lightweight conditional ETag/If-None-Match update check after setup.
.PARAMETER SignInHuggingFace
  Automatically open your browser to 1-click Sign in with Hugging Face (PKCE OAuth) after starting the daemon.
.PARAMETER NoBrowser
  Skip automatically opening the browser after install.
#>
param(
    [switch]$InstallPlugin,
    [switch]$ConfigureCodex,
    [switch]$ConfigureHermes,
    [switch]$StartDaemon,
    [ValidateSet("", "core", "standard", "legal", "finance", "full")]
    [string]$InstallProfile = "",
    [switch]$CheckUpdates,
    [switch]$SignInHuggingFace,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot

Write-Host "==> Checking Python..." -ForegroundColor Cyan
$py = Get-Command python -ErrorAction Stop
Write-Host "    Found: $($py.Source)"

if ($InstallPlugin) {
    $Target = Join-Path $env:USERPROFILE ".gemini\config\plugins\roshi-environment-mcp"
    Write-Host "==> Installing Roshi's Environment MCP plugin to $Target ..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    $Items = @(
        "plugin.json",
        "auth.json",
        "mcp_config.json",
        ".mcp.json",
        "pyproject.toml",
        "README.md",
        "LICENSE",
        "bootstrap_mcp.py",
        "run_mcp.py",
        "run_cli.py",
        "setup.ps1",
        "setup.sh",
        "env-tool.ps1",
        "assets",
        "registry",
        "rules",
        "skills",
        "environment_mcp"
    )
    foreach ($item in $Items) {
        $src = Join-Path $RepoRoot $item
        $dst = Join-Path $Target $item
        if (Test-Path $src) {
            if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
            Copy-Item -Recurse -Force $src $dst
        }
    }
    Get-ChildItem -Path $Target -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "    Plugin installed to $Target!" -ForegroundColor Green
}

Write-Host "==> Pre-warming isolated Python venv (~/.cache/roshi-environment-mcp/venv)..." -ForegroundColor Cyan
$VenvDir = Join-Path $env:USERPROFILE ".cache\roshi-environment-mcp\venv"
if (-not (Test-Path (Join-Path $VenvDir "Scripts\python.exe"))) {
    python -m venv $VenvDir
}
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
& $VenvPy -m pip install --quiet --upgrade pip
& $VenvPy -m pip install --quiet "mcp>=2.0.0"
"ok" | Set-Content -Path (Join-Path $VenvDir ".deps_ready_v1") -Encoding ASCII
Write-Host "    Python MCP environment ready at $VenvDir" -ForegroundColor Green

$CliScript = if ($InstallPlugin) {
    Join-Path $env:USERPROFILE ".gemini\config\plugins\roshi-environment-mcp\run_cli.py"
} else {
    Join-Path $RepoRoot "run_cli.py"
}

if ($ConfigureCodex) {
    Write-Host "==> Registering roshi-environment in OpenAI Codex..." -ForegroundColor Cyan
    python $CliScript install roshi-environment-mcp --hosts codex
}

if ($ConfigureHermes) {
    Write-Host "==> Registering roshi-environment in Hermes Agent..." -ForegroundColor Cyan
    python $CliScript install roshi-environment-mcp --hosts hermes
}

if ($InstallProfile) {
    Write-Host "==> Installing Roshi install_profile '$InstallProfile'..." -ForegroundColor Cyan
    python $CliScript install-profile $InstallProfile
}

if ($CheckUpdates) {
    Write-Host "==> Checking ETag/If-None-Match update feeds..." -ForegroundColor Cyan
    python $CliScript check-updates
}

if ($StartDaemon -or $SignInHuggingFace) {
    Write-Host "==> Starting Roshi Environment Marketplace Dashboard (https://roshi.env.local/)..." -ForegroundColor Cyan
    python $CliScript daemon-start
    if (-not $NoBrowser) {
        $HfAuthFile = Join-Path $env:USERPROFILE ".roshi-environment-mcp\hf_auth.json"
        if ($SignInHuggingFace -or (-not (Test-Path $HfAuthFile))) {
            Write-Host "==> Opening browser for 1-click Sign in with Hugging Face (PKCE OAuth)..." -ForegroundColor Cyan
            python $CliScript hf-login
        } else {
            Start-Process "https://roshi.env.local/"
        }
    }
}

Write-Host ""
Write-Host "All set! Roshi's Environment MCP is ready." -ForegroundColor Green
Write-Host "  - Live Marketplace: https://roshi.env.local/"
Write-Host "  - CLI List:         .\env-tool.ps1 list"
Write-Host "  - CLI Doctor:       .\env-tool.ps1 doctor"
