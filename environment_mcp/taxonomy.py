"""Canonical category, practice-area, jurisdiction-tier & multi-facet search helpers."""

from __future__ import annotations

from typing import Any

from .profiles import INSTALL_PROFILE_SPECS, normalize_profile_name

CANONICAL_CATEGORY_ALIASES: dict[str, str] = {
    "legal & court ops": "Legal & Courts",
    "legal & efiling": "Legal & Courts",
    "legal & courts": "Legal & Courts",
    "finance & legal": "Finance & Banking",
    "finance & banking": "Finance & Banking",
    "veterans & benefits": "Veterans & Civic",
    "civic & governance": "Veterans & Civic",
    "veterans & civic": "Veterans & Civic",
    "analytics & web": "Social & Analytics",
    "social & publishing": "Social & Analytics",
    "social & analytics": "Social & Analytics",
    "messaging & comms": "Messaging & Evidence",
    "messaging & evidence": "Messaging & Evidence",
    "ai & orchestration": "AI & Models",
    "ai & models": "AI & Models",
}

JURISDICTION_TIER_LABELS: dict[str, str] = {
    "county": "County",
    "state": "State",
    "national": "National / Federal",
    "federal": "Federal",
    "international": "International",
    "local_device": "Local Device",
    "cross_jurisdiction": "Cross-Jurisdiction",
}

JURISDICTION_TIER_ORDER: dict[str, int] = {
    "county": 0,
    "state": 1,
    "national": 2,
    "federal": 3,
    "international": 4,
    "local_device": 5,
    "cross_jurisdiction": 6,
}

