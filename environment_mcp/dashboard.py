"""Self-contained zero-Node localhost Marketplace Dashboard for Roshi's Environment MCP."""

from __future__ import annotations

from .desktop_app import APP_NAME, CANONICAL_URL, render_app_install_widget

_RAW_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Roshi's Environment MCP — Plugin Marketplace &amp; Manager</title>
  <link rel="icon" type="image/png" href="/assets/logo.png" />
  <link rel="manifest" href="/manifest.webmanifest" />
  <style>
    :root {
      --bg: #08101c;
      --bg-elev: #0c1627;
      --card: #0f1b2e;
      --card2: #16243a;
      --border: #253650;
      --gold: #d4a853;
      --gold-bright: #f2cc7c;
      --gold-soft: rgba(212, 168, 83, 0.16);
      --text: #e6eef8;
      --muted: #93a4bc;
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.14);
      --ok: #34d399;
      --ok-soft: rgba(52, 211, 153, 0.14);
      --warn: #f59e0b;
      --warn-soft: rgba(245, 158, 11, 0.15);
      --danger: #f87171;
      --danger-soft: rgba(248, 113, 113, 0.14);
      --purple: #a78bfa;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    * { box-sizing: border-box; }
    html, body { max-width: 100%; overflow-x: clip; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.48;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }
    .skip-link {
      position: fixed;
      top: -120px;
      left: 16px;
      z-index: 120;
      background: var(--gold-bright);
      color: #08101c;
      padding: 10px 14px;
      border-radius: 8px;
      font-weight: 800;
      font-size: 13px;
      border: 2px solid #ffffff;
      text-decoration: none;
      transition: top 0.15s ease;
    }
    .skip-link:focus, .skip-link:focus-visible {
      top: 12px;
      outline: 2px solid var(--accent);
      outline-offset: 2px;
      text-decoration: none;
    }
    :focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      flex-wrap: wrap;
      padding: 12px 24px;
      border-bottom: 1px solid var(--border);
      background: rgba(8, 16, 28, 0.94);
      position: sticky;
      top: 0;
      z-index: 30;
      backdrop-filter: blur(10px);
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      font-weight: 700;
      font-size: 16px;
    }
    .brand img { width: 34px; height: 34px; object-fit: contain; }
    .brand small { display: block; font-size: 11px; font-weight: 500; color: var(--muted); }
    .header-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }

    .btn, button {
      background: var(--card2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 13px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 600;
      font-family: inherit;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }
    .btn:hover, button:hover { border-color: var(--accent); background: #1d2f4a; }
    .btn:disabled, button:disabled { opacity: 0.45; cursor: not-allowed; }
    .btn-primary {
      background: linear-gradient(135deg, #d4a853, #b5842e);
      color: #08101c;
      border-color: #e6bf6d;
    }
    .btn-primary:hover { background: linear-gradient(135deg, #ecc36d, #c69238); border-color: #f8db96; color: #08101c; }
    .btn-accent {
      background: var(--accent-soft);
      color: var(--accent);
      border-color: rgba(56, 189, 248, 0.35);
    }
    .btn-accent:hover { background: rgba(56, 189, 248, 0.24); }
    .btn-danger {
      background: var(--danger-soft);
      color: var(--danger);
      border-color: rgba(248, 113, 113, 0.35);
    }
    .btn-danger:hover { background: rgba(248, 113, 113, 0.24); border-color: var(--danger); }
    .btn-sm { padding: 5px 10px; font-size: 12px; border-radius: 7px; }

    .wrap { max-width: 1320px; margin: 0 auto; padding: 18px 24px 64px; }

    .hero-card {
      position: relative;
      border: 1px solid var(--border);
      border-radius: 16px;
      overflow: hidden;
      background: linear-gradient(135deg, #0b1628 0%, #101f38 55%, #0c172a 100%);
      margin-bottom: 20px;
      display: grid;
      grid-template-columns: 1.15fr 1fr;
      align-items: center;
    }
    @media (max-width: 960px) {
      .hero-card { grid-template-columns: 1fr; }
    }
    .hero-copy { padding: 24px 28px; }
    .hero-eyebrow {
      display: inline-flex; align-items: center; gap: 7px;
      font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
      color: var(--gold); background: var(--gold-soft); border: 1px solid rgba(212,168,83,0.3);
      padding: 4px 10px; border-radius: 999px; margin-bottom: 10px;
    }
    .hero-copy h1 { margin: 0 0 8px; font-size: 26px; line-height: 1.2; }
    .hero-copy p { margin: 0 0 14px; color: var(--muted); font-size: 14px; max-width: 60ch; }
    .hero-media {
      width: 100%;
      background: #060c16;
      display: flex;
      align-items: center;
      justify-content: center;
      border-left: 1px solid var(--border);
    }
    .hero-media img {
      width: 100%;
      height: auto;
      display: block;
      object-fit: contain;
    }

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 12px;
      margin-bottom: 20px;
    }
    .stat {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }
    .stat-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
    .stat-val { font-size: 26px; font-weight: 800; margin-top: 4px; color: var(--text); }
    .stat-val.gold { color: var(--gold); }
    .stat-val.ok { color: var(--ok); }
    .stat-val.warn { color: var(--warn); }
    .stat-val.accent { color: var(--accent); }

    .tabs {
      display: flex;
      gap: 6px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 18px;
      overflow-x: auto;
      padding-bottom: 2px;
    }
    .tab {
      background: transparent;
      border: none;
      border-bottom: 2px solid transparent;
      border-radius: 8px 8px 0 0;
      padding: 10px 16px;
      color: var(--muted);
      font-weight: 600;
      font-size: 14px;
      cursor: pointer;
    }
    .tab:hover { color: var(--text); background: rgba(255,255,255,0.03); border-color: transparent; }
    .tab.active { color: var(--gold); border-bottom-color: var(--gold); background: var(--gold-soft); }

    .toolbar {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
    }
    .filter-group { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
    .pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--muted);
      cursor: pointer;
    }
    .pill.active { background: var(--gold-soft); color: var(--gold-bright); border-color: var(--gold); }
    .search-box {
      box-sizing: border-box;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--text);
      border-radius: 9px;
      padding: 8px 13px;
      font-size: 13px;
      min-width: 220px;
      max-width: 100%;
      outline: none;
    }
    .search-box:focus { border-color: var(--accent); }
    select.search-box { min-width: 165px; }
    .result-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
      font-size: 12.5px;
      color: var(--muted);
    }
    @media (max-width: 720px) {
      header { padding: 10px 12px; }
      .wrap { padding: 14px 12px 48px; min-width: 0; }
      .hero-copy { padding: 16px 14px; }
      .stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .hosting-grid, .form-grid, .market-grid { grid-template-columns: minmax(0, 1fr); }
      .toolbar, .filter-group { width: 100%; }
      .search-box, select.search-box, #mb-query { width: 100%; min-width: 0 !important; }
      .plugin-card, .hosting-box, .panel { min-width: 0; max-inline-size: 100%; overflow-wrap: break-word; }
    }

    .market-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 16px;
    }
    .plugin-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      transition: transform 0.14s ease, border-color 0.14s ease;
    }
    .plugin-card:hover { transform: translateY(-2px); border-color: #365078; }
    .plugin-card.installed { border-color: rgba(52, 211, 153, 0.32); }
    .plugin-card.needs-update { border-color: rgba(245, 158, 11, 0.5); }

    .card-top { display: flex; gap: 14px; align-items: flex-start; }
    .plugin-logo {
      width: 54px; height: 54px; border-radius: 12px; flex: none;
      background: rgba(255,255,255,0.04); border: 1px solid var(--border);
      display: flex; align-items: center; justify-content: center; overflow: hidden;
      padding: 4px;
    }
    .plugin-logo img { width: 100%; height: 100%; object-fit: contain; }
    .card-title-wrap { flex: 1; min-width: 0; }
    .card-title-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .card-title { font-size: 16px; font-weight: 700; margin: 0; }
    .card-id { font-family: var(--mono); font-size: 11px; color: var(--muted); }
    .card-desc { margin: 0; font-size: 13px; color: var(--muted); }

    .badges { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
    .badge {
      font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--card2); color: var(--muted);
    }
    .badge-ok { background: var(--ok-soft); color: var(--ok); border-color: rgba(52,211,153,0.35); }
    .badge-warn { background: var(--warn-soft); color: var(--warn); border-color: rgba(245,158,11,0.4); }
    .badge-gold { background: var(--gold-soft); color: var(--gold-bright); border-color: rgba(212,168,83,0.35); }
    .badge-accent { background: var(--accent-soft); color: var(--accent); border-color: rgba(56,189,248,0.35); }
    .badge-danger { background: var(--danger-soft); color: var(--danger); border-color: rgba(248,113,113,0.35); }

    .host-chips { display: flex; gap: 5px; flex-wrap: wrap; }
    .host-chip {
      font-size: 11px; padding: 2px 7px; border-radius: 6px; font-weight: 600;
      border: 1px solid var(--border); color: #677b96; background: rgba(255,255,255,0.02);
    }
    .host-chip.on {
      color: var(--ok); background: var(--ok-soft); border-color: rgba(52,211,153,0.35);
    }

    .card-meta {
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
      font-size: 12px; color: var(--muted); padding-top: 6px; border-top: 1px solid rgba(37,54,80,0.65);
    }
    .card-actions { display: flex; gap: 7px; flex-wrap: wrap; margin-top: auto; }

    table { width: 100%; border-collapse: collapse; background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
    th, td { text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--border); font-size: 13px; }
    th { background: var(--bg-elev); color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; }
    tr:last-child td { border-bottom: none; }

    .panel {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
      margin-bottom: 16px;
    }
    .panel h3 { margin: 0 0 10px; font-size: 16px; }
    pre.code {
      background: #060c16;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      overflow-x: auto;
      font-family: var(--mono);
      font-size: 12px;
      color: #dbeafe;
      margin: 8px 0;
    }

    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(3, 7, 14, 0.78);
      backdrop-filter: blur(4px); z-index: 60;
      display: none; align-items: center; justify-content: center; padding: 20px;
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      background: var(--bg-elev);
      border: 1px solid var(--border);
      border-radius: 16px;
      width: min(760px, 100%);
      max-height: 90vh;
      overflow-y: auto;
      padding: 22px 24px;
      box-shadow: 0 24px 64px rgba(0,0,0,0.6);
    }
    .modal-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
    .host-checks { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; margin: 10px 0 14px; }
    .host-check {
      display: flex; align-items: center; gap: 8px; padding: 8px 10px;
      border: 1px solid var(--border); border-radius: 8px; background: var(--card); font-size: 13px; cursor: pointer;
    }
    .toast {
      position: fixed; bottom: 20px; right: 20px; z-index: 80;
      background: var(--card2); border: 1px solid var(--gold); color: var(--text);
      padding: 12px 16px; border-radius: 10px; box-shadow: 0 10px 30px rgba(0,0,0,0.5);
      max-width: 420px; font-size: 13px; display: none;
    }
    .toast.show { display: block; }
    .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
    .field label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    .field input { width: 100%; background: var(--bg); border: 1px solid var(--border); color: var(--text); border-radius: 8px; padding: 8px 10px; font-size: 13px; }
    .hidden { display: none !important; }
    .hosting-card {
      background: linear-gradient(135deg, rgba(15, 27, 46, 0.96), rgba(19, 34, 58, 0.94));
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 20px;
      margin-bottom: 20px;
    }
    .hosting-card.intranet-on {
      border-color: rgba(56, 189, 248, 0.55);
      box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.16);
    }
    .hosting-head {
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      margin-bottom: 10px;
    }
    .hosting-title { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .hosting-title h3 { margin: 0; font-size: 15px; color: var(--gold-bright); }
    .hosting-grid {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px;
      margin-top: 10px;
    }
    .hosting-box {
      background: rgba(8, 16, 28, 0.72); border: 1px solid var(--border); border-radius: 10px;
      padding: 10px 12px; font-size: 12.5px;
    }
    .hosting-box strong {
      display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em;
      color: var(--accent); margin-bottom: 5px;
    }
    .hosting-urls { display: flex; flex-direction: column; gap: 4px; font-family: var(--mono); font-size: 12px; }

    /* Zen Mokugyo & Mallet Loader */
    .mokugyo-loader {
      grid-column: 1 / -1;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      padding: 40px 20px; gap: 14px; text-align: center;
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    }
    .mokugyo-stage { position: relative; width: 132px; height: 112px; display: flex; align-items: flex-end; justify-content: center; }
    .mokugyo-body { width: 92px; height: auto; object-fit: contain; transform-origin: center bottom; animation: mokugyo-pulse 1.35s ease-in-out infinite; position: relative; z-index: 2; }
    .mokugyo-mallet { position: absolute; width: 72px; top: 2px; right: 2px; transform-origin: 82% 82%; animation: mallet-tap 1.35s ease-in-out infinite; z-index: 3; }
    .mokugyo-ripple { position: absolute; top: 34px; left: 50%; width: 54px; height: 22px; margin-left: -27px; border-radius: 50%; border: 2px solid var(--gold); opacity: 0; animation: ripple-out 1.35s ease-out infinite; z-index: 1; }
    .mokugyo-ripple.r2 { border-color: var(--accent); animation-delay: 0.14s; }
    @keyframes mallet-tap { 0%, 100% { transform: rotate(22deg); } 44% { transform: rotate(-14deg); } 56% { transform: rotate(10deg); } }
    @keyframes mokugyo-pulse { 0%, 40%, 100% { transform: scale(1); } 48% { transform: scale(1.045, 0.96); } 62% { transform: scale(0.99, 1.01); } }
    @keyframes ripple-out { 0%, 42% { transform: scale(0.5); opacity: 0; } 48% { opacity: 0.85; } 100% { transform: scale(2.15); opacity: 0; } }
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <header>
    <div class="brand">
      <img src="/assets/logo.png" alt="Roshi Environment MCP Logo" onerror="this.onerror=null;this.style.display='none';" />
      <div>
        Roshi's Environment MCP
        <small>https://roshi.env.local &bull; Unified Roshi MCP Marketplace &amp; Multi-Host Manager</small>
      </div>
    </div>
    <div class="header-actions">
      <span id="header-hosting-badge"></span>
      <span id="hf-auth-slot"></span>
      <button id="btn-sync" onclick="syncCatalog()">Refresh Catalog</button>
      <button id="btn-check-updates" onclick="checkForUpdates()">Check Updates (ETag)</button>
      <button id="btn-update-all" class="btn-accent" onclick="updateAll()">Update Outdated</button>
      <button class="btn-primary" onclick="loadAll(true)">Reload</button>
    </div>
  </header>

  <main id="main-content" class="wrap" tabindex="-1">
    <section class="hero-card">
      <div class="hero-copy">
        <span class="hero-eyebrow">Roshi &amp; TWiN Local MCP Ecosystem</span>
        <h1>One Marketplace for Every Roshi MCP</h1>
        <p>
          Discover every official and local Roshi MCP, track installed versions, file drift, isolated Python venvs,
          and live daemons across <strong>Antigravity, Hermes, Codex, Claude Code, OpenClaw, Cursor, and VS Code</strong>
          &mdash; and install, reinstall, update, or uninstall plugins with one click.
        </p>
        <div class="badges" id="hero-host-badges"></div>
      </div>
      <div class="hero-media">
        <img src="/assets/roshi-environment-mcp-header.png" alt="Roshi Environment Sanctuary Banner" onerror="this.onerror=null;this.parentElement.style.display='none';" />
      </div>
    </section>

    <section class="stats-grid" id="stats-grid"></section>

    <section class="panel hidden" id="update-banner" style="border-color:rgba(245,158,11,0.55);background:linear-gradient(135deg,rgba(245,158,11,0.12),rgba(15,27,46,0.95));">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <strong style="color:var(--warn);font-size:14px;" id="update-banner-title">Update Available</strong>
          <div id="update-banner-detail" style="font-size:12.5px;color:var(--muted);margin-top:3px;"></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn-sm" onclick="setFilter('updates');switchTab('marketplace')">View Updates</button>
          <button class="btn-accent btn-sm" onclick="updateAll()">Bulk Update Outdated</button>
        </div>
      </div>
    </section>

    <section class="hosting-card" id="hosting-card">
      <div class="hosting-head">
        <div class="hosting-title">
          <h3>Hosting &amp; Intranet (LAN) Access</h3>
          <span id="hosting-mode-badge" class="badge badge-ok">LOCAL ONLY</span>
          <span id="hosting-auth-badge" class="badge">Local Loopback Only</span>
          <span id="hosting-sm-badge" class="badge">Server Manager: Standalone</span>
        </div>
        <div class="header-actions">
          <button id="btn-hosting-toggle" class="btn-accent btn-sm" onclick="toggleHostingMode()">Enable Intranet (LAN)</button>
          <button id="btn-hosting-rotate" class="btn-sm" onclick="rotateHostingToken()">Rotate Token</button>
          <button id="btn-hosting-reveal" class="btn-sm" onclick="revealHostingToken()">Reveal Token</button>
        </div>
      </div>
      <div id="hosting-summary" style="font-size:13px;color:var(--muted);">Loading hosting status...</div>
      <div class="hosting-grid">
        <div class="hosting-box">
          <strong>Canonical &amp; LAN URLs</strong>
          <div class="hosting-urls" id="hosting-urls"><code>https://roshi.env.local/</code></div>
        </div>
        <div class="hosting-box">
          <strong>Authentication &amp; Token</strong>
          <div id="hosting-token-info" style="color:var(--muted);">Not configured yet</div>
          <div id="hosting-token-revealed" class="hidden" style="margin-top:6px;"></div>
        </div>
        <div class="hosting-box">
          <strong>Phone &amp; Device Share (Offline QR)</strong>
          <div id="hosting-share-box" style="margin-top:6px;">
            <div style="font-size:12.5px;color:var(--muted);">Enable Intranet (LAN) to generate an instant offline QR code &amp; one-click share link for your phone.</div>
          </div>
          <details style="margin-top:8px;font-size:11.5px;color:var(--muted);">
            <summary style="cursor:pointer;">Developer CLI / curl</summary>
            <pre id="hosting-connect-cmd" class="code" style="margin:6px 0 0;padding:8px;font-size:11px;"></pre>
          </details>
        </div>
      </div>
    </section>

    <nav class="tabs" role="tablist" aria-label="Marketplace sections">
      <button id="tabbtn-marketplace" class="tab active" role="tab" aria-selected="true" aria-controls="tab-marketplace" tabindex="0" data-tab="marketplace" onclick="switchTab('marketplace')">Marketplace</button>
      <button id="tabbtn-models" class="tab" role="tab" aria-selected="false" aria-controls="tab-models" tabindex="-1" data-tab="models" onclick="switchTab('models')">Models (Workday Boss)</button>
      <button id="tabbtn-installed" class="tab" role="tab" aria-selected="false" aria-controls="tab-installed" tabindex="-1" data-tab="installed" onclick="switchTab('installed')">Installed &amp; Health</button>
      <button id="tabbtn-hosts" class="tab" role="tab" aria-selected="false" aria-controls="tab-hosts" tabindex="-1" data-tab="hosts" onclick="switchTab('hosts')">AI Hosts</button>
      <button id="tabbtn-sources" class="tab" role="tab" aria-selected="false" aria-controls="tab-sources" tabindex="-1" data-tab="sources" onclick="switchTab('sources')">Sources &amp; Registry</button>
      <button id="tabbtn-history" class="tab" role="tab" aria-selected="false" aria-controls="tab-history" tabindex="-1" data-tab="history" onclick="switchTab('history')">Activity Log</button>
      <button id="tabbtn-connect" class="tab" role="tab" aria-selected="false" aria-controls="tab-connect" tabindex="-1" data-tab="connect" onclick="switchTab('connect')">Connect</button>
    </nav>

    <!-- MARKETPLACE TAB -->
    <section id="tab-marketplace" role="tabpanel" aria-labelledby="tabbtn-marketplace">
      <div class="panel" id="profiles-panel" style="padding:14px 16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
          <div>
            <strong style="color:var(--gold-bright);font-size:14px;">Install Profile Packs</strong>
            <small style="color:var(--muted);display:block;">Core &amp; Standard installs keep Court/Legal and Finance MCPs strictly opt-in.</small>
          </div>
          <span class="badge" id="active-profile-badge">Active Profile: core</span>
        </div>
        <div class="hosting-grid" id="profiles-grid" style="margin-top:0;"></div>
      </div>
      <div class="toolbar">
        <div class="filter-group" id="status-filters">
          <span class="pill active" data-filter="all" onclick="setFilter('all')">All</span>
          <span class="pill" data-filter="core" onclick="setFilter('core')">Core Boot (Auto-Start)</span>
          <span class="pill" data-filter="installed" onclick="setFilter('installed')">Installed</span>
          <span class="pill" data-filter="available" onclick="setFilter('available')">Available</span>
          <span class="pill" data-filter="updates" onclick="setFilter('updates')">Updates / Drift</span>
          <span class="pill" data-filter="daemons" onclick="setFilter('daemons')">Daemons Online</span>
        </div>
        <div class="filter-group" style="width:100%;">
          <select id="profile-select" class="search-box" aria-label="Filter by install profile" onchange="renderMarketplace()">
            <option value="">All Profiles</option>
            <option value="core">Core Boot</option>
            <option value="standard">Standard</option>
            <option value="legal">Legal / Court (Opt-In)</option>
            <option value="finance">Finance (Opt-In)</option>
          </select>
          <select id="category-select" class="search-box" aria-label="Filter by category" onchange="renderMarketplace()">
            <option value="">All Categories</option>
          </select>
          <select id="practice-select" class="search-box" aria-label="Filter by practice area" onchange="renderMarketplace()">
            <option value="">All Practice Areas</option>
          </select>
          <select id="jurisdiction-scope-select" class="search-box" aria-label="Filter by jurisdiction level" onchange="renderMarketplace()">
            <option value="">All Jurisdiction Levels</option>
          </select>
          <select id="jurisdiction-select" class="search-box" aria-label="Filter by jurisdiction" onchange="renderMarketplace()">
            <option value="">All Jurisdictions</option>
          </select>
          <input id="search-input" class="search-box" type="search" aria-label="Search Roshi MCPs" placeholder="Search MCPs, practice, county/state/federal, skills..." oninput="renderMarketplace()" />
          <button id="reset-filters-btn" class="btn-sm" type="button" onclick="resetMarketplaceFilters()">Reset Filters</button>
        </div>
      </div>
      <div class="result-bar">
        <span id="market-result-count" role="status" aria-live="polite">Loading Roshi MCP catalog...</span>
      </div>
      <div class="market-grid" id="market-grid">
        <div class="mokugyo-loader">
          <div class="mokugyo-stage">
            <div class="mokugyo-ripple"></div>
            <div class="mokugyo-ripple r2"></div>
            <img class="mokugyo-body" src="/assets/mokugyo.png" alt="Loading" onerror="this.onerror=null;this.style.display='none';" />
            <img class="mokugyo-mallet" src="/assets/mokugyo-mallet.png" alt="" onerror="this.onerror=null;this.style.display='none';" />
          </div>
          <div style="font-weight:700;color:var(--gold-bright);">Scanning Roshi MCP Marketplace &amp; AI Hosts...</div>
          <small style="color:var(--muted);">Checking installed versions, drift hashes, and live daemons</small>
        </div>
      </div>
    </section>

    <!-- INSTALLED & HEALTH TAB -->
    <section id="tab-installed" class="hidden" role="tabpanel" aria-labelledby="tabbtn-installed">
      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
          <div>
            <h3 style="margin:0;">Installed Roshi MCPs &amp; Drift Matrix</h3>
            <small style="color:var(--muted);">Compares installed plugin bundles against catalog &amp; local source repos, checks cached venvs and live daemon health.</small>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <span id="root-service-badge" class="badge">Boot Service: checking...</span>
            <button class="btn-sm" onclick="ensureCoreServices()" title="Ensure OS boot service and all 4 Core Boot Quartet services are installed and running">Ensure Core Services</button>
            <button class="btn-accent btn-sm" onclick="updateAll()">Update All Outdated / Drifted</button>
          </div>
        </div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Plugin</th>
                <th>Installed</th>
                <th>Latest</th>
                <th>State</th>
                <th>Hosts</th>
                <th>Venv</th>
                <th>Daemon</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody id="installed-tbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- AI HOSTS TAB -->
    <section id="tab-hosts" class="hidden" role="tabpanel" aria-labelledby="tabbtn-hosts">
      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
          <div>
            <h3 style="margin:0;">Connected AI Hosts on This Machine</h3>
            <small style="color:var(--muted);">First-class support for Antigravity, Hermes, OpenClaw, Codex, Claude Code, Cursor, and VS Code / Copilot.</small>
          </div>
          <button class="btn-accent btn-sm" onclick="exportManifests()">Export Unified Marketplace Manifests</button>
        </div>
        <div class="market-grid" id="hosts-grid"></div>
      </div>
    </section>

    <!-- SOURCES & REGISTRY TAB -->
    <section id="tab-sources" class="hidden" role="tabpanel" aria-labelledby="tabbtn-sources">
      <div class="panel">
        <h3>Registry Feeds &amp; Discovery Sources</h3>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr><th>Feed</th><th>Kind</th><th>Target</th><th>Status</th><th>Last Synced</th></tr>
            </thead>
            <tbody id="feeds-tbody"></tbody>
          </table>
        </div>
      </div>
      <div class="panel">
        <h3>Register a Custom Roshi MCP</h3>
        <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">Add a private, team, or experimental Roshi MCP so it appears in the marketplace and can be installed across hosts.</p>
        <div class="form-grid">
          <div class="field"><label>Plugin ID *</label><input id="c-id" placeholder="roshi-my-plugin-mcp" /></div>
          <div class="field"><label>Display Name</label><input id="c-name" placeholder="Roshi's My Plugin MCP" /></div>
          <div class="field"><label>Category</label><input id="c-cat" value="Custom" /></div>
          <div class="field"><label>Repository URL</label><input id="c-repo" placeholder="https://github.com/..." /></div>
          <div class="field"><label>Version</label><input id="c-ver" value="0.1.0" /></div>
          <div class="field"><label>Description</label><input id="c-desc" placeholder="What this Roshi MCP does..." /></div>
        </div>
        <div style="margin-top:12px;">
          <button class="btn-primary" onclick="registerCustomPlugin()">Add to Marketplace</button>
        </div>
      </div>
    </section>

    <!-- ACTIVITY LOG TAB -->
    <section id="tab-history" class="hidden" role="tabpanel" aria-labelledby="tabbtn-history">
      <div class="panel">
        <h3>Installation &amp; Sync Activity Ledger</h3>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr><th>Time</th><th>Plugin</th><th>Action</th><th>Hosts</th><th>Version</th><th>Status</th><th>Summary</th></tr>
            </thead>
            <tbody id="history-tbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- MODELS (WORKDAY BOSS) TAB -->
    <section id="tab-models" class="hidden" role="tabpanel" aria-labelledby="tabbtn-models">
      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
          <div>
            <h3 style="margin:0;">Boss of the Model Work Day &mdash; Full Model CRUD</h3>
            <small style="color:var(--muted);">
              Orchestrates local AI models, Hugging Face &amp; Ollama pulls, reinstalls, runners, and workday stacks via
              <a href="https://roshi.models.local/" target="_blank" rel="noopener" style="color:var(--accent);">Roshi's Model Manager</a>.
            </small>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <span id="mm-status-badge" class="badge">Checking Model Manager...</span>
            <span id="mm-vram-badge" class="badge">VRAM: --</span>
            <button class="btn-sm" onclick="ensureModelManagerDaemon()">Start Model Manager</button>
            <button class="btn-sm" onclick="scanLocalModels()">Scan Disks</button>
            <button class="btn-danger btn-sm" onclick="stopWorkdayModels()">Stop All (End Workday)</button>
            <button class="btn-primary btn-sm" onclick="loadModelsBoss(true)">Refresh</button>
          </div>
        </div>

        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">
          <input id="mb-query" class="search-box" style="flex:1;min-width:260px;" type="search" placeholder="Task ('coding', 'asr', 'tts', 'vlm', 'embeddings') or model URI ('ollama://...', 'hf://...')" onkeydown="if(event.key==='Enter') searchModelsBoss()" />
          <button class="btn-accent" onclick="searchModelsBoss()">Search Local + HF</button>
          <button class="btn-primary" onclick="ensureModelBoss(false)">Start / Ensure</button>
          <button class="btn-sm" onclick="ensureModelBoss(true)" title="Pull missing model automatically if not installed">Ensure + Auto-Install</button>
        </div>

        <div id="mb-loader" class="mokugyo-loader hidden" style="margin-bottom:14px;">
          <div class="mokugyo-stage">
            <div class="mokugyo-ripple"></div>
            <div class="mokugyo-ripple r2"></div>
            <img class="mokugyo-body" src="/assets/mokugyo.png" alt="Loading" onerror="this.onerror=null;this.style.display='none';" />
            <img class="mokugyo-mallet" src="/assets/mokugyo-mallet.png" alt="" onerror="this.onerror=null;this.style.display='none';" />
          </div>
          <div id="mb-loader-title" style="font-weight:700;color:var(--gold-bright);">Working on local models...</div>
          <small id="mb-loader-sub" style="color:var(--muted);">Coordinating with Roshi's Model Manager</small>
        </div>

        <div id="mb-search-results" class="hidden" style="margin-bottom:16px;"></div>
      </div>

      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
          <div>
            <h3 style="margin:0;">Workday Model Stacks</h3>
            <small style="color:var(--muted);">Launch a full team of models for your work session in one click.</small>
          </div>
        </div>
        <div class="market-grid" id="mb-stacks-grid" style="margin-bottom:14px;"></div>
        <details style="background:rgba(8,16,28,0.65);border:1px solid var(--border);border-radius:10px;padding:10px 14px;">
          <summary style="cursor:pointer;color:var(--accent);font-weight:600;font-size:13px;">+ Create / Save Custom Workday Stack</summary>
          <div class="form-grid" style="margin-top:10px;">
            <div class="field"><label>Stack Name *</label><input id="mb-stack-name" placeholder="morning-research" /></div>
            <div class="field"><label>Tasks or Models (comma-separated) *</label><input id="mb-stack-items" placeholder="coding, embeddings, vlm" /></div>
            <div class="field"><label>Description</label><input id="mb-stack-desc" placeholder="My daily coding &amp; vision stack" /></div>
          </div>
          <div style="margin-top:10px;">
            <button class="btn-primary btn-sm" onclick="saveWorkdayStack()">Save Stack</button>
          </div>
        </details>
      </div>

      <div class="panel">
        <h3 style="margin:0 0 10px;">Running AI Models</h3>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr><th>Model</th><th>Runner</th><th>VRAM</th><th>Leases</th><th>Endpoint</th><th>Actions</th></tr>
            </thead>
            <tbody id="mb-running-tbody"><tr><td colspan="6" style="color:var(--muted);">Click Models tab to load live status.</td></tr></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <h3 style="margin:0 0 10px;">Installed Local Models (CRUD)</h3>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr><th>Model</th><th>Modality</th><th>Runner / Source</th><th>Size</th><th>Actions</th></tr>
            </thead>
            <tbody id="mb-installed-tbody"><tr><td colspan="5" style="color:var(--muted);">No models loaded yet.</td></tr></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- CONNECT TAB -->
    <section id="tab-connect" class="hidden" role="tabpanel" aria-labelledby="tabbtn-connect">
      <div id="connect-panels"></div>
    </section>
  </main>

  <!-- DETAIL & INSTALL MODAL -->
  <div class="modal-backdrop" id="detail-modal" onclick="if(event.target===this) closeModal()">
    <div class="modal" id="modal-content" role="dialog" aria-modal="true" aria-label="Plugin details and hosts"></div>
  </div>

  <div class="toast" id="toast" role="status" aria-live="polite"></div>

  <script>
    function syncEnvironmentDashboardLocale() {
      const supported = ['en', 'es', 'zh-Hans', 'hi', 'ar', 'pt', 'fr', 'ja', 'ko', 'de'];
      let chosen = null;
      try {
        const q = new URLSearchParams(window.location.search || '').get('lang');
        if (q) chosen = q.trim();
      } catch (_) {}
      if (!chosen) {
        try {
          chosen = window.localStorage.getItem('roshi_environment_site_lang');
        } catch (_) {}
      }
      if (!chosen && typeof navigator !== 'undefined') {
        const langs = Array.isArray(navigator.languages) && navigator.languages.length ? navigator.languages : (navigator.language ? [navigator.language] : []);
        for (const raw of langs) {
          const lower = String(raw || '').toLowerCase();
          const exact = supported.find(c => c.toLowerCase() === lower);
          if (exact) { chosen = exact; break; }
          try {
            if (typeof Intl !== 'undefined' && typeof Intl.Locale === 'function') {
              const loc = new Intl.Locale(raw).maximize();
              if (loc.language === 'zh') { chosen = 'zh-Hans'; break; }
              if (supported.includes(loc.language)) { chosen = loc.language; break; }
            }
          } catch (_) {}
          const base = lower.split('-')[0];
          if (base === 'zh') { chosen = 'zh-Hans'; break; }
          if (supported.includes(base)) { chosen = base; break; }
        }
      }
      const locale = supported.includes(chosen) ? chosen : 'en';
      document.documentElement.lang = locale;
      document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr';
    }
    syncEnvironmentDashboardLocale();

    let STATE = { snapshot: null, history: [], connect: null, hosting: null, filter: 'all', activeTab: 'marketplace' };

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function showToast(msg, duration = 4200) {
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.add('show');
      clearTimeout(el._t);
      el._t = setTimeout(() => el.classList.remove('show'), duration);
    }

    async function api(path, method = 'GET', body = null) {
      const opts = { method, headers: {} };
      if (body !== null) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
      const res = await fetch(path, opts);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || data.detail || 'Request failed');
      return data;
    }

    function switchTab(tab) {
      STATE.activeTab = tab;
      document.querySelectorAll('.tab').forEach(b => {
        const active = b.dataset.tab === tab;
        b.classList.toggle('active', active);
        b.setAttribute('aria-selected', active ? 'true' : 'false');
        b.setAttribute('tabindex', active ? '0' : '-1');
      });
      ['marketplace','models','installed','hosts','sources','history','connect'].forEach(t => {
        const el = document.getElementById('tab-' + t);
        if (el) el.classList.toggle('hidden', t !== tab);
      });
      if (tab === 'models' && !STATE.modelsBoss) {
        loadModelsBoss(true);
      }
    }

    (function wireTabKeyboardNav() {
      const tablist = document.querySelector('[role="tablist"]');
      if (!tablist) return;
      tablist.addEventListener('keydown', function (ev) {
        const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
        const idx = tabs.indexOf(document.activeElement);
        if (idx < 0 || !tabs.length) return;
        const rtl = (document.documentElement.dir || '').toLowerCase() === 'rtl';
        let next = -1;
        if (ev.key === 'ArrowRight') next = rtl ? (idx - 1 + tabs.length) % tabs.length : (idx + 1) % tabs.length;
        else if (ev.key === 'ArrowLeft') next = rtl ? (idx + 1) % tabs.length : (idx - 1 + tabs.length) % tabs.length;
        else if (ev.key === 'Home') next = 0;
        else if (ev.key === 'End') next = tabs.length - 1;
        if (next >= 0) {
          ev.preventDefault();
          const target = tabs[next];
          switchTab(target.dataset.tab);
          target.focus();
        }
      });
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape') {
          const m = document.getElementById('detail-modal');
          if (m && m.classList.contains('open') && typeof closeModal === 'function') {
            closeModal();
          }
        }
      });
    })();

    function setFilter(f) {
      STATE.filter = f;
      document.querySelectorAll('#status-filters .pill').forEach(p => p.classList.toggle('active', p.dataset.filter === f));
      renderMarketplace();
    }

    function stateBadge(p) {
      if (p.install_state === 'up_to_date') return '<span class="badge badge-ok">Installed &bull; Up to Date</span>';
      if (p.install_state === 'update_available') {
        const tag = p.remote_release_tag ? ` (${esc(p.remote_release_tag)})` : '';
        const commitHint = p.commit_behind && p.remote_commit ? ` &bull; ${esc(p.remote_commit.slice(0, 7))}` : '';
        return `<span class="badge badge-warn">Update Available: v${esc(p.installed_version || '?')} &rarr; v${esc(p.latest_version || '?')}${tag}${commitHint}</span>`;
      }
      if (p.install_state === 'drifted') return '<span class="badge badge-warn">Local Drift &bull; Reinstall Recommended</span>';
      if (p.install_state === 'local_ahead') return '<span class="badge badge-accent">Installed (Local Ahead)</span>';
      if (p.install_state === 'legacy_installed') return '<span class="badge badge-danger">Legacy Installed</span>';
      if (p.status === 'legacy') return '<span class="badge">Legacy</span>';
      return '<span class="badge">Available</span>';
    }

    function renderStats() {
      const s = STATE.snapshot.summary;
      document.getElementById('stats-grid').innerHTML = `
        <div class="stat"><div class="stat-label">Marketplace Catalog</div><div class="stat-val gold">${s.total_catalog}</div></div>
        <div class="stat"><div class="stat-label">Installed on System</div><div class="stat-val ok">${s.installed_count}</div></div>
        <div class="stat"><div class="stat-label">Available to Install</div><div class="stat-val accent">${s.available_count}</div></div>
        <div class="stat"><div class="stat-label">Updates / Drift</div><div class="stat-val ${s.updates_or_drift_count ? 'warn' : ''}">${s.updates_or_drift_count}</div></div>
        <div class="stat"><div class="stat-label">Daemons Online</div><div class="stat-val ok">${s.daemons_online_count}</div></div>
        <div class="stat"><div class="stat-label">Detected AI Hosts</div><div class="stat-val">${s.detected_hosts.length}</div></div>
      `;
      const updBtn = document.getElementById('btn-update-all');
      if (updBtn) {
        updBtn.textContent = s.updates_or_drift_count ? `Update Outdated (${s.updates_or_drift_count})` : 'Update Outdated';
      }
      const banner = document.getElementById('update-banner');
      if (banner) {
        const outdated = (STATE.snapshot.plugins || []).filter(p => p.installed && p.needs_update);
        if (outdated.length) {
          banner.classList.remove('hidden');
          document.getElementById('update-banner-title').textContent = `Update Available for ${outdated.length} Installed Roshi MCP(s)`;
          const names = outdated.slice(0, 5).map(p => p.id + (p.remote_release_tag ? ` ${p.remote_release_tag}` : '')).join(', ');
          document.getElementById('update-banner-detail').textContent = `${names}${outdated.length > 5 ? ` (+${outdated.length - 5} more)` : ''} — Active sessions are preserved and never silently restarted.`;
        } else {
          banner.classList.add('hidden');
        }
      }
      const profBadge = document.getElementById('active-profile-badge');
      if (profBadge && s.active_install_profile) {
        profBadge.textContent = `Active Profile: ${s.active_install_profile}`;
      }
      const profGrid = document.getElementById('profiles-grid');
      if (profGrid && STATE.snapshot.profiles) {
        profGrid.innerHTML = STATE.snapshot.profiles.map(pr => `
          <div class="hosting-box" style="display:flex;flex-direction:column;gap:6px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <strong style="margin:0;">${esc(pr.label)}</strong>
              ${pr.opt_in_required ? '<span class="badge badge-warn">Opt-In</span>' : '<span class="badge badge-ok">Default-Safe</span>'}
            </div>
            <div style="font-size:12px;color:var(--muted);flex:1;">${esc(pr.description)}</div>
            <div style="font-size:11.5px;color:var(--text);">${pr.installed_count}/${pr.plugin_count} installed</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px;">
              <button class="btn-sm" onclick="installProfilePack(${jsArg(pr.id)}, true)">Preview</button>
              <button class="${pr.opt_in_required ? 'btn-accent' : 'btn-primary'} btn-sm" onclick="installProfilePack(${jsArg(pr.id)}, false)">Install ${esc(pr.id)}</button>
            </div>
          </div>
        `).join('');
      }
      const hostBadges = Object.values(STATE.snapshot.hosts).map(h =>
        `<span class="badge ${h.detected ? 'badge-ok' : ''}">${esc(h.name)}: ${h.count}</span>`
      ).join('');
      document.getElementById('hero-host-badges').innerHTML = hostBadges;

      const catSel = document.getElementById('category-select');
      const curCat = catSel.value;
      const catCounts = (s.facet_counts && s.facet_counts.categories) || {};
      catSel.innerHTML = '<option value="">All Categories</option>' +
        (s.categories || []).map(c => `<option value="${esc(c)}">${esc(c)}${catCounts[c] ? ` (${catCounts[c]})` : ''}</option>`).join('');
      catSel.value = curCat;

      const paSel = document.getElementById('practice-select');
      if (paSel) {
        const curPa = paSel.value;
        const paCounts = (s.facet_counts && s.facet_counts.practice_areas) || {};
        paSel.innerHTML = '<option value="">All Practice Areas</option>' +
          (s.practice_areas || []).map(pa => `<option value="${esc(pa)}">${esc(pa)}${paCounts[pa] ? ` (${paCounts[pa]})` : ''}</option>`).join('');
        paSel.value = curPa;
      }

      const scopeSel = document.getElementById('jurisdiction-scope-select');
      if (scopeSel) {
        const curScope = scopeSel.value;
        const labels = s.jurisdiction_scope_labels || {};
        const scopeCounts = (s.facet_counts && s.facet_counts.jurisdiction_tiers) || {};
        scopeSel.innerHTML = '<option value="">All Jurisdiction Levels</option>' +
          (s.jurisdiction_tiers || []).map(t => `<option value="${esc(t)}">${esc(labels[t] || t)}${scopeCounts[t] ? ` (${scopeCounts[t]})` : ''}</option>`).join('');
        scopeSel.value = curScope;
      }

      const jurSel = document.getElementById('jurisdiction-select');
      if (jurSel) {
        const curJur = jurSel.value;
        const jurCounts = (s.facet_counts && s.facet_counts.jurisdictions) || {};
        jurSel.innerHTML = '<option value="">All Jurisdictions</option>' +
          (s.jurisdictions || []).map(j => `<option value="${esc(j)}">${esc(j)}${jurCounts[j] ? ` (${jurCounts[j]})` : ''}</option>`).join('');
        jurSel.value = curJur;
      }
    }

    function resetMarketplaceFilters() {
      STATE.filter = 'all';
      document.querySelectorAll('#status-filters .pill').forEach(p => p.classList.toggle('active', p.dataset.filter === 'all'));
      ['profile-select', 'category-select', 'practice-select', 'jurisdiction-scope-select', 'jurisdiction-select', 'search-input'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = '';
      });
      renderMarketplace();
    }

    function renderMarketplace() {
      const q = (document.getElementById('search-input').value || '').trim().toLowerCase();
      const cat = document.getElementById('category-select').value;
      const prof = (document.getElementById('profile-select')?.value || '').trim();
      const pa = (document.getElementById('practice-select')?.value || '').trim();
      const jScope = (document.getElementById('jurisdiction-scope-select')?.value || '').trim();
      const jur = (document.getElementById('jurisdiction-select')?.value || '').trim();
      const totalAll = STATE.snapshot.plugins.length;
      let list = STATE.snapshot.plugins;
      if (STATE.filter === 'core') list = list.filter(p => p.core_boot || p.auto_start);
      else if (STATE.filter === 'installed') list = list.filter(p => p.installed);
      else if (STATE.filter === 'available') list = list.filter(p => !p.installed && p.status !== 'legacy');
      else if (STATE.filter === 'updates') list = list.filter(p => p.needs_update);
      else if (STATE.filter === 'daemons') list = list.filter(p => p.daemon_online);
      if (cat) list = list.filter(p => p.category === cat);
      if (prof) list = list.filter(p => (p.install_profile || 'standard') === prof);
      if (pa) list = list.filter(p => (p.practice_areas || []).includes(pa));
      if (jScope) list = list.filter(p => p.jurisdiction_scope === jScope || (p.jurisdiction_tiers || []).includes(jScope));
      if (jur) list = list.filter(p => (p.jurisdictions || []).includes(jur));
      if (q) {
        list = list.filter(p =>
          (
            p.id + ' ' + p.display_name + ' ' + p.category + ' ' + p.description + ' ' +
            (p.tags || []).join(' ') + ' ' + (p.skills || []).join(' ') + ' ' +
            (p.practice_areas || []).join(' ') + ' ' + (p.jurisdictions || []).join(' ') + ' ' +
            (p.jurisdiction_tiers || []).join(' ')
          ).toLowerCase().includes(q)
        );
      }

      const countEl = document.getElementById('market-result-count');
      if (countEl) {
        countEl.textContent = `Showing ${list.length} of ${totalAll} Roshi MCPs`;
      }

      const grid = document.getElementById('market-grid');
      if (!list.length) {
        grid.innerHTML = '<div class="panel" style="grid-column:1/-1;text-align:center;color:var(--muted);">No Roshi MCPs match this filter.</div>';
        return;
      }

      grid.innerHTML = list.map(p => {
        const hostChips = Object.values(p.hosts).map(h =>
          `<span class="host-chip ${h.installed ? 'on' : ''}">${esc(h.host === 'claude_code' ? 'Claude' : h.host === 'antigravity' ? 'Antigravity' : h.host === 'vscode' ? 'VS Code' : h.host.charAt(0).toUpperCase() + h.host.slice(1))}</span>`
        ).join('');

        const daemonBadge = p.daemon_online
          ? `<a href="${esc(p.daemon_url || (p.local_hostname ? `https://${p.local_hostname}/` : '#'))}" target="_blank" class="badge badge-ok" style="text-decoration:none;">&#9679; Live (${esc(p.local_hostname || 'online')})</a>`
          : (p.has_daemon ? `<span class="badge">Daemon (${esc(p.local_hostname || 'stopped')})</span>` : '');

        const canRunSvc = Boolean(p.has_daemon || p.local_hostname);
        const svcButtons = (p.installed && canRunSvc)
          ? `
            ${p.daemon_online
              ? (p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger btn-sm" onclick="mcpServiceAction('${esc(p.id)}','stop')">Stop</button>` : '')
              : `<button class="btn-primary btn-sm" onclick="mcpServiceAction('${esc(p.id)}','start')">Start</button>`}
            <button class="btn-accent btn-sm" onclick="mcpServiceAction('${esc(p.id)}','open')">Open App</button>
          `
          : '';

        const actions = p.installed
          ? `
            ${svcButtons}
            ${p.needs_update ? `<button class="btn-primary btn-sm" onclick="quickAction('${esc(p.id)}','update')">Update</button>` : ''}
            <button class="btn-sm" onclick="openModal('${esc(p.id)}')">Manage / Hosts</button>
          `
          : `
            <button class="btn-primary btn-sm" onclick="quickAction('${esc(p.id)}','install')">Install</button>
            <button class="btn-sm" onclick="openModal('${esc(p.id)}')">Details &amp; Hosts</button>
          `;

        return `
          <article class="plugin-card ${p.installed ? 'installed' : ''} ${p.needs_update ? 'needs-update' : ''}">
            <div class="card-top">
              <div class="plugin-logo">
                <img src="${esc(p.logo_url)}" alt="${esc(p.display_name)}" loading="lazy" decoding="async" onerror="this.onerror=null;this.src='/assets/logo.png';" />
              </div>
              <div class="card-title-wrap">
                <div class="card-title-row">
                  <h3 class="card-title">${esc(p.display_name)}</h3>
                </div>
                <div class="card-id">${esc(p.id)} &bull; v${esc(p.installed_version || p.latest_version || '0.1.0')}</div>
              </div>
            </div>
            <div class="badges">
              ${stateBadge(p)}
              ${(p.core_boot || p.auto_start) ? '<span class="badge badge-gold" title="Starts automatically with the system">&#9733; Core Boot</span>' : ''}
              ${p.opt_in_required ? `<span class="badge badge-warn" title="Strict opt-in profile (${esc(p.install_profile)})">Opt-In: ${esc(p.install_profile)}</span>` : `<span class="badge">${esc(p.install_profile || 'standard')}</span>`}
              <span class="badge badge-gold">${esc(p.category)}</span>
              ${p.jurisdiction_scope ? `<span class="badge badge-accent">${esc((STATE.snapshot.summary.jurisdiction_scope_labels || {})[p.jurisdiction_scope] || p.jurisdiction_scope)}</span>` : ''}
              ${daemonBadge}
            </div>
            <p class="card-desc">${esc(p.tagline || p.description)}</p>
            ${(p.jurisdictions && p.jurisdictions.length) ? `<div style="font-size:11.5px;color:var(--muted);"><strong>Scope:</strong> ${esc(p.jurisdictions.slice(0, 3).join(' · '))}${p.jurisdictions.length > 3 ? ` (+${p.jurisdictions.length - 3})` : ''}</div>` : ''}
            <div class="host-chips">${hostChips}</div>
            <div class="card-meta">
              <span>${p.local_hostname ? `<code>${esc(p.local_hostname)}</code>` : ''}</span>
              <span>${p.local_repo_path ? 'Local repo linked' : 'GitHub source'}</span>
            </div>
            <div class="card-actions">${actions}</div>
          </article>
        `;
      }).join('');
    }

    function renderInstalledTable() {
      const rows = STATE.snapshot.plugins.filter(p => p.installed);
      const tbody = document.getElementById('installed-tbody');
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--muted);">No Roshi MCPs installed yet.</td></tr>';
        return;
      }
      tbody.innerHTML = rows.map(p => `
        <tr>
          <td><strong>${esc(p.display_name)}</strong> ${(p.core_boot || p.auto_start) ? '<span class="badge badge-gold" style="margin-left:4px;">&#9733; Core Boot</span>' : ''}<br/><span class="card-id">${esc(p.id)}</span></td>
          <td><code>v${esc(p.installed_version || '?')}</code></td>
          <td><code>v${esc(p.latest_version || '?')}</code></td>
          <td>${stateBadge(p)}</td>
          <td>${(p.installed_hosts || []).map(h => `<span class="badge badge-ok">${esc(h)}</span>`).join(' ')}</td>
          <td>${p.venv && p.venv.ready ? '<span class="badge badge-ok">Ready</span>' : (p.venv && p.venv.exists ? '<span class="badge badge-warn">Partial</span>' : '<span class="badge">Lazy</span>')}</td>
          <td>${p.daemon_online ? `<a href="${esc(p.daemon_url || (p.local_hostname ? `https://${p.local_hostname}/` : '#'))}" target="_blank" class="badge badge-ok">Online (${esc(p.local_hostname || 'live')})</a>` : (p.has_daemon ? '<span class="badge">Stopped</span>' : '<span class="badge">Stdio</span>')}</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              ${(p.has_daemon || p.local_hostname) ? (p.daemon_online ? (p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger btn-sm" onclick="mcpServiceAction('${esc(p.id)}','stop')">Stop</button>` : '') : `<button class="btn-primary btn-sm" onclick="mcpServiceAction('${esc(p.id)}','start')">Start</button>`) : ''}
              ${(p.has_daemon || p.local_hostname) ? `<button class="btn-accent btn-sm" onclick="mcpServiceAction('${esc(p.id)}','open')">Open</button>` : ''}
              ${p.needs_update ? `<button class="btn-primary btn-sm" onclick="quickAction('${esc(p.id)}','update')">Update</button>` : ''}
              <button class="btn-sm" onclick="openModal('${esc(p.id)}')">Manage</button>
              ${p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger btn-sm" onclick="quickUninstall('${esc(p.id)}')">Uninstall</button>` : ''}
            </div>
          </td>
        </tr>
      `).join('');
    }

    function renderHosts() {
      const grid = document.getElementById('hosts-grid');
      grid.innerHTML = Object.values(STATE.snapshot.hosts).map(h => `
        <div class="plugin-card ${h.detected ? 'installed' : ''}">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 style="margin:0;">${esc(h.name)}</h3>
            <span class="badge ${h.detected ? 'badge-ok' : ''}">${h.detected ? 'Detected' : 'Not Detected'}</span>
          </div>
          <div class="card-id">${esc(h.plugins_dir || h.config_file)}</div>
          <div style="font-size:13px;color:var(--muted);">Registered Roshi MCPs: <strong style="color:var(--text);">${h.count}</strong></div>
          <div class="badges">${Object.keys(h.registered_plugins || {}).map(k => `<span class="badge badge-accent">${esc(k)}</span>`).join('') || '<span class="badge">None yet</span>'}</div>
          <div class="card-actions">
            <button class="btn-accent btn-sm" onclick="syncHost('${esc(h.id)}')">Sync All Installed Roshi MCPs to ${esc(h.name)}</button>
          </div>
        </div>
      `).join('');
    }

    function renderSources() {
      const tbody = document.getElementById('feeds-tbody');
      tbody.innerHTML = (STATE.snapshot.feeds || []).map(f => `
        <tr>
          <td><strong>${esc(f.name)}</strong><br/><span class="card-id">${esc(f.feed_id)}</span></td>
          <td><span class="badge badge-gold">${esc(f.kind)}</span></td>
          <td style="font-family:var(--mono);font-size:12px;word-break:break-all;">${esc(f.target)}</td>
          <td><span class="badge ${f.last_status === 'ok' ? 'badge-ok' : (f.last_status ? 'badge-warn' : '')}">${esc(f.last_status || 'pending')}</span>${f.last_error ? `<br/><small style="color:var(--warn)">${esc(f.last_error.slice(0,120))}</small>` : ''}</td>
          <td>${f.last_synced_at ? new Date(f.last_synced_at * 1000).toLocaleString() : 'Never'}</td>
        </tr>
      `).join('');
    }

    function renderHistory() {
      const tbody = document.getElementById('history-tbody');
      if (!STATE.history.length) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--muted);">No operations logged yet.</td></tr>';
        return;
      }
      tbody.innerHTML = STATE.history.map(h => `
        <tr>
          <td style="white-space:nowrap;">${new Date(h.created_at * 1000).toLocaleString()}</td>
          <td><code>${esc(h.plugin_id)}</code></td>
          <td><span class="badge badge-accent">${esc(h.action)}</span></td>
          <td>${(h.hosts || []).map(x => `<span class="badge">${esc(x)}</span>`).join(' ')}</td>
          <td><code>${esc(h.version_before || '-')} &rarr; ${esc(h.version_after || '-')}</code></td>
          <td><span class="badge ${h.status === 'ok' ? 'badge-ok' : (h.status === 'dry_run' ? 'badge-gold' : 'badge-danger')}">${esc(h.status)}</span></td>
          <td>${esc(h.summary)}</td>
        </tr>
      `).join('');
    }

    function renderConnect() {
      if (!STATE.connect) return;
      const c = STATE.connect.clients;
      document.getElementById('connect-panels').innerHTML = `
        <div class="panel">
          <h3>Antigravity</h3>
          <pre class="code">${esc(c.antigravity.setup_windows)}\n# macOS / Linux:\n${esc(c.antigravity.setup_unix)}</pre>
        </div>
        <div class="panel">
          <h3>Hermes Agent (First-Class Local / Open-Source AI)</h3>
          <small style="color:var(--muted);">Add to <code>${esc(c.hermes.config_file)}</code>:</small>
          <pre class="code">${esc(c.hermes.yaml)}</pre>
        </div>
        <div class="panel">
          <h3>OpenAI Codex</h3>
          <small style="color:var(--muted);">Add to <code>${esc(c.codex.config_file)}</code>:</small>
          <pre class="code">${esc(c.codex.toml)}</pre>
        </div>
        <div class="panel">
          <h3>Claude Code &amp; OpenClaw</h3>
          <pre class="code">${esc(c.claude_code.cli)}\n\n${esc(c.claude_code.mcp_json)}</pre>
        </div>
        <div class="panel">
          <h3>VS Code / GitHub Copilot</h3>
          <pre class="code">${esc(c.vscode_copilot.mcp_json)}</pre>
        </div>
        <div class="panel">
          <h3>Standalone CLI &amp; Local HTTPS REST API</h3>
          <pre class="code">${esc(c.cli_and_rest.cli_list)}\n${esc(c.cli_and_rest.cli_install)}\n${esc(c.cli_and_rest.cli_update_all)}\n\n# REST API:\n${esc(c.cli_and_rest.curl_marketplace)}\n${esc(c.cli_and_rest.curl_install)}</pre>
        </div>
      `;
    }

    async function openModal(pluginId) {
      const p = await api('/api/v1/plugins/' + encodeURIComponent(pluginId));
      const hostChecks = Object.values(p.hosts).map(h => `
        <label class="host-check">
          <input type="checkbox" class="modal-host-cb" value="${esc(h.host)}" ${h.installed || (h.host === 'antigravity' && !p.installed) ? 'checked' : ''} />
          <span>${esc(h.name)} ${h.installed ? '&#10003;' : ''}</span>
        </label>
      `).join('');

      document.getElementById('modal-content').innerHTML = `
        <div class="modal-header">
          <div style="display:flex;gap:14px;align-items:center;">
            <div class="plugin-logo"><img src="${esc(p.logo_url)}" onerror="this.onerror=null;this.src='/assets/logo.png';" /></div>
            <div>
              <h2 style="margin:0;font-size:20px;">${esc(p.display_name)}</h2>
              <div class="card-id">${esc(p.id)} &bull; Installed: v${esc(p.installed_version || 'none')} &bull; Latest: v${esc(p.latest_version || '?')}</div>
            </div>
          </div>
          <button class="btn-sm" onclick="closeModal()">Close</button>
        </div>
        <div class="badges" style="margin-bottom:12px;">
          ${stateBadge(p)}
          ${(p.core_boot || p.auto_start) ? '<span class="badge badge-gold">&#9733; Core Boot &bull; Auto-Start</span>' : ''}
          ${p.opt_in_required ? `<span class="badge badge-warn">Opt-In: ${esc(p.install_profile)}</span>` : `<span class="badge">Profile: ${esc(p.install_profile || 'standard')}</span>`}
          <span class="badge badge-gold">${esc(p.category)}</span>
          ${p.local_hostname ? `<span class="badge badge-accent">${esc(p.local_hostname)}</span>` : ''}
          ${p.daemon_online ? `<a href="${esc(p.daemon_url || (p.local_hostname ? `https://${p.local_hostname}/` : '#'))}" target="_blank" class="badge badge-ok">Open Dashboard (${esc(p.local_hostname || 'HTTPS')})</a>` : ''}
        </div>
        <p style="color:var(--text);font-size:14px;">${esc(p.description)}</p>
        <div style="font-size:12px;color:var(--muted);margin-bottom:14px;display:flex;gap:14px;flex-wrap:wrap;">
          ${p.repository ? `<a href="${esc(p.repository)}" target="_blank">GitHub Repository &nearr;</a>` : ''}
          ${p.homepage ? `<a href="${esc(p.homepage)}" target="_blank">Documentation &nearr;</a>` : ''}
          ${p.remote_release_url ? `<a href="${esc(p.remote_release_url)}" target="_blank">Latest Release (${esc(p.remote_release_tag || p.remote_release_version)}) &nearr;</a>` : ''}
          ${p.installed_commit ? `<span>Installed commit: <code>${esc(p.installed_commit.slice(0, 7))}</code></span>` : ''}
          ${p.remote_commit ? `<span>Remote main: <code>${esc(p.remote_commit.slice(0, 7))}</code></span>` : ''}
          ${p.local_repo_path ? `<span>Local repo: <code>${esc(p.local_repo_path)}</code> (${esc(p.local_repo_commit || 'uncommitted')})</span>` : ''}
        </div>

        <h4 style="margin:12px 0 6px;">Target AI Hosts</h4>
        <div class="host-checks">${hostChecks}</div>

        <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:14px;font-size:13px;">
          <label><input type="checkbox" id="m-warm-venv" checked /> Pre-warm / rebuild isolated venv (recommended)</label>
          <label><input type="checkbox" id="m-purge-venv" /> Purge venv cache on uninstall (user data vaults always preserved)</label>
        </div>

        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;">
          ${(p.installed && (p.has_daemon || p.local_hostname)) ? (p.daemon_online ? (p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger" onclick="mcpServiceAction('${esc(p.id)}','stop')">Stop Service</button>` : '') : `<button class="btn-primary" onclick="mcpServiceAction('${esc(p.id)}','start')">Start Service</button>`) : ''}
          ${(p.installed && (p.has_daemon || p.local_hostname)) ? `<button class="btn-accent" onclick="mcpServiceAction('${esc(p.id)}','open')">Open Desktop App</button>` : ''}
          <button class="btn-primary" onclick="modalExec('${esc(p.id)}','install')">Install to Selected Hosts</button>
          <button class="btn-accent" onclick="modalExec('${esc(p.id)}','reinstall')">Reinstall / Repair</button>
          ${p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger" onclick="modalExec('${esc(p.id)}','uninstall')">Uninstall from Selected Hosts</button>` : ''}
        </div>

        ${p.data_dirs && p.data_dirs.length ? `<div style="font-size:12px;color:var(--muted);margin-bottom:10px;">Preserved user data paths: ${p.data_dirs.map(d => `<code>${esc(d)}</code>`).join(', ')}</div>` : ''}
        ${p.practice_areas && p.practice_areas.length ? `<div style="font-size:12px;color:var(--muted);margin-bottom:10px;">Practice areas: ${p.practice_areas.map(pa => `<span class="badge badge-gold">${esc(pa)}</span>`).join(' ')}</div>` : ''}
        ${p.jurisdictions && p.jurisdictions.length ? `<div style="font-size:12px;color:var(--muted);margin-bottom:10px;">Jurisdictions: ${p.jurisdictions.map(j => `<span class="badge badge-accent">${esc(j)}</span>`).join(' ')}</div>` : ''}
        ${p.skills && p.skills.length ? `<div style="font-size:12px;color:var(--muted);margin-bottom:10px;">Bundled skills: ${p.skills.map(s => `<span class="badge">${esc(s)}</span>`).join(' ')}</div>` : ''}

        <pre id="modal-output" class="code hidden"></pre>
      `;
      document.getElementById('detail-modal').classList.add('open');
    }

    function closeModal() {
      document.getElementById('detail-modal').classList.remove('open');
    }

    async function modalExec(pluginId, action) {
      const hosts = Array.from(document.querySelectorAll('.modal-host-cb:checked')).map(c => c.value);
      if (!hosts.length) { showToast('Select at least one AI host first.'); return; }
      if (action === 'uninstall' && !confirm(`Uninstall ${pluginId} from ${hosts.join(', ')}? User data vaults will be preserved.`)) return;
      const out = document.getElementById('modal-output');
      out.classList.remove('hidden');
      out.textContent = `Running ${action} for ${pluginId} on ${hosts.join(', ')}...`;
      try {
        const body = { hosts };
        if (action === 'install') body.warm_venv = document.getElementById('m-warm-venv').checked;
        if (action === 'reinstall') body.rebuild_venv = document.getElementById('m-warm-venv').checked;
        if (action === 'uninstall') body.purge_venv = document.getElementById('m-purge-venv').checked;
        const res = await api(`/api/v1/plugins/${encodeURIComponent(pluginId)}/${action}`, 'POST', body);
        out.textContent = JSON.stringify(res, null, 2);
        showToast(res.summary || `${action} completed for ${pluginId}`);
        await loadAll();
      } catch (e) {
        out.textContent = 'Error: ' + e.message;
        showToast('Error: ' + e.message);
      }
    }

    async function mcpServiceAction(pluginId, action) {
      const verb = action === 'start' ? 'Starting' : (action === 'stop' ? 'Stopping' : 'Opening');
      showToast(`${verb} ${pluginId}...`);
      try {
        const res = await api(`/api/v1/plugins/${encodeURIComponent(pluginId)}/${action}`, 'POST', {});
        showToast(res.summary || `${action} completed for ${pluginId}`);
        await loadAll();
      } catch (e) {
        showToast('Error: ' + e.message);
      }
    }

    async function ensureCoreServices() {
      showToast('Ensuring OS root boot service & Core Boot Quartet...');
      try {
        const res = await api('/api/v1/services/ensure-core', 'POST', {});
        showToast(res.summary || 'Core Boot Quartet verified.');
        await loadAll();
        loadServiceBadge();
      } catch (e) {
        showToast('Error: ' + e.message);
      }
    }

    async function loadServiceBadge() {
      const el = document.getElementById('root-service-badge');
      if (!el) return;
      try {
        const st = await api('/api/v1/services/status');
        const ok = Boolean(st && st.root_os_service && st.root_os_service.installed);
        el.className = ok ? 'badge badge-ok' : 'badge badge-warn';
        el.textContent = ok ? `Boot Service: Active (${st.root_os_service.platform})` : 'Boot Service: Not Installed';
      } catch (_) {}
    }

    async function quickAction(pluginId, action) {
      showToast(`Running ${action} on ${pluginId}...`);
      try {
        const endpoint = `/api/v1/plugins/${encodeURIComponent(pluginId)}/${action}`;
        const res = await api(endpoint, 'POST', {});
        const rec = res.restart_recommended_for && res.restart_recommended_for.length
          ? ` (Active session preserved — restart when ready: ${res.restart_recommended_for.join(', ')})`
          : '';
        showToast((res.summary || `${action} finished for ${pluginId}`) + rec);
        await loadAll();
      } catch (e) {
        showToast('Error: ' + e.message);
      }
    }

    async function checkForUpdates() {
      showToast('Checking GitHub main head & releases via conditional ETag...');
      try {
        const res = await api('/api/v1/updates/check', 'POST', { include_catalog: true, force: false });
        showToast(`ETag check complete: ${res.updates_available_count} update(s) available (${res.not_modified_count} unchanged 304).`);
        await loadAll();
      } catch (e) {
        showToast('Update check error: ' + e.message);
      }
    }

    async function installProfilePack(profileId, dryRun) {
      if (!dryRun && (profileId === 'legal' || profileId === 'finance' || profileId === 'full')) {
        if (!confirm(`Install opt-in "${profileId}" profile pack?`)) return;
      }
      showToast(`${dryRun ? 'Previewing' : 'Installing'} "${profileId}" profile pack...`);
      try {
        const res = await api(`/api/v1/profiles/${encodeURIComponent(profileId)}/install`, 'POST', { dry_run: dryRun });
        showToast(dryRun ? `Preview "${profileId}": ${res.plugin_count} plugin(s) [${res.plugin_ids.join(', ')}]` : `Installed profile "${profileId}": ${res.installed_count}/${res.total} plugin(s).`);
        await loadAll();
      } catch (e) {
        showToast('Profile error: ' + e.message);
      }
    }

    async function quickUninstall(pluginId) {
      if (!confirm(`Uninstall ${pluginId} from all registered hosts? Your local vaults and private data will be preserved.`)) return;
      await quickAction(pluginId, 'uninstall');
    }

    async function syncCatalog() {
      showToast('Refreshing marketplace feeds & scanning local repositories...');
      try {
        const res = await api('/api/v1/catalog/sync', 'POST', { include_remote: true });
        showToast(`Catalog refreshed (${res.local_repos_found} local repos found).`);
        await loadAll();
      } catch (e) {
        showToast('Catalog sync error: ' + e.message);
      }
    }

    async function updateAll() {
      showToast('Checking and updating outdated/drifted Roshi MCPs (preserving active sessions)...');
      try {
        const res = await api('/api/v1/plugins/update-all', 'POST', { pull_remote: false });
        const rec = res.restart_recommended_for && res.restart_recommended_for.length
          ? ` Active sessions preserved; restart recommended for: ${res.restart_recommended_for.join(', ')}.`
          : '';
        showToast(`Updated ${res.updated_count} plugin(s).${rec}`);
        await loadAll();
      } catch (e) {
        showToast('Update error: ' + e.message);
      }
    }

    async function syncHost(hostId) {
      showToast(`Registering all installed Roshi MCPs in ${hostId}...`);
      try {
        const res = await api(`/api/v1/hosts/${encodeURIComponent(hostId)}/sync`, 'POST', {});
        showToast(`Synced ${res.processed} plugin(s) to ${hostId}.`);
        await loadAll();
      } catch (e) {
        showToast('Host sync error: ' + e.message);
      }
    }

    async function exportManifests() {
      try {
        const res = await api('/api/v1/hosts/export-manifests', 'POST', {});
        showToast(`Exported unified marketplace manifests to ${res.export_dir}`);
      } catch (e) {
        showToast('Export error: ' + e.message);
      }
    }

    async function registerCustomPlugin() {
      const payload = {
        id: document.getElementById('c-id').value.trim(),
        display_name: document.getElementById('c-name').value.trim(),
        category: document.getElementById('c-cat').value.trim() || 'Custom',
        repository: document.getElementById('c-repo').value.trim(),
        version: document.getElementById('c-ver').value.trim() || '0.1.0',
        description: document.getElementById('c-desc').value.trim(),
      };
      if (!payload.id) { showToast('Plugin ID is required.'); return; }
      try {
        await api('/api/v1/catalog/custom', 'POST', payload);
        showToast(`Registered ${payload.id} in the marketplace!`);
        document.getElementById('c-id').value = '';
        await loadAll();
      } catch (e) {
        showToast('Error: ' + e.message);
      }
    }

    function renderHfAuth(hf) {
      const slot = document.getElementById('hf-auth-slot');
      if (!slot || !hf) return;
      if (hf.authenticated) {
        slot.innerHTML = `<a class="badge badge-ok" href="/setup/hf" style="padding:6px 10px;text-decoration:none;" title="Manage Hugging Face account in this window">HF: @${esc(hf.username || 'signed-in')}</a> <button class="btn-sm" onclick="hfLogout()">Sign out</button>`;
      } else if (hf.configured) {
        slot.innerHTML = `<a class="btn btn-accent" href="/setup/hf" style="text-decoration:none;">Sign in with Hugging Face</a>`;
      } else {
        slot.innerHTML = `<a class="badge" href="/setup/hf" style="text-decoration:none;" title="Configure Hugging Face account in this window">HF Account Setup</a>`;
      }
    }

    async function hfLogout() {
      await api('/auth/hf/logout', 'POST', {});
      showToast('Signed out of Hugging Face locally.');
      await loadAll();
    }

    function renderHosting() {
      const h = STATE.hosting;
      if (!h) return;
      const card = document.getElementById('hosting-card');
      const modeBadge = document.getElementById('hosting-mode-badge');
      const headerBadge = document.getElementById('header-hosting-badge');
      const authBadge = document.getElementById('hosting-auth-badge');
      const smBadge = document.getElementById('hosting-sm-badge');
      const toggleBtn = document.getElementById('btn-hosting-toggle');
      const isLan = Boolean(h.intranet_enabled);

      card.classList.toggle('intranet-on', isLan);
      const badgeLabel = isLan ? 'INTRANET (LAN)' : 'LOCAL ONLY';
      const badgeCls = isLan ? 'badge badge-accent' : 'badge badge-ok';
      modeBadge.className = badgeCls;
      modeBadge.textContent = badgeLabel;
      if (headerBadge) {
        headerBadge.innerHTML = `<span class="${badgeCls}">${badgeLabel}</span>`;
      }
      authBadge.className = h.auth_required ? 'badge badge-gold' : 'badge';
      authBadge.textContent = h.auth_required
        ? `Bearer Auth Required${h.token_preview ? ' · ' + h.token_preview : ''}`
        : (h.token_configured ? `Token Ready (${h.token_preview})` : 'Local Loopback Only');
      smBadge.className = h.server_manager_synced ? 'badge badge-ok' : 'badge';
      smBadge.textContent = h.server_manager_synced ? 'Server Manager: Synced' : 'Server Manager: Standalone';
      toggleBtn.textContent = isLan ? 'Switch to Local Only' : 'Enable Intranet (LAN)';
      toggleBtn.className = isLan ? 'btn-danger btn-sm' : 'btn-primary btn-sm';

      const ci = h.connect_instructions || {};
      document.getElementById('hosting-summary').textContent = ci.summary || '';
      const urls = isLan && (h.intranet_urls || []).length ? h.intranet_urls : [h.canonical_url || 'https://roshi.env.local/'];
      document.getElementById('hosting-urls').innerHTML = urls.map(u => {
        const sameOrigin = u.replace(/\\/+$/, '') === window.location.origin.replace(/\\/+$/, '');
        return sameOrigin
          ? `<a href="${esc(u)}">${esc(u)}</a>`
          : `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a>`;
      }).join('');
      document.getElementById('hosting-token-info').innerHTML = h.token_configured
        ? `Token preview: <code>${esc(h.token_preview)}</code><br/><small style="color:var(--muted);">Header: <code>${esc(ci.auth_header || 'Authorization: Bearer <YOUR_BEARER_TOKEN>')}</code></small>`
        : `No LAN token generated yet. Enabling Intranet (LAN) auto-generates a secure <code>rsh_...</code> Bearer token.`;
      document.getElementById('hosting-connect-cmd').textContent = ci.curl_example || 'curl https://roshi.env.local/api/v1/marketplace';
      loadHostingShare(isLan);
    }

    async function loadHostingShare(isLan) {
      const box = document.getElementById('hosting-share-box');
      if (!box) return;
      if (!isLan) {
        STATE.lanShare = null;
        box.innerHTML = `<div style="font-size:12.5px;color:var(--muted);">Enable Intranet (LAN) to generate an instant offline QR code &amp; one-click share link for your phone or another device.</div>`;
        return;
      }
      try {
        const s = await api('/api/v1/hosting/share');
        STATE.lanShare = s;
        if (!STATE.lanShareMode) {
          let saved = 'mdns';
          try {
            const sm = localStorage.getItem('roshi_lan_share_mode');
            if (sm === 'ip' || sm === 'mdns') saved = sm;
          } catch (_) {}
          STATE.lanShareMode = saved;
        }
        renderHostingShare();
      } catch (_) {
        box.innerHTML = `<div style="font-size:12px;color:var(--muted);">QR &amp; share links are generated locally on the host computer.</div>`;
      }
    }

    function renderHostingShare() {
      const box = document.getElementById('hosting-share-box');
      const s = STATE.lanShare;
      if (!box || !s || !s.intranet_enabled) return;
      const hasMdns = !!(s.mdns_qr_svg && s.mdns_share_url);
      const hasIp = !!(s.ip_qr_svg && s.ip_share_url);
      const hasCert = !!(s.trust_qr_svg && s.trust_url);
      const useCert = STATE.lanShareMode === 'cert' && hasCert;
      const useIp = !useCert && ((STATE.lanShareMode === 'ip' && hasIp) || (!hasMdns && hasIp));
      const qr = useCert ? s.trust_qr_svg : (useIp ? s.ip_qr_svg : (s.mdns_qr_svg || s.qr_svg || s.ip_qr_svg));
      const baseUrl = useCert ? s.trust_url : (useIp ? (s.ip_base_url || s.lan_base_url) : (s.mdns_base_url || s.ip_base_url || s.lan_base_url));
      const label = useCert ? 'HTTPS CA Certificate Setup' : (useIp ? 'Direct LAN IP' : ('mDNS \u2022 ' + (s.mdns_hostname || 'machine.local')));
      const modeSwitch = (hasMdns || hasIp || hasCert) ? `
        <div style="display:inline-flex;gap:4px;padding:3px;border-radius:9px;background:rgba(8,16,28,0.9);border:1px solid var(--border);width:fit-content;flex-wrap:wrap;">
          ${hasMdns ? `<button class="btn-sm ${!useIp && !useCert ? 'btn-primary' : ''}" onclick="setShareLinkMode('mdns')">mDNS (Default)</button>` : ''}
          ${hasIp ? `<button class="btn-sm ${useIp ? 'btn-primary' : ''}" onclick="setShareLinkMode('ip')">IP Address</button>` : ''}
          ${hasCert ? `<button class="btn-sm ${useCert ? 'btn-primary' : ''}" onclick="setShareLinkMode('cert')">HTTPS Cert</button>` : ''}
        </div>` : '';
      box.innerHTML = `
        <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
          <div style="background:#fff;padding:6px;border-radius:10px;line-height:0;box-shadow:0 6px 18px rgba(0,0,0,0.35);flex-shrink:0;">
            ${qr || ''}
          </div>
          <div style="flex:1;min-width:175px;display:flex;flex-direction:column;gap:7px;">
            ${modeSwitch}
            <div style="font-size:12px;color:var(--muted);">
              ${useCert
                ? `<strong style="color:#7dd3fc;">1-Time HTTPS Certificate Install</strong><br/>Scan on phone to install Roshi Local CA (.mobileconfig / .crt) for trusted HTTPS &amp; PWAs.`
                : `<strong style="color:var(--gold-bright);">Scan with Phone Camera</strong> (${esc(label)})<br/>100% offline QR &bull; sets an HttpOnly cookie and clears the URL bar automatically.`}
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button class="btn-primary btn-sm" onclick="copyShareLink()">${useCert ? 'Copy Cert Link' : 'Copy Share Link'}</button>
              ${useCert ? '' : `<button class="btn-sm" onclick="copyLanToken()">Copy Token</button>`}
            </div>
            <div style="font-family:var(--mono);font-size:11px;color:var(--muted);word-break:break-all;">${esc(baseUrl || '')}</div>
          </div>
        </div>
      `;
    }

    function setShareLinkMode(mode) {
      STATE.lanShareMode = (mode === 'ip' || mode === 'cert') ? mode : 'mdns';
      if (STATE.lanShareMode !== 'cert') {
        try { localStorage.setItem('roshi_lan_share_mode', STATE.lanShareMode); } catch (_) {}
      }
      renderHostingShare();
    }

    async function copyTextClip(text, label) {
      if (!text) { showToast('Nothing to copy yet.'); return; }
      try {
        await navigator.clipboard.writeText(text);
        showToast(label + ' copied to clipboard!');
      } catch (_) {
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
        showToast(label + ' copied to clipboard!');
      }
    }

    async function copyShareLink() {
      const s = STATE.lanShare;
      if (!s) return;
      if (STATE.lanShareMode === 'cert' && s.trust_url) {
        await copyTextClip(s.trust_url, 'HTTPS certificate setup link');
        return;
      }
      const hasMdns = !!s.mdns_share_url;
      const hasIp = !!s.ip_share_url;
      const useIp = (STATE.lanShareMode === 'ip' && hasIp) || (!hasMdns && hasIp);
      const url = useIp ? s.ip_share_url : (s.mdns_share_url || s.share_url || s.ip_share_url);
      await copyTextClip(url, useIp ? 'IP share link' : 'mDNS share link');
    }

    async function copyLanToken() {
      try {
        const res = await api('/api/v1/hosting', 'POST', { action: 'reveal_token' });
        await copyTextClip(res.bearer_token || '', 'Intranet token');
      } catch (e) {
        showToast('Could not copy token: ' + e.message);
      }
    }

    async function toggleHostingMode() {
      const h = STATE.hosting || { intranet_enabled: false };
      const action = h.intranet_enabled ? 'disable_intranet' : 'enable_intranet';
      try {
        STATE.hosting = await api('/api/v1/hosting', 'POST', { action, require_auth: true });
        document.getElementById('hosting-token-revealed').classList.add('hidden');
        renderHosting();
        showToast(STATE.hosting.intranet_enabled ? 'Intranet (LAN) access enabled with Bearer auth.' : 'Switched back to Local-Only mode.');
      } catch (e) {
        showToast('Hosting update error: ' + e.message);
      }
    }

    async function rotateHostingToken() {
      try {
        STATE.hosting = await api('/api/v1/hosting', 'POST', { action: 'rotate_token' });
        document.getElementById('hosting-token-revealed').classList.add('hidden');
        renderHosting();
        showToast('Rotated LAN Bearer token (' + (STATE.hosting.token_preview || 'updated') + ').');
      } catch (e) {
        showToast('Rotate token error: ' + e.message);
      }
    }

    async function revealHostingToken() {
      try {
        const res = await api('/api/v1/hosting', 'POST', { action: 'reveal_token' });
        const el = document.getElementById('hosting-token-revealed');
        el.innerHTML = res.bearer_token
          ? `<div style="font-family:var(--mono);font-size:11.5px;word-break:break-all;color:var(--gold-bright);">Bearer ${esc(res.bearer_token)}</div>`
          : `<small style="color:var(--muted);">No token generated yet — enable Intranet or click Rotate Token.</small>`;
        el.classList.remove('hidden');
      } catch (e) {
        showToast('Reveal token blocked: ' + e.message);
      }
    }

    function jsArg(v) {
      return esc(JSON.stringify(String(v ?? '')));
    }

    function setMbLoader(show, title = 'Working on local models...', sub = "Coordinating with Roshi's Model Manager") {
      const el = document.getElementById('mb-loader');
      if (!el) return;
      el.classList.toggle('hidden', !show);
      const t = document.getElementById('mb-loader-title');
      const s = document.getElementById('mb-loader-sub');
      if (t) t.textContent = title;
      if (s) s.textContent = sub;
    }

    async function loadModelsBoss(autoStart = false) {
      setMbLoader(true, 'Loading Model Workday Boss...', 'Fetching live GPU VRAM, running models, installed catalog & stacks');
      try {
        const data = await api('/api/v1/models/status' + (autoStart ? '?auto_start=1' : ''));
        STATE.modelsBoss = data;
        renderModelsBoss();
      } catch (e) {
        showToast('Model Boss error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    function renderModelsBoss() {
      const mb = STATE.modelsBoss;
      if (!mb) return;
      const stBadge = document.getElementById('mm-status-badge');
      const vBadge = document.getElementById('mm-vram-badge');
      const online = Boolean(mb.model_manager_online);
      if (stBadge) {
        stBadge.className = online ? 'badge badge-ok' : 'badge badge-warn';
        stBadge.textContent = online ? 'Model Manager: Online (roshi.models.local)' : 'Model Manager: Offline';
      }
      const tel = mb.telemetry || {};
      if (vBadge) {
        if (tel.vram_total_mb) {
          const used = Math.round((tel.vram_used_mb || 0) / 1024 * 10) / 10;
          const tot = Math.round((tel.vram_total_mb || 0) / 1024 * 10) / 10;
          vBadge.textContent = `VRAM: ${used} / ${tot} GiB`;
        } else {
          vBadge.textContent = online ? 'VRAM: Ready' : 'VRAM: --';
        }
      }

      const stacksGrid = document.getElementById('mb-stacks-grid');
      const stacks = mb.workday_stacks || [];
      if (stacksGrid) {
        stacksGrid.innerHTML = stacks.map(s => `
          <div class="card">
            <div class="card-head">
              <div>
                <h4 style="margin:0;font-size:15px;color:var(--gold-bright);">${esc(s.name)}</h4>
                <small style="color:var(--muted);">${esc(s.description || '')}</small>
              </div>
              <span class="badge">${(s.items || []).length} models</span>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 12px;">
              ${(s.items || []).map(it => `<span class="badge badge-accent">${esc(it)}</span>`).join('')}
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="btn-primary btn-sm" onclick="startWorkdayStack(${jsArg(s.name)}, false)">Start Workday</button>
              <button class="btn-sm" onclick="startWorkdayStack(${jsArg(s.name)}, true)">Start + Auto-Install</button>
              ${s.builtin ? '' : `<button class="btn-danger btn-sm" onclick="deleteWorkdayStack(${jsArg(s.name)})">Delete</button>`}
            </div>
          </div>
        `).join('');
      }

      const runBody = document.getElementById('mb-running-tbody');
      const running = mb.managed_instances || [];
      const extRunning = mb.external_running_models || [];
      if (runBody) {
        const rows = [];
        running.forEach(i => {
          const vram = i.measured_vram_mb || i.estimated_vram_mb || 0;
          const leases = (i.leases || []).map(l => `<span class="badge badge-accent">${esc(l.owner)}</span>`).join(' ') || '<span style="color:var(--muted);">none</span>';
          rows.push(`<tr>
            <td><strong>${esc(i.model_name || i.model_id)}</strong><br/><small style="color:var(--muted);">${esc(i.instance_id)}</small></td>
            <td><code>${esc(i.runner_id || '')}</code></td>
            <td>${vram} MiB</td>
            <td>${leases}</td>
            <td><code>${esc(i.endpoint || '-')}</code></td>
            <td style="white-space:nowrap;">
              <button class="btn-sm" onclick="restartModelBoss(${jsArg(i.instance_id)})">Restart</button>
              <button class="btn-danger btn-sm" onclick="stopModelBoss(${jsArg(i.instance_id)})">Stop</button>
            </td>
          </tr>`);
        });
        extRunning.forEach(e => {
          rows.push(`<tr>
            <td><strong>${esc(e.name || e.model || 'External Model')}</strong> <span class="badge">External</span></td>
            <td><code>${esc(e.runner || e.kind || 'external')}</code></td>
            <td>${e.vram_mb || 0} MiB</td>
            <td><span style="color:var(--muted);">unmanaged</span></td>
            <td><code>${esc(e.endpoint || '-')}</code></td>
            <td><a href="https://roshi.models.local/" target="_blank" rel="noopener" style="color:var(--accent);font-size:12px;">Inspect in Model Manager &nearr;</a></td>
          </tr>`);
        });
        runBody.innerHTML = rows.length ? rows.join('') : '<tr><td colspan="6" style="color:var(--muted);">No local AI models are currently loaded in VRAM.</td></tr>';
      }

      const instBody = document.getElementById('mb-installed-tbody');
      const models = mb.installed_models || [];
      if (instBody) {
        if (!models.length) {
          instBody.innerHTML = '<tr><td colspan="5" style="color:var(--muted);">No local models indexed yet. Click Scan Disks or search above to pull one.</td></tr>';
        } else {
          instBody.innerHTML = models.slice(0, 60).map(m => {
            const gb = m.size_bytes ? (m.size_bytes / 1073741824).toFixed(2) + ' GB' : '-';
            return `<tr>
              <td><strong>${esc(m.display_name || m.model_id)}</strong><br/><small style="color:var(--muted);">${esc(m.model_id)}</small></td>
              <td><span class="badge">${esc(m.modality || 'llm')}</span></td>
              <td><code>${esc(m.preferred_runner || m.source || '-')}</code></td>
              <td>${gb}</td>
              <td style="white-space:nowrap;">
                <button class="btn-primary btn-sm" onclick="startModelById(${jsArg(m.model_id)})">Start</button>
                <button class="btn-sm" onclick="reinstallModelBoss(${jsArg(m.model_id)})">Reinstall</button>
                <button class="btn-danger btn-sm" onclick="removeModelBoss(${jsArg(m.model_id)}, ${jsArg(m.display_name || m.model_id)})">Remove</button>
              </td>
            </tr>`;
          }).join('');
        }
      }
    }

    async function ensureModelManagerDaemon() {
      setMbLoader(true, "Starting Roshi's Model Manager...", 'Checking Server Manager & booting https://roshi.models.local/');
      try {
        const res = await api('/api/v1/models/ensure-daemon', 'POST', { auto_install: false });
        showToast(res.ready ? "Roshi's Model Manager is online!" : (res.error || 'Could not start Model Manager'));
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function scanLocalModels() {
      setMbLoader(true, 'Scanning local disks & model caches...', 'Checking Ollama, Hugging Face, LM Studio & ~/RoshiModels');
      try {
        await api('/api/v1/models/scan', 'POST', { prune_missing: true });
        showToast('Model scan complete!');
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Scan error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function searchModelsBoss() {
      const q = (document.getElementById('mb-query')?.value || '').trim();
      const box = document.getElementById('mb-search-results');
      setMbLoader(true, 'Searching local catalog & Hugging Face Hub...', 'Filtering for models compatible with your GPU/VRAM');
      try {
        const res = await api('/api/v1/models/search?need=' + encodeURIComponent(q) + '&include_online=true&limit=12');
        const items = res.results || [];
        const rows = [];
        items.forEach(item => {
          const origin = String(item.source_origin || '');
          const uri = String(item.source_uri || '');
          const name = item.display_name || item.candidate_id || uri;
          const vram = item.estimated_vram_mb ? `${Math.round(item.estimated_vram_mb / 1024 * 10) / 10} GiB VRAM` : '';
          const fit = item.fit_verdict || '';
          const meta = [item.modality, item.recommended_runner, vram, fit].filter(Boolean).join(' · ');
          if (origin.includes('local')) {
            rows.push(`<div class="hosting-box" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
              <div><span class="badge badge-ok">Installed</span> <strong>${esc(name)}</strong> <small style="color:var(--muted);">${esc(meta)}</small></div>
              <button class="btn-primary btn-sm" onclick="startModelById(${jsArg(item.candidate_id || name)})">Start Now</button>
            </div>`);
          } else {
            const isHf = origin.includes('huggingface') || uri.startsWith('hf://');
            const badge = isHf ? '<span class="badge badge-accent">Hugging Face</span>' : '<span class="badge badge-gold">Recommended</span>';
            const repoSlug = uri.startsWith('hf://') ? uri.slice(5) : '';
            const titleHtml = repoSlug
              ? `<a href="https://huggingface.co/${esc(repoSlug)}" target="_blank" rel="noopener" style="color:var(--text);font-weight:700;">${esc(name)}</a>`
              : `<strong>${esc(name)}</strong>`;
            rows.push(`<div class="hosting-box" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
              <div>${badge} ${titleHtml} <small style="color:var(--muted);">${esc(meta)} &middot; <code>${esc(uri)}</code></small></div>
              <div style="display:flex;gap:6px;">
                <button class="btn-accent btn-sm" onclick="installModelBoss(${jsArg(uri)}, false)">Install</button>
                <button class="btn-primary btn-sm" onclick="installModelBoss(${jsArg(uri)}, true)">Install &amp; Start</button>
              </div>
            </div>`);
          }
        });
        if (box) {
          box.innerHTML = rows.length ? ('<div style="display:grid;gap:8px;">' + rows.join('') + '</div>') : '<div style="color:var(--muted);font-size:13px;">No matching compatible models found.</div>';
          box.classList.remove('hidden');
        }
      } catch (e) {
        showToast('Search error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function ensureModelBoss(autoInstall) {
      const target = (document.getElementById('mb-query')?.value || '').trim();
      if (!target) { showToast('Enter a task (e.g. coding, asr, tts) or model name/URI first.'); return; }
      setMbLoader(true, `Getting "${target}" going...`, autoInstall ? 'Installing if missing & starting with VRAM lease' : 'Checking local models & starting');
      try {
        const res = await api('/api/v1/models/ensure', 'POST', { task_or_model: target, auto_install: autoInstall, dry_run: false });
        if (res.status === 'install_required') {
          showToast(`Not installed yet: recommended ${res.recommended_source_uri}. Click "Ensure + Auto-Install" to pull & start.`);
        } else if (res.status === 'insufficient_vram') {
          showToast('VRAM tight — open Model Manager (roshi.models.local) to choose an eviction/offload plan.');
        } else {
          showToast(`Model "${target}" status: ${res.status || 'ok'}`);
        }
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Ensure error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function installModelBoss(uri, autoStart) {
      setMbLoader(true, `Installing ${uri}...`, autoStart ? 'Downloading weights and starting model' : 'Downloading weights locally');
      try {
        const res = await api('/api/v1/models/install', 'POST', { source_uri: uri, auto_start: autoStart, dry_run: false });
        showToast(`Install ${uri}: ${res.status || 'done'}`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Install error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function startModelById(modelId) {
      setMbLoader(true, `Starting ${modelId}...`, "Allocating VRAM lease via Roshi's Model Manager");
      try {
        const res = await api('/api/v1/models/start', 'POST', { model_id_or_name: modelId });
        showToast(`Start ${modelId}: ${res.status || 'started'}`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Start error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function stopModelBoss(instanceId) {
      try {
        await api('/api/v1/models/stop', 'POST', { instance_id: instanceId });
        showToast('Stopped model instance and released VRAM.');
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Stop error: ' + e.message);
      }
    }

    async function restartModelBoss(instanceId) {
      setMbLoader(true, 'Restarting model instance...', 'Releasing and reacquiring VRAM cleanly');
      try {
        await api('/api/v1/models/restart', 'POST', { instance_id: instanceId });
        showToast('Model restarted!');
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Restart error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function reinstallModelBoss(modelId) {
      const uri = prompt(`Reinstall "${modelId}"?\\nOptionally enter source URI (leave blank to reuse original source):`, '');
      if (uri === null) return;
      setMbLoader(true, `Reinstalling ${modelId}...`, 'Stopping old instance, refreshing weights & rescanning');
      try {
        const res = await api('/api/v1/models/reinstall', 'POST', { model_id: modelId, source_uri: uri.trim(), dry_run: false });
        showToast(res.error ? ('Reinstall: ' + res.error) : `Reinstalled ${modelId} (${res.status})!`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Reinstall error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function removeModelBoss(modelId, displayName) {
      if (!confirm(`Remove "${displayName}" from Model Manager catalog?`)) return;
      const delFile = confirm(`Also delete weight files on disk for "${displayName}"? (Cancel = keep files on disk, remove catalog entry only)`);
      try {
        const res = await api('/api/v1/models/remove', 'POST', { model_id: modelId, delete_file: delFile, dry_run: false });
        showToast(`Removed ${displayName} (${res.status}).`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Remove error: ' + e.message);
      }
    }

    async function startWorkdayStack(stackName, autoInstall) {
      setMbLoader(true, `Starting Workday Stack "${stackName}"...`, 'Bringing up all models in this stack via Model Manager');
      try {
        const res = await api('/api/v1/models/workday/start', 'POST', { stack_name: stackName, auto_install: autoInstall, dry_run: false });
        showToast(`Workday "${stackName}": ${res.ready_count || 0}/${res.total || 0} models ready.`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Workday start error: ' + e.message);
      } finally {
        setMbLoader(false);
      }
    }

    async function stopWorkdayModels() {
      if (!confirm('Stop all managed running local models and free GPU VRAM?')) return;
      try {
        const res = await api('/api/v1/models/workday/stop', 'POST', {});
        showToast(`Workday stopped: unloaded ${res.stopped_count || 0} model(s).`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Stop workday error: ' + e.message);
      }
    }

    async function saveWorkdayStack() {
      const name = (document.getElementById('mb-stack-name')?.value || '').trim();
      const rawItems = (document.getElementById('mb-stack-items')?.value || '').trim();
      const desc = (document.getElementById('mb-stack-desc')?.value || '').trim();
      const items = rawItems.split(',').map(x => x.trim()).filter(Boolean);
      if (!name || !items.length) { showToast('Stack name and at least one task/model are required.'); return; }
      try {
        await api('/api/v1/models/stacks', 'POST', { action: 'save', name, items, description: desc });
        showToast(`Saved workday stack "${name}"!`);
        document.getElementById('mb-stack-name').value = '';
        document.getElementById('mb-stack-items').value = '';
        document.getElementById('mb-stack-desc').value = '';
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Save stack error: ' + e.message);
      }
    }

    async function deleteWorkdayStack(name) {
      if (!confirm(`Delete custom workday stack "${name}"?`)) return;
      try {
        await api('/api/v1/models/stacks', 'POST', { action: 'delete', name });
        showToast(`Deleted stack "${name}".`);
        await loadModelsBoss(false);
      } catch (e) {
        showToast('Delete stack error: ' + e.message);
      }
    }

    async function loadAll(forceRefresh = false) {
      try {
        const q = forceRefresh ? '?refresh=1' : '';
        const [snap, hist, conn, hf, hosting] = await Promise.all([
          api('/api/v1/marketplace' + q),
          api('/api/v1/history?limit=60'),
          api('/api/v1/connect'),
          api('/auth/hf/status').catch(() => null),
          api('/api/v1/hosting').catch(() => null),
        ]);
        STATE.snapshot = snap;
        STATE.history = hist.history || [];
        STATE.connect = conn;
        STATE.hosting = hosting;
        renderHfAuth(hf);
        renderHosting();
        renderStats();
        renderMarketplace();
        renderInstalledTable();
        renderHosts();
        renderSources();
        renderHistory();
        renderConnect();
        loadServiceBadge();
      } catch (e) {
        showToast('Failed to load marketplace data: ' + e.message);
      }
    }

    if (new URLSearchParams(window.location.search).get('hf_auth') === 'ok') {
      showToast('Signed in with Hugging Face! Your session is saved locally in ~/.roshi-environment-mcp/hf_auth.json.');
      window.history.replaceState({}, '', '/');
    }
    loadAll();
  </script>
</body>
</html>
"""

from .lan_share import LAN_PAIR_BOOTSTRAP_SCRIPT

DASHBOARD_HTML = _RAW_DASHBOARD_HTML.replace(
    "</body>",
    LAN_PAIR_BOOTSTRAP_SCRIPT + "\n" + render_app_install_widget(APP_NAME, CANONICAL_URL) + "\n</body>",
    1,
)
