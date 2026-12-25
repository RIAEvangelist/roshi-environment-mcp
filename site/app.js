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
      var card = el("article", "mcp-card");

      var head = el("div", "mcp-card-head");
      var icon = document.createElement("img");
      icon.className = "mcp-card-icon";
      icon.src = p.icon || "assets/logo.png";
      icon.alt = "";
      icon.width = 44;
      icon.height = 44;
      head.appendChild(icon);

      var titleWrap = el("div", "");
      titleWrap.appendChild(el("h3", "mcp-card-title", p.display_name || p.id));
      titleWrap.appendChild(el("div", "mcp-card-id", p.id + (p.version ? " · v" + p.version : "")));
      head.appendChild(titleWrap);
      card.appendChild(head);

      var badges = el("div", "badge-row");
      if (p.category) badges.appendChild(el("span", "badge", p.category));
      if (p.auto_start) {
        badges.appendChild(el("span", "badge badge-core", "Core Boot Quartet"));
      } else {
        badges.appendChild(el("span", "badge badge-ok", "On-Demand"));
      }
      card.appendChild(badges);

      if (p.tagline) card.appendChild(el("p", "mcp-card-tagline", p.tagline));
      if (p.description) card.appendChild(el("p", "mcp-card-desc", p.description));

      var metaLines = [];
      if (p.local_hostname) metaLines.push("Local HTTPS: https://" + p.local_hostname + "/");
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
      if (p.repository) {
        var repoLink = el("a", "", "GitHub Source");
        repoLink.href = p.repository;
        repoLink.target = "_blank";
        repoLink.rel = "noopener";
        links.appendChild(repoLink);
      }
      if (p.homepage) {
        var homeLink = el("a", "", "Docs / Site");
        homeLink.href = p.homepage;
        homeLink.target = "_blank";
        homeLink.rel = "noopener";
        links.appendChild(homeLink);
      }
      card.appendChild(links);
      container.appendChild(card);
    }
  }

  function initCatalogStorefront() {
    var grid = document.getElementById("mcp-storefront-grid");
    if (!grid || typeof fetch !== "function") return;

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

    fetch("assets/catalog-data.json")
      .then(function (resp) {
        if (!resp.ok) throw new Error("Failed to load catalog-data.json");
        return resp.json();
      })
      .then(function (catalog) {
        var allPlugins = Array.isArray(catalog.plugins) ? catalog.plugins : [];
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