# Explicit authoritative taxonomy defaults keyed by plugin ID so both bundled catalog
# entries and live discovered local repositories inherit accurate practice & scope metadata.
PLUGIN_TAXONOMY_DEFAULTS: dict[str, dict[str, Any]] = {
    "roshi-one-legal-mcp": {
        "category": "Legal & Courts",
        "practice_areas": ["Court eFiling", "Civil & Family Litigation", "Service of Process", "Conformed Vault"],
        "jurisdiction_scope": "state",
        "jurisdiction_tiers": ["county", "state", "national"],
        "jurisdictions": ["California", "US Superior & Trial Courts"],
    },
    "roshi-truefiling-mcp": {
        "category": "Legal & Courts",
        "practice_areas": ["Court eFiling", "Appellate & Supreme Court", "Probate", "Register of Actions"],
        "jurisdiction_scope": "state",
        "jurisdiction_tiers": ["county", "state"],
        "jurisdictions": ["California Appellate & Supreme", "Michigan (MiFILE)", "Georgia Probate", "Ohio"],
    },
    "roshi-tyler-tech-mcp": {
        "category": "Legal & Courts",
        "practice_areas": ["Court eFiling", "Civil & Family Litigation", "eService", "Case Search"],
        "jurisdiction_scope": "state",
        "jurisdiction_tiers": ["county", "state", "national"],
        "jurisdictions": ["California (eFileCA)", "Texas (eFileTX)", "Illinois (eFileIL)", "Georgia (eFileGA)", "Multi-State Odyssey"],
    },
    "roshi-talkingparents-mcp": {
        "category": "Legal & Courts",
        "practice_areas": ["Family Law & Co-Parenting", "Courtroom Evidence"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["county", "state", "local_device"],
        "jurisdictions": ["Local Case Archive", "Multi-Jurisdiction Family Court"],
    },
    "roshi-ftr-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Courtroom Audio & FTR (.trm)", "Certified Shorthand Reporters (CSR)", "Litigation Evidence"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["county", "state", "federal", "local_device"],
        "jurisdictions": ["Local Device", "Cross-Jurisdiction Courtroom Audio"],
    },
    "roshi-transcription-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Universal Transcription & Diarization", "Google Recorder & Media", "Legal & General Docs", "Certified Shorthand Reporters (CSR)"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local GPU", "Google Recorder / Hearings / Documents"],
    },
    "roshi-recorder-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Audio Evidence Vault", "Long-Form Safe-Vault (18h+)", "Legal & DV Documentation"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device", "Google Recorder"],
    },
    "roshi-speech-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Local TTS & Spoken Alerts", "Accessibility"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Device"],
    },
    "roshi-google-music-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Media & Jukebox Control"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Intranet"],
    },
    "roshi-diarization-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Legacy Audio Diarization"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Device (Deprecated -> roshi-transcription-mcp)"],
    },
    "roshi-signal-mcp": {
        "category": "Messaging & Evidence",
        "practice_areas": ["Encrypted Messaging Evidence", "Chain-of-Custody Export", "DV & Trafficking Documentation"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device (Signal Desktop)", "Cross-Jurisdiction Evidence"],
    },
    "roshi-google-chat-mcp": {
        "category": "Messaging & Evidence",
        "practice_areas": ["Messaging & Workspace Evidence", "Non-Destructive Edit/Delete Vault", "Litigation & Investigations"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device / Workspace", "Cross-Jurisdiction Evidence"],
    },
    "roshi-google-messages-mcp": {
        "category": "Messaging & Evidence",
        "practice_areas": ["SMS/MMS/RCS Evidence", "DV & Family Law Documentation"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device (SMS/MMS)", "Cross-Jurisdiction Evidence"],
    },
    "roshi-google-meet-mcp": {
        "category": "Messaging & Evidence",
        "practice_areas": ["Video Hearings & Meetings", "Multi-AI Collaboration"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-google-cameras-mcp": {
        "category": "Messaging & Evidence",
        "practice_areas": ["Camera & Perimeter Evidence", "SafeHaven & DV Safety"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device", "Home / Perimeter"],
    },
    "roshi-chase-mcp": {
        "category": "Finance & Banking",
        "practice_areas": ["Financial & Bank Forensics", "Read-Only Payment Proof & Zelle", "Pre-Lockout Preservation"],
        "jurisdiction_scope": "national",
        "jurisdiction_tiers": ["national", "local_device"],
        "jurisdictions": ["United States Banking", "Local Vault"],
    },
    "roshi-va-mcp": {
        "category": "Veterans & Civic",
        "practice_areas": ["Veterans Benefits & Appeals", "VA PCAFC & Form Vault"],
        "jurisdiction_scope": "federal",
        "jurisdiction_tiers": ["national", "federal"],
        "jurisdictions": ["United States (Federal VA)"],
    },
    "roshi-echoaction-mcp": {
        "category": "Veterans & Civic",
        "practice_areas": ["Civic & Government Accountability", "Oversight & International Routing"],
        "jurisdiction_scope": "international",
        "jurisdiction_tiers": ["county", "state", "national", "federal", "international"],
        "jurisdictions": ["County", "State", "United States Federal", "International"],
    },
    "roshi-environment-mcp": {
        "category": "Core Infrastructure",
        "practice_areas": ["Core Platform & Marketplace", "Plugin Governance"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-server-manager-mcp": {
        "category": "Core Infrastructure",
        "practice_areas": ["Core Platform & Security", "Port & Threat Telemetry"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Host & Intranet"],
    },
    "roshi-cert-manager-mcp": {
        "category": "Core Infrastructure",
        "practice_areas": ["Core Platform & Security", "Local Root CA & HTTPS"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Host & LAN Devices"],
    },
    "roshi-agent-board-mcp": {
        "category": "AI & Models",
        "practice_areas": ["Multi-Agent Orchestration", "Git-Synced Coordination"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local & Federated Workspaces"],
    },
    "roshi-model-manager-mcp": {
        "category": "AI & Models",
        "practice_areas": ["Local AI Model & VRAM Governance", "Offline Courtroom AI"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local GPU"],
    },
    "roshi-emissary-mcp": {
        "category": "AI & Models",
        "practice_areas": ["Autonomous Identity & Memory"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Device"],
    },
    "roshi-kempo-mcp": {
        "category": "AI & Models",
        "practice_areas": ["AI Ethics & Benchmark Evaluation"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-disk-space-mcp": {
        "category": "System & Storage",
        "practice_areas": ["Disk Space & Bloat Cleanup", "Local Vault Maintenance"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Device"],
    },
    "roshi-linkedin-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Social & Growth", "Professional Publishing"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-meta-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Social & Growth", "Messaging & Publishing"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-x-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Social & Growth", "Video & Cadence Publishing"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-reddit-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Social & Growth", "Community Discovery"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-youtube-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Social & Growth", "Video Publishing & Studio"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-google-analytics-mcp": {
        "category": "Social & Analytics",
        "practice_areas": ["Analytics & Web", "SEO & Conversion Telemetry"],
        "jurisdiction_scope": "cross_jurisdiction",
        "jurisdiction_tiers": ["cross_jurisdiction"],
        "jurisdictions": ["Cross-Jurisdiction"],
    },
    "roshi-audio-sentiment-mcp": {
        "category": "Audio & Voice",
        "practice_areas": ["Voice Emotion & Sentiment Diarization", "Multimodal Sentiment Fusion"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device", "cross_jurisdiction"],
        "jurisdictions": ["Local Device"],
    },
    "roshi-food-ordering-mcp": {
        "category": "Mobility & Road Trip",
        "practice_areas": ["Road-Trip Food Discovery & Pickup", "EV Charging-Stop Pairing"],
        "jurisdiction_scope": "national",
        "jurisdiction_tiers": ["local_device", "national"],
        "jurisdictions": ["United States Road Corridors", "Local Device"],
    },
    "roshi-ev-charging-mcp": {
        "category": "Mobility & Road Trip",
        "practice_areas": ["EV Fast Charging & NACS Filtering", "Cold-Weather EV Trip Planning"],
        "jurisdiction_scope": "national",
        "jurisdiction_tiers": ["local_device", "national"],
        "jurisdictions": ["United States Charging Corridors", "Local Device"],
    },
    "roshi-vw-mcp": {
        "category": "Mobility & Road Trip",
        "practice_areas": ["EV Vehicle Telemetry (myVW / Android Auto)", "Read-Only Trip & Charging Vault"],
        "jurisdiction_scope": "local_device",
        "jurisdiction_tiers": ["local_device"],
        "jurisdictions": ["Local Vehicle Telemetry"],
    },
}

_GENERIC_PLACEHOLDER_CATEGORIES = frozenset({"", "other", "custom", "local / custom", "community / github"})


def normalize_category_label(category: str, plugin_id: str = "") -> str:
    """Map fragmented or stale cached category strings onto consistent canonical Marketplace categories."""
    override = PLUGIN_TAXONOMY_DEFAULTS.get(plugin_id, {}).get("category")
    raw = str(category or "").strip()
    raw_low = raw.lower()
    if override and (raw_low in _GENERIC_PLACEHOLDER_CATEGORIES or raw_low in CANONICAL_CATEGORY_ALIASES):
        return override
    if not raw:
        return override or "Other"
    mapped = CANONICAL_CATEGORY_ALIASES.get(raw_low)
    if mapped:
        return mapped
    return raw


def _clean_string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",") if part.strip()]
    elif isinstance(value, (list, tuple, set)):
        items = [str(item).strip() for item in value if str(item).strip()]
    else:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        low = item.lower()
        if low not in seen:
            seen.add(low)
            out.append(item)
    return out


def normalize_jurisdiction_tier(value: str) -> str:
    clean = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "natl": "national",
        "nat": "national",
        "intl": "international",
        "global": "cross_jurisdiction",
        "all": "cross_jurisdiction",
        "local": "local_device",
        "us_federal": "federal",
    }
    return aliases.get(clean, clean)


def normalize_plugin_taxonomy(plugin: dict[str, Any]) -> dict[str, Any]:
    """Return enriched category, practice_areas, jurisdiction_scope, jurisdiction_tiers, and jurisdictions."""
    pid = str(plugin.get("id") or "").strip()
    defaults = PLUGIN_TAXONOMY_DEFAULTS.get(pid, {})

    category = normalize_category_label(str(plugin.get("category") or ""), pid)

    practice_areas = _clean_string_list(plugin.get("practice_areas")) or list(
        defaults.get("practice_areas") or ([category] if category not in ("Other", "Custom", "Local / Custom") else ["General"])
    )

    raw_tiers = _clean_string_list(plugin.get("jurisdiction_tiers"))
    tiers = [normalize_jurisdiction_tier(t) for t in raw_tiers if normalize_jurisdiction_tier(t)]
    if not tiers:
        tiers = list(defaults.get("jurisdiction_tiers") or ["cross_jurisdiction"])
    # Preserve unique normalized tiers sorted hierarchically.
    tiers = sorted(dict.fromkeys(tiers), key=lambda t: (JURISDICTION_TIER_ORDER.get(t, 99), t))

    raw_scope = str(plugin.get("jurisdiction_scope") or "").strip()
    jurisdiction_scope = (
        normalize_jurisdiction_tier(raw_scope)
        if raw_scope
        else str(defaults.get("jurisdiction_scope") or tiers[0])
    )
    if jurisdiction_scope not in tiers:
        tiers = sorted([*tiers, jurisdiction_scope], key=lambda t: (JURISDICTION_TIER_ORDER.get(t, 99), t))

    jurisdictions = _clean_string_list(plugin.get("jurisdictions")) or list(
        defaults.get("jurisdictions") or [JURISDICTION_TIER_LABELS.get(jurisdiction_scope, jurisdiction_scope.title())]
    )

    return {
        "category": category,
        "practice_areas": practice_areas,
        "jurisdiction_scope": jurisdiction_scope,
        "jurisdiction_tiers": tiers,
        "jurisdictions": jurisdictions,
    }


def filter_plugins(
    plugins: list[dict[str, Any]],
    *,
    status: str = "all",
    category: str = "",
    practice_area: str = "",
    jurisdiction_scope: str = "",
    jurisdiction: str = "",
    profile: str = "",
    host: str = "",
    query: str = "",
) -> list[dict[str, Any]]:
    """Apply consistent multi-facet Marketplace filters across MCP tools, CLI, and HTTP API."""
    filtered = list(plugins)

    st = (status or "all").strip().lower()
    if st == "installed":
        filtered = [p for p in filtered if p.get("installed")]
    elif st == "available":
        filtered = [p for p in filtered if not p.get("installed") and p.get("status") != "legacy"]
    elif st in ("updates", "outdated", "drifted"):
        filtered = [p for p in filtered if p.get("needs_update")]
    elif st in ("daemons", "running"):
        filtered = [p for p in filtered if p.get("daemon_online")]
    elif st == "core":
        filtered = [p for p in filtered if p.get("core_boot") or p.get("auto_start")]
    elif st == "legacy":
        filtered = [p for p in filtered if p.get("status") == "legacy"]

    if category:
        cat_clean = category.strip().lower()
        canonical_target = CANONICAL_CATEGORY_ALIASES.get(cat_clean, category.strip()).lower()
        filtered = [
            p
            for p in filtered
            if str(p.get("category") or "").strip().lower() in (cat_clean, canonical_target)
        ]

    if practice_area:
        pa_l = practice_area.strip().lower()
        filtered = [
            p
            for p in filtered
            if any(pa_l in str(item).lower() for item in (p.get("practice_areas") or []))
        ]

    if jurisdiction_scope:
        scope_norm = normalize_jurisdiction_tier(jurisdiction_scope)
        filtered = [
            p
            for p in filtered
            if scope_norm == str(p.get("jurisdiction_scope") or "").lower()
            or scope_norm in [str(t).lower() for t in (p.get("jurisdiction_tiers") or [])]
        ]

    if jurisdiction:
        jur_l = jurisdiction.strip().lower()
        filtered = [
            p
            for p in filtered
            if any(jur_l in str(item).lower() for item in (p.get("jurisdictions") or []))
        ]

    if profile:
        pnorm = normalize_profile_name(profile)
        allowed = set(INSTALL_PROFILE_SPECS[pnorm]["includes"])
        filtered = [p for p in filtered if p.get("install_profile") in allowed]

    if host:
        h_clean = host.strip().lower().replace("-", "_")
        if h_clean == "claude":
            h_clean = "claude_code"
        filtered = [p for p in filtered if h_clean in (p.get("installed_hosts") or [])]

    if query:
        q = query.strip().lower()
        filtered = [
            p
            for p in filtered
            if q
            in " ".join(
                [
                    str(p.get("id") or ""),
                    str(p.get("short_id") or ""),
                    str(p.get("display_name") or ""),
                    str(p.get("category") or ""),
                    str(p.get("tagline") or ""),
                    str(p.get("description") or ""),
                    " ".join(str(x) for x in (p.get("tags") or [])),
                    " ".join(str(x) for x in (p.get("skills") or [])),
                    " ".join(str(x) for x in (p.get("practice_areas") or [])),
                    " ".join(str(x) for x in (p.get("jurisdictions") or [])),
                    " ".join(str(x) for x in (p.get("jurisdiction_tiers") or [])),
                ]
            ).lower()
        ]

    return filtered


def summarize_catalog_facets(plugins: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute sorted taxonomy inventories and facet counts for UI dropdowns and API consumers."""
    category_counts: dict[str, int] = {}
    practice_counts: dict[str, int] = {}
    scope_counts: dict[str, int] = {}
    jurisdiction_counts: dict[str, int] = {}

    for p in plugins:
        cat = str(p.get("category") or "Other")
        category_counts[cat] = category_counts.get(cat, 0) + 1
        for pa in p.get("practice_areas") or []:
            practice_counts[pa] = practice_counts.get(pa, 0) + 1
        for tier in p.get("jurisdiction_tiers") or ([p.get("jurisdiction_scope")] if p.get("jurisdiction_scope") else []):
            scope_counts[tier] = scope_counts.get(tier, 0) + 1
        for jur in p.get("jurisdictions") or []:
            jurisdiction_counts[jur] = jurisdiction_counts.get(jur, 0) + 1

    ordered_scopes = sorted(scope_counts.keys(), key=lambda t: (JURISDICTION_TIER_ORDER.get(t, 99), t))
    return {
        "categories": sorted(category_counts.keys()),
        "practice_areas": sorted(practice_counts.keys()),
        "jurisdiction_tiers": ordered_scopes,
        "jurisdiction_scope_labels": {t: JURISDICTION_TIER_LABELS.get(t, t.replace("_", " ").title()) for t in ordered_scopes},
        "jurisdictions": sorted(jurisdiction_counts.keys()),
        "facet_counts": {
            "categories": dict(sorted(category_counts.items())),
            "practice_areas": dict(sorted(practice_counts.items())),
            "jurisdiction_tiers": {k: scope_counts[k] for k in ordered_scopes},
            "jurisdictions": dict(sorted(jurisdiction_counts.items())),
        },
    }
