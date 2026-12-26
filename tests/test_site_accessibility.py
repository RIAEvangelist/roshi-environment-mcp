from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from environment_mcp.dashboard import DASHBOARD_HTML
from environment_mcp.lan_share import render_lan_signin_gate_html

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
SITE_PAGES = ["index.html", "marketplace.html", "mcp.html", "hosts.html", "tools.html", "cli.html"]


def test_site_pages_have_skip_links_landmarks_and_i18n_hooks() -> None:
    import re

    assert (SITE_DIR / "favicon.ico").is_file()
    robots_txt = (SITE_DIR / "robots.txt").read_text(encoding="utf-8")
    assert "Sitemap: https://roshi.thewizardnexus.com/sitemap.xml" in robots_txt
    sitemap_xml = (SITE_DIR / "sitemap.xml").read_text(encoding="utf-8")

    for name in SITE_PAGES:
        text = (SITE_DIR / name).read_text(encoding="utf-8")
        assert not re.search(r'<a\b[^>]*href=["\'][^"\']*\.local\b', text, re.I), f"Clickable .local link in {name}"
        assert not re.search(r'<a\b[^>]*href=["\']https?://(?:www\.)?github\.com/', text, re.I), f"Buyer-facing GitHub link in {name}"
        assert 'href="styles.css"' in text
        assert '<script src="app.js" defer></script>' in text
        assert 'class="skip-link"' in text and 'href="#main-content"' in text
        assert '<nav class="nav" aria-label="Primary">' in text
        assert 'aria-label="Primary navigation"' not in text
        assert 'alt="Logo"' not in text
        assert 'meta name="description"' in text
        assert 'meta name="theme-color"' in text
        assert 'property="og:title"' in text and 'property="og:image"' in text
        assert 'name="twitter:card" content="summary_large_image"' in text
        assert 'application/ld+json' in text
        assert 'aria-current="page"' in text
        assert '<main id="main-content" class="wrap" tabindex="-1">' in text
        assert 'id="site-lang-select"' in text
        assert 'class="nav-toggle"' in text
        assert 'class="hero-banner' in text
        assert "18 Roshi MCPs" not in text
        assert "18-MCP" not in text
        assert "v0.2.2" not in text
        for ld_match in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            json.loads(ld_match.group(1))
        loc = "https://roshi.thewizardnexus.com/" if name == "index.html" else f"https://roshi.thewizardnexus.com/{name}"
        assert loc in sitemap_xml
        if "<table" in text:
            assert 'class="table-wrap"' in text

    catalog_data = json.loads((SITE_DIR / "assets" / "catalog-data.json").read_text(encoding="utf-8"))
    assert catalog_data["total_count"] == 31
    assert len(catalog_data["plugins"]) == 31
    seen_icons: set[str] = set()
    for plugin in catalog_data["plugins"]:
        expected_icon = f"assets/plugins/{plugin['id']}.webp"
        assert plugin["icon"] == expected_icon, f"Expected unique custom WebP icon for {plugin['id']}: {plugin['icon']}"
        assert plugin["icon"] not in seen_icons, f"Duplicate plugin icon {plugin['icon']}"
        seen_icons.add(plugin["icon"])
        assert (SITE_DIR / plugin["icon"]).exists(), f"Missing plugin icon {plugin['icon']}"
        page_path = SITE_DIR / plugin["page_url"]
        assert page_path.exists(), f"Missing per-MCP static page {plugin['page_url']}"
        page_html = page_path.read_text(encoding="utf-8")
        assert f'src="../{expected_icon}"' in page_html
        assert not re.search(r'<a\b[^>]*href=["\'][^"\']*\.local\b', page_html, re.I)
        assert not re.search(r'<a\b[^>]*href=["\']https?://(?:www\.)?github\.com/', page_html, re.I)
        assert f'SKU: <code>{plugin["commercial"]["sku"]}</code>' not in page_html
        assert 'class="skip-link"' in page_html
        assert '<nav class="nav" aria-label="Primary">' in page_html
        assert 'alt="Logo"' not in page_html
        assert 'property="og:image"' in page_html
        assert 'name="twitter:card" content="summary_large_image"' in page_html
        assert 'application/ld+json' in page_html
        assert f"https://roshi.thewizardnexus.com/mcp/{plugin['id']}.html" in sitemap_xml
        assert '<main id="main-content" class="wrap" tabindex="-1">' in page_html
        assert 'href="../styles.css"' in page_html
        assert '<script src="../app.js" defer></script>' in page_html
        assert f'data-checkout-sku="{plugin["commercial"]["sku"]}"' in page_html
        assert 'data-checkout-endpoint="/api/checkout"' in page_html
        assert "Harvey BYOMCP" in page_html
        assert "CoCounsel" in page_html
        assert "Legora" in page_html
        assert "127.0.0.1" not in page_html
        assert "boss-polar" not in page_html.lower()
        assert "bosslibraries" not in page_html.lower()

    # No oversized PNGs (> 50 KB) remain in site/assets/
    for png in (SITE_DIR / "assets").rglob("*.png"):
        assert png.stat().st_size <= 50_000, f"Oversized PNG remains in site/assets: {png}"

    # Verify all 12 commercial bundles & exact pricing
    bundles = {b["sku"]: b for b in catalog_data["commercial_bundles"]}
    assert len(bundles) == 12
    expected_prices = {
        "bundle-geo-california-complete": 499,
        "bundle-geo-federal-appellate": 999,
        "bundle-geo-intl-hague": 1499,
        "bundle-geo-us-50-state": 1999,
        "bundle-firm-solo-pro": 299,
        "bundle-firm-small-team": 899,
        "bundle-firm-mid-regional": 2499,
        "bundle-firm-national-enterprise": 6500,
        "bundle-agency-csr-documentor": 599,
        "bundle-agency-pi-forensics": 1499,
        "bundle-hardware-turnkey-workstation": 12500,
        "bundle-hardware-turnkey-firm-vault": 29000,
    }
    for sku, price in expected_prices.items():
        assert sku in bundles, f"Missing bundle SKU {sku}"
        assert bundles[sku]["price_usd"] == price
        assert bundles[sku]["video_slot"]["slot_id"] == sku

    # FTR & Universal Transcription remain 100% decoupled standalone SKUs ($29/mo each)
    by_id = {p["id"]: p for p in catalog_data["plugins"]}
    assert by_id["roshi-ftr-mcp"]["commercial"]["price_usd"] == 29
    assert by_id["roshi-transcription-mcp"]["commercial"]["price_usd"] == 29
    assert by_id["roshi-ftr-mcp"]["commercial"]["sku"] == "mcp-roshi-ftr"
    assert by_id["roshi-transcription-mcp"]["commercial"]["sku"] == "mcp-roshi-transcription"


