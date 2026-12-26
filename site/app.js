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
      nav_marketplace: "Solutions & Catalog",
      nav_hosts: "AI Integrations",
      nav_tools: "Capabilities",
      nav_cli: "Developer Docs",
      nav_menu: "Menu",
      lang_label: "Language"
    },
    "es": {
      skip_to_main: "Ir al contenido principal",
      nav_home: "Resumen",
      nav_marketplace: "Soluciones y catálogo",
      nav_hosts: "Integraciones IA",
      nav_tools: "Capacidades",
      nav_cli: "Docs para desarrolladores",
      nav_menu: "Menú",
      lang_label: "Idioma"
    },
    "zh-Hans": {
      skip_to_main: "跳至主要内容",
      nav_home: "概览",
      nav_marketplace: "方案与目录",
      nav_hosts: "AI 集成",
      nav_tools: "核心能力",
      nav_cli: "开发者文档",
      nav_menu: "菜单",
      lang_label: "语言"
    },
    "hi": {
      skip_to_main: "मुख्य सामग्री पर जाएं",
      nav_home: "सारांश",
      nav_marketplace: "समाधान और कैटलॉग",
      nav_hosts: "AI एकीकरण",
      nav_tools: "क्षमताएं",
      nav_cli: "डेवलपर दस्तावेज़",
      nav_menu: "मेनू",
      lang_label: "भाषा"
    },
    "ar": {
      skip_to_main: "انتقل إلى المحتوى الرئيسي",
      nav_home: "نظرة عامة",
      nav_marketplace: "الحلول والدليل",
      nav_hosts: "تكاملات الذكاء",
      nav_tools: "القدرات",
      nav_cli: "وثائق المطورين",
      nav_menu: "القائمة",
      lang_label: "اللغة"
    },
    "pt": {
      skip_to_main: "Ir para o conteúdo principal",
      nav_home: "Visão geral",
      nav_marketplace: "Soluções e catálogo",
      nav_hosts: "Integrações de IA",
      nav_tools: "Recursos",
      nav_cli: "Docs para devs",
      nav_menu: "Menu",
      lang_label: "Idioma"
    },
    "fr": {
      skip_to_main: "Aller au contenu principal",
      nav_home: "Aperçu",
      nav_marketplace: "Solutions & catalogue",
      nav_hosts: "Intégrations IA",
      nav_tools: "Capacités",
      nav_cli: "Docs développeur",
      nav_menu: "Menu",
      lang_label: "Langue"
    },
    "ja": {
      skip_to_main: "メインコンテンツへスキップ",
      nav_home: "概要",
      nav_marketplace: "ソリューション一覧",
      nav_hosts: "AI 連携",
      nav_tools: "機能一覧",
      nav_cli: "開発者ドキュメント",
      nav_menu: "メニュー",
      lang_label: "言語"
    },
    "ko": {
      skip_to_main: "본문으로 건너뛰기",
      nav_home: "개요",
      nav_marketplace: "솔루션 및 카탈로그",
      nav_hosts: "AI 연동",
      nav_tools: "주요 기능",
      nav_cli: "개발자 문서",
      nav_menu: "메뉴",
      lang_label: "언어"
    },
    "de": {
      skip_to_main: "Zum Hauptinhalt springen",
      nav_home: "Überblick",
      nav_marketplace: "Lösungen & Katalog",
      nav_hosts: "KI-Integrationen",
      nav_tools: "Funktionen",
      nav_cli: "Entwickler-Doku",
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
          return "zh-Hans";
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

  function showCheckoutNotice(anchorEl, sku, priceUsd, message, state) {
    var hostCard = (anchorEl && anchorEl.closest) ? (anchorEl.closest(".plan-card, .checkout-panel, .mcp-card, main")) : null;
    if (!hostCard) hostCard = document.querySelector("main") || document.body;
    if (!hostCard) return;
    var existing = hostCard.querySelector(".checkout-feedback");
    if (!existing) {
      existing = el("div", "checkout-feedback");
      existing.setAttribute("role", "status");
      existing.setAttribute("aria-live", "polite");
      hostCard.appendChild(existing);
    }
    while (existing.firstChild) existing.removeChild(existing.firstChild);

    var titleText = state === "pending"
      ? "Connecting Self-Serve Checkout..."
      : ("Signed Dashboard Ready: " + (sku || "Selected Plan"));
    existing.appendChild(el("h4", "", titleText));
    existing.appendChild(el("p", "", message));

    if (state !== "pending") {
      var priceStr = priceUsd ? (" ($" + priceUsd + (Number(priceUsd) >= 10000 ? " one-time" : "/mo") + ")") : "";
      var info = el("p", "mcp-card-meta", "Plan: " + (sku || "roshi-suite") + priceStr + " · Auto-installs locally & auto-announces to Antigravity, Claude, Codex, Hermes & Cursor.");
      existing.appendChild(info);

      var actions = el("div", "cta-row");
      var emailBtn = el("a", "btn btn-primary", "Request Self-Serve License / Hardship Waiver");
      emailBtn.href = "mailto:thewizardnexus@gmail.com?subject=" + encodeURIComponent("Signed Dashboard License / Waiver: " + (sku || "Roshi Suite"));
      actions.appendChild(emailBtn);

      var installGuide = el("a", "btn", "View Auto-Install Guide");
      installGuide.href = window.location.pathname.indexOf("/mcp/") !== -1 ? "../cli.html" : "cli.html";
      actions.appendChild(installGuide);
      existing.appendChild(actions);
    }
  }

  function initCheckoutButtons() {
    document.addEventListener("click", function (evt) {
      var target = evt && evt.target && evt.target.closest ? evt.target.closest("[data-checkout-sku]") : null;
      if (!target) return;
      var sku = target.getAttribute("data-checkout-sku");
      var endpoint = target.getAttribute("data-checkout-endpoint") || "/api/checkout";
      var priceUsd = target.getAttribute("data-price-usd") || "";
      if (!sku) return;
      if (typeof fetch !== "function") return;

      var checkoutPayload = {};
      checkoutPayload.sku = sku;
      checkoutPayload.source = "roshi.thewizardnexus.com";
      evt.preventDefault();
      showCheckoutNotice(target, sku, priceUsd, "Checking self-serve Polar checkout status for " + sku + "...", "pending");
      fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(checkoutPayload)
      })
        .then(function (resp) {
          if (!resp.ok) throw new Error("HTTP " + resp.status);
          return resp.json();
        })
        .then(function (data) {
          var redirectUrl = data && (data.checkoutUrl || data.url);
          if (redirectUrl && typeof redirectUrl === "string" && redirectUrl.indexOf("https://") === 0) {
            window.location.assign(redirectUrl);
            return;
          }
          showCheckoutNotice(
            target,
            sku,
            priceUsd,
            "Automated web checkout for this SKU is activating soon. Use the local quick-install command (`roshi-env install`) or email thewizardnexus@gmail.com for instant activation or a hardship/Veteran grant waiver.",
            "activating"
          );
        })
        .catch(function () {
          showCheckoutNotice(
            target,
            sku,
            priceUsd,
            "Automated web checkout for this SKU is activating soon on Verification/Polar. You can install locally now via Roshi Environment (`roshi-env install`) or email thewizardnexus@gmail.com for licensing or a hardship/Veteran grant waiver.",
            "activating"
          );
        });
    });
  }

  function buildCheckoutCta(label, sku, endpoint, priceUsd, fallbackUrl) {
    var btn = el("a", "btn btn-primary", label);
    btn.href = fallbackUrl || "#checkout";
    if (sku) btn.setAttribute("data-checkout-sku", sku);
    if (endpoint) btn.setAttribute("data-checkout-endpoint", endpoint);
    if (priceUsd !== undefined && priceUsd !== null) btn.setAttribute("data-price-usd", String(priceUsd));
    return btn;
  }

  function renderCatalogCards(container, plugins) {
    while (container.firstChild) container.removeChild(container.firstChild);
    if (!plugins.length) {
      var empty = el("div", "card");
      empty.appendChild(el("h3", "", "No matching toolkits"));
      empty.appendChild(el("p", "", "Try clearing one of the filters or search terms to browse all 31 local-first tools."));
      container.appendChild(empty);
      return;
    }

    for (var i = 0; i < plugins.length; i++) {
      var p = plugins[i];
      var pageHref = p.page_url || ("mcp/" + p.id + ".html");
      var comm = p.commercial || {};
      var bv = p.buyer_value || {};
      var card = el("article", "mcp-card");

      var head = el("div", "mcp-card-head");
      var icon = document.createElement("img");
      icon.className = "mcp-card-icon";
      icon.src = p.icon || "assets/plugins/roshi-environment-mcp.webp";
      icon.alt = "";
      icon.width = 48;
      icon.height = 48;
      head.appendChild(icon);

      var titleWrap = el("div", "");
      var titleH3 = el("h3", "mcp-card-title");
      var titleLink = el("a", "", p.display_name || p.id);
      titleLink.href = pageHref;
      titleH3.appendChild(titleLink);
      titleWrap.appendChild(titleH3);
      titleWrap.appendChild(el("div", "mcp-card-sub", (p.category || "Local Toolkit") + (comm.price_display ? " · From " + comm.price_display : "")));
      head.appendChild(titleWrap);
      card.appendChild(head);

      var badges = el("div", "badge-row");
      if (comm.price_display) {
        badges.appendChild(el("span", "badge badge-price", comm.price_display));
      }
      badges.appendChild(el("span", "badge badge-ok", "100% Local on Your Computer"));
      if (comm.hardship_waiver_eligible) {
        badges.appendChild(el("span", "badge", "Fee Waiver Eligible"));
      }
      card.appendChild(badges);

      if (bv.outcome_headline) {
        card.appendChild(el("p", "mcp-card-tagline", bv.outcome_headline));
      } else if (p.tagline) {
        card.appendChild(el("p", "mcp-card-tagline", p.tagline));
      }

      if (bv.roi_impact) {
        card.appendChild(el("p", "mcp-card-desc", bv.roi_impact));
      } else if (p.description) {
        card.appendChild(el("p", "mcp-card-desc", p.description));
      }

      if (bv.who_its_for) {
        card.appendChild(el("div", "mcp-card-meta", "Best for: " + bv.who_its_for));
      }

      var links = el("div", "mcp-card-links");
      var pageBtn = el("a", "btn btn-primary", "See How It Helps \u2192");
      pageBtn.href = pageHref;
      links.appendChild(pageBtn);

      if (comm.sku) {
        var buyBtn = el("a", "btn", "Get Signed Dashboard");
        buyBtn.href = pageHref + "#checkout";
        buyBtn.setAttribute("data-checkout-sku", comm.sku);
        buyBtn.setAttribute("data-checkout-endpoint", comm.checkout_endpoint || "/api/checkout");
        if (comm.price_usd !== undefined) buyBtn.setAttribute("data-price-usd", String(comm.price_usd));
        links.appendChild(buyBtn);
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
      container.appendChild(el("p", "storefront-status", "No solution suites matched that category."));
      return;
    }

    var checkoutEp = (policy && policy.checkout_endpoint) || "/api/checkout";
    var storeBase = (policy && policy.storefront_url) || "https://roshi.thewizardnexus.com";

    for (var j = 0; j < items.length; j++) {
      var b = items[j];
      var card = el("article", "plan-card");

      var top = el("div", "");
      var badges = el("div", "badge-row");
      badges.appendChild(el("span", "badge badge-core", b.bundle_group_label || b.bundle_group));
      if (b.seat_model) badges.appendChild(el("span", "badge", b.seat_model));
      if (b.plugin_limit) {
        badges.appendChild(el("span", "badge badge-ok", "Up to " + b.plugin_limit + " Toolkits"));
      } else {
        badges.appendChild(el("span", "badge badge-ok", "All 31 Toolkits"));
      }
      top.appendChild(badges);

      top.appendChild(el("h3", "", b.name));
      top.appendChild(el("div", "plan-price", b.price_display || ("$" + b.price_usd)));
      if (b.price_note) {
        top.appendChild(el("div", "mcp-card-meta", b.price_note));
      }

      var compatBadges = el("div", "badge-row");
      compatBadges.appendChild(el("span", "badge", "Standalone Local App"));
      compatBadges.appendChild(el("span", "badge", "Claude & ChatGPT"));
      compatBadges.appendChild(el("span", "badge badge-price", "Harvey AI · CoCounsel · Legora"));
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
      videoBox.appendChild(el("span", "bundle-video-label", vslot.duration_label || "Product Walkthrough"));
      videoBox.appendChild(el("span", "", vslot.title || b.name));
      var vLink = el("a", "", vslot.cta_label || "Preview Suite Walkthrough");
      vLink.href = vslot.url || (storeBase + "/marketplace.html?suite=" + encodeURIComponent(b.sku) + "#bundles");
      if (vLink.href.indexOf("https://redress.") === 0) {
        vLink.target = "_blank";
        vLink.rel = "noopener";
      }
      videoBox.appendChild(vLink);
      top.appendChild(videoBox);

      card.appendChild(top);

      var ctas = el("div", "cta-row");
      var btn = buildCheckoutCta(
        b.billing_interval === "one_time" ? "Configure On-Site Build \u2192" : "Choose This Suite \u2192",
        b.sku,
        checkoutEp,
        b.price_usd,
        "marketplace.html?suite=" + encodeURIComponent(b.sku) + "#bundles"
      );
      ctas.appendChild(btn);

      var viewBtn = el("a", "btn", "Compare All 3 Tiers");
      viewBtn.href = "index.html#signed-dashboards";
      ctas.appendChild(viewBtn);

      card.appendChild(ctas);
      container.appendChild(card);
    }
  }

  function initIndustryFunnel(catalog, onSelectRole) {
    var tabsRoot = document.getElementById("industry-funnel-tabs");
    var panelRoot = document.getElementById("industry-funnel-panel");
    if (!tabsRoot || !panelRoot) return;

    var pathways = Array.isArray(catalog.industry_pathways) ? catalog.industry_pathways : [];
    var bundles = Array.isArray(catalog.commercial_bundles) ? catalog.commercial_bundles : [];
    var plugins = Array.isArray(catalog.plugins) ? catalog.plugins : [];
    var policy = catalog.commercial_policy || {};
    if (!pathways.length) return;

    var byBundleSku = {};
    for (var i = 0; i < bundles.length; i++) byBundleSku[bundles[i].sku] = bundles[i];
    var byPluginId = {};
    for (var j = 0; j < plugins.length; j++) byPluginId[plugins[j].id] = plugins[j];

    var activeId = pathways[0].id;
    try {
      var qRole = new URLSearchParams(window.location.search || "").get("role");
      if (qRole) {
        for (var q = 0; q < pathways.length; q++) {
          if (pathways[q].id === qRole) {
            activeId = qRole;
            break;
          }
        }
      }
    } catch (_) {}

    function renderPanel(pathway) {
      while (panelRoot.firstChild) panelRoot.removeChild(panelRoot.firstChild);
      panelRoot.appendChild(el("div", "eyebrow", pathway.label));
      panelRoot.appendChild(el("h3", "", pathway.headline));
      panelRoot.appendChild(el("p", "section-sub", pathway.summary));

      if (pathway.roi_bullets && pathway.roi_bullets.length) {
        var ul = el("ul", "compact-list");
        for (var r = 0; r < pathway.roi_bullets.length; r++) {
          ul.appendChild(el("li", "", pathway.roi_bullets[r]));
        }
        panelRoot.appendChild(ul);
      }

      var threeGrid = el("div", "rule-of-three-grid");
      var bundle = byBundleSku[pathway.bundle_sku];
      if (bundle) {
        var bCard = el("article", "plan-card");
        var bTop = el("div", "");
        var bBadges = el("div", "badge-row");
        bBadges.appendChild(el("span", "badge badge-core", "Recommended Suite"));
        bBadges.appendChild(el("span", "badge badge-price", bundle.price_display));
        bTop.appendChild(bBadges);
        bTop.appendChild(el("h3", "", bundle.name));
        if (bundle.highlights && bundle.highlights.length) {
          bTop.appendChild(el("p", "", bundle.highlights[0]));
        }
        bCard.appendChild(bTop);

        var bCta = el("div", "cta-row");
        bCta.appendChild(buildCheckoutCta(
          "Get This Suite (" + bundle.price_display + ") \u2192",
          bundle.sku,
          policy.checkout_endpoint || "/api/checkout",
          bundle.price_usd,
          "marketplace.html?suite=" + encodeURIComponent(bundle.sku) + "#bundles"
        ));
        bCard.appendChild(bCta);
        threeGrid.appendChild(bCard);
      }

      var topIds = pathway.top_plugin_ids || [];
      for (var t = 0; t < topIds.length && t < 2; t++) {
        var tp = byPluginId[topIds[t]];
        if (!tp) continue;
        var tComm = tp.commercial || {};
        var tBv = tp.buyer_value || {};
        var tCard = el("article", "plan-card");
        var tTop = el("div", "");

        var tHead = el("div", "mcp-card-head");
        var tImg = document.createElement("img");
        tImg.className = "mcp-card-icon";
        tImg.src = tp.icon || "assets/plugins/roshi-environment-mcp.webp";
        tImg.alt = "";
        tImg.width = 44;
        tImg.height = 44;
        tHead.appendChild(tImg);

        var tMeta = el("div", "");
        tMeta.appendChild(el("h3", "mcp-card-title", tp.display_name || tp.id));
        tMeta.appendChild(el("div", "mcp-card-sub", "Single Tool · " + (tComm.price_display || "$15/mo")));
        tHead.appendChild(tMeta);
        tTop.appendChild(tHead);

        tTop.appendChild(el("p", "", tBv.outcome_headline || tp.tagline || ""));
        tCard.appendChild(tTop);

        var tCta = el("div", "cta-row");
        var tLink = el("a", "btn", "See How It Helps \u2192");
        tLink.href = tp.page_url || ("mcp/" + tp.id + ".html");
        tCta.appendChild(tLink);
        tCard.appendChild(tCta);
        threeGrid.appendChild(tCard);
      }
      panelRoot.appendChild(threeGrid);

      var footCta = el("div", "cta-row");
      if (typeof onSelectRole === "function") {
        var filterAction = el("button", "btn", "Show All Matching Tools Below \u2193");
        filterAction.type = "button";
        filterAction.addEventListener("click", function () {
          onSelectRole(pathway.id);
        });
        footCta.appendChild(filterAction);
      } else {
        var browseLink = el("a", "btn", "Browse All Tools for " + pathway.short_label + " \u2192");
        browseLink.href = "marketplace.html?role=" + encodeURIComponent(pathway.id);
        footCta.appendChild(browseLink);
      }
      panelRoot.appendChild(footCta);
    }

    while (tabsRoot.firstChild) tabsRoot.removeChild(tabsRoot.firstChild);
    var btnEls = [];
    function selectPathway(id) {
      activeId = id;
      var chosen = pathways[0];
      for (var k = 0; k < pathways.length; k++) {
        var active = pathways[k].id === id;
        if (active) chosen = pathways[k];
        if (btnEls[k]) {
          btnEls[k].setAttribute("aria-pressed", active ? "true" : "false");
          if (active) {
            btnEls[k].classList.add("is-active");
          } else {
            btnEls[k].classList.remove("is-active");
          }
        }
      }
      renderPanel(chosen);
    }

    for (var idx = 0; idx < pathways.length; idx++) {
      (function (pw) {
        var b = el("button", "pathway-btn", pw.label);
        b.type = "button";
        b.setAttribute("data-pathway-id", pw.id);
        b.addEventListener("click", function () {
          selectPathway(pw.id);
          if (typeof onSelectRole === "function") {
            onSelectRole(pw.id);
          }
        });
        btnEls.push(b);
        tabsRoot.appendChild(b);
      })(pathways[idx]);
    }

    selectPathway(activeId);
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
      notFound.appendChild(el("h1", "", "Choose a Private Local AI Toolkit"));
      notFound.appendChild(el("p", "", "Select any of our 31 standalone local-first tools below to see plain-English outcomes, ROI, and licensing options:"));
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
    var bv = plugin.buyer_value || {};
    var hero = el("section", "mcp-detail-hero");
    var head = el("div", "mcp-detail-head");
    var icon = document.createElement("img");
    icon.className = "mcp-detail-icon";
    icon.src = plugin.icon || "assets/plugins/roshi-environment-mcp.webp";
    icon.alt = (plugin.display_name || plugin.id) + " icon";
    icon.width = 76;
    icon.height = 76;
    head.appendChild(icon);

    var titleWrap = el("div", "mcp-detail-title-wrap");
    titleWrap.appendChild(el("div", "eyebrow", (plugin.display_name || plugin.id) + " · " + (plugin.category || "Local Toolkit")));
    titleWrap.appendChild(el("h1", "", bv.outcome_headline || plugin.display_name || plugin.id));
    var badges = el("div", "badge-row");
    if (comm.price_display) badges.appendChild(el("span", "badge badge-price", "Commercial Plan: " + comm.price_display));
    badges.appendChild(el("span", "badge badge-ok", "100% Local on Your Computer"));
    if (comm.hardship_waiver_eligible) badges.appendChild(el("span", "badge", "Fee Waiver Eligible"));
    titleWrap.appendChild(badges);
    head.appendChild(titleWrap);
    hero.appendChild(head);

    if (plugin.tagline) hero.appendChild(el("p", "mcp-card-tagline", plugin.tagline));
    if (bv.roi_impact) hero.appendChild(el("p", "section-sub", bv.roi_impact));

    var panel = el("div", "checkout-panel");
    var priceCol = el("div", "checkout-price-col");
    priceCol.appendChild(el("div", "plan-price", (comm.price_display || "$15/mo") + " — À La Carte Signed Dashboard"));
    priceCol.appendChild(el("div", "mcp-card-meta", "Auto-installs locally & auto-announces to Antigravity, Claude, Codex, Hermes & Cursor · Zero cloud sharing"));
    panel.appendChild(priceCol);

    var ctas = el("div", "cta-row");
    ctas.appendChild(buildCheckoutCta(
      "Get Signed Dashboard (" + (comm.price_display || "") + ") \u2192",
      comm.sku,
      comm.checkout_endpoint || "/api/checkout",
      comm.price_usd,
      (plugin.page_url || ("mcp/" + plugin.id + ".html")) + "#checkout"
    ));

    var staticLink = el("a", "btn", "View Full Product Overview");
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
    var funnelTabs = document.getElementById("industry-funnel-tabs");
    if ((!grid && !bundlesGrid && !detailRoot && !funnelTabs) || typeof fetch !== "function") return;

    var searchInput = document.getElementById("mcp-search");
    var roleSelect = document.getElementById("mcp-role");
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
      local_device: "Local Computer",
      cross_jurisdiction: "Everywhere / Cross-Region"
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
        if (!grid) {
          initIndustryFunnel(catalog, null);
          return;
        }

        var pathways = Array.isArray(catalog.industry_pathways) ? catalog.industry_pathways : [];
        var roleIds = [];
        var roleLabels = {};
        for (var rIdx = 0; rIdx < pathways.length; rIdx++) {
          roleIds.push(pathways[rIdx].id);
          roleLabels[pathways[rIdx].id] = pathways[rIdx].short_label || pathways[rIdx].label;
        }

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

        populateSelect(roleSelect, roleIds, "All Industries & Roles", roleLabels);
        populateSelect(categorySelect, cats, "All Categories (" + cats.length + ")");
        populateSelect(practiceSelect, practices, "All Workflow Areas (" + practices.length + ")");
        populateSelect(scopeSelect, scopes, "All Regions", scopeLabels);

        try {
          var initialRole = new URLSearchParams(window.location.search || "").get("role") || "";
          if (initialRole && roleSelect && roleLabels[initialRole]) {
            roleSelect.value = initialRole;
          }
        } catch (_) {}

        function applyFilters() {
          var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
          var role = roleSelect ? roleSelect.value : "";
          var cat = categorySelect ? categorySelect.value : "";
          var prac = practiceSelect ? practiceSelect.value : "";
          var scope = scopeSelect ? scopeSelect.value : "";

          var filtered = [];
          for (var idx = 0; idx < allPlugins.length; idx++) {
            var item = allPlugins[idx];
            if (role && (!item.personas || item.personas.indexOf(role) === -1)) continue;
            if (cat && item.category !== cat) continue;
            if (prac && (!item.practice_areas || item.practice_areas.indexOf(prac) === -1)) continue;
            if (scope) {
              var tiers = item.jurisdiction_tiers || [];
              if (item.jurisdiction_scope !== scope && tiers.indexOf(scope) === -1) continue;
            }
            if (q) {
              var bv = item.buyer_value || {};
              var hay = [
                item.id,
                item.display_name,
                item.category,
                item.tagline,
                item.description,
                bv.outcome_headline || "",
                bv.who_its_for || "",
                bv.roi_impact || "",
                (item.practice_areas || []).join(" "),
                (item.jurisdictions || []).join(" "),
                (item.tags || []).join(" ")
              ].join(" ").toLowerCase();
              if (hay.indexOf(q) === -1) continue;
            }
            filtered.push(item);
          }

          if (statusEl) {
            statusEl.textContent = "Showing " + filtered.length + " of " + allPlugins.length + " local-first toolkits.";
          }
          renderCatalogCards(grid, filtered);
        }

        initIndustryFunnel(catalog, function (roleId) {
          if (roleSelect) roleSelect.value = roleId;
          applyFilters();
        });

        if (searchInput) searchInput.addEventListener("input", applyFilters);
        if (roleSelect) roleSelect.addEventListener("change", applyFilters);
        if (categorySelect) categorySelect.addEventListener("change", applyFilters);
        if (practiceSelect) practiceSelect.addEventListener("change", applyFilters);
        if (scopeSelect) scopeSelect.addEventListener("change", applyFilters);
        if (resetBtn) {
          resetBtn.addEventListener("click", function () {
            if (searchInput) searchInput.value = "";
            if (roleSelect) roleSelect.value = "";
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
          statusEl.textContent = "Unable to load catalog data right now. Please refresh or explore the solution suites below.";
        }
      });
  }

  function init() {
    initSwitcher();
    initMobileNav();
    applyLocale(detectLocale(), false);
    initCheckoutButtons();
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
