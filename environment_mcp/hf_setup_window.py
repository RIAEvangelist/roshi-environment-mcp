"""Keisaku / One-Legal-style standalone chromeless desktop app window for Roshi's Environment MCP.

Launches a native Chrome/Edge `--app=` desktop window (no tabs, no URL bar) so users can
complete 1-click Sign in with Hugging Face (PKCE S256 OAuth) and continue directly into the
full Marketplace Dashboard inside the same window — zero AI-runner lock-in, automatically
shared across Antigravity, Codex, Hermes, Claude Code, VS Code, CLI, and sibling Roshi MCPs.
"""

from __future__ import annotations

import base64
import html
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

from .config import CANONICAL_HOSTNAME, DEFAULT_PORT, PLUGIN_ROOT
from .roshi_ecosystem import ensure_canonical_hostname_viable

WINDOW_TITLE_MARKER = "ROSHI'S HUGGING FACE ACCOUNT SETUP"


def _logo_data_uri() -> str:
    logo = PLUGIN_ROOT / "assets" / "logo.png"
    if not logo.exists():
        return ""
    return f"data:image/png;base64,{base64.b64encode(logo.read_bytes()).decode('ascii')}"


def get_desktop_session_info() -> dict[str, Any]:
    """Detect whether the current process runs on the interactive Windows Default desktop."""
    info: dict[str, Any] = {
        "os": sys.platform,
        "desktop_name": "Default",
        "is_interactive_default": True,
        "warning": "",
    }
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            u = ctypes.windll.user32
            k = ctypes.windll.kernel32
            hdesk = u.GetThreadDesktop(k.GetCurrentThreadId())
            buf = ctypes.create_unicode_buffer(256)
            needed = wintypes.DWORD()
            if u.GetUserObjectInformationW(hdesk, 2, buf, ctypes.sizeof(buf), ctypes.byref(needed)):
                dname = buf.value or "Default"
                info["desktop_name"] = dname
                if dname.lower() != "default":
                    info["is_interactive_default"] = False
                    info["warning"] = (
                        f"Process is running inside an isolated Windows desktop ('{dname}'), "
                        "so GUI windows spawned here cannot appear on your main Default desktop."
                    )
        except Exception:
            pass
    elif sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        info["desktop_name"] = "headless"
        info["is_interactive_default"] = False
        info["warning"] = "No DISPLAY/WAYLAND_DISPLAY detected (headless Linux session)."
    return info