def test_site_css_has_skip_link_focus_overflow_and_mobile_rules() -> None:
    css = (SITE_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".skip-link" in css
    assert ":focus-visible" in css
    assert ".sr-only" in css
    assert ".table-wrap" in css
    assert "max-inline-size: 100%" in css
    assert "overflow-wrap: break-word" in css
    assert "@media (max-width: 640px)" in css


def test_site_app_js_uses_no_innerhtml_and_supports_10_locales() -> None:
    app_js = SITE_DIR / "app.js"
    src = app_js.read_text(encoding="utf-8")
    assert "innerHTML" not in src
    assert '"SKU: "' not in src
    assert '"GitHub Source"' not in src
    subprocess.run(["node", "--check", str(app_js)], check=True)
    probe = r"""
const fs = require("fs");
const vm = require("vm");
const code = fs.readFileSync(process.env.APP_JS, "utf8");
const attrs = {};
const nodes = [{
  getAttribute: (k) => (k === "data-i18n" ? "nav_home" : null),
  textContent: ""
}];
const selectEl = {
  value: "en",
  firstChild: null,
  appendChild() {},
  removeChild() {},
  setAttribute() {},
  addEventListener() {}
};
const sandbox = {
  window: { location: { search: process.env.TEST_SEARCH || "" }, localStorage: { getItem: () => null, setItem() {} } },
  navigator: { languages: (process.env.TEST_LANGS || "es-MX,en").split(",") },
  document: {
    readyState: "loading",
    documentElement: attrs,
    addEventListener() {},
    createElement: () => ({ value: "", textContent: "" }),
    getElementById: (id) => (id === "site-lang-select" ? selectEl : null),
    querySelectorAll: () => nodes
  },
  URLSearchParams,
  Intl
};
vm.runInNewContext(code, sandbox);
const api = sandbox.window.RoshiEnvironmentSiteI18n;
const detected = api.detectLocale();
const applied = api.applyLocale(detected, false);
console.log(JSON.stringify({ count: api.SUPPORTED_LOCALES.length, locales: api.SUPPORTED_LOCALES, detected, applied, dir: attrs.dir, navHome: nodes[0].textContent }));
"""
    es_out = subprocess.run(
        ["node", "-e", probe],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "APP_JS": str(app_js), "TEST_LANGS": "es-MX,en", "TEST_SEARCH": ""},
    )
    es_data = json.loads(es_out.stdout)
    assert es_data["count"] == 10
    assert es_data["detected"] == "es"
    assert es_data["dir"] == "ltr"
    assert es_data["navHome"] == "Resumen"

    ar_out = subprocess.run(
        ["node", "-e", probe],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "APP_JS": str(app_js), "TEST_LANGS": "en-US", "TEST_SEARCH": "?lang=ar"},
    )
    ar_data = json.loads(ar_out.stdout)
    assert ar_data["detected"] == "ar"
    assert ar_data["dir"] == "rtl"


