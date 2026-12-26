#!/usr/bin/env python3
"""Generate `site/assets/catalog-data.json` and static per-MCP pages (`site/mcp/<plugin-id>.html`).

Reads `registry/catalog.json` as the single source of truth for the 31 official Roshi MCPs
and merges exact commercial SKU pricing, 12 Geo / Firm-Size / Agency / On-Site Hardware
bundles, dual-license breakdowns, and Legal-AI compatibility flags synced with
TheWizardNexus/Stripe-Server (`modules/commercial-skus.js`).
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_CATALOG_PATH = REPO_ROOT / "registry" / "catalog.json"
SITE_DIR = REPO_ROOT / "site"
SITE_ASSETS_DIR = SITE_DIR / "assets"
SITE_CATALOG_JSON = SITE_ASSETS_DIR / "catalog-data.json"
SITE_MCP_DIR = SITE_DIR / "mcp"

POLAR_PRIVATE_AI_CHECKOUT_URL = (
    "https://buy.polar.sh/polar_cl_KWxEVLthTqQvm1uaBjYywYxj9wMz8pS9tUyK63Ho85R"
)
SERVICE_INQUIRY_BASE_URL = "https://thewizardnexus.com/service-private-ai.html"
CONTACT_URL = "https://thewizardnexus.com/contact.html"
CHECKOUT_ENDPOINT = "/api/checkout"

# Verified standalone repo LICENSE files on disk (MIT), vs repos governed by repo LICENSE (MIT / AGPL-3.0).
MIT_VERIFIED_REPOS = frozenset(
    {
        "roshi-environment-mcp",
        "roshi-agent-board-mcp",
        "roshi-server-manager-mcp",
        "roshi-model-manager-mcp",
        "roshi-speech-mcp",
        "roshi-transcription-mcp",
        "roshi-recorder-mcp",
        "roshi-signal-mcp",
        "roshi-google-chat-mcp",
        "roshi-google-messages-mcp",
        "roshi-disk-space-mcp",
        "roshi-one-legal-mcp",
        "roshi-tyler-tech-mcp",
        "roshi-ftr-mcp",
        "roshi-cert-manager-mcp",
        "roshi-chase-mcp",
        "roshi-google-music-mcp",
        "roshi-truefiling-mcp",
        "roshi-google-meet-mcp",
    }
)

# Exact 31 standalone `mcp-plugin` SKUs aligned with Stripe-Server/modules/commercial-skus.js (7116c33d).
MCP_PLUGIN_SKUS: dict[str, dict[str, Any]] = {
    "roshi-environment-mcp": {
        "sku": "mcp-roshi-environment",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Unified Roshi MCP marketplace, multi-host plugin installer, health tracker & workday model orchestration"
        ],
    },
    "roshi-agent-board-mcp": {
        "sku": "mcp-roshi-agent-board",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local cross-project, cross-AI message board, handoffs, advisory locks & Git-backed federation"
        ],
    },
    "roshi-server-manager-mcp": {
        "sku": "mcp-roshi-server-manager",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local server & port guardian with exposure detection, .local HTTPS routing & forensic threat alerts"
        ],
    },
    "roshi-model-manager-mcp": {
        "sku": "mcp-roshi-model-manager",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Universal local AI model manager, weight deduplicator & shared GPU VRAM lease coordinator"
        ],
    },
    "roshi-emissary-mcp": {
        "sku": "mcp-roshi-emissary",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Zero-PII runtime for persistent AI agents with SHA-256 voice/portrait locks, burst cadence & heartbeats"
        ],
    },
    "roshi-speech-mcp": {
        "sku": "mcp-roshi-speech",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local Kokoro-82M & GPU neural TTS, spoken attention hooks, chimes & OpenAI-compatible local API"
        ],
    },
    "roshi-transcription-mcp": {
        "sku": "mcp-roshi-transcription",
        "price_usd": 29,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": True,
        "decoupled_note": (
            "Standalone Universal Transcription & Diarization Studio — completely separate from FTR. "
            "Supports Google Recorder, audio/video, hearings, and general transcription without buying FTR. "
            "Optional $49/mo CSR Studio Dual-Plugin Pack (redress-csr-studio-pack) combines both."
        ),
        "highlights": [
            "Completely separate from FTR: supports Google Recorder, audio/video files, hearings, interviews & document workflows",
            "Local GPU Nemotron-3 diarization + multi-pass ASR with court-reporter PDF/DOCX/TXT/SRT formatting",
            "Supports configurable 'Transcribed by <Studio>' branding cleanly",
        ],
    },
    "roshi-recorder-mcp": {
        "sku": "mcp-roshi-recorder",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Crash-safe Google Recorder archive, 18h+ local Safe-Vault checkpoints & timestamped clip export"
        ],
    },
    "roshi-signal-mcp": {
        "sku": "mcp-roshi-signal",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local Signal Desktop search, media preservation, ignore/redaction rules & exhibit export"
        ],
    },
    "roshi-google-chat-mcp": {
        "sku": "mcp-roshi-google-chat",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Non-destructive Google Chat history, edit preservation, Takeout import & thread export"
        ],
    },
    "roshi-google-messages-mcp": {
        "sku": "mcp-roshi-google-messages",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local SHA-256 SQLite FTS5 archive, XML/Takeout import, OTP redaction & thread exhibit export"
        ],
    },
    "roshi-disk-space-mcp": {
        "sku": "mcp-roshi-disk-space",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% offline Gravity-Well storage map, duplicate finder & dry-run-first Recycle Bin cleanup"
        ],
    },
    "roshi-one-legal-mcp": {
        "sku": "mcp-roshi-one-legal",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "CA/US court eFiling, physical filing, eService, clerk status monitor & SHA-256 conformed vault"
        ],
    },
    "roshi-tyler-tech-mcp": {
        "sku": "mcp-roshi-tyler-tech",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Multi-state Tyler Odyssey File & Serve (CA/TX/IL/GA+) envelopes, eService & conformed-copy vault"
        ],
    },
    "roshi-ftr-mcp": {
        "sku": "mcp-roshi-ftr",
        "price_usd": 29,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "decoupled_note": (
            "Standalone For The Record (.trm) Courtroom Audio Studio — independently purchasable without "
            "roshi-transcription-mcp. Optional $49/mo CSR Studio Dual-Plugin Pack (redress-csr-studio-pack) "
            "combines both."
        ),
        "highlights": [
            "Standalone For The Record (.trm) courtroom audio studio supporting CSRs and pro se / firm review",
            "Multi-channel stem splitter, WAV/MP3/M4A converter, clerk log notes & Search Folder watcher",
            "Independently purchasable without roshi-transcription-mcp",
        ],
    },
    "roshi-cert-manager-mcp": {
        "sku": "mcp-roshi-cert-manager",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local Root CA, live Port-443 SNI hot-reload, mDNS SAN auto-sync & encrypted LAN CA sync"
        ],
    },
    "roshi-chase-mcp": {
        "sku": "mcp-roshi-chase",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% read-only statements, Zelle receipts, check scans & SHA-256 payment-proof bundles"
        ],
    },
    "roshi-google-music-mcp": {
        "sku": "mcp-roshi-google-music",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local YouTube Music controller, 4-stage song inference & authenticated intranet jukebox dashboard"
        ],
    },
    "roshi-truefiling-mcp": {
        "sku": "mcp-roshi-truefiling",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "CA appellate, Georgia Probate, Ohio & Michigan MiFILE Register of Actions & conformed copies"
        ],
    },
    "roshi-google-meet-mcp": {
        "sku": "mcp-roshi-google-meet",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Isolated per-AI Google Meet presence, live captions/chat SHA-256 vault & local lip-sync avatar studio"
        ],
    },
    "roshi-kempo-mcp": {
        "sku": "mcp-roshi-kempo",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local-first 100-scenario AI safety & ethics evaluation suite with human-gated critical-failure review"
        ],
    },
    "roshi-linkedin-mcp": {
        "sku": "mcp-roshi-linkedin",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local LinkedIn archive, messaging search & draft-first publishing controls"
        ],
    },
    "roshi-meta-mcp": {
        "sku": "mcp-roshi-meta",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Unified local archive across Facebook, Messenger & Instagram with FTS5 search & SHA-256 preservation"
        ],
    },
    "roshi-talkingparents-mcp": {
        "sku": "mcp-roshi-talkingparents",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local TalkingParents 9-module court-record archive, exhibit indexing & SHA-256 evidence exports"
        ],
    },
    "roshi-x-mcp": {
        "sku": "mcp-roshi-x",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local X post, thread & DM archive with privacy locks and SHA-256 evidence preservation"
        ],
    },
    "roshi-reddit-mcp": {
        "sku": "mcp-roshi-reddit",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local Reddit thread search, archive & monitoring via TWiN Bridge with zero external cloud storage"
        ],
    },
    "roshi-youtube-mcp": {
        "sku": "mcp-roshi-youtube",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local multi-account & multi-channel YouTube transcript, metadata & publishing prep workflow"
        ],
    },
    "roshi-va-mcp": {
        "sku": "mcp-roshi-va",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local VA.gov archive & claims dossier organization with Veteran hardship fee-waiver eligibility"
        ],
    },
    "roshi-google-analytics-mcp": {
        "sku": "mcp-roshi-google-analytics",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local GA4 Admin & Data API queries, privacy-safe property audits & dashboard reporting"
        ],
    },
    "roshi-echoaction-mcp": {
        "sku": "mcp-roshi-echoaction",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Nonpartisan, human-directed Veteran & civic advocacy drafting and outreach tracking"
        ],
    },
    "roshi-diarization-mcp": {
        "sku": "mcp-roshi-diarization",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Legacy predecessor compatibility SKU; new deployments should select standalone roshi-transcription-mcp"
        ],
    },
}

# Exact 12 High-Value Geo, Firm-Size, Agency & On-Site Hardware Appliance Bundles (Stripe-Server 7116c33d).
COMMERCIAL_BUNDLES: list[dict[str, Any]] = [
    {
        "sku": "bundle-geo-california-complete",
        "bundle_group": "geographic",
        "bundle_group_label": "Geographic Suite",
        "name": "California Complete Legal & Evidence Suite",
        "price_usd": 499,
        "price_display": "$499/mo",
        "billing_interval": "monthly",
        "seat_model": "per-team-up-to-5",
        "plugin_limit": 10,
        "allowed_plugins": [
            "roshi-one-legal-mcp",
            "roshi-truefiling-mcp",
            "roshi-tyler-tech-mcp",
            "roshi-talkingparents-mcp",
            "roshi-ftr-mcp",
            "roshi-transcription-mcp",
            "roshi-recorder-mcp",
            "roshi-chase-mcp",
            "roshi-signal-mcp",
            "roshi-google-messages-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-geo-california-complete",
            "title": "CA Complete 3/3 EFSP + Evidence Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-geo-california-complete#walkthroughs",
        },
        "highlights": [
            "Full 3/3 California EFSP triad (One Legal, TrueFiling, Odyssey) + family/evidence/audio suite",
            "Standalone Studio UI + BYO-AI + opt-in Harvey BYOMCP Streamable HTTP /mcp compatibility",
        ],
    },
    {
        "sku": "bundle-geo-federal-appellate",
        "bundle_group": "geographic",
        "bundle_group_label": "Geographic Suite",
        "name": "Federal & Appellate Litigation Command Suite",
        "price_usd": 999,
        "price_display": "$999/mo",
        "billing_interval": "monthly",
        "seat_model": "per-team-up-to-10",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-federal-appellate",
            "title": "Federal & Appellate Command Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-geo-federal-appellate#walkthroughs",
        },
        "highlights": [
            "Appellate record preservation, SHA-256 conformed-copy vaults & Sentinel provenance integration",
            "Standalone Studio UI + BYO-AI + opt-in Harvey BYOMCP Streamable HTTP /mcp compatibility",
        ],
    },
    {
        "sku": "bundle-geo-intl-hague",
        "bundle_group": "geographic",
        "bundle_group_label": "Geographic Suite",
        "name": "International, Hague Convention & Diplomatic Oversight Suite",
        "price_usd": 1499,
        "price_display": "$1,499/mo",
        "billing_interval": "monthly",
        "seat_model": "per-team-up-to-10",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-intl-hague",
            "title": "10-Locale Hague & Diplomatic Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-geo-intl-hague#walkthroughs",
        },
        "highlights": [
            "10-locale evidence vaults, Hague/embassy/foreign-ministry dossier packs & Sentinel oversight bridge",
            "Standalone Studio UI + BYO-AI + opt-in Harvey BYOMCP Streamable HTTP /mcp compatibility",
        ],
    },
    {
        "sku": "bundle-geo-us-50-state",
        "bundle_group": "geographic",
        "bundle_group_label": "Geographic Suite",
        "name": "U.S. 50-State Multi-Jurisdiction Litigation Suite",
        "price_usd": 1999,
        "price_display": "$1,999/mo",
        "billing_interval": "monthly",
        "seat_model": "per-team-up-to-20",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-us-50-state",
            "title": "U.S. 50-State 31-MCP Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-geo-us-50-state#walkthroughs",
        },
        "highlights": [
            "All 31 cataloged Roshi MCPs unlocked across multi-state filing, evidence, audio & oversight workflows",
            "Standalone Studio UI + BYO-AI + opt-in Harvey BYOMCP Streamable HTTP /mcp compatibility",
        ],
    },
    {
        "sku": "bundle-firm-solo-pro",
        "bundle_group": "firm-size",
        "bundle_group_label": "Firm Size",
        "name": "Solo Practitioner Pro Legal & Evidence Suite",
        "price_usd": 299,
        "price_display": "$299/mo",
        "billing_interval": "monthly",
        "seat_model": "single-practitioner",
        "plugin_limit": 8,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-solo-pro",
            "title": "Solo Practitioner Pro Local Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-firm-solo-pro#walkthroughs",
        },
        "highlights": [
            "Up to 8 selectable legal, eFiling, audio & evidence MCPs with local-only client confidentiality",
            "Includes Standalone Local Studio + BYO-AI + Harvey BYOMCP / CoCounsel / Legora compatibility",
        ],
    },
    {
        "sku": "bundle-firm-small-team",
        "bundle_group": "firm-size",
        "bundle_group_label": "Firm Size",
        "name": "Small Law Firm Practice Suite (Up to 5 Seats)",
        "price_usd": 899,
        "price_display": "$899/mo",
        "billing_interval": "monthly",
        "seat_model": "up-to-5-seats",
        "plugin_limit": 16,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-small-team",
            "title": "Small Firm 5-Seat LAN Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-firm-small-team#walkthroughs",
        },
        "highlights": [
            "Shared LAN-ready dashboards, 16 selectable MCPs, commercial non-AGPL rights & Harvey BYOMCP support",
            "Zero cloud document egress; local Root CA HTTPS across up to 5 practitioners",
        ],
    },
    {
        "sku": "bundle-firm-mid-regional",
        "bundle_group": "firm-size",
        "bundle_group_label": "Firm Size",
        "name": "Mid-Size & Regional Firm Command Suite (Up to 20 Seats)",
        "price_usd": 2499,
        "price_display": "$2,499/mo",
        "billing_interval": "monthly",
        "seat_model": "up-to-20-seats",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-mid-regional",
            "title": "Mid-Size & Regional 20-Seat Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-firm-mid-regional#walkthroughs",
        },
        "highlights": [
            "All 31 cataloged MCPs, custom studio attribution, multi-matter LAN vaults & priority onboarding",
            "Full Harvey BYOMCP Streamable HTTP /mcp + CoCounsel + Legora + Claude/Codex host sync",
        ],
    },
    {
        "sku": "bundle-firm-national-enterprise",
        "bundle_group": "firm-size",
        "bundle_group_label": "Firm Size",
        "name": "National & Global Enterprise Legal Suite (Multi-Office)",
        "price_usd": 6500,
        "price_display": "$6,500+/mo",
        "price_note": "$6,500+/mo contract scoped per office count & SLA",
        "billing_interval": "monthly",
        "seat_model": "custom-enterprise-org",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-national-enterprise",
            "title": "National Enterprise Multi-Office Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-firm-national-enterprise#walkthroughs",
        },
        "highlights": [
            "Unlimited offices & jurisdictions, sovereign deployment option, Harvey/Legora/CoCounsel connectors & SLA",
            "Scoped per office count with dedicated Root CA multi-machine CA sync & audit governance",
        ],
    },
    {
        "sku": "bundle-agency-csr-documentor",
        "bundle_group": "agency",
        "bundle_group_label": "Agency Suite",
        "name": "CSR, LDA & Court Documentor Agency Suite",
        "price_usd": 599,
        "price_display": "$599/mo",
        "billing_interval": "monthly",
        "seat_model": "up-to-5-seats",
        "plugin_limit": 8,
        "allowed_plugins": [
            "roshi-ftr-mcp",
            "roshi-transcription-mcp",
            "roshi-recorder-mcp",
            "roshi-one-legal-mcp",
            "roshi-truefiling-mcp",
            "roshi-tyler-tech-mcp",
            "roshi-speech-mcp",
            "roshi-disk-space-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-agency-csr-documentor",
            "title": "CSR & Court Documentor Agency Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-agency-csr-documentor#walkthroughs",
        },
        "highlights": [
            "Full court-audio, universal diarization/transcription & 3/3 CA EFSP filing suite (FTR & Transcription decoupled)",
            "Configurable 'Transcribed by <Studio>' attribution with honest uncertified provenance footer",
        ],
    },
    {
        "sku": "bundle-agency-pi-forensics",
        "bundle_group": "agency",
        "bundle_group_label": "Agency Suite",
        "name": "Private Investigation & Digital Forensics Agency Suite",
        "price_usd": 1499,
        "price_display": "$1,499/mo",
        "billing_interval": "monthly",
        "seat_model": "up-to-10-seats",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-agency-pi-forensics",
            "title": "PI & Digital Forensics Exhibit Suite Walkthrough",
            "duration_label": "Walkthrough Video Slot",
            "cta_label": "Preview Walkthrough / Request Demo",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-agency-pi-forensics#walkthroughs",
        },
        "highlights": [
            "Read-only bank/Zelle forensics, encrypted messaging/camera/audio vaults & SHA-256 exhibit dossiers",
            "All 31 MCPs unlocked for up to 10 investigators with offline QR & LAN evidence sharing",
        ],
    },
    {
        "sku": "bundle-hardware-turnkey-workstation",
        "bundle_group": "turnkey-hardware",
        "bundle_group_label": "100% Local On-Site Hardware",
        "name": "Turnkey On-Site Legal Workstation Appliance (100% Local)",
        "price_usd": 12500,
        "price_display": "$12,500 one-time",
        "price_note": "$12,500 one-time hardware + pre-loaded local MCPs & dashboards; optional support SLA",
        "billing_interval": "one_time",
        "seat_model": "per-appliance",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-hardware-turnkey-workstation",
            "title": "Turnkey On-Site Legal Workstation Hardware Tour",
            "duration_label": "Hardware Walkthrough Slot",
            "cta_label": "Preview Hardware Tour / Request Build",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-hardware-turnkey-workstation#walkthroughs",
        },
        "highlights": [
            "Pre-configured 100% on-premises GPU workstation with all 31 MCPs, dashboards & local LLMs",
            "Zero third-party cloud exposure for client records, privileged prompts, or case strategy",
        ],
    },
    {
        "sku": "bundle-hardware-turnkey-firm-vault",
        "bundle_group": "turnkey-hardware",
        "bundle_group_label": "100% Local On-Site Hardware",
        "name": "Turnkey On-Site Sovereign Firm Vault Appliance (Multi-Seat LAN)",
        "price_usd": 29000,
        "price_display": "$29,000+ one-time",
        "price_note": "$29,000+ contract scoped per storage/GPU capacity & office SLA",
        "billing_interval": "one_time",
        "seat_model": "per-appliance-lan",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-hardware-turnkey-firm-vault",
            "title": "Sovereign Firm Vault Multi-Seat Rack Tour",
            "duration_label": "Hardware Walkthrough Slot",
            "cta_label": "Preview Hardware Tour / Request Scoping",
            "url": f"{SERVICE_INQUIRY_BASE_URL}?bundle=bundle-hardware-turnkey-firm-vault#walkthroughs",
        },
        "highlights": [
            "Multi-seat air-gapped on-premises server rack with local Root CA HTTPS, full MCP suite & encrypted backups",
            "Eliminates third-party cloud subpoena/discoverability risk out of the box",
        ],
    },
]

DEFAULT_COMPATIBILITY: dict[str, Any] = {
    "standalone_studio": True,
    "byo_ai_stdio": True,
    "harvey_byomcp": True,
    "harvey_protocol": "Streamable HTTP /mcp + OAuth or Bearer (opt-in)",
    "cocounsel_compatible": True,
    "legora_compatible": True,
    "local_only_default": True,
}


def resolve_icon_rel(plugin_id: str) -> str:
    candidate = SITE_ASSETS_DIR / "plugins" / f"{plugin_id}.webp"
    if candidate.exists():
        return f"assets/plugins/{plugin_id}.webp"
    return "assets/logo.webp"


def resolve_license_info(plugin_id: str) -> dict[str, str]:
    if plugin_id in MIT_VERIFIED_REPOS:
        return {
            "repo_license": "MIT",
            "commercial_license": "TheWizardNexus/Redress/COMMERCIAL-LICENSE.md",
            "summary": "MIT (standalone repository) · Commercial Non-AGPL & Team Suite rights via The Wizard Nexus LLC",
        }
    return {
        "repo_license": "AGPL-3.0 / MIT (per repo LICENSE)",
        "commercial_license": "TheWizardNexus/Redress/COMMERCIAL-LICENSE.md",
        "summary": "Open-source AGPL-3.0 / MIT (per repository LICENSE) · Commercial Non-AGPL practitioner rights via The Wizard Nexus LLC",
    }


def matching_bundles_for_plugin(plugin_id: str) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for bundle in COMMERCIAL_BUNDLES:
        allowed = bundle.get("allowed_plugins") or []
        if plugin_id in allowed:
            matched.append(bundle)
    # Include Solo Pro / Small Firm / 50-State / Turnkey Hardware as key upgrade paths
    for bundle in COMMERCIAL_BUNDLES:
        if bundle in matched:
            continue
        if bundle["sku"] in (
            "bundle-firm-solo-pro",
            "bundle-geo-us-50-state",
            "bundle-hardware-turnkey-workstation",
        ):
            matched.append(bundle)
    return matched[:4]


def build_enriched_catalog(raw_catalog: dict[str, Any]) -> dict[str, Any]:
    plugins = list(raw_catalog.get("plugins") or [])
    enriched_plugins: list[dict[str, Any]] = []

    for plugin in plugins:
        pid = str(plugin["id"])
        sku_info = MCP_PLUGIN_SKUS.get(pid)
        if not sku_info:
            raise KeyError(f"Missing commercial SKU mapping for catalog plugin '{pid}'")
        icon_rel = resolve_icon_rel(pid)
        lic_info = resolve_license_info(pid)
        rec_bundles = [
            {
                "sku": b["sku"],
                "name": b["name"],
                "price_display": b["price_display"],
                "bundle_group_label": b["bundle_group_label"],
            }
            for b in matching_bundles_for_plugin(pid)
        ]
        enriched = {
            **plugin,
            "icon": icon_rel,
            "page_url": f"mcp/{pid}.html",
            "interactive_url": f"mcp.html?id={pid}",
            "license": lic_info,
            "compatibility": dict(DEFAULT_COMPATIBILITY),
            "commercial": {
                "sku": sku_info["sku"],
                "price_usd": sku_info["price_usd"],
                "billing_interval": "monthly",
                "price_display": f"${sku_info['price_usd']}/mo",
                "hardship_waiver_eligible": bool(sku_info["hardship_waiver_eligible"]),
                "grant_eligible": bool(sku_info["grant_eligible"]),
                "studio_attribution_allowed": bool(sku_info["studio_attribution_allowed"]),
                "standalone": True,
                "highlights": list(sku_info["highlights"]),
                "decoupled_note": sku_info.get("decoupled_note", ""),
                "checkout_endpoint": CHECKOUT_ENDPOINT,
                "polar_fallback_url": POLAR_PRIVATE_AI_CHECKOUT_URL,
                "service_inquiry_url": f"{SERVICE_INQUIRY_BASE_URL}?sku={sku_info['sku']}",
                "recommended_bundles": rec_bundles,
            },
        }
        enriched_plugins.append(enriched)

    return {
        "schema_version": raw_catalog.get("schema_version", "1.0.0"),
        "registry_id": raw_catalog.get("registry_id", "roshi-official"),
        "name": raw_catalog.get("name", "Roshi MCP Official Marketplace"),
        "owner": raw_catalog.get("owner", {}),
        "updated_at": raw_catalog.get("updated_at", ""),
        "total_count": len(enriched_plugins),
        "commercial_policy": {
            "rights_owner": "The Wizard Nexus LLC",
            "checkout_endpoint": CHECKOUT_ENDPOINT,
            "polar_private_ai_url": POLAR_PRIVATE_AI_CHECKOUT_URL,
            "service_inquiry_url": SERVICE_INQUIRY_BASE_URL,
            "hardship_contact": "thewizardnexus@gmail.com",
            "commercial_license_doc": "TheWizardNexus/Redress/COMMERCIAL-LICENSE.md",
            "ftr_transcription_decoupled": True,
        },
        "commercial_bundles": COMMERCIAL_BUNDLES,
        "plugins": enriched_plugins,
    }


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def render_mcp_page(
    plugin: dict[str, Any],
    *,
    prev_plugin: dict[str, Any] | None = None,
    next_plugin: dict[str, Any] | None = None,
) -> str:
    pid = plugin["id"]
    name = plugin.get("display_name") or pid
    version = plugin.get("version") or "0.1.0"
    category = plugin.get("category") or "General"
    tagline = plugin.get("tagline") or ""
    desc = plugin.get("description") or ""
    local_host = plugin.get("local_hostname") or "roshi.env.local"
    icon_src = f"../{plugin['icon']}"
    comm = plugin["commercial"]
    lic = plugin["license"]
    compat = plugin["compatibility"]

    is_core = bool(plugin.get("auto_start"))
    boot_badge = (
        '<span class="badge badge-core">Core Boot Quartet</span>'
        if is_core
        else '<span class="badge badge-ok">On-Demand</span>'
    )
    hardship_badge = (
        '<span class="badge badge-ok">Pro Se Hardship Waiver Eligible</span>'
        if comm["hardship_waiver_eligible"]
        else ""
    )
    grant_badge = (
        '<span class="badge">Survivor / Nonprofit Grant Eligible</span>'
        if comm["grant_eligible"]
        else ""
    )
    studio_badge = (
        '<span class="badge">Configurable Studio Attribution</span>'
        if comm["studio_attribution_allowed"]
        else ""
    )

    highlights_html = "\n".join(f"        <li>{_esc(h)}</li>" for h in comm["highlights"])
    decoupled_html = (
        f'\n      <div class="callout"><strong>Standalone by Design:</strong> {_esc(comm["decoupled_note"])}</div>'
        if comm.get("decoupled_note")
        else ""
    )

    practice_list = ", ".join(plugin.get("practice_areas") or []) or category
    jurisdiction_list = ", ".join(plugin.get("jurisdictions") or []) or "Cross-Jurisdiction"
    tiers_list = ", ".join(plugin.get("jurisdiction_tiers") or []) or plugin.get("jurisdiction_scope") or "local_device"
    hosts_list = ", ".join(plugin.get("supported_hosts") or []) or "antigravity, hermes, codex, claude_code"
    data_dirs_html = ", ".join(f"<code>{_esc(d)}</code>" for d in (plugin.get("data_dirs") or [])) or "<code>~/.roshi-environment-mcp</code>"

    bundles_cards = []
    for b_ref in comm["recommended_bundles"]:
        full_b = next((x for x in COMMERCIAL_BUNDLES if x["sku"] == b_ref["sku"]), None)
        if not full_b:
            continue
        b_highlights = "".join(f"<li>{_esc(item)}</li>" for item in full_b["highlights"])
        bundles_cards.append(
            f"""        <article class="sku-card">
          <div>
            <div class="badge-row">
              <span class="badge badge-core">{_esc(full_b["bundle_group_label"])}</span>
              <span class="badge">{_esc(full_b["seat_model"])}</span>
            </div>
            <h3>{_esc(full_b["name"])}</h3>
            <div class="sku-price">{_esc(full_b["price_display"])}</div>
            <ul class="compact-list">{b_highlights}</ul>
          </div>
          <div class="cta-row">
            <a class="btn btn-primary" href="{_esc(full_b["video_slot"]["url"])}" target="_blank" rel="noopener" data-checkout-sku="{_esc(full_b["sku"])}" data-checkout-endpoint="{_esc(CHECKOUT_ENDPOINT)}" data-price-usd="{_esc(full_b["price_usd"])}">Checkout / Scope &rarr;</a>
            <a class="btn" href="../marketplace.html#bundles">All 12 Bundles</a>
          </div>
        </article>"""
        )
    bundles_grid_html = "\n".join(bundles_cards)

    prev_link = (
        f'<a href="{_esc(prev_plugin["id"])}.html">&larr; {_esc(prev_plugin["display_name"])}</a>'
        if prev_plugin
        else '<a href="../marketplace.html">&larr; All 31 MCPs</a>'
    )
    next_link = (
        f'<a href="{_esc(next_plugin["id"])}.html">{_esc(next_plugin["display_name"])} &rarr;</a>'
        if next_plugin
        else '<a href="../marketplace.html">Back to Storefront &rarr;</a>'
    )

    sku_code = comm["sku"]
    hardship_subject = f"Hardship Waiver Request: {pid} ({sku_code})"
    hardship_cta = (
        f'<a class="btn" href="{_esc(CONTACT_URL)}?subject={_esc(hardship_subject)}" target="_blank" rel="noopener">Request Hardship / Grant Waiver</a>'
        if comm["hardship_waiver_eligible"] or comm["grant_eligible"]
        else ""
    )

    page_title = f"{name} ({comm['price_display']}) — Roshi's Environment MCP"
    page_url = f"https://roshi.thewizardnexus.com/mcp/{pid}.html"
    og_image_url = "https://roshi.thewizardnexus.com/assets/roshi-ecosystem-marketplace.webp"
    og_image_alt = "Roshi's 31-MCP Ecosystem Storefront Constellation"
    license_url = (
        "https://opensource.org/license/mit"
        if lic["repo_license"] == "MIT"
        else "https://www.gnu.org/licenses/agpl-3.0.html"
    )
    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "@id": page_url,
            "name": name,
            "description": tagline or desc,
            "url": page_url,
            "applicationCategory": "DeveloperApplication",
            "operatingSystem": "Windows, macOS, Linux",
            "softwareVersion": version,
            "license": license_url,
            "image": og_image_url,
            "publisher": {
                "@type": "Organization",
                "name": "The Wizard Nexus LLC",
                "url": "https://thewizardnexus.com/",
            },
            "offers": {
                "@type": "Offer",
                "price": str(comm["price_usd"]),
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock",
                "url": page_url,
            },
        },
        indent=2,
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(tagline)}" />
  <meta name="theme-color" content="#07101f" />
  <meta name="robots" content="index,follow" />
  <link rel="canonical" href="{_esc(page_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="Roshi's Environment MCP" />
  <meta property="og:title" content="{_esc(page_title)}" />
  <meta property="og:description" content="{_esc(tagline)}" />
  <meta property="og:url" content="{_esc(page_url)}" />
  <meta property="og:image" content="{_esc(og_image_url)}" />
  <meta property="og:image:width" content="1344" />
  <meta property="og:image:height" content="756" />
  <meta property="og:image:alt" content="{_esc(og_image_alt)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(tagline)}" />
  <meta name="twitter:image" content="{_esc(og_image_url)}" />
  <meta name="twitter:image:alt" content="{_esc(og_image_alt)}" />
  <link rel="icon" href="../favicon.ico" sizes="any" />
  <link rel="icon" type="image/png" href="../assets/favicon-32.png" />
  <link rel="stylesheet" href="../styles.css" />
  <script src="../app.js" defer></script>
  <script type="application/ld+json">
{ld_json}
  </script>
</head>
<body>
  <a class="skip-link" href="#main-content" data-i18n="skip_to_main">Skip to main content</a>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="../index.html"><img src="../assets/logo.webp" alt="Roshi's Environment MCP" width="32" height="32" /> Roshi's Environment MCP</a>
      <button type="button" class="nav-toggle" aria-expanded="false" aria-controls="primary-nav" aria-label="Toggle navigation menu">
        <span aria-hidden="true">&#9776;</span> <span data-i18n="nav_menu">Menu</span>
      </button>
      <div id="primary-nav" class="nav-collapse">
        <nav class="nav" aria-label="Primary">
          <a href="../index.html" data-i18n="nav_home">Overview</a>
          <a class="active" aria-current="page" href="../marketplace.html" data-i18n="nav_marketplace">Marketplace &amp; Tracking</a>
          <a href="../hosts.html" data-i18n="nav_hosts">Multi-Host Setup</a>
          <a href="../tools.html" data-i18n="nav_tools">MCP Tools</a>
          <a href="../cli.html" data-i18n="nav_cli">CLI &amp; REST API</a>
          <a href="https://github.com/RIAEvangelist/roshi-environment-mcp" target="_blank" rel="noopener" data-i18n="nav_github">GitHub</a>
          <label class="sr-only" for="site-lang-select" data-i18n="lang_label">Language</label>
          <select id="site-lang-select" class="site-lang-select" aria-label="Language"></select>
        </nav>
      </div>
    </div>
  </header>

  <main id="main-content" class="wrap" tabindex="-1">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="../index.html">Overview</a> &rsaquo;
      <a href="../marketplace.html">31-MCP Storefront</a> &rsaquo;
      <span aria-current="page">{_esc(name)}</span>
    </nav>

    <section class="mcp-detail-hero">
      <div class="mcp-detail-head">
        <img class="mcp-detail-icon" src="{_esc(icon_src)}" alt="{_esc(name)} icon" width="76" height="76" />
        <div class="mcp-detail-title-wrap">
          <h1>{_esc(name)}</h1>
          <div class="mcp-card-id">{_esc(pid)} &middot; v{_esc(version)} &middot; SKU: <code>{_esc(comm["sku"])}</code></div>
          <div class="badge-row">
            <span class="badge badge-sku">Pro Se A-La-Carte: {_esc(comm["price_display"])}</span>
            <span class="badge">{_esc(category)}</span>
            {boot_badge}
            {hardship_badge}
            {grant_badge}
            {studio_badge}
          </div>
        </div>
      </div>

      <p class="mcp-card-tagline">{_esc(tagline)}</p>
      <p class="section-sub">{_esc(desc)}</p>

      <div class="checkout-panel">
        <div class="checkout-price-col">
          <div class="sku-price">{_esc(comm["price_display"])} <span class="sku-price-sub">Pro Se / Solo A-La-Carte Commercial License</span></div>
          <div class="mcp-card-meta">Includes 100% local execution, non-AGPL commercial practitioner rights on generated records, and full local provenance export.</div>
        </div>
        <div class="cta-row">
          <a class="btn btn-primary" href="{_esc(comm["service_inquiry_url"])}" target="_blank" rel="noopener" data-checkout-sku="{_esc(comm["sku"])}" data-checkout-endpoint="{_esc(CHECKOUT_ENDPOINT)}" data-polar-fallback="{_esc(POLAR_PRIVATE_AI_CHECKOUT_URL)}" data-price-usd="{_esc(comm["price_usd"])}">Direct Checkout ({_esc(comm["price_display"])}) &rarr;</a>
          <a class="btn" href="{_esc(POLAR_PRIVATE_AI_CHECKOUT_URL)}" target="_blank" rel="noopener">Polar Private AI Checkout</a>
          {hardship_cta}
        </div>
      </div>{decoupled_html}
    </section>

    <section class="section-block" aria-labelledby="highlights-heading">
      <h2 id="highlights-heading">Capabilities &amp; Commercial Scope</h2>
      <ul>
{highlights_html}
      </ul>
    </section>

    <section class="section-block" aria-labelledby="scope-heading">
      <h2 id="scope-heading">Jurisdiction, Domain &amp; Dual-License Breakdown</h2>
      <div class="grid">
        <div class="card">
          <h3>Practice &amp; Jurisdiction Scope</h3>
          <p><strong>Category:</strong> {_esc(category)}</p>
          <p><strong>Practice Areas:</strong> {_esc(practice_list)}</p>
          <p><strong>Jurisdictions:</strong> {_esc(jurisdiction_list)}</p>
          <p><strong>Scope Tiers:</strong> {_esc(tiers_list)}</p>
        </div>
        <div class="card">
          <h3>Local Endpoints &amp; Vaults</h3>
          <p><strong>Local HTTPS Studio:</strong> <code>https://{_esc(local_host)}/</code></p>
          <p><strong>Supported AI Hosts:</strong> {_esc(hosts_list)}</p>
          <p><strong>Preserved Data Vaults:</strong> {data_dirs_html}</p>
        </div>
        <div class="card">
          <h3>Dual-License Clarity (MIT vs AGPL-3.0)</h3>
          <p><strong>Open-Source Repo License:</strong> <code>{_esc(lic["repo_license"])}</code></p>
          <p><strong>Commercial License Doc:</strong> <code>{_esc(lic["commercial_license"])}</code></p>
          <p>{_esc(lic["summary"])}</p>
        </div>
      </div>
    </section>

    <section class="section-block" aria-labelledby="compat-heading">
      <h2 id="compat-heading">Legal-AI &amp; Host Compatibility Matrix</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Platform / Mode</th><th>Status</th><th>Protocol &amp; Integration Path</th></tr>
          </thead>
          <tbody>
            <tr><td><strong>Standalone Local Studio</strong></td><td><span class="badge badge-ok">Supported</span></td><td>Local-first dashboard at <code>https://{_esc(local_host)}/</code> (100% local hardware, zero cloud required)</td></tr>
            <tr><td><strong>Claude / Copilot / Cursor / Codex / Antigravity / Hermes</strong></td><td><span class="badge badge-ok">Supported</span></td><td>BYO-AI local <code>stdio</code> via <code>bootstrap_mcp.py</code> &amp; <code>roshi-env install {_esc(pid)}</code></td></tr>
            <tr><td><strong>Harvey BYOMCP</strong></td><td><span class="badge badge-core">Opt-In Supported</span></td><td>{_esc(compat["harvey_protocol"])} via <code>https://roshi.env.local/mcp</code> (fail-closed Bearer/OAuth)</td></tr>
            <tr><td><strong>Thomson Reuters CoCounsel</strong></td><td><span class="badge badge-ok">Compatible</span></td><td>Local MCP connector &amp; SHA-256 verified evidence/filing export workflows</td></tr>
            <tr><td><strong>Legora</strong></td><td><span class="badge badge-ok">Compatible</span></td><td>Local MCP &amp; Streamable HTTP / local vault evidence bridge</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="section-block" aria-labelledby="upsell-heading">
      <h2 id="upsell-heading">Bundle Upgrades &amp; Turnkey On-Site Hardware</h2>
      <p class="section-sub">Upgrade from a single a-la-carte plugin to a geographic, firm-size, agency, or 100% local on-site turnkey hardware appliance suite.</p>
      <div class="license-grid">
{bundles_grid_html}
      </div>
    </section>

    <section class="section-block" aria-labelledby="install-heading">
      <h2 id="install-heading">Quick Local Install &amp; Source</h2>
      <pre>python run_cli.py install {_esc(pid)} --hosts antigravity,claude_code,codex,hermes --warm-venv</pre>
      <div class="cta-row">
        <a class="btn" href="{_esc(plugin.get("repository") or "https://github.com/RIAEvangelist")}" target="_blank" rel="noopener">GitHub Source &rarr;</a>
        <a class="btn" href="../mcp.html?id={_esc(pid)}">Interactive Catalog View</a>
        <a class="btn" href="../hosts.html">Harvey BYOMCP &amp; Multi-Host Guide</a>
      </div>
    </section>

    <footer>
      <span>{prev_link}</span>
      <span><a href="../marketplace.html">31-MCP Storefront</a> &middot; <a href="https://roshi.thewizardnexus.com/">roshi.thewizardnexus.com</a></span>
      <span>{next_link}</span>
    </footer>
  </main>
</body>
</html>
"""


