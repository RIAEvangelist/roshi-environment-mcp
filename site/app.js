(function () {
  "use strict";

  var SUPPORTED_LOCALES = ["en", "es", "zh-Hans", "hi", "ar", "pt", "fr", "ja", "ko", "de"];
  var LOCALE_LABELS = {
    "en": "English",
    "es": "Español",
    "zh-Hans": "简体中文",
    "hi": "हिन्दी",
    "ar": "العربية",
    "pt": "Português",
    "fr": "Français",
    "ja": "日本語",
    "ko": "한국어",
    "de": "Deutsch"
  };

  var I18N = {
    "en": {
      skip_to_main: "Skip to main content",
      nav_home: "Overview",
      nav_marketplace: "Marketplace & Tracking",
      nav_hosts: "Multi-Host Setup",
      nav_tools: "MCP Tools",
      nav_cli: "CLI & REST API",
      nav_github: "GitHub",
      nav_menu: "Menu",
      lang_label: "Language"
    },
    "es": {
      skip_to_main: "Ir al contenido principal",
      nav_home: "Resumen",
      nav_marketplace: "Mercado y seguimiento",
      nav_hosts: "Configuración multi-host",
      nav_tools: "Herramientas MCP",
      nav_cli: "CLI y API REST",
      nav_github: "GitHub",
      nav_menu: "Menú",
      lang_label: "Idioma"
    },
    "zh-Hans": {
      skip_to_main: "跳至主要内容",
      nav_home: "概览",
      nav_marketplace: "市场与追踪",
      nav_hosts: "多宿主配置",
      nav_tools: "MCP 工具",
      nav_cli: "CLI 与 REST API",
      nav_github: "GitHub",
      nav_menu: "菜单",
      lang_label: "语言"
    },
    "hi": {
      skip_to_main: "मुख्य सामग्री पर जाएं",
      nav_home: "सारांश",
      nav_marketplace: "मार्केटप्लेस और ट्रैकिंग",
      nav_hosts: "मल्टी-होस्ट सेटअप",
      nav_tools: "MCP टूल्स",
      nav_cli: "CLI और REST API",
      nav_github: "GitHub",
      nav_menu: "मेनू",
      lang_label: "भाषा"
    },
    "ar": {
      skip_to_main: "انتقل إلى المحتوى الرئيسي",
      nav_home: "نظرة عامة",
      nav_marketplace: "السوق والتتبع",
      nav_hosts: "إعداد متعدد المضيفين",
      nav_tools: "أدوات MCP",
      nav_cli: "CLI وواجهة REST",
      nav_github: "GitHub",
      nav_menu: "القائمة",
      lang_label: "اللغة"
    },
    "pt": {
      skip_to_main: "Ir para o conteúdo principal",
      nav_home: "Visão geral",
      nav_marketplace: "Marketplace e rastreamento",
      nav_hosts: "Configuração multi-host",
      nav_tools: "Ferramentas MCP",
      nav_cli: "CLI e API REST",
      nav_github: "GitHub",
      nav_menu: "Menu",
      lang_label: "Idioma"
    },
    "fr": {
      skip_to_main: "Aller au contenu principal",
      nav_home: "Aperçu",
      nav_marketplace: "Marketplace et suivi",
      nav_hosts: "Configuration multi-hôte",
      nav_tools: "Outils MCP",
      nav_cli: "CLI et API REST",
      nav_github: "GitHub",
      nav_menu: "Menu",
      lang_label: "Langue"
    },
    "ja": {
      skip_to_main: "メインコンテンツへスキップ",
      nav_home: "概要",
      nav_marketplace: "マーケットプレイスと追跡",
      nav_hosts: "マルチホスト設定",
      nav_tools: "MCP ツール",
      nav_cli: "CLI と REST API",
      nav_github: "GitHub",
      nav_menu: "メニュー",
      lang_label: "言語"
    },
    "ko": {
      skip_to_main: "본문으로 건너뛰기",
      nav_home: "개요",
      nav_marketplace: "마켓플레이스 및 추적",
      nav_hosts: "멀티 호스트 설정",
      nav_tools: "MCP 도구",
      nav_cli: "CLI 및 REST API",
      nav_github: "GitHub",
      nav_menu: "메뉴",
      lang_label: "언어"
    },
    "de": {
      skip_to_main: "Zum Hauptinhalt springen",
      nav_home: "Überblick",
      nav_marketplace: "Marktplatz & Tracking",
      nav_hosts: "Multi-Host-Setup",
      nav_tools: "MCP-Tools",
      nav_cli: "CLI & REST-API",
      nav_github: "GitHub",
      nav_menu: "Menü",
      lang_label: "Sprache"
    }
  };

  function normalizeTag(raw) {
    if (!raw || typeof raw !== "string") return null;
    var trimmed = raw.trim();
    if (!trimmed) return null;
    if (I18N[trimmed]) return trimmed;
    var lower = trimmed.toLowerCase();
    for (var i = 0; i < SUPPORTED_LOCALES.length; i++) {
      if (SUPPORTED_LOCALES[i].toLowerCase() === lower) return SUPPORTED_LOCALES[i];
    }
    try {
      if (typeof Intl !== "undefined" && typeof Intl.Locale === "function") {
        var loc = new Intl.Locale(trimmed).maximize();
        if (loc.language === "zh") {
          return loc.script === "Hant" ? "zh-Hans" : "zh-Hans";
        }
        if (I18N[loc.language]) return loc.language;
      }
    } catch (_) {}
    var base = lower.split("-")[0];
    if (base === "zh") return "zh-Hans";
    return I18N[base] ? base : null;
  }

  function detectLocale() {
    try {
      var params = new URLSearchParams(window.location.search || "");
      var q = normalizeTag(params.get("lang"));
      if (q) return q;
    } catch (_) {}
    try {
      var saved = normalizeTag(window.localStorage.getItem("roshi_environment_site_lang"));
      if (saved) return saved;
    } catch (_) {}
    var langs = [];
    if (typeof navigator !== "undefined") {
      if (Array.isArray(navigator.languages) && navigator.languages.length) {
        langs = navigator.languages;
      } else if (navigator.language) {
        langs = [navigator.language];
      }
    }
    for (var i = 0; i < langs.length; i++) {
      var match = normalizeTag(langs[i]);
      if (match) return match;
    }
    return "en";
  }

  function applyLocale(tag, persist) {
    var locale = normalizeTag(tag) || "en";
    var dict = I18N[locale] || I18N.en;
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) {
      var key = nodes[i].getAttribute("data-i18n");
      if (key && dict[key]) {
        nodes[i].textContent = dict[key];
      }
    }
    var select = document.getElementById("site-lang-select");
    if (select) {
      if (dict.lang_label) select.setAttribute("aria-label", dict.lang_label);
      if (select.value !== locale) select.value = locale;
    }
    if (persist) {
      try {
        window.localStorage.setItem("roshi_environment_site_lang", locale);
      } catch (_) {}
    }
    return locale;
  }

  function initSwitcher() {
    var select = document.getElementById("site-lang-select");
    if (!select) return;
    while (select.firstChild) {
      select.removeChild(select.firstChild);
    }
    for (var i = 0; i < SUPPORTED_LOCALES.length; i++) {
      var code = SUPPORTED_LOCALES[i];
      var opt = document.createElement("option");
      opt.value = code;
      opt.textContent = LOCALE_LABELS[code] || code;
      select.appendChild(opt);
    }
    select.addEventListener("change", function () {
      applyLocale(select.value, true);
    });
  }

  function initMobileNav() {
    if (typeof document.querySelector !== "function") return;
    var toggle = document.querySelector(".nav-toggle");
    var drawer = document.getElementById("primary-nav");
    if (!toggle || !drawer) return;

    function setOpen(open) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (drawer.classList) {
        if (open) {
          drawer.classList.add("is-open");
        } else {
          drawer.classList.remove("is-open");
        }
      }
    }

    toggle.addEventListener("click", function () {
      var isOpen = toggle.getAttribute("aria-expanded") === "true";
      setOpen(!isOpen);
    });

    document.addEventListener("keydown", function (evt) {
      if (evt && evt.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        if (typeof toggle.focus === "function") toggle.focus();
      }
    });
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (typeof text === "string") node.textContent = text;
    return node;
  }

  function populateSelect(select, values, allLabel, labelMap) {
    if (!select) return;
    while (select.firstChild) select.removeChild(select.firstChild);
    var first = el("option", "", allLabel);
    first.value = "";
    select.appendChild(first);
    for (var i = 0; i < values.length; i++) {
      var val = values[i];
      var opt = el("option", "", labelMap && labelMap[val] ? labelMap[val] : val);
      opt.value = val;
      select.appendChild(opt);
    }
  }

  function renderCatalogCards(container, plugins) {
    while (container.firstChild) container.removeChild(container.firstChild);
    if (!plugins.length) {
      var empty = el("div", "card");
      empty.appendChild(el("h3", "", "No matching Roshi MCPs"));
      empty.appendChild(el("p", "", "Try clearing one of the filters or search terms to view all 31 cataloged servers."));
      container.appendChild(empty);
      return;
    }

    for (var i = 0; i < plugins.length; i++) {
      var p = plugins[i];
      var pageHref = p.page_url || ("mcp/" + p.id + ".html");
      var comm = p.commercial || {};
      var card = el("article", "mcp-card");

      var head = el("div", "mcp-card-head");
      var icon = document.createElement("img");
      icon.className = "mcp-card-icon";
      icon.src = p.icon || "assets/logo.webp";
      icon.alt = "";
      icon.width = 44;
      icon.height = 44;
      head.appendChild(icon);

      var titleWrap = el("div", "");
      var titleH3 = el("h3", "mcp-card-title");
      var titleLink = el("a", "", p.display_name || p.id);
      titleLink.href = pageHref;
      titleH3.appendChild(titleLink);
      titleWrap.appendChild(titleH3);
      titleWrap.appendChild(el("div", "mcp-card-id", p.id + (p.version ? " · v" + p.version : "")));
      head.appendChild(titleWrap);
      card.appendChild(head);

      var badges = el("div", "badge-row");
      if (comm.price_display) {
        badges.appendChild(el("span", "badge badge-sku", "Pro Se: " + comm.price_display));
      }
      if (p.category) badges.appendChild(el("span", "badge", p.category));
      if (p.auto_start) {
        badges.appendChild(el("span", "badge badge-core", "Core Boot Quartet"));
      } else {
        badges.appendChild(el("span", "badge badge-ok", "On-Demand"));
      }
      if (comm.hardship_waiver_eligible) {
        badges.appendChild(el("span", "badge", "Hardship Eligible"));
      }
      card.appendChild(badges);

      if (p.tagline) card.appendChild(el("p", "mcp-card-tagline", p.tagline));
      if (p.description) card.appendChild(el("p", "mcp-card-desc", p.description));

      var metaLines = [];
      if (p.local_hostname) metaLines.push("Local HTTPS: https://" + p.local_hostname + "/");
      if (comm.sku) metaLines.push("SKU: " + comm.sku);
      if (p.practice_areas && p.practice_areas.length) {
        metaLines.push("Practice: " + p.practice_areas.join(" · "));
      }
      if (p.jurisdictions && p.jurisdictions.length) {
        metaLines.push("Scope: " + p.jurisdictions.join(" · "));
      }
      if (metaLines.length) {
        card.appendChild(el("div", "mcp-card-meta", metaLines.join(" | ")));
      }

      var links = el("div", "mcp-card-links");
      var pageBtn = el("a", "btn btn-primary", "View SKU & Checkout \u2192");
      pageBtn.href = pageHref;
      links.appendChild(pageBtn);

      if (comm.service_inquiry_url) {
        var checkoutLink = el("a", "btn", "Direct Checkout");
        checkoutLink.href = comm.service_inquiry_url;
        checkoutLink.target = "_blank";
        checkoutLink.rel = "noopener";
        if (comm.sku) checkoutLink.setAttribute("data-checkout-sku", comm.sku);
        if (comm.checkout_endpoint) checkoutLink.setAttribute("data-checkout-endpoint", comm.checkout_endpoint);
        if (comm.polar_fallback_url) checkoutLink.setAttribute("data-polar-fallback", comm.polar_fallback_url);
        if (comm.price_usd !== undefined) checkoutLink.setAttribute("data-price-usd", String(comm.price_usd));
        links.appendChild(checkoutLink);
      }
      if (p.repository) {
        var repoLink = el("a", "", "GitHub Source");
        repoLink.href = p.repository;
        repoLink.target = "_blank";
        repoLink.rel = "noopener";
        links.appendChild(repoLink);
      }
      card.appendChild(links);
      container.appendChild(card);
    }
  }

  function renderBundlesGrid(container, bundles, policy, groupFilter) {
    if (!container) return;
    while (container.firstChild) container.removeChild(container.firstChild);
    var items = [];
    for (var i = 0; i < bundles.length; i++) {
      if (!groupFilter || bundles[i].bundle_group === groupFilter) {
        items.push(bundles[i]);
      }
    }
    if (!items.length) {
      container.appendChild(el("p", "storefront-status", "No commercial bundles matched that category."));
      return;
    }

    var checkoutEp = (policy && policy.checkout_endpoint) || "/api/checkout";
    var polarUrl = (policy && policy.polar_private_ai_url) || "https://buy.polar.sh/polar_cl_KWxEVLthTqQvm1uaBjYywYxj9wMz8pS9tUyK63Ho85R";
    var inquiryBase = (policy && policy.service_inquiry_url) || "https://thewizardnexus.com/service-private-ai.html";

    for (var j = 0; j < items.length; j++) {
      var b = items[j];
      var card = el("article", "sku-card");

      var top = el("div", "");
      var badges = el("div", "badge-row");
      badges.appendChild(el("span", "badge badge-core", b.bundle_group_label || b.bundle_group));
      if (b.seat_model) badges.appendChild(el("span", "badge", b.seat_model));
      if (b.plugin_limit) {
        badges.appendChild(el("span", "badge badge-ok", "Up to " + b.plugin_limit + " MCPs"));
      } else {
        badges.appendChild(el("span", "badge badge-ok", "All 31 MCPs"));
      }
      top.appendChild(badges);

      top.appendChild(el("h3", "", b.name));
      top.appendChild(el("div", "mcp-card-id", "SKU: " + b.sku));
      top.appendChild(el("div", "sku-price", b.price_display || ("$" + b.price_usd)));
      if (b.price_note) {
        top.appendChild(el("div", "mcp-card-meta", b.price_note));
      }

      var compatBadges = el("div", "badge-row");
      compatBadges.appendChild(el("span", "badge", "Standalone Studio"));
      compatBadges.appendChild(el("span", "badge", "BYO-AI stdio"));
      compatBadges.appendChild(el("span", "badge badge-sku", "Harvey BYOMCP"));
      compatBadges.appendChild(el("span", "badge", "CoCounsel + Legora"));
      top.appendChild(compatBadges);

      if (b.highlights && b.highlights.length) {
        var ul = el("ul", "compact-list");
        for (var h = 0; h < b.highlights.length; h++) {
          ul.appendChild(el("li", "", b.highlights[h]));
        }
        top.appendChild(ul);
      }

      var vslot = b.video_slot || {};
      var videoBox = el("div", "bundle-video-slot");
      videoBox.setAttribute("data-video-slot", vslot.slot_id || b.sku);
      videoBox.appendChild(el("span", "bundle-video-label", vslot.duration_label || "Walkthrough Video Slot"));
      videoBox.appendChild(el("span", "", vslot.title || b.name));
      var vLink = el("a", "", vslot.cta_label || "Preview Walkthrough / Request Demo");
      vLink.href = vslot.url || (inquiryBase + "?bundle=" + encodeURIComponent(b.sku) + "#walkthroughs");
      vLink.target = "_blank";
      vLink.rel = "noopener";
      videoBox.appendChild(vLink);
      top.appendChild(videoBox);

      card.appendChild(top);

      var ctas = el("div", "cta-row");
      var btn = el("a", "btn btn-primary", b.billing_interval === "one_time" ? "Scope Appliance \u2192" : "Checkout / Scope \u2192");
      btn.href = inquiryBase + "?sku=" + encodeURIComponent(b.sku);
      btn.target = "_blank";
      btn.rel = "noopener";
      btn.setAttribute("data-checkout-sku", b.sku);
      btn.setAttribute("data-checkout-endpoint", checkoutEp);
      btn.setAttribute("data-polar-fallback", polarUrl);
      btn.setAttribute("data-price-usd", String(b.price_usd || ""));
      ctas.appendChild(btn);

      var polarBtn = el("a", "btn", "Polar Checkout");
      polarBtn.href = polarUrl;
      polarBtn.target = "_blank";
      polarBtn.rel = "noopener";
      ctas.appendChild(polarBtn);

      card.appendChild(ctas);
      container.appendChild(card);
    }
  }

  function initBundlesShowcase(catalog) {
    var grid = document.getElementById("commercial-bundles-grid");
    if (!grid) return;
    var bundles = Array.isArray(catalog.commercial_bundles) ? catalog.commercial_bundles : [];
    var policy = catalog.commercial_policy || {};
    var activeGroup = "";

    var filterBtns = document.querySelectorAll("[data-bundle-group]");
    function syncButtons() {
      for (var i = 0; i < filterBtns.length; i++) {
        var grp = filterBtns[i].getAttribute("data-bundle-group") || "";
        if (grp === activeGroup) {
          filterBtns[i].classList.add("is-active");
        } else {
          filterBtns[i].classList.remove("is-active");
        }
      }
    }
    for (var k = 0; k < filterBtns.length; k++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          activeGroup = btn.getAttribute("data-bundle-group") || "";
          syncButtons();
          renderBundlesGrid(grid, bundles, policy, activeGroup);
        });
      })(filterBtns[k]);
    }
    syncButtons();
    renderBundlesGrid(grid, bundles, policy, activeGroup);
  }

  function findPluginBySlug(plugins, rawSlug) {
    if (!rawSlug) return null;
    var clean = String(rawSlug).trim().toLowerCase();
    for (var i = 0; i < plugins.length; i++) {
      var p = plugins[i];
      var pid = String(p.id || "").toLowerCase();
      var shortId = String(p.short_id || "").toLowerCase();
      var bare = pid.replace(/^roshi-/, "").replace(/-mcp$/, "");
      if (pid === clean || shortId === clean || bare === clean || ("roshi-" + clean + "-mcp") === pid) {
        return p;
      }
    }
    return null;
  }

  function renderMcpDetail(root, plugin, catalog) {
    while (root.firstChild) root.removeChild(root.firstChild);
    if (!plugin) {
      var notFound = el("div", "card");
      notFound.appendChild(el("h1", "", "Select a Roshi MCP to View Pricing & Checkout"));
      notFound.appendChild(el("p", "", "Pass ?id=<plugin-id> (for example ?id=roshi-one-legal-mcp) or pick any of the 31 official Roshi MCPs below:"));
      var listWrap = el("div", "cta-row");
      var plugins = Array.isArray(catalog.plugins) ? catalog.plugins : [];
      for (var i = 0; i < plugins.length; i++) {
        var pl = plugins[i];
        var a = el("a", "btn", (pl.display_name || pl.id) + " (" + ((pl.commercial && pl.commercial.price_display) || "$15/mo") + ")");
        a.href = pl.page_url || ("mcp/" + pl.id + ".html");
        listWrap.appendChild(a);
      }
      notFound.appendChild(listWrap);
      root.appendChild(notFound);
      return;
    }

    var comm = plugin.commercial || {};
    var lic = plugin.license || {};
    var hero = el("section", "mcp-detail-hero");
    var head = el("div", "mcp-detail-head");
    var icon = document.createElement("img");
    icon.className = "mcp-detail-icon";
    icon.src = plugin.icon || "assets/logo.webp";
    icon.alt = (plugin.display_name || plugin.id) + " icon";
    icon.width = 76;
    icon.height = 76;
    head.appendChild(icon);

    var titleWrap = el("div", "mcp-detail-title-wrap");
    titleWrap.appendChild(el("h1", "", plugin.display_name || plugin.id));
    titleWrap.appendChild(el("div", "mcp-card-id", plugin.id + " · v" + (plugin.version || "0.1.0") + " · SKU: " + (comm.sku || "")));
    var badges = el("div", "badge-row");
    if (comm.price_display) badges.appendChild(el("span", "badge badge-sku", "Pro Se A-La-Carte: " + comm.price_display));
    if (plugin.category) badges.appendChild(el("span", "badge", plugin.category));
    badges.appendChild(el("span", plugin.auto_start ? "badge badge-core" : "badge badge-ok", plugin.auto_start ? "Core Boot Quartet" : "On-Demand"));
    if (comm.hardship_waiver_eligible) badges.appendChild(el("span", "badge badge-ok", "Hardship Eligible"));
    titleWrap.appendChild(badges);
    head.appendChild(titleWrap);
    hero.appendChild(head);

    if (plugin.tagline) hero.appendChild(el("p", "mcp-card-tagline", plugin.tagline));
    if (plugin.description) hero.appendChild(el("p", "section-sub", plugin.description));

    var panel = el("div", "checkout-panel");
    var priceCol = el("div", "checkout-price-col");
    priceCol.appendChild(el("div", "sku-price", (comm.price_display || "$15/mo") + " — Pro Se A-La-Carte License"));
    priceCol.appendChild(el("div", "mcp-card-meta", "Open-Source License: " + (lic.repo_license || "MIT / AGPL-3.0") + " | Commercial: " + (lic.commercial_license || "TheWizardNexus/Redress/COMMERCIAL-LICENSE.md")));
    panel.appendChild(priceCol);

    var ctas = el("div", "cta-row");
    var direct = el("a", "btn btn-primary", "Direct Checkout (" + (comm.price_display || "") + ") \u2192");
    direct.href = comm.service_inquiry_url || "https://thewizardnexus.com/service-private-ai.html";
    direct.target = "_blank";
    direct.rel = "noopener";
    if (comm.sku) direct.setAttribute("data-checkout-sku", comm.sku);
    if (comm.checkout_endpoint) direct.setAttribute("data-checkout-endpoint", comm.checkout_endpoint);
    ctas.appendChild(direct);

    var staticLink = el("a", "btn", "Open Static Page");
    staticLink.href = plugin.page_url || ("mcp/" + plugin.id + ".html");
    ctas.appendChild(staticLink);
    panel.appendChild(ctas);
    hero.appendChild(panel);
    root.appendChild(hero);
  }

  function initCatalogStorefront() {
    var grid = document.getElementById("mcp-storefront-grid");
    var bundlesGrid = document.getElementById("commercial-bundles-grid");
    var detailRoot = document.getElementById("mcp-detail-root");
    if ((!grid && !bundlesGrid && !detailRoot) || typeof fetch !== "function") return;

    var searchInput = document.getElementById("mcp-search");
    var categorySelect = document.getElementById("mcp-category");
    var practiceSelect = document.getElementById("mcp-practice");
    var scopeSelect = document.getElementById("mcp-scope");
    var resetBtn = document.getElementById("mcp-reset");
    var statusEl = document.getElementById("mcp-storefront-status");

    var scopeLabels = {
      county: "County",
      state: "State",
      national: "National",
      federal: "Federal",
      international: "International",
      local_device: "Local Device",
      cross_jurisdiction: "Cross-Jurisdiction"
    };

    var catalogUrl = window.location.pathname.indexOf("/mcp/") !== -1
      ? "../assets/catalog-data.json"
      : "assets/catalog-data.json";

    fetch(catalogUrl)
      .then(function (resp) {
        if (!resp.ok) throw new Error("Failed to load catalog-data.json");
        return resp.json();
      })
      .then(function (catalog) {
        if (bundlesGrid) {
          initBundlesShowcase(catalog);
        }
        var allPlugins = Array.isArray(catalog.plugins) ? catalog.plugins : [];
        if (detailRoot) {
          var qId = "";
          try {
            qId = new URLSearchParams(window.location.search || "").get("id") || "";
          } catch (_) {}
          renderMcpDetail(detailRoot, findPluginBySlug(allPlugins, qId), catalog);
        }
        if (!grid) return;
        var cats = [];
        var practices = [];
        var scopes = [];
        var seenCat = {};
        var seenPrac = {};
        var seenScope = {};

        for (var i = 0; i < allPlugins.length; i++) {
          var p = allPlugins[i];
          if (p.category && !seenCat[p.category]) {
            seenCat[p.category] = true;
            cats.push(p.category);
          }
          var pa = p.practice_areas || [];
          for (var j = 0; j < pa.length; j++) {
            if (pa[j] && !seenPrac[pa[j]]) {
              seenPrac[pa[j]] = true;
              practices.push(pa[j]);
            }
          }
          var tiers = p.jurisdiction_tiers && p.jurisdiction_tiers.length
            ? p.jurisdiction_tiers
            : (p.jurisdiction_scope ? [p.jurisdiction_scope] : []);
          for (var k = 0; k < tiers.length; k++) {
            if (tiers[k] && !seenScope[tiers[k]]) {
              seenScope[tiers[k]] = true;
              scopes.push(tiers[k]);
            }
          }
        }

        cats.sort();
        practices.sort();
        scopes.sort();

        populateSelect(categorySelect, cats, "All Categories (" + cats.length + ")");
        populateSelect(practiceSelect, practices, "All Practice Areas (" + practices.length + ")");
        populateSelect(scopeSelect, scopes, "All Jurisdictions", scopeLabels);

        function applyFilters() {
          var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
          var cat = categorySelect ? categorySelect.value : "";
          var prac = practiceSelect ? practiceSelect.value : "";
          var scope = scopeSelect ? scopeSelect.value : "";

          var filtered = [];
          for (var idx = 0; idx < allPlugins.length; idx++) {
            var item = allPlugins[idx];
            if (cat && item.category !== cat) continue;
            if (prac && (!item.practice_areas || item.practice_areas.indexOf(prac) === -1)) continue;
            if (scope) {
              var tiers = item.jurisdiction_tiers || [];
              if (item.jurisdiction_scope !== scope && tiers.indexOf(scope) === -1) continue;
            }
            if (q) {
              var hay = [
                item.id,
                item.display_name,
                item.category,
                item.tagline,
                item.description,
                item.local_hostname,
                (item.commercial && item.commercial.sku) || "",
                (item.practice_areas || []).join(" "),
                (item.jurisdictions || []).join(" "),
                (item.tags || []).join(" ")
              ].join(" ").toLowerCase();
              if (hay.indexOf(q) === -1) continue;
            }
            filtered.push(item);
          }

          if (statusEl) {
            statusEl.textContent = "Showing " + filtered.length + " of " + allPlugins.length + " official Roshi MCP servers.";
          }
          renderCatalogCards(grid, filtered);
        }

        if (searchInput) searchInput.addEventListener("input", applyFilters);
        if (categorySelect) categorySelect.addEventListener("change", applyFilters);
        if (practiceSelect) practiceSelect.addEventListener("change", applyFilters);
        if (scopeSelect) scopeSelect.addEventListener("change", applyFilters);
        if (resetBtn) {
          resetBtn.addEventListener("click", function () {
            if (searchInput) searchInput.value = "";
            if (categorySelect) categorySelect.value = "";
            if (practiceSelect) practiceSelect.value = "";
            if (scopeSelect) scopeSelect.value = "";
            applyFilters();
          });
        }

        applyFilters();
      })
      .catch(function () {
        if (statusEl) {
          statusEl.textContent = "Unable to load catalog-data.json dynamically; browse registry/catalog.json on GitHub.";
        }
      });
  }

  function init() {
    initSwitcher();
    initMobileNav();
    applyLocale(detectLocale(), false);
    initCatalogStorefront();
  }

  window.RoshiEnvironmentSiteI18n = {
    SUPPORTED_LOCALES: SUPPORTED_LOCALES,
    I18N: I18N,
    normalizeTag: normalizeTag,
    detectLocale: detectLocale,
    applyLocale: applyLocale
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