def test_dashboard_and_pairing_templates_have_landmarks_locale_init_and_valid_scripts() -> None:
    assert 'class="skip-link"' in DASHBOARD_HTML
    assert 'href="#main-content"' in DASHBOARD_HTML
    assert '<main id="main-content" class="wrap" tabindex="-1">' in DASHBOARD_HTML
    assert 'role="tablist"' in DASHBOARD_HTML
    assert 'role="tab"' in DASHBOARD_HTML
    assert 'role="tabpanel"' in DASHBOARD_HTML
    assert ":focus-visible" in DASHBOARD_HTML
    assert "syncEnvironmentDashboardLocale" in DASHBOARD_HTML

    lan_html = render_lan_signin_gate_html("Roshi's Environment", canonical_hostname="roshi.env.local").decode("utf-8")
    assert 'class="skip-link"' in lan_html
    assert '<main id="main-content" tabindex="-1" class="card">' in lan_html
    assert 'role="alert" aria-live="assertive"' in lan_html
    assert ":focus-visible" in lan_html
    assert "syncPairingDocumentLocale" in lan_html


def test_catalog_and_site_have_no_github_io_and_canonical_homepages() -> None:
    registry = json.loads((REPO_ROOT / "registry" / "catalog.json").read_text(encoding="utf-8"))
    site_catalog = json.loads((SITE_DIR / "assets" / "catalog-data.json").read_text(encoding="utf-8"))
    assert "github.io" not in (REPO_ROOT / "registry" / "catalog.json").read_text(encoding="utf-8").lower()
    assert "github.io" not in (SITE_DIR / "assets" / "catalog-data.json").read_text(encoding="utf-8").lower()

    by_id = {p["id"]: p for p in registry["plugins"]}
    assert by_id["roshi-environment-mcp"]["homepage"] == "https://roshi.thewizardnexus.com/"
    assert by_id["roshi-kempo-mcp"]["homepage"] == "https://kempo.thewizardnexus.com/"
    for plugin in site_catalog["plugins"]:
        assert plugin["homepage"].startswith("https://")
        assert "github.io" not in plugin["homepage"].lower()