def generate_all() -> dict[str, Any]:
    raw_catalog = json.loads(REGISTRY_CATALOG_PATH.read_text(encoding="utf-8"))
    enriched = build_enriched_catalog(raw_catalog)

    SITE_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    SITE_CATALOG_JSON.write_text(json.dumps(enriched, indent=2) + "\n", encoding="utf-8")

    SITE_MCP_DIR.mkdir(parents=True, exist_ok=True)
    plugins = enriched["plugins"]
    written_pages: list[str] = []
    for idx, plugin in enumerate(plugins):
        prev_p = plugins[idx - 1] if idx > 0 else None
        next_p = plugins[idx + 1] if idx + 1 < len(plugins) else None
        out_path = SITE_MCP_DIR / f"{plugin['id']}.html"
        out_path.write_text(
            render_mcp_page(plugin, prev_plugin=prev_p, next_plugin=next_p),
            encoding="utf-8",
        )
        written_pages.append(str(out_path.relative_to(REPO_ROOT)))

    base_url = "https://roshi.thewizardnexus.com"
    robots_path = SITE_DIR / "robots.txt"
    robots_path.write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n",
        encoding="utf-8",
    )
    sitemap_urls: list[tuple[str, str]] = [
        (f"{base_url}/", "1.0"),
        (f"{base_url}/marketplace.html", "0.9"),
        (f"{base_url}/hosts.html", "0.8"),
        (f"{base_url}/tools.html", "0.8"),
        (f"{base_url}/cli.html", "0.8"),
        (f"{base_url}/mcp.html", "0.6"),
    ]
    for plugin in plugins:
        sitemap_urls.append((f"{base_url}/mcp/{plugin['id']}.html", "0.7"))
    url_nodes = "\n".join(
        f"  <url>\n    <loc>{_esc(loc)}</loc>\n    <priority>{prio}</priority>\n  </url>"
        for loc, prio in sitemap_urls
    )
    sitemap_path = SITE_DIR / "sitemap.xml"
    sitemap_path.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{url_nodes}\n"
        f"</urlset>\n",
        encoding="utf-8",
    )

    return {
        "plugins_count": len(plugins),
        "bundles_count": len(enriched["commercial_bundles"]),
        "catalog_json": str(SITE_CATALOG_JSON.relative_to(REPO_ROOT)),
        "generated_pages": written_pages,
        "robots_txt": str(robots_path.relative_to(REPO_ROOT)),
        "sitemap_xml": str(sitemap_path.relative_to(REPO_ROOT)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate site/assets/catalog-data.json and site/mcp/*.html")
    parser.parse_args(argv)
    summary = generate_all()
    print(
        f"Generated {summary['plugins_count']} MCP pages + {summary['bundles_count']} bundles -> {summary['catalog_json']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
