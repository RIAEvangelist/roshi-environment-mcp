"""Install profile packs for Roshi's Environment MCP.

Defines explicit install profiles (`core`, `standard`, `legal`, `finance`, `full`)
so that Court/Legal and Finance MCPs remain strictly opt-in outside Core and
Standard installations.
"""

from __future__ import annotations

from typing import Any

VALID_INSTALL_PROFILES: tuple[str, ...] = ("core", "standard", "legal", "finance", "full")

CORE_PROFILE_PLUGINS: tuple[str, ...] = (
    "roshi-environment-mcp",
    "roshi-server-manager-mcp",
    "roshi-model-manager-mcp",
    "roshi-agent-board-mcp",
)

LEGAL_PROFILE_PLUGINS: tuple[str, ...] = (
    "roshi-one-legal-mcp",
    "roshi-truefiling-mcp",
    "roshi-tyler-tech-mcp",
    "roshi-ftr-mcp",
    "roshi-talkingparents-mcp",
)

FINANCE_PROFILE_PLUGINS: tuple[str, ...] = (
    "roshi-chase-mcp",
)

OPT_IN_PROFILES: tuple[str, ...] = ("legal", "finance")

INSTALL_PROFILE_SPECS: dict[str, dict[str, Any]] = {
    "core": {
        "id": "core",
        "label": "Core Boot Quartet",
        "description": (
            "Essential local Roshi infrastructure only: Environment, Server Manager, "
            "Model Manager, and Agent Board. Excludes Court/Legal and Finance MCPs."
        ),
        "opt_in_required": False,
        "includes": ["core"],
    },
    "standard": {
        "id": "standard",
        "label": "Standard Ecosystem",
        "description": (
            "Core Boot Quartet plus general-purpose voice, messaging, storage, media, "
            "and social Roshi MCPs. Strictly excludes opt-in Court/Legal and Finance MCPs."
        ),
        "opt_in_required": False,
        "includes": ["core", "standard"],
    },
    "legal": {
        "id": "legal",
        "label": "Court & Legal Ops (Opt-In)",
        "description": (
            "Opt-in pack for court eFiling, courtroom audio, and co-parenting records: "
            "One Legal, TrueFiling, Tyler Tech, FTR, and TalkingParents."
        ),
        "opt_in_required": True,
        "includes": ["legal"],
    },
    "finance": {
        "id": "finance",
        "label": "Finance & Banking (Opt-In)",
        "description": (
            "Opt-in pack for strictly read-only personal financial archiving: Chase Bank MCP."
        ),
        "opt_in_required": True,
        "includes": ["finance"],
    },
    "full": {
        "id": "full",
        "label": "Full Ecosystem (Explicit Opt-In)",
        "description": (
            "All official non-legacy Roshi MCPs including Core, Standard, Court/Legal, and Finance."
        ),
        "opt_in_required": True,
        "includes": ["core", "standard", "legal", "finance"],
    },
}

_LEGAL_SET = frozenset(LEGAL_PROFILE_PLUGINS)
_FINANCE_SET = frozenset(FINANCE_PROFILE_PLUGINS)
_CORE_SET = frozenset(CORE_PROFILE_PLUGINS)


def normalize_profile_name(profile: str) -> str:
    clean = (profile or "").strip().lower().replace("-", "_")
    aliases = {
        "court": "legal",
        "court_legal": "legal",
        "legal_ops": "legal",
        "banking": "finance",
        "all": "full",
    }
    clean = aliases.get(clean, clean)
    if clean not in VALID_INSTALL_PROFILES:
        raise ValueError(
            f"Unsupported install_profile '{profile}'. "
            f"Choose one of: {', '.join(VALID_INSTALL_PROFILES)}."
        )
    return clean


def classify_plugin_profile(entry: dict[str, Any]) -> str:
    """Return the canonical install_profile ('core', 'standard', 'legal', 'finance', or 'legacy') for a plugin."""
    pid = str(entry.get("id") or "").strip()
    status = str(entry.get("status") or "").strip().lower()
    if status == "legacy":
        return "legacy"
    if pid in _LEGAL_SET:
        return "legal"
    if pid in _FINANCE_SET:
        return "finance"
    if pid in _CORE_SET:
        return "core"

    explicit = str(entry.get("install_profile") or "").strip().lower()
    if explicit in ("core", "standard", "legal", "finance"):
        return explicit

    category = str(entry.get("category") or "").strip().lower()
    tags = {str(t).strip().lower() for t in (entry.get("tags") or [])}
    if "finance" in category or "banking" in tags:
        return "finance"
    if any(tok in category for tok in ("legal", "court", "efiling")) or (
        tags & {"efiling", "court", "court-audio", "one-legal", "truefiling", "tyler-tech", "talkingparents"}
    ):
        return "legal"
    return "standard"


def is_opt_in_profile(profile_name: str) -> bool:
    return profile_name in OPT_IN_PROFILES


def resolve_profile_plugins(
    profile: str,
    catalog: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return ordered plugin dicts included in `profile`, keeping Court/Legal and Finance strictly opt-in."""
    norm = normalize_profile_name(profile)
    allowed_tiers = set(INSTALL_PROFILE_SPECS[norm]["includes"])
    selected: list[dict[str, Any]] = []
    for pid in sorted(catalog.keys()):
        entry = catalog[pid]
        if entry.get("status") == "legacy":
            continue
        tier = classify_plugin_profile(entry)
        if tier in allowed_tiers:
            selected.append({**entry, "install_profile": tier, "opt_in_required": is_opt_in_profile(tier)})

    # Keep Core Boot Quartet first in deterministic order
    core_rank = {pid: idx for idx, pid in enumerate(CORE_PROFILE_PLUGINS)}
    selected.sort(key=lambda p: (0 if p["id"] in core_rank else 1, core_rank.get(p["id"], 99), p["id"]))
    return selected


def summarize_install_profiles(
    catalog: dict[str, dict[str, Any]],
    installed_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Build UI/API/CLI metadata for all install_profile packs."""
    installed = installed_ids or set()
    summaries: list[dict[str, Any]] = []
    for pid in VALID_INSTALL_PROFILES:
        spec = dict(INSTALL_PROFILE_SPECS[pid])
        members = resolve_profile_plugins(pid, catalog)
        member_ids = [m["id"] for m in members]
        installed_count = sum(1 for m in member_ids if m in installed)
        summaries.append(
            {
                **spec,
                "plugin_ids": member_ids,
                "plugin_count": len(member_ids),
                "installed_count": installed_count,
                "missing_count": len(member_ids) - installed_count,
            }
        )
    return summaries
