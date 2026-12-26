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
    assert (SITE_DIR / "assets" / "roshi-local-workspace-showcase.webp").is_file()
    seen_icons: set[str] = set()
    for plugin in catalog_data["plugins"]:
        assert plugin["icon"] == f"assets/plugins/{plugin['id']}.webp"
        assert plugin["icon"] not in seen_icons
        seen_icons.add(plugin["icon"])
        assert "logo.webp" not in plugin["icon"]
        assert (SITE_DIR / plugin["icon"]).exists(), f"Missing plugin icon {plugin['icon']}"
        page_path = SITE_DIR / plugin["page_url"]
        assert page_path.exists(), f"Missing per-MCP static page {plugin['page_url']}"
        page_html = page_path.read_text(encoding="utf-8")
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
        assert "roshi-local-workspace-showcase.webp" not in page_html
        shot_id = {"roshi-diarization-mcp": "roshi-transcription-mcp"}.get(plugin["id"], plugin["id"])
        expected_shot = f"assets/screenshots/{shot_id}.webp"
        assert (SITE_DIR / expected_shot).is_file(), f"Missing screenshot asset {expected_shot}"
        assert plugin["has_dedicated_screenshot"] is True
        assert expected_shot in page_html
        assert "<details class=\"tech-drawer\">" in page_html

    # No oversized PNGs (> 50 KB) remain in site/assets/
    for png in (SITE_DIR / "assets").rglob("*.png"):
        assert png.stat().st_size <= 50_000, f"Oversized PNG remains in site/assets: {png}"

    # Verify all 6 multi-industry pathways and all 17 commercial bundles (12 legacy + 5 multi-industry)
    pathways = catalog_data["industry_pathways"]
    assert len(pathways) == 6
    assert {pw["id"] for pw in pathways} == {
        "creator",
        "media-marketing",
        "small-business",
        "clinician",
        "veteran-civic",
        "legal",
    }
    bundles = {b["sku"]: b for b in catalog_data["commercial_bundles"]}
    assert len(bundles) == 17
    expected_prices = {
        "bundle-creator-everyday": 29,
        "bundle-media-marketing-studio": 79,
        "bundle-small-business-ops": 149,
        "bundle-clinician-wellness": 99,
        "bundle-veteran-prose-care": 39,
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
    import re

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

    # Enforce zero clickable .local links, zero visible SKU jargon, zero GitHub buyer CTAs, zero contracting copy
    local_href_re = re.compile(r'<a[^>]+href=["\']https?://[^"\']*\.local', re.IGNORECASE)
    sku_visible_re = re.compile(r'\bSKU\s*:|badge-sku|SKU:\s*<code>', re.IGNORECASE)
    github_href_re = re.compile(r'https?://github\.com/RIAEvangelist', re.IGNORECASE)

    buyer_html_pages = [SITE_DIR / name for name in SITE_PAGES]
    buyer_html_pages.extend(sorted((SITE_DIR / "mcp").glob("*.html")))

    banned_terms = (
        "polar_cl_KWxEVLthTqQvm1uaBjYywYxj9wMz8pS9tUyK63Ho85R",
        "service-private-ai.html",
        "thewizardnexus.com/contact.html",
        "try free community edition",
        "community edition",
        "$350/hr",
        "roshi-local-workspace-showcase.webp",
    )
    for html_file in buyer_html_pages:
        content = html_file.read_text(encoding="utf-8")
        content_lower = content.lower()
        assert not local_href_re.search(content), f"Clickable .local anchor found in {html_file}"
        assert not sku_visible_re.search(content), f"Visible SKU label found in {html_file}"
        assert "hire us for consulting" not in content_lower
        assert "custom engineering agency" not in content_lower
        for banned in banned_terms:
            assert banned.lower() not in content_lower, f"Forbidden term {banned!r} found in {html_file}"
        assert not re.search(r'<a\b[^>]*href=["\']https?://(?:www\.)?github\.com/', content, re.I), (
            f"GitHub anchor found on buyer page {html_file}"
        )

    app_js_src = (SITE_DIR / "app.js").read_text(encoding="utf-8")
    app_js_lower = app_js_src.lower()
    assert not sku_visible_re.search(app_js_src), "Visible SKU label found in site/app.js"
    assert "GitHub Source" not in app_js_src
    assert "github.com" not in app_js_lower
    for banned in banned_terms:
        assert banned.lower() not in app_js_lower, f"Forbidden term {banned!r} found in site/app.js"

    catalog_json_raw = (SITE_DIR / "assets" / "catalog-data.json").read_text(encoding="utf-8").lower()
    for banned in banned_terms:
        assert banned.lower() not in catalog_json_raw, f"Forbidden term {banned!r} found in catalog-data.json"