def find_app_mode_browser() -> tuple[str | None, str]:
    """Locate Edge/Chrome/Brave/Chromium supporting chromeless `--app=<url>` windows."""
    if sys.platform == "win32":
        candidates = [
            (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "Microsoft Edge"),
            (r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", "Microsoft Edge"),
            (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "Google Chrome"),
            (r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "Google Chrome"),
            (str(Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe"), "Google Chrome"),
            (r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe", "Brave"),
        ]
        for exe, label in candidates:
            if Path(exe).exists():
                return (exe, label)
    elif sys.platform == "darwin":
        candidates = [
            ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "Google Chrome"),
            ("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Microsoft Edge"),
            ("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser", "Brave"),
        ]
        for exe, label in candidates:
            if Path(exe).exists():
                return (exe, label)
    else:
        for bin_name, label in (
            ("google-chrome", "Google Chrome"),
            ("google-chrome-stable", "Google Chrome"),
            ("chromium", "Chromium"),
            ("chromium-browser", "Chromium"),
            ("microsoft-edge", "Microsoft Edge"),
            ("brave-browser", "Brave"),
        ):
            found = shutil.which(bin_name)
            if found:
                return (found, label)
    return (None, "")


def _win32_promote_setup_window() -> None:
    """Center the standalone Hugging Face Setup window and promote to foreground on Windows."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        for _ in range(32):
            time.sleep(0.25)
            found: list[int] = []

            def _cb(hwnd: int, _lparam: int) -> bool:
                if not user32.IsWindowVisible(hwnd):
                    return True
                n = user32.GetWindowTextLengthW(hwnd)
                if n <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                upper = buf.value.upper()
                if WINDOW_TITLE_MARKER in upper or "ROSHI'S ENVIRONMENT MCP" in upper:
                    found.append(hwnd)
                return True

            user32.EnumWindows(EnumWindowsProc(_cb), 0)
            if found:
                hwnd = found[0]
                sw = user32.GetSystemMetrics(0)
                sh = user32.GetSystemMetrics(1)
                w = min(1120, max(760, sw - 80))
                h = min(840, max(680, sh - 80))
                x = max(20, (sw - w) // 2)
                y = max(20, (sh - h) // 2)
                fg = user32.GetForegroundWindow()
                fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
                cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
                attached = False
                if fg_tid and fg_tid != cur_tid:
                    attached = bool(user32.AttachThreadInput(fg_tid, cur_tid, True))
                try:
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    # Briefly promote to top so Windows brings the app window to foreground,
                    # then release HWND_NOTOPMOST so it behaves like a normal desktop app window.
                    user32.SetWindowPos(hwnd, -1, x, y, w, h, 0x0040)  # HWND_TOPMOST | SWP_SHOWWINDOW
                    user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0043)  # HWND_NOTOPMOST | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                finally:
                    if attached:
                        user32.AttachThreadInput(fg_tid, cur_tid, False)
                return
    except Exception:
        pass


def _promote_setup_window(proc_pid: int) -> None:
    if sys.platform == "win32":
        _win32_promote_setup_window()
        return
    if sys.platform == "darwin" and shutil.which("osascript"):
        for _ in range(12):
            time.sleep(0.3)
            try:
                res = subprocess.run(
                    [
                        "osascript",
                        "-e",
                        f'tell application "System Events" to set frontmost of first process whose unix id is {int(proc_pid)} to true',
                    ],
                    capture_output=True,
                    timeout=2.0,
                )
                if res.returncode == 0:
                    return
            except Exception:
                return
    elif sys.platform.startswith("linux"):
        wmctrl = shutil.which("wmctrl")
        xdotool = shutil.which("xdotool")
        for _ in range(15):
            time.sleep(0.3)
            try:
                if wmctrl:
                    r = subprocess.run([wmctrl, "-a", WINDOW_TITLE_MARKER], capture_output=True, timeout=2.0)
                    if r.returncode == 0:
                        return
                elif xdotool:
                    r = subprocess.run([xdotool, "search", "--name", WINDOW_TITLE_MARKER, "windowactivate"], capture_output=True, timeout=2.0)
                    if r.returncode == 0:
                        return
            except Exception:
                return


def _hostname_resolves(hostname: str) -> bool:
    try:
        socket.getaddrinfo(hostname, None)
        return True
    except OSError:
        return False


def spawn_hf_setup_window(
    *,
    state_dir: Path,
    port: int = DEFAULT_PORT,
    auto_redirect: bool = False,
    prefer_https: bool = True,
    wait_for_promote: bool = False,
    start_path: str = "/setup/hf",
) -> tuple[bool, str, str]:
    """Launch the standalone chromeless Roshi Environment desktop app window."""
    desk = get_desktop_session_info()
    if not desk.get("is_interactive_default", True):
        return (False, f"isolated_desktop:{desk.get('desktop_name', 'unknown')}", "")

    exe, browser_name = find_app_mode_browser()
    if not exe:
        return (False, "no_app_browser_found", "")

    clean_path = "/" + (start_path or "/setup/hf").lstrip("/")
    qs = urllib.parse.urlencode({"auto": "1"}) if (auto_redirect and clean_path == "/setup/hf") else ""
    suffix = f"{clean_path}?{qs}" if qs else clean_path
    viability = ensure_canonical_hostname_viable(
        local_hostname=CANONICAL_HOSTNAME,
        port=int(port),
        health_path="/api/v1/health",
        timeout_seconds=6.0,
    )
    if not viability.get("viable"):
        return (False, f"hostname_not_viable:{viability.get('error') or 'https_unreachable'}", f"https://{CANONICAL_HOSTNAME}{suffix}")
    url = f"https://{CANONICAL_HOSTNAME}{suffix}"

    profile_dir = state_dir / "hf_setup_app_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        exe,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        "--window-size=1120,840",
        "--new-window",
        "--no-first-run",
        "--no-default-browser-check",
        "--no-proxy-server",
        "--disable-extensions",
    ]
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() not in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY")
    }
    kwargs: dict[str, Any] = {
        "env": env,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "stdin": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 1  # SW_SHOWNORMAL
        kwargs["startupinfo"] = si
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
    else:
        kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(cmd, **kwargs)
        t = threading.Thread(target=_promote_setup_window, args=(proc.pid,), daemon=True)
        t.start()
        if wait_for_promote:
            t.join(timeout=2.5)
        return (True, browser_name, url)
    except Exception as exc:
        return (False, str(exc), url)


def render_hf_setup_html(
    *,
    status: dict[str, Any],
    hf_auth_result: str = "",
    error_message: str = "",
    auto_redirect: bool = False,
) -> str:
    """Render the Keisaku/One-Legal-style standalone Hugging Face OAuth setup page."""
    esc = html.escape
    logo_uri = _logo_data_uri()
    logo_tag = (
        f'<img src="{logo_uri}" alt="Roshi" style="width:46px;height:46px;object-fit:contain;flex:0 0 auto;" />'
        if logo_uri
        else ""
    )
    authenticated = bool(status.get("authenticated"))
    username = str(status.get("username") or "")
    scopes = status.get("scopes") or []
    scopes_str = ", ".join(str(s) for s in scopes) if scopes else "openid, profile, read-repos"

    if authenticated:
        badge_cls = "pill-ok"
        badge_text = "HUGGING FACE CONNECTED"
        heading = f"Connected as @{esc(username) or 'user'}"
        subtitle = "Your Hugging Face PKCE OAuth token is saved locally and shared across all AI hosts and Roshi MCPs."
    else:
        badge_cls = "pill-gold"
        badge_text = "ACCOUNT ACCESS SETUP"
        heading = "Connect Your Hugging Face Account"
        subtitle = "Sign in once with Hugging Face (OAuth 2.0 + PKCE) to unlock gated models, faster Hub downloads, and Space publishing."

    banner_html = ""
    if error_message:
        banner_html = f'<div class="err-box">{esc(error_message)}</div>'
    elif hf_auth_result == "ok" and authenticated:
        banner_html = (
            '<div class="ok-box">'
            f'Signed in as <strong>@{esc(username)}</strong>! Token saved locally (<code>0600</code>) and automatically shared across '
            'Antigravity, Codex, Hermes, Claude Code, VS Code &amp; CLI.'
            '</div>'
        )

    if authenticated:
        actions_html = f"""
        <div class="connected-card">
          <div>
            <div style="font-size:13px;color:var(--muted);">Active Hugging Face Identity</div>
            <div style="font-size:18px;font-weight:700;color:var(--ok);margin-top:2px;">@{esc(username)}</div>
            <div style="font-size:12px;color:var(--muted);margin-top:4px;">Scopes: <code>{esc(scopes_str)}</code></div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="btn-secondary" href="/auth/hf/login?return_to=setup">Switch Account</a>
            <button class="btn-danger" type="button" onclick="signOutHf()">Sign Out</button>
            <a class="btn-primary" href="/" onclick="openDashboardHere(event)">Done</a>
          </div>
        </div>
        """
    else:
        actions_html = """
        <div class="cta-wrap">
          <a id="oauthBtn" class="btn-primary" href="/auth/hf/login?return_to=setup" onclick="startOAuth(event)">
            Sign in with Hugging Face (1-Click OAuth)
          </a>
        </div>
        <details class="manual-box">
          <summary>Or paste a Hugging Face Read Token manually (optional fallback)</summary>
          <form onsubmit="saveManualToken(event)" style="display:grid;gap:10px;margin-top:10px;">
            <input class="field" id="manualToken" type="password" placeholder="hf_..." autocomplete="off" required />
            <button class="btn-secondary" type="submit" id="manualSaveBtn">Save Token Locally</button>
          </form>
        </details>
        """

    auto_js = (
        "setTimeout(() => { const b = document.getElementById('oauthBtn'); if (b) b.click(); }, 350);"
        if (auto_redirect and not authenticated and not error_message)
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{WINDOW_TITLE_MARKER}</title>
  <style>
    :root {{
      --bg: #08101c; --card: #0e1726; --card2: #122036; --border: #253449;
      --gold: #d4a853; --gold-soft: rgba(212, 168, 83, 0.35);
      --cyan: #38bdf8; --ok: #34d399; --danger: #f87171;
      --text: #e6eef8; --muted: #9aa9be;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: var(--sans); background: var(--bg); color: var(--text);
      min-height: 100vh; display: flex; flex-direction: column;
    }}
    .shell {{
      flex: 1; padding: 28px 24px 18px; display: flex; flex-direction: column; gap: 16px;
      max-width: 820px; width: 100%; margin: 0 auto;
    }}
    .head {{ display: flex; align-items: flex-start; gap: 14px; }}
    .pill {{
      display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 10.5px;
      font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 6px;
    }}
    .pill-gold {{ background: rgba(212,168,83,0.16); color: var(--gold); border: 1px solid var(--gold-soft); }}
    .pill-ok {{ background: rgba(52,211,153,0.14); color: var(--ok); border: 1px solid rgba(52,211,153,0.45); }}
    h1 {{ margin: 0; font-size: 21px; line-height: 1.25; }}
    .sub {{ margin: 5px 0 0; font-size: 13.5px; color: var(--muted); line-height: 1.45; }}
    .facts-grid {{
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
    }}
    @media (max-width: 600px) {{ .facts-grid {{ grid-template-columns: 1fr; }} }}
    .fact-card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 13px 14px; font-size: 12.5px; line-height: 1.48; color: var(--muted);
    }}
    .fact-card h3 {{
      margin: 0 0 6px; font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase;
      color: var(--cyan);
    }}
    .fact-card strong {{ color: var(--text); }}
    .fact-card code {{ font-family: var(--mono); font-size: 11.5px; color: var(--cyan); }}
    .ok-box {{
      background: rgba(52,211,153,0.12); border: 1px solid rgba(52,211,153,0.4);
      border-radius: 10px; padding: 11px 14px; font-size: 13px; color: #a7f3d0;
    }}
    .err-box {{
      background: rgba(248,113,113,0.12); border: 1px solid rgba(248,113,113,0.45);
      border-radius: 10px; padding: 11px 14px; font-size: 13px; color: #fecaca;
    }}
    .cta-wrap {{ display: flex; flex-direction: column; gap: 10px; margin-top: 4px; }}
    .btn-primary {{
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      background: linear-gradient(135deg, #d4a853, #b88930); color: #08101c;
      font-weight: 700; font-size: 14.5px; padding: 13px 20px; border-radius: 10px;
      border: none; cursor: pointer; text-decoration: none; text-align: center;
      box-shadow: 0 6px 20px rgba(212,168,83,0.28);
    }}
    .btn-primary:hover {{ filter: brightness(1.06); }}
    .btn-secondary {{
      display: inline-flex; align-items: center; justify-content: center;
      background: var(--card2); color: var(--text); border: 1px solid var(--border);
      font-weight: 600; font-size: 13px; padding: 9px 14px; border-radius: 9px;
      cursor: pointer; text-decoration: none;
    }}
    .btn-secondary:hover {{ border-color: var(--cyan); }}
    .btn-danger {{
      background: rgba(248,113,113,0.12); color: var(--danger);
      border: 1px solid rgba(248,113,113,0.4); font-weight: 600; font-size: 13px;
      padding: 9px 14px; border-radius: 9px; cursor: pointer;
    }}
    .connected-card {{
      background: var(--card); border: 1px solid rgba(52,211,153,0.35); border-radius: 12px;
      padding: 16px; display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap;
    }}
    .manual-box {{
      background: var(--card); border: 1px solid var(--border); border-radius: 10px;
      padding: 11px 14px; font-size: 12.5px; color: var(--muted);
    }}
    .manual-box summary {{ cursor: pointer; color: var(--cyan); font-weight: 600; }}
    .field {{
      width: 100%; background: #091322; color: var(--text); border: 1px solid var(--border);
      border-radius: 8px; padding: 9px 11px; font-family: var(--mono); font-size: 13px;
    }}
    .mokugyo-loader {{
      display: none; align-items: center; gap: 12px; padding: 10px 14px;
      background: var(--card); border: 1px solid var(--gold-soft); border-radius: 10px;
    }}
    .mokugyo-loader.show {{ display: flex; }}
    .mokugyo-stage {{ position: relative; width: 42px; height: 34px; flex: 0 0 auto; }}
    .mokugyo-drum {{ position: absolute; bottom: 0; left: 4px; width: 32px; height: 26px; object-fit: contain; animation: mkRes 1.15s ease-in-out infinite; }}
    .mokugyo-mallet {{ position: absolute; top: -4px; right: -2px; width: 30px; height: 24px; object-fit: contain; transform-origin: 85% 65%; animation: mkHit 1.15s ease-in-out infinite; }}
    .mokugyo-ripple {{ position: absolute; top: 5px; left: 9px; width: 22px; height: 22px; border-radius: 50%; border: 1.5px solid var(--gold); opacity: 0; animation: mkRip 1.15s ease-out infinite; }}
    .mokugyo-ripple.r2 {{ border-color: var(--cyan); animation-delay: .14s; }}
    @keyframes mkHit {{ 0%,100% {{ transform: rotate(22deg); }} 38% {{ transform: rotate(-16deg); }} 52% {{ transform: rotate(10deg); }} }}
    @keyframes mkRes {{ 0%,35%,100% {{ transform: scale(1); }} 42% {{ transform: scale(1.06,.95); }} }}
    @keyframes mkRip {{ 0%,36% {{ transform: scale(.4); opacity: 0; }} 42% {{ opacity: .85; }} 100% {{ transform: scale(1.85); opacity: 0; }} }}
    #statusMsg {{ font-size: 13px; font-weight: 600; min-height: 18px; color: var(--cyan); }}
    footer {{
      padding: 10px 24px; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; font-size: 11.5px; color: var(--muted);
    }}
    footer a {{ color: var(--cyan); text-decoration: none; }}
  </style>
</head>
<body>
  <div class="shell">
    <div class="head">
      {logo_tag}
      <div>
        <span class="pill {badge_cls}">{badge_text}</span>
        <h1>{heading}</h1>
        <p class="sub">{subtitle}</p>
      </div>
    </div>

    {banner_html}

    <div class="facts-grid">
      <div class="fact-card">
        <h3>What This Accesses</h3>
        <code>huggingface.co</code> &amp; Hub LFS — Gated models (Llama, Gemma, Flux, Qwen, NeMo), raised Hub download limits &amp; Space publishing.
      </div>
      <div class="fact-card">
        <h3>PKCE OAuth + Local Vault</h3>
        Zero client secret embedded. Saved locally at <code>~/.roshi-environment-mcp/hf_auth.json</code> (<code>0600</code>). Never sent to any LLM.
      </div>
      <div class="fact-card">
        <h3>Shared Across All AI Hosts</h3>
        One sign-in unlocks <strong>Antigravity</strong>, <strong>Codex</strong>, <strong>Hermes</strong>, <strong>Claude Code</strong>, <strong>VS Code</strong> &amp; CLI across Model Manager, Transcription &amp; Environment.
      </div>
    </div>

    {actions_html}

    <div id="loader" class="mokugyo-loader">
      <div class="mokugyo-stage">
        <div class="mokugyo-ripple"></div>
        <div class="mokugyo-ripple r2"></div>
        <img class="mokugyo-drum" src="/assets/mokugyo.png" alt="" />
        <img class="mokugyo-mallet" src="/assets/mokugyo-mallet.png" alt="" />
      </div>
      <span id="loaderTxt" style="font-size:13px;color:var(--muted);">Redirecting to Hugging Face PKCE OAuth...</span>
    </div>
    <div id="statusMsg"></div>
  </div>
  <footer>
    <a href="/" onclick="openDashboardHere(event)">Open Full Marketplace Dashboard</a>
    <span>Roshi MCP Ecosystem · {esc(CANONICAL_HOSTNAME)}</span>
  </footer>
  <script>
    window.focus();
    function openDashboardHere(ev) {{
      if (ev) ev.preventDefault();
      try {{
        if (window.outerWidth && window.outerWidth < 960 && window.resizeTo) {{
          const w = Math.min(1180, Math.max(960, (screen.availWidth || 1280) - 80));
          const h = Math.min(860, Math.max(720, (screen.availHeight || 900) - 80));
          window.resizeTo(w, h);
        }}
      }} catch (_) {{}}
      location.href = '/';
    }}
    function startOAuth(ev) {{
      const l = document.getElementById('loader');
      if (l) l.classList.add('show');
    }}
    async function saveManualToken(ev) {{
      ev.preventDefault();
      const inp = document.getElementById('manualToken');
      const st = document.getElementById('statusMsg');
      const l = document.getElementById('loader');
      if (l) l.classList.add('show');
      st.textContent = '';
      try {{
        const res = await fetch('/api/v1/hf/token', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ token: inp.value }})
        }});
        const data = await res.json().catch(() => ({{}}));
        inp.value = '';
        if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
        location.href = '/setup/hf?hf_auth=ok';
      }} catch (e) {{
        st.style.color = '#f87171';
        st.textContent = 'Error: ' + e.message;
      }} finally {{
        if (l) l.classList.remove('show');
      }}
    }}
    async function signOutHf() {{
      await fetch('/auth/hf/logout', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: '{{}}' }});
      location.href = '/setup/hf';
    }}
    {auto_js}
  </script>
</body>
</html>"""
