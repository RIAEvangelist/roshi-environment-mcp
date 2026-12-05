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
  Start the persistent localhost Marketplace Web Dashboard (http://127.0.0.1:8795/ | roshi.env.local).
#>
param(
    [switch]$InstallPlugin,
    [switch]$ConfigureCodex,
    [switch]$ConfigureHermes,
    [switch]$StartDaemon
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

if ($StartDaemon) {
    Write-Host "==> Starting Roshi Environment Marketplace Dashboard (http://127.0.0.1:8795/)..." -ForegroundColor Cyan
    python $CliScript daemon-start
}

Write-Host ""
Write-Host "All set! Roshi's Environment MCP is ready." -ForegroundColor Green
Write-Host "  - Live Marketplace: http://127.0.0.1:8795/  (roshi.env.local)"
Write-Host "  - CLI List:         .\env-tool.ps1 list"
Write-Host "  - CLI Doctor:       .\env-tool.ps1 doctor"
