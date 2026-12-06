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
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.48;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }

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
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--text);
      border-radius: 9px;
      padding: 8px 13px;
      font-size: 13px;
      min-width: 240px;
      outline: none;
    }
    .search-box:focus { border-color: var(--accent); }
    select.search-box { min-width: 170px; }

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
      <button id="btn-update-all" class="btn-accent" onclick="updateAll()">Update Outdated</button>
      <button class="btn-primary" onclick="loadAll(true)">Reload</button>
    </div>
  </header>

  <main class="wrap">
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
          <strong>Multi-Device Connect</strong>
          <pre id="hosting-connect-cmd" class="code" style="margin:0;padding:8px;font-size:11.5px;"></pre>
        </div>
      </div>
    </section>

    <nav class="tabs">
      <button class="tab active" data-tab="marketplace" onclick="switchTab('marketplace')">Marketplace</button>
      <button class="tab" data-tab="installed" onclick="switchTab('installed')">Installed &amp; Health</button>
      <button class="tab" data-tab="hosts" onclick="switchTab('hosts')">AI Hosts</button>
      <button class="tab" data-tab="sources" onclick="switchTab('sources')">Sources &amp; Registry</button>
      <button class="tab" data-tab="history" onclick="switchTab('history')">Activity Log</button>
      <button class="tab" data-tab="connect" onclick="switchTab('connect')">Connect</button>
    </nav>

    <!-- MARKETPLACE TAB -->
    <section id="tab-marketplace">
      <div class="toolbar">
        <div class="filter-group" id="status-filters">
          <span class="pill active" data-filter="all" onclick="setFilter('all')">All</span>
          <span class="pill" data-filter="installed" onclick="setFilter('installed')">Installed</span>
          <span class="pill" data-filter="available" onclick="setFilter('available')">Available</span>
          <span class="pill" data-filter="updates" onclick="setFilter('updates')">Updates / Drift</span>
          <span class="pill" data-filter="daemons" onclick="setFilter('daemons')">Daemons Online</span>
        </div>
        <div class="filter-group">
          <select id="category-select" class="search-box" onchange="renderMarketplace()">
            <option value="">All Categories</option>
          </select>
          <input id="search-input" class="search-box" type="search" placeholder="Search Roshi MCPs, tags, skills..." oninput="renderMarketplace()" />
        </div>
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
    <section id="tab-installed" class="hidden">
      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
          <div>
            <h3 style="margin:0;">Installed Roshi MCPs &amp; Drift Matrix</h3>
            <small style="color:var(--muted);">Compares installed plugin bundles against catalog &amp; local source repos, checks cached venvs and live daemon health.</small>
          </div>
          <div style="display:flex;gap:8px;">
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
    <section id="tab-hosts" class="hidden">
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
    <section id="tab-sources" class="hidden">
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
    <section id="tab-history" class="hidden">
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

    <!-- CONNECT TAB -->
    <section id="tab-connect" class="hidden">
      <div id="connect-panels"></div>
    </section>
  </main>

  <!-- DETAIL & INSTALL MODAL -->
  <div class="modal-backdrop" id="detail-modal" onclick="if(event.target===this) closeModal()">
    <div class="modal" id="modal-content"></div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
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
      document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
      ['marketplace','installed','hosts','sources','history','connect'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('hidden', t !== tab);
      });
    }

    function setFilter(f) {
      STATE.filter = f;
      document.querySelectorAll('#status-filters .pill').forEach(p => p.classList.toggle('active', p.dataset.filter === f));
      renderMarketplace();
    }

    function stateBadge(p) {
      if (p.install_state === 'up_to_date') return '<span class="badge badge-ok">Installed &bull; Up to Date</span>';
      if (p.install_state === 'update_available') return `<span class="badge badge-warn">Update v${esc(p.installed_version)} &rarr; v${esc(p.latest_version)}</span>`;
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
      const hostBadges = Object.values(STATE.snapshot.hosts).map(h =>
        `<span class="badge ${h.detected ? 'badge-ok' : ''}">${esc(h.name)}: ${h.count}</span>`
      ).join('');
      document.getElementById('hero-host-badges').innerHTML = hostBadges;

      const catSel = document.getElementById('category-select');
      const cur = catSel.value;
      catSel.innerHTML = '<option value="">All Categories</option>' +
        s.categories.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
      catSel.value = cur;
    }

    function renderMarketplace() {
      const q = (document.getElementById('search-input').value || '').trim().toLowerCase();
      const cat = document.getElementById('category-select').value;
      let list = STATE.snapshot.plugins;
      if (STATE.filter === 'installed') list = list.filter(p => p.installed);
      else if (STATE.filter === 'available') list = list.filter(p => !p.installed && p.status !== 'legacy');
      else if (STATE.filter === 'updates') list = list.filter(p => p.needs_update);
      else if (STATE.filter === 'daemons') list = list.filter(p => p.daemon_online);
      if (cat) list = list.filter(p => p.category === cat);
      if (q) {
        list = list.filter(p =>
          (p.id + ' ' + p.display_name + ' ' + p.description + ' ' + (p.tags || []).join(' ') + ' ' + (p.skills || []).join(' '))
            .toLowerCase().includes(q)
        );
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

        const actions = p.installed
          ? `
            ${p.needs_update ? `<button class="btn-primary btn-sm" onclick="quickAction('${esc(p.id)}','update')">Update</button>` : ''}
            <button class="btn-accent btn-sm" onclick="quickAction('${esc(p.id)}','reinstall')">Reinstall</button>
            ${p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger btn-sm" onclick="quickUninstall('${esc(p.id)}')">Uninstall</button>` : ''}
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
              <span class="badge badge-gold">${esc(p.category)}</span>
              ${daemonBadge}
            </div>
            <p class="card-desc">${esc(p.tagline || p.description)}</p>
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
          <td><strong>${esc(p.display_name)}</strong><br/><span class="card-id">${esc(p.id)}</span></td>
          <td><code>v${esc(p.installed_version || '?')}</code></td>
          <td><code>v${esc(p.latest_version || '?')}</code></td>
          <td>${stateBadge(p)}</td>
          <td>${(p.installed_hosts || []).map(h => `<span class="badge badge-ok">${esc(h)}</span>`).join(' ')}</td>
          <td>${p.venv && p.venv.ready ? '<span class="badge badge-ok">Ready</span>' : (p.venv && p.venv.exists ? '<span class="badge badge-warn">Partial</span>' : '<span class="badge">Lazy</span>')}</td>
          <td>${p.daemon_online ? `<a href="${esc(p.daemon_url || (p.local_hostname ? `https://${p.local_hostname}/` : '#'))}" target="_blank" class="badge badge-ok">Online (${esc(p.local_hostname || 'live')})</a>` : (p.has_daemon ? '<span class="badge">Stopped</span>' : '<span class="badge">Stdio</span>')}</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              ${p.needs_update ? `<button class="btn-primary btn-sm" onclick="quickAction('${esc(p.id)}','update')">Update</button>` : ''}
              <button class="btn-accent btn-sm" onclick="quickAction('${esc(p.id)}','reinstall')">Reinstall</button>
              <button class="btn-sm" onclick="openModal('${esc(p.id)}')">Inspect</button>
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
          <span class="badge badge-gold">${esc(p.category)}</span>
          ${p.local_hostname ? `<span class="badge badge-accent">${esc(p.local_hostname)}</span>` : ''}
          ${p.daemon_online ? `<a href="${esc(p.daemon_url || (p.local_hostname ? `https://${p.local_hostname}/` : '#'))}" target="_blank" class="badge badge-ok">Open Dashboard (${esc(p.local_hostname || 'HTTPS')})</a>` : ''}
        </div>
        <p style="color:var(--text);font-size:14px;">${esc(p.description)}</p>
        <div style="font-size:12px;color:var(--muted);margin-bottom:14px;display:flex;gap:14px;flex-wrap:wrap;">
          ${p.repository ? `<a href="${esc(p.repository)}" target="_blank">GitHub Repository &nearr;</a>` : ''}
          ${p.homepage ? `<a href="${esc(p.homepage)}" target="_blank">Documentation &nearr;</a>` : ''}
          ${p.local_repo_path ? `<span>Local repo: <code>${esc(p.local_repo_path)}</code> (${esc(p.local_repo_commit || 'uncommitted')})</span>` : ''}
        </div>

        <h4 style="margin:12px 0 6px;">Target AI Hosts</h4>
        <div class="host-checks">${hostChecks}</div>

        <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:14px;font-size:13px;">
          <label><input type="checkbox" id="m-warm-venv" /> Pre-warm / rebuild isolated venv</label>
          <label><input type="checkbox" id="m-purge-venv" /> Purge venv cache on uninstall (user data vaults always preserved)</label>
        </div>

        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;">
          <button class="btn-primary" onclick="modalExec('${esc(p.id)}','install')">Install to Selected Hosts</button>
          <button class="btn-accent" onclick="modalExec('${esc(p.id)}','reinstall')">Reinstall / Repair</button>
          ${p.id !== 'roshi-environment-mcp' ? `<button class="btn-danger" onclick="modalExec('${esc(p.id)}','uninstall')">Uninstall from Selected Hosts</button>` : ''}
        </div>

        ${p.data_dirs && p.data_dirs.length ? `<div style="font-size:12px;color:var(--muted);margin-bottom:10px;">Preserved user data paths: ${p.data_dirs.map(d => `<code>${esc(d)}</code>`).join(', ')}</div>` : ''}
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

    async function quickAction(pluginId, action) {
      showToast(`Running ${action} on ${pluginId}...`);
      try {
        const endpoint = action === 'update'
          ? `/api/v1/plugins/${encodeURIComponent(pluginId)}/reinstall`
          : `/api/v1/plugins/${encodeURIComponent(pluginId)}/${action}`;
        const res = await api(endpoint, 'POST', {});
        showToast(res.summary || `${action} finished for ${pluginId}`);
        await loadAll();
      } catch (e) {
        showToast('Error: ' + e.message);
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
      showToast('Checking and updating outdated/drifted Roshi MCPs...');
      try {
        const res = await api('/api/v1/plugins/update-all', 'POST', { pull_remote: false });
        showToast(`Updated ${res.updated_count} plugin(s).`);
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

DASHBOARD_HTML = _RAW_DASHBOARD_HTML.replace(
    "</body>",
    render_app_install_widget(APP_NAME, CANONICAL_URL) + "\n</body>",
    1,
)
