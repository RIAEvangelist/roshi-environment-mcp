"""Hugging Face Space app for Roshi's Environment MCP (public marketplace + built-in HF OAuth)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

try:
    from huggingface_hub import attach_huggingface_oauth, parse_huggingface_oauth
except Exception:  # pragma: no cover
    attach_huggingface_oauth = None
    parse_huggingface_oauth = None

APP_ROOT = Path(__file__).resolve().parent
CATALOG_PATH = APP_ROOT / "registry" / "catalog.json"
if not CATALOG_PATH.exists():
    CATALOG_PATH = APP_ROOT.parent / "registry" / "catalog.json"
ASSETS_DIR = APP_ROOT / "assets"
if not ASSETS_DIR.exists():
    ASSETS_DIR = APP_ROOT.parent / "assets"

app = FastAPI(title="Roshi's Environment MCP — Marketplace & HF OAuth Hub")

if attach_huggingface_oauth is not None and os.environ.get("OAUTH_CLIENT_ID"):
    attach_huggingface_oauth(app)


def _load_catalog() -> dict[str, Any]:
    if CATALOG_PATH.exists():
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return {"plugins": []}


@app.get("/api/v1/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "roshi-environment-mcp-space",
        "oauth_configured": bool(os.environ.get("OAUTH_CLIENT_ID")),
        "oauth_client_id": os.environ.get("OAUTH_CLIENT_ID", ""),
    }


@app.get("/api/v1/catalog")
def get_catalog() -> JSONResponse:
    return JSONResponse(_load_catalog())


@app.get("/assets/{filename}")
def get_asset(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        return JSONResponse({"error": "Invalid filename"}, status_code=400)
    fp = ASSETS_DIR / filename
    if fp.exists() and fp.is_file():
        return FileResponse(fp)
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    oauth_info = parse_huggingface_oauth(request) if (parse_huggingface_oauth and os.environ.get("OAUTH_CLIENT_ID")) else None
    user_block = ""
    if oauth_info is not None:
        u = oauth_info.user_info
        uname = u.get("preferred_username") or u.get("name") or "Hugging Face User"
        user_block = (
            f'<div class="auth-pill ok">Signed in as <strong>@{uname}</strong> '
            f'&bull; <a href="/logout">Sign out</a></div>'
        )
    elif os.environ.get("OAUTH_CLIENT_ID"):
        user_block = '<a class="btn btn-primary" href="/login/huggingface">Sign in with Hugging Face</a>'
    else:
        user_block = '<span class="auth-pill">HF OAuth activates automatically on Hugging Face Spaces</span>'

    catalog = _load_catalog()
    cards = []
    for p in catalog.get("plugins", []):
        if p.get("status") == "legacy":
            continue
        cards.append(
            f"""
            <article class="card">
              <div class="card-head">
                <h3>{p.get('display_name', p.get('id'))}</h3>
                <span class="badge">v{p.get('version', '0.1.0')}</span>
              </div>
              <div class="pid">{p.get('id')} &bull; {p.get('category', '')}</div>
              <p>{p.get('tagline') or p.get('description', '')}</p>
              <div class="links">
                <a href="{p.get('repository', '#')}" target="_blank">GitHub &nearr;</a>
                <a href="{p.get('homepage', '#')}" target="_blank">Docs &nearr;</a>
              </div>
            </article>
            """
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Roshi's Environment MCP — Official Marketplace &amp; OAuth Hub</title>
  <style>
    :root {{ --bg:#08101c; --card:#0f1b2e; --border:#253650; --gold:#d4a853; --accent:#38bdf8; --ok:#34d399; --text:#e6eef8; --muted:#93a4bc; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
    a {{ color:var(--accent); text-decoration:none; }}
    header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; padding:14px 24px; border-bottom:1px solid var(--border); background:#0a1322; }}
    .brand {{ display:flex; align-items:center; gap:10px; font-weight:800; }}
    .brand img {{ width:32px; height:32px; object-fit:contain; }}
    .wrap {{ max-width:1160px; margin:0 auto; padding:24px 20px 64px; }}
    .banner {{ border-radius:16px; overflow:hidden; border:1px solid var(--border); margin-bottom:22px; background:#060c16; }}
    .banner img {{ width:100%; height:auto; display:block; object-fit:contain; }}
    .btn {{ display:inline-block; padding:8px 14px; border-radius:8px; font-weight:700; font-size:13px; border:1px solid var(--border); }}
    .btn-primary {{ background:linear-gradient(135deg,#d4a853,#b5842e); color:#08101c; border-color:#e6bf6d; }}
    .auth-pill {{ font-size:13px; color:var(--muted); padding:6px 12px; border-radius:999px; border:1px solid var(--border); }}
    .auth-pill.ok {{ color:var(--ok); border-color:rgba(52,211,153,0.4); background:rgba(52,211,153,0.1); }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(310px,1fr)); gap:16px; margin-top:18px; }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:18px; display:flex; flex-direction:column; gap:8px; }}
    .card-head {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
    .card-head h3 {{ margin:0; font-size:16px; color:#f2cc7c; }}
    .pid {{ font-family:ui-monospace,monospace; font-size:12px; color:var(--muted); }}
    .card p {{ margin:0; font-size:13px; color:var(--muted); }}
    .badge {{ font-size:11px; font-weight:700; padding:2px 8px; border-radius:999px; background:rgba(212,168,83,0.16); color:#f2cc7c; border:1px solid rgba(212,168,83,0.35); }}
    .links {{ display:flex; gap:14px; font-size:13px; margin-top:auto; padding-top:8px; }}
    pre {{ background:#060c16; border:1px solid var(--border); border-radius:10px; padding:12px 14px; overflow-x:auto; font-size:12px; color:#dbeafe; }}
  </style>
</head>
<body>
  <header>
    <div class="brand"><img src="/assets/logo.png" alt="Logo" /> Roshi's Environment MCP</div>
    <div>{user_block}</div>
  </header>
  <main class="wrap">
    <div class="banner"><img src="/assets/roshi-environment-mcp-header.png" alt="Roshi's Environment MCP" /></div>
    <h1 style="margin:0 0 6px;">Official Roshi MCP Marketplace</h1>
    <p style="color:var(--muted);margin:0 0 14px;">Install locally to manage all Roshi MCPs across Antigravity, Hermes, Codex, Claude Code, OpenClaw, Cursor, and VS Code.</p>
    <pre>git clone https://github.com/RIAEvangelist/roshi-environment-mcp.git
cd roshi-environment-mcp
.\\setup.ps1 -InstallPlugin -StartDaemon   # Windows
bash ./setup.sh --install-plugin --start-daemon  # macOS / Linux</pre>
    <div class="grid">{''.join(cards)}</div>
  </main>
</body>
</html>"""
    return HTMLResponse(html)
