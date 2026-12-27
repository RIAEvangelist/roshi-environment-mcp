#!/usr/bin/env python3
"""Generate `site/assets/catalog-data.json` and static per-tool pages (`site/mcp/<plugin-id>.html`).

Reads `registry/catalog.json` as the single source of truth for the 31 official Roshi tools
and merges commercial plan pricing, multi-industry buyer pathways, Geo / Firm / Agency /
Creator / Business / Clinician / Veteran / Hardware solution suites, dual-license clarity,
and Legal-AI compatibility metadata synced with TheWizardNexus/Stripe-Server.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_CATALOG_PATH = REPO_ROOT / "registry" / "catalog.json"
SITE_DIR = REPO_ROOT / "site"
SITE_ASSETS_DIR = SITE_DIR / "assets"
SITE_CATALOG_JSON = SITE_ASSETS_DIR / "catalog-data.json"
SITE_MCP_DIR = SITE_DIR / "mcp"

STOREFRONT_BASE_URL = "https://roshi.thewizardnexus.com"
WORKSTATION_PRODUCT_URL = "https://redress.thewizardnexus.com/turnkey-on-site-workstation.html"
HARDSHIP_EMAIL = "thewizardnexus@gmail.com"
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

# 6 Human-First Buyer Pathways (Rule of Three recommendations per pathway).
INDUSTRY_PATHWAYS: list[dict[str, Any]] = [
    {
        "id": "creator",
        "label": "Basic Creator & Everyday AI",
        "short_label": "Creators & Everyday",
        "headline": "Replace 5 Monthly AI Subscriptions ($174–$251/mo) With One Private Local Studio.",
        "summary": "Stop paying stacked monthly bills and credit meters across Descript, OpusClip, ElevenLabs, HeyGen, Buffer, and Zapier. Generate studio voiceovers, transcribe recordings, and manage your workspace locally—zero coding required.",
        "roi_bullets": [
            "Replace $174–$251/mo in metered cloud creator tools with one predictable flat plan (Starter / Solo Creator $29/mo)",
            "Zero per-minute or character-credit traps—create and revise unlimited drafts locally",
            "Keep every unpublished video, voice profile, and personal file 100% private on your computer",
        ],
        "bundle_sku": "bundle-creator-everyday",
        "top_plugin_ids": ["roshi-transcription-mcp", "roshi-speech-mcp"],
    },
    {
        "id": "media-marketing",
        "label": "Video, Audio & Marketing Teams",
        "short_label": "Video & Marketing",
        "headline": "Publish, transcribe, analyze, and grow across YouTube, LinkedIn, X, Reddit, and Meta.",
        "summary": "Coordinate multi-channel video uploads, captions, podcasts, social scheduling, and GA4 performance insights locally—with approval gates before anything ever goes live.",
        "roi_bullets": [
            "Save 8–12 hours/week managing uploads, transcripts, comments, and multi-platform scheduling",
            "Catch traffic drops and tag errors fast with automated local GA4 property audits",
            "Keep unreleased campaign drafts, analytics vaults, and brand voices strictly on your own hardware",
        ],
        "bundle_sku": "bundle-media-marketing-studio",
        "top_plugin_ids": ["roshi-youtube-mcp", "roshi-google-analytics-mcp"],
    },
    {
        "id": "small-business",
        "label": "Small Business & Founders",
        "short_label": "Small Business",
        "headline": "Keep every client conversation, meeting, receipt, and team workflow searchable locally.",
        "summary": "Stop losing critical decisions across Google Chat, texts, Signal, Meet calls, and bank statements. Search years of business records in seconds and coordinate multiple AI assistants securely.",
        "roi_bullets": [
            "Recover 5–10 hours/week of admin hunting across emails, texts, calls, and receipts",
            "Protect sensitive customer, financial, and strategy records from third-party AI training",
            "Run local AI assistants that already know your real business history without cloud lock-in",
        ],
        "bundle_sku": "bundle-small-business-ops",
        "top_plugin_ids": ["roshi-google-meet-mcp", "roshi-chase-mcp"],
    },
    {
        "id": "clinician",
        "label": "Clinicians, Counselors & Wellness",
        "short_label": "Clinicians & Care",
        "headline": "Private session capture, voice notes, and client communications that never touch the cloud.",
        "summary": "Built for counselors, behavioral-health practices, and care teams who cannot risk third-party cloud uploads. Transcribe sessions, archive client messages, and check ethical safety locally.",
        "roi_bullets": [
            "Cut after-hours documentation time in half with offline speaker-labeled session transcripts",
            "Zero third-party cloud audio retention—client trust stays intact on your office machine",
            "Evaluate AI assistants on 100 real-world safety & ethics scenarios before clinical use",
        ],
        "bundle_sku": "bundle-clinician-wellness",
        "top_plugin_ids": ["roshi-transcription-mcp", "roshi-recorder-mcp"],
    },
    {
        "id": "veteran-civic",
        "label": "Veterans, Citizens & Pro Se Self-Help",
        "short_label": "Veterans & Pro Se",
        "headline": "Organize VA claims, benefit letters & court records without $1,000s in 'claim shark' fees.",
        "summary": "Self-help VA.gov SHA-256 records vault and 21P-527EZ / 10-10CG form organizer (honoring 38 U.S.C. § 5904—built to hand clean timelines straight to your free accredited VSO), plus affordable single-tool plans starting at $12–$19/mo.",
        "roi_bullets": [
            "Flat-rate $12/mo single tool or $39/mo care pack—never 6x monthly increase coaching fees or back-pay cuts",
            "Syncs VA.gov claims, disability ratings, benefit letters & HealtheVet messages into a clean packet for your free VSO",
            "Pro Se Hardship & Veteran/Survivor Grant fee waivers available—no one locked out",
        ],
        "bundle_sku": "bundle-veteran-prose-care",
        "top_plugin_ids": ["roshi-va-mcp", "roshi-echoaction-mcp"],
    },
    {
        "id": "legal",
        "label": "Law Firms, Court Reporters (CSRs) & Investigators",
        "short_label": "Legal, CSRs & PIs",
        "headline": "Zero Cloud AI Subpoena Surface—Privilege-Safe Local Vaults & $0/min Court Audio.",
        "summary": "In 2026 federal rulings (U.S. v. Heppner & Fontainebleau v. Botach) and ABA Op. 512, cloud AI prompts are discoverable and subpoenaable. Roshi runs 100% on your hardware—working offline in courtrooms with zero Wi-Fi alongside Harvey AI, CoCounsel & Legora.",
        "roi_bullets": [
            "Zero third-party AI cloud vendor to subpoena—keeps privilege and ABA Rule 1.6 confidentiality intact",
            "$0/min unlimited local GPU transcription vs $1.99/min Rev/Verbit + native FTR (.trm) stem splitting",
            "Pre-audit court eFilings across 3/3 CA portals before paying non-refundable clerk fees",
        ],
        "bundle_sku": "bundle-firm-solo-pro",
        "top_plugin_ids": ["roshi-one-legal-mcp", "roshi-ftr-mcp"],
    },
]

# Human-first value & ROI metadata for all 31 tools.
BUYER_VALUE_PROPS: dict[str, dict[str, Any]] = {
    "roshi-environment-mcp": {
        "outcome_headline": "Manage All 31 Private Local AI Tools From One Simple Desktop App",
        "who_its_for": "Creators, business owners, teams, and professionals running AI privately on their own hardware",
        "roi_impact": "Eliminates hours of setup guesswork with one-click installation, health checks, and automatic updates across every major AI assistant.",
        "privacy_benefit": "Everything stays strictly on your own computer with zero cloud account lock-in or telemetry.",
        "personas": ["creator", "small-business", "media-marketing", "legal"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-small-business-ops", "bundle-firm-solo-pro"],
    },
    "roshi-agent-board-mcp": {
        "outcome_headline": "Keep Every AI Assistant on Your Team Coordinated Without Repeating Yourself",
        "who_its_for": "Founders, marketing teams, researchers, and multi-assistant operators",
        "roi_impact": "Stops duplicated work and context loss—your writing, research, and operations assistants share tasks and handoffs automatically.",
        "privacy_benefit": "100% local coordination bus; project notes and handoffs never pass through external coordination clouds.",
        "personas": ["small-business", "media-marketing", "creator"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-media-marketing-studio", "bundle-firm-small-team"],
    },
    "roshi-server-manager-mcp": {
        "outcome_headline": "Protect Your Local Tools With Automatic Security Monitoring & Safe Routing",
        "who_its_for": "Small businesses, clinics, law firms, and creators running local apps on office or home networks",
        "roi_impact": "Prevents unexpected downtime and catches suspicious background network activity before it disrupts client work.",
        "privacy_benefit": "Keeps your private tools strictly local by default—never exposed to the public internet unless you explicitly approve.",
        "personas": ["small-business", "clinician", "legal"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-clinician-wellness", "bundle-firm-solo-pro"],
    },
    "roshi-model-manager-mcp": {
        "outcome_headline": "Run Faster Local AI Models Without Crashing Your Graphics Card or Overpaying Cloud APIs",
        "who_its_for": "Creators, clinics, businesses, and builders running private voice, vision, or language AI locally",
        "roi_impact": "Cuts recurring cloud AI token bills to $0 by sharing GPU memory cleanly and removing duplicate model downloads.",
        "privacy_benefit": "Your prompts, audio, and documents are processed completely offline on your own hardware.",
        "personas": ["creator", "small-business", "clinician"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-small-business-ops", "bundle-hardware-turnkey-workstation"],
    },
    "roshi-emissary-mcp": {
        "outcome_headline": "Give Your Team a Reliable, Persistent AI Coordinator With Consistent Identity & Memory",
        "who_its_for": "Founders, agencies, and customer-facing teams managing ongoing projects",
        "roi_impact": "Maintains standing commitments, relationship context, and scheduled check-ins automatically across days and weeks.",
        "privacy_benefit": "Zero personal data stored in code; encrypted local memory stays completely under your ownership.",
        "personas": ["small-business", "media-marketing"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-media-marketing-studio", "bundle-firm-small-team"],
    },
    "roshi-speech-mcp": {
        "outcome_headline": "Turn Any Script or Alert Into Studio-Quality Voice Narration Offline",
        "who_its_for": "YouTubers, podcasters, educators, clinicians, and busy founders",
        "roi_impact": "Saves hundreds of dollars in studio voiceover fees and per-character cloud TTS bills—generate unlimited narration locally.",
        "privacy_benefit": "Voice models and custom voice profiles stay 100% on your computer with zero third-party voice harvesting.",
        "personas": ["creator", "media-marketing", "clinician"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-media-marketing-studio", "bundle-clinician-wellness"],
    },
    "roshi-transcription-mcp": {
        "outcome_headline": "Unlimited $0/min Speaker-Labeled Transcripts Offline (No Cloud Subpoena Risk)",
        "who_its_for": "Podcasters, clinicians, journalists, court reporters (CSRs), and litigators",
        "roi_impact": "Replaces $0.25–$1.99/min Rev/Verbit fees and Descript credit meters—one 6-hour recording pays for the whole year.",
        "privacy_benefit": "Zero third-party cloud audio upload (crucial under ABA Op. 512 & U.S. v. Heppner); includes 25-line court formatting & honest Unofficial Automated Transcript disclosure.",
        "personas": ["creator", "media-marketing", "clinician", "legal"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-clinician-wellness", "bundle-agency-csr-documentor"],
    },
    "roshi-recorder-mcp": {
        "outcome_headline": "Never Lose a Crucial Interview, Session, or Hearing Recording Again",
        "who_its_for": "Clinicians, journalists, veterans, pro se litigants, and founders",
        "roi_impact": "Crash-safe 18+ hour recording protection with instant search and clip exports—eliminates manual re-listening.",
        "privacy_benefit": "Your private recordings and transcripts live in a local vault on your own drive, never sold or scanned.",
        "personas": ["clinician", "veteran-civic", "creator", "legal"],
        "recommended_bundles": ["bundle-clinician-wellness", "bundle-veteran-prose-care", "bundle-firm-solo-pro"],
    },
    "roshi-signal-mcp": {
        "outcome_headline": "Search Years of Signal Messages & Attachments and Export Clean Records in Seconds",
        "who_its_for": "Small businesses, investigators, journalists, families, and legal teams",
        "roi_impact": "Replaces endless phone scrolling and manual screenshotting with instant full-text search and one-click PDF/media exports.",
        "privacy_benefit": "Reads strictly locally with strict ignore lists and automatic text redaction—zero cloud sync.",
        "personas": ["small-business", "veteran-civic", "legal"],
        "recommended_bundles": ["bundle-veteran-prose-care", "bundle-small-business-ops", "bundle-agency-pi-forensics"],
    },
    "roshi-google-chat-mcp": {
        "outcome_headline": "Archive, Search, and Summarize Team & Client Google Chat History Locally",
        "who_its_for": "Small businesses, agencies, remote teams, and compliance leads",
        "roi_impact": "Finds past approvals, client requests, and links in seconds while preserving original text even if remote messages change.",
        "privacy_benefit": "Local searchable vault with built-in privacy redaction and dry-run preview before sending any message.",
        "personas": ["small-business", "media-marketing", "legal"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-media-marketing-studio", "bundle-firm-small-team"],
    },
    "roshi-google-messages-mcp": {
        "outcome_headline": "Search Every Text Message & Photo Receipt and Export Verified Threads in Minutes",
        "who_its_for": "Small business owners, families, pro se individuals, and legal teams",
        "roi_impact": "Turns years of SMS/MMS texts into clean, searchable records and timestamped exhibits without manual screenshotting.",
        "privacy_benefit": "Automatically hides one-time 2FA login codes and keeps all texts strictly on your local computer.",
        "personas": ["veteran-civic", "small-business", "legal"],
        "recommended_bundles": ["bundle-veteran-prose-care", "bundle-small-business-ops", "bundle-geo-california-complete"],
    },
    "roshi-disk-space-mcp": {
        "outcome_headline": "Find Hidden Storage Hogs & Duplicates Fast—Without Risky Accidental Deletions",
        "who_its_for": "Video creators, photographers, small businesses, and anyone running out of hard drive space",
        "roi_impact": "Reclaims tens of gigabytes of bloated caches and duplicate exports safely in minutes, delaying costly hardware upgrades.",
        "privacy_benefit": "100% offline visual disk explorer that previews every cleanup first and sends files safely to your Recycle Bin.",
        "personas": ["creator", "media-marketing", "small-business"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-media-marketing-studio", "bundle-small-business-ops"],
    },
    "roshi-one-legal-mcp": {
        "outcome_headline": "Track Court Filings, Rejections, and Conformed Copies Automatically",
        "who_its_for": "Law firms, paralegals, legal document assistants (LDAs), and pro se filers",
        "roi_impact": "Catches clerk rejections immediately and saves hours of manual portal downloading and docket reconciliation.",
        "privacy_benefit": "All conformed copies, service proofs, and encrypted credentials remain strictly inside your local office vault.",
        "personas": ["legal", "veteran-civic"],
        "recommended_bundles": ["bundle-geo-california-complete", "bundle-firm-solo-pro", "bundle-agency-csr-documentor"],
    },
    "roshi-tyler-tech-mcp": {
        "outcome_headline": "Streamline Multi-State Odyssey Court Filings, Envelopes & eService From One Desk",
        "who_its_for": "Multi-state litigation firms, paralegals, and self-represented filers (CA, TX, IL, GA+)",
        "roi_impact": "Cuts filing preparation errors and tracks every envelope status across state portals automatically.",
        "privacy_benefit": "Local SHA-256 conformed-copy archive keeps client filings off third-party aggregator clouds.",
        "personas": ["legal", "veteran-civic"],
        "recommended_bundles": ["bundle-geo-california-complete", "bundle-geo-us-50-state", "bundle-firm-solo-pro"],
    },
    "roshi-ftr-mcp": {
        "outcome_headline": "Split, Play, and Convert For The Record (.trm) Courtroom Audio Without Lock-In",
        "who_its_for": "Certified Shorthand Reporters (CSRs), attorneys, investigators, and pro se parties",
        "roi_impact": "Turns proprietary multi-channel courtroom recordings into clean individual speaker stems and standard audio files in minutes.",
        "privacy_benefit": "Works completely offline in the courtroom or office—100% standalone without forcing you to buy extra software.",
        "personas": ["legal", "veteran-civic"],
        "recommended_bundles": ["bundle-agency-csr-documentor", "bundle-geo-california-complete", "bundle-firm-solo-pro"],
    },
    "roshi-cert-manager-mcp": {
        "outcome_headline": "Keep Every Office Tool & Mobile Device Connected Over Trusted Private HTTPS",
        "who_its_for": "Small businesses, clinics, studios, and firms sharing local AI tools across office laptops and phones",
        "roi_impact": "Eliminates browser security warnings and manual IT certificate headaches when connecting office devices.",
        "privacy_benefit": "100% local private certificate authority—your internal network traffic stays encrypted and private.",
        "personas": ["small-business", "clinician", "legal"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-firm-small-team", "bundle-hardware-turnkey-firm-vault"],
    },
    "roshi-chase-mcp": {
        "outcome_headline": "Search Years of Bank Statements, Zelle Receipts & Check Images in Seconds",
        "who_its_for": "Small business owners, bookkeepers, pro se individuals, and forensic investigators",
        "roi_impact": "Turns hours of tax-prep, expense auditing, and payment-proof hunting into a 10-second search with clean proof packs.",
        "privacy_benefit": "Strictly 100% read-only—never initiates transfers, never sees your password, and stores zero banking data in the cloud.",
        "personas": ["small-business", "veteran-civic", "legal"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-veteran-prose-care", "bundle-agency-pi-forensics"],
    },
    "roshi-google-music-mcp": {
        "outcome_headline": "Find Any Song From a Partial Lyric or Vibe and Share Office Jukebox Control Locally",
        "who_its_for": "Creators, everyday listeners, home offices, and studio teams",
        "roi_impact": "Ends the 'what was that song?' hunt and lets your studio or office queue music cleanly from phones via offline QR.",
        "privacy_benefit": "Runs directly against your own browser session—zero third-party music tracking apps.",
        "personas": ["creator", "small-business"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-small-business-ops", "bundle-media-marketing-studio"],
    },
    "roshi-truefiling-mcp": {
        "outcome_headline": "Monitor Appellate, Probate & Multi-State Court Dockets Automatically",
        "who_its_for": "Appellate attorneys, probate teams, and multi-state practices (CA, GA, OH, MI)",
        "roi_impact": "Tracks Register of Actions changes and pulls conformed copies cleanly without manual portal checking.",
        "privacy_benefit": "Local encrypted credential handling and timestamped docket archive on your own hardware.",
        "personas": ["legal"],
        "recommended_bundles": ["bundle-geo-california-complete", "bundle-geo-federal-appellate", "bundle-firm-solo-pro"],
    },
    "roshi-google-meet-mcp": {
        "outcome_headline": "Capture Live Meeting Captions, In-Call Chat & Follow-Ups Privately on Your Own Machine",
        "who_its_for": "Founders, sales teams, clinicians, educators, and legal teams on Google Meet",
        "roi_impact": "Replaces noisy third-party meeting bots that join your calls—gives you searchable meeting records and action items instantly.",
        "privacy_benefit": "No external cloud meeting-recorder SaaS storing your confidential client or team calls.",
        "personas": ["small-business", "clinician", "media-marketing", "legal"],
        "recommended_bundles": ["bundle-small-business-ops", "bundle-clinician-wellness", "bundle-firm-solo-pro"],
    },
    "roshi-kempo-mcp": {
        "outcome_headline": "Verify Any AI Model's Ethics, Safety & Judgment Before Trusting It With Real People",
        "who_its_for": "Clinicians, healthcare organizations, AI product builders, and compliance teams",
        "roi_impact": "Prevents costly PR, clinical, and compliance mistakes by benchmarking models across 100 human-reviewed safety scenarios.",
        "privacy_benefit": "Runs evaluations 100% locally by default with mandatory human sign-off on any critical failure.",
        "personas": ["clinician", "small-business", "legal"],
        "recommended_bundles": ["bundle-clinician-wellness", "bundle-small-business-ops", "bundle-hardware-turnkey-workstation"],
    },
    "roshi-linkedin-mcp": {
        "outcome_headline": "Grow Your Business & Personal Brand on LinkedIn Without Losing Your Voice or History",
        "who_its_for": "Founders, B2B marketers, consultants, job seekers, and media teams",
        "roi_impact": "Drafts high-signal posts, organizes DMs and connections, and tracks post analytics—saving hours of social busywork every week.",
        "privacy_benefit": "Every post previews in safe draft mode first and keeps your full messaging archive offline on your desk.",
        "personas": ["media-marketing", "small-business", "creator"],
        "recommended_bundles": ["bundle-media-marketing-studio", "bundle-small-business-ops", "bundle-creator-everyday"],
    },
    "roshi-meta-mcp": {
        "outcome_headline": "Unify Facebook, Instagram, Threads & WhatsApp Messages, Archives & Publishing Locally",
        "who_its_for": "Small businesses, creators, social media managers, and families preserving records",
        "roi_impact": "Manage replies, scheduled campaigns, and full message archives from one place instead of juggling five apps.",
        "privacy_benefit": "Strict preview-before-publish safety and local searchable backups of conversations and receipts.",
        "personas": ["media-marketing", "creator", "small-business", "veteran-civic"],
        "recommended_bundles": ["bundle-media-marketing-studio", "bundle-creator-everyday", "bundle-veteran-prose-care"],
    },
    "roshi-talkingparents-mcp": {
        "outcome_headline": "Organize & Search Co-Parenting Messages, Calls, and Payment Logs With Verified Timestamps",
        "who_its_for": "Parents, family law attorneys, mediators, and investigators",
        "roi_impact": "Replaces weeks of manual record sorting—instantly pull date-ranged conversation and payment exhibits ready for court or mediation.",
        "privacy_benefit": "100% local private vault with tamper-evident hashes and hardship/grant fee waivers available.",
        "personas": ["veteran-civic", "legal"],
        "recommended_bundles": ["bundle-veteran-prose-care", "bundle-geo-california-complete", "bundle-firm-solo-pro"],
    },
    "roshi-x-mcp": {
        "outcome_headline": "Draft Threads, Schedule Video Posts & Search Your Full X Archive Locally",
        "who_its_for": "Creators, founders, journalists, and marketing teams",
        "roi_impact": "Eliminates expensive social-scheduler SaaS fees while keeping every post, bookmark, and DM searchable offline.",
        "privacy_benefit": "Dry-run preview before publishing anything and encrypted local credential storage.",
        "personas": ["media-marketing", "creator", "small-business"],
        "recommended_bundles": ["bundle-media-marketing-studio", "bundle-creator-everyday", "bundle-small-business-ops"],
    },
    "roshi-reddit-mcp": {
        "outcome_headline": "Spot Real Customer Conversations on Reddit & Check Subreddit Rules Before Posting",
        "who_its_for": "Founders, product marketers, creators, and community researchers",
        "roi_impact": "Saves hours of manual subreddit browsing and prevents accidental rule violations with built-in flair & cooldown checks.",
        "privacy_benefit": "Zero spam automation—human-reviewed drafts and local traction analytics stored on your computer.",
        "personas": ["media-marketing", "small-business", "creator"],
        "recommended_bundles": ["bundle-media-marketing-studio", "bundle-small-business-ops", "bundle-creator-everyday"],
    },
    "roshi-youtube-mcp": {
        "outcome_headline": "Publish Videos & Shorts Faster, Manage Captions & Track Channel Growth From Your Desk",
        "who_its_for": "YouTubers, podcasters, educators, and brand video teams",
        "roi_impact": "Automates resumable uploads, multilingual captions, playlist organization, and comment triage—saving hours per episode.",
        "privacy_benefit": "Your unreleased videos, analytics, and multi-channel metadata live locally under your control.",
        "personas": ["creator", "media-marketing", "small-business"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-media-marketing-studio", "bundle-small-business-ops"],
    },
    "roshi-va-mcp": {
        "outcome_headline": "Organize VA Claims, Ratings & Letters Locally — Never Pay $1,000s in 'Claim Shark' Fees",
        "who_its_for": "U.S. Veterans, family caregivers, VSOs, and Veteran advocates",
        "roi_impact": "Flat $12/mo self-help vault (hardship waivers available) vs unaccredited coaches taking up to 6x your monthly benefit increase—hand a clean packet straight to your free accredited VSO.",
        "privacy_benefit": "Honors 38 U.S.C. § 5904 (self-help SHA-256 records & 21P-527EZ / 10-10CG prep software, never unaccredited representation); your VA records never leave your computer.",
        "personas": ["veteran-civic", "clinician"],
        "recommended_bundles": ["bundle-veteran-prose-care", "bundle-clinician-wellness", "bundle-firm-solo-pro"],
    },
    "roshi-google-analytics-mcp": {
        "outcome_headline": "Turn Confusing GA4 Reports & Tracking Tag Checks Into Plain-English Growth Answers",
        "who_its_for": "Small business owners, marketers, e-commerce teams, and creators",
        "roi_impact": "Catches broken conversion tracking and surfaces winning traffic channels in seconds without hiring a data analyst.",
        "privacy_benefit": "Stores multi-site analytics rollups locally on your drive with strict privacy-flag auditing.",
        "personas": ["media-marketing", "small-business", "creator"],
        "recommended_bundles": ["bundle-media-marketing-studio", "bundle-small-business-ops", "bundle-creator-everyday"],
    },
    "roshi-echoaction-mcp": {
        "outcome_headline": "Draft Civic Letters, Track Legislation & Route Complaints to the Right Authority Fast",
        "who_its_for": "Veterans, citizens, nonprofits, advocacy groups, and community organizers",
        "roi_impact": "Saves hours researching which city, county, state, or federal office handles an issue—and prepares clear EN/ES outreach in minutes.",
        "privacy_benefit": "Nonpartisan, human-approved before any message sends, and keeps your personal case notes strictly local.",
        "personas": ["veteran-civic", "legal"],
        "recommended_bundles": ["bundle-veteran-prose-care", "bundle-geo-us-50-state", "bundle-geo-intl-hague"],
    },
    "roshi-diarization-mcp": {
        "outcome_headline": "Legacy Speaker Separation Package (Upgrade to Roshi's Transcription Studio)",
        "who_its_for": "Existing legacy users migrating to modern speaker-labeled transcription",
        "roi_impact": "Cleanly upgrades older workflows into full multi-speaker transcripts, PDFs, DOCX, and subtitles.",
        "privacy_benefit": "100% local offline processing with smooth migration into our flagship Transcription Studio.",
        "personas": ["creator", "legal"],
        "recommended_bundles": ["bundle-creator-everyday", "bundle-agency-csr-documentor", "bundle-firm-solo-pro"],
    },
}

# Exact 31 standalone commercial plan mappings aligned with Stripe-Server/modules/commercial-skus.js (7116c33d).
MCP_PLUGIN_SKUS: dict[str, dict[str, Any]] = {
    "roshi-environment-mcp": {
        "sku": "mcp-roshi-environment",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "One clean desktop storefront & launcher for all 31 local-first tools",
            "Automatic health checks, version drift detection, and multi-assistant syncing",
        ],
    },
    "roshi-agent-board-mcp": {
        "sku": "mcp-roshi-agent-board",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local cross-project coordination board connecting Claude, ChatGPT, Codex & local assistants",
            "Shared task handoffs, conflict locks, and offline team sync",
        ],
    },
    "roshi-server-manager-mcp": {
        "sku": "mcp-roshi-server-manager",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Automatic local app health monitor, network exposure detection, and threat alerts",
            "Keeps office tools private by default with safe local routing",
        ],
    },
    "roshi-model-manager-mcp": {
        "sku": "mcp-roshi-model-manager",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Universal local AI model manager, duplicate storage cleaner & shared GPU memory coordinator",
        ],
    },
    "roshi-emissary-mcp": {
        "sku": "mcp-roshi-emissary",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Persistent AI assistant runtime with locked voice/portrait identity & local relationship memory",
        ],
    },
    "roshi-speech-mcp": {
        "sku": "mcp-roshi-speech",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Studio-quality local neural voice narration, spoken status alerts, and voice design",
            "Zero per-character cloud TTS bills—generate unlimited audio offline",
        ],
    },
    "roshi-transcription-mcp": {
        "sku": "mcp-roshi-transcription",
        "price_usd": 29,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": True,
        "decoupled_note": (
            "Standalone Universal Transcription & Diarization Studio — completely separate from FTR courtroom audio. "
            "Supports podcasts, meetings, Google Recorder, video files, and hearings without buying FTR."
        ),
        "highlights": [
            "Turns audio & video recordings into speaker-labeled PDF, Word, text & subtitle files offline",
            "Completely separate from FTR: works for podcasts, interviews, clinical notes & hearings",
            "Supports custom 'Transcribed by Your Studio' branding cleanly",
        ],
    },
    "roshi-recorder-mcp": {
        "sku": "mcp-roshi-recorder",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Crash-safe recording archive with 18+ hour local checkpoints & instant timestamped clip export",
        ],
    },
    "roshi-signal-mcp": {
        "sku": "mcp-roshi-signal",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local Signal Desktop search, media preservation, automatic privacy redaction & clean PDF export",
        ],
    },
    "roshi-google-chat-mcp": {
        "sku": "mcp-roshi-google-chat",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Non-destructive Google Chat history, edit preservation, Takeout import & thread export",
        ],
    },
    "roshi-google-messages-mcp": {
        "sku": "mcp-roshi-google-messages",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Searchable local text/MMS archive, automatic 2FA code redaction & verified thread export",
        ],
    },
    "roshi-disk-space-mcp": {
        "sku": "mcp-roshi-disk-space",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% offline visual storage explorer, duplicate finder & safe Recycle Bin cleanup",
        ],
    },
    "roshi-one-legal-mcp": {
        "sku": "mcp-roshi-one-legal",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Automated court eFiling tracking, rejection alerts, eService & local conformed-copy vault",
        ],
    },
    "roshi-tyler-tech-mcp": {
        "sku": "mcp-roshi-tyler-tech",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Multi-state Odyssey File & Serve (CA/TX/IL/GA+) envelopes, eService & conformed-copy vault",
        ],
    },
    "roshi-ftr-mcp": {
        "sku": "mcp-roshi-ftr",
        "price_usd": 29,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "decoupled_note": (
            "Standalone For The Record (.trm) Courtroom Audio Studio — independently available without "
            "requiring any extra transcription bundle."
        ),
        "highlights": [
            "Standalone For The Record (.trm) courtroom audio studio for CSRs, attorneys & pro se review",
            "Multi-channel speaker splitter, WAV/MP3/M4A converter & clerk log-note parser",
            "Works 100% offline in courtrooms with zero Wi-Fi",
        ],
    },
    "roshi-cert-manager-mcp": {
        "sku": "mcp-roshi-cert-manager",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local private HTTPS certificate manager & zero-warning office device pairing",
        ],
    },
    "roshi-chase-mcp": {
        "sku": "mcp-roshi-chase",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Strictly read-only Chase statements, Zelle receipts, check images & timestamped payment proof",
        ],
    },
    "roshi-google-music-mcp": {
        "sku": "mcp-roshi-google-music",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Smart lyric/scene song finder & shared office jukebox dashboard with offline QR pairing",
        ],
    },
    "roshi-truefiling-mcp": {
        "sku": "mcp-roshi-truefiling",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "California appellate, Georgia Probate, Ohio & Michigan MiFILE docket monitor & conformed copies",
        ],
    },
    "roshi-google-meet-mcp": {
        "sku": "mcp-roshi-google-meet",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Private Google Meet live captions, chat archive & local AI meeting participation—no cloud recorder bot",
        ],
    },
    "roshi-kempo-mcp": {
        "sku": "mcp-roshi-kempo",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local-first 100-scenario AI safety & ethics evaluation suite with mandatory human review gates",
        ],
    },
    "roshi-linkedin-mcp": {
        "sku": "mcp-roshi-linkedin",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local LinkedIn archive, DM search & preview-before-publish scheduling controls",
        ],
    },
    "roshi-meta-mcp": {
        "sku": "mcp-roshi-meta",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Unified local archive & safe publishing across Facebook, Messenger, Instagram, Threads & WhatsApp",
        ],
    },
    "roshi-talkingparents-mcp": {
        "sku": "mcp-roshi-talkingparents",
        "price_usd": 19,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local TalkingParents court-record archive, exhibit indexing & timestamped evidence exports",
        ],
    },
    "roshi-x-mcp": {
        "sku": "mcp-roshi-x",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local X post, thread, video & DM archive with safe preview-first publishing",
        ],
    },
    "roshi-reddit-mcp": {
        "sku": "mcp-roshi-reddit",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Subreddit rule checker, organic customer-conversation radar & local traction analytics",
        ],
    },
    "roshi-youtube-mcp": {
        "sku": "mcp-roshi-youtube",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Multi-channel YouTube uploads, Shorts, multilingual captions, comment triage & quota ledger",
        ],
    },
    "roshi-va-mcp": {
        "sku": "mcp-roshi-va",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "100% local VA.gov claims, disability ratings, benefit letters & form assistant (21P-527EZ / 10-10CG)",
        ],
    },
    "roshi-google-analytics-mcp": {
        "sku": "mcp-roshi-google-analytics",
        "price_usd": 15,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Local GA4 multi-site growth insights, broken tracking-tag audits & privacy checks",
        ],
    },
    "roshi-echoaction-mcp": {
        "sku": "mcp-roshi-echoaction",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": True,
        "studio_attribution_allowed": False,
        "highlights": [
            "Nonpartisan EN/ES civic participation, authority routing & human-approved outreach tracking",
        ],
    },
    "roshi-diarization-mcp": {
        "sku": "mcp-roshi-diarization",
        "price_usd": 12,
        "hardship_waiver_eligible": True,
        "grant_eligible": False,
        "studio_attribution_allowed": False,
        "highlights": [
            "Legacy speaker separation compatibility plan; new users should choose Roshi's Transcription Studio",
        ],
    },
}

# Multi-Industry Solution Bundles (5 Creator/Business/Clinician/Veteran suites + 12 Legal/Geo/Firm/Agency/Hardware suites).
COMMERCIAL_BUNDLES: list[dict[str, Any]] = [
    {
        "sku": "bundle-creator-everyday",
        "bundle_group": "creator-business",
        "bundle_group_label": "Starter / Solo Creator",
        "name": "Starter / Solo Creator — Basic Everyday Private AI Pack",
        "price_usd": 29,
        "price_display": "$29/mo",
        "billing_interval": "monthly",
        "seat_model": "1 person · unlimited devices you own",
        "plugin_limit": 6,
        "allowed_plugins": [
            "roshi-environment-mcp",
            "roshi-transcription-mcp",
            "roshi-speech-mcp",
            "roshi-disk-space-mcp",
            "roshi-google-music-mcp",
            "roshi-youtube-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-creator-everyday",
            "title": "Basic Creator & Everyday Private AI Tour",
            "duration_label": "Product Walkthrough",
            "cta_label": "See How Creators Use It",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-creator-everyday#bundles",
        },
        "highlights": [
            "Unlimited offline audio transcription, studio voiceovers, YouTube prep & hard-drive cleanup",
            "Replaces $75+/mo in cloud SaaS subscriptions with zero per-minute fees",
        ],
    },
    {
        "sku": "bundle-media-marketing-studio",
        "bundle_group": "creator-business",
        "bundle_group_label": "Creator Pro (Most Popular)",
        "name": "Creator Pro (Most Popular) — Video, Voice & Marketing Studio",
        "price_usd": 79,
        "price_display": "$79/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 3 team members",
        "plugin_limit": 9,
        "allowed_plugins": [
            "roshi-youtube-mcp",
            "roshi-linkedin-mcp",
            "roshi-meta-mcp",
            "roshi-x-mcp",
            "roshi-reddit-mcp",
            "roshi-google-analytics-mcp",
            "roshi-transcription-mcp",
            "roshi-speech-mcp",
            "roshi-disk-space-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-media-marketing-studio",
            "title": "Multi-Channel Video & Marketing Studio Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "See Marketing Workflow",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-media-marketing-studio#bundles",
        },
        "highlights": [
            "Publish & analyze across YouTube, LinkedIn, Meta, X, Reddit & GA4 from one private desk",
            "Built-in draft approvals, subreddit rule checks & voiceover/transcript generation",
        ],
    },
    {
        "sku": "bundle-small-business-ops",
        "bundle_group": "creator-business",
        "bundle_group_label": "Studio / Team",
        "name": "Studio / Team — Small Business & Founder Ops Suite",
        "price_usd": 149,
        "price_display": "$149/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 5 team members",
        "plugin_limit": 12,
        "allowed_plugins": [
            "roshi-environment-mcp",
            "roshi-google-meet-mcp",
            "roshi-google-chat-mcp",
            "roshi-google-messages-mcp",
            "roshi-signal-mcp",
            "roshi-chase-mcp",
            "roshi-transcription-mcp",
            "roshi-google-analytics-mcp",
            "roshi-linkedin-mcp",
            "roshi-agent-board-mcp",
            "roshi-server-manager-mcp",
            "roshi-disk-space-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-small-business-ops",
            "title": "Small Business Operations Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "See Founder Ops Tour",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-small-business-ops#bundles",
        },
        "highlights": [
            "Keep client calls, chats, texts, bank/Zelle proof & GA4 metrics searchable in one private vault",
            "Works standalone or plugs cleanly into your team's existing Claude, ChatGPT, or Gemini workflow",
        ],
    },
    {
        "sku": "bundle-clinician-wellness",
        "bundle_group": "clinician-veteran",
        "bundle_group_label": "Clinicians & Care",
        "name": "Clinician, Counselor & Wellness Private Care Suite",
        "price_usd": 99,
        "price_display": "$99/mo",
        "billing_interval": "monthly",
        "seat_model": "1–3 practitioners",
        "plugin_limit": 8,
        "allowed_plugins": [
            "roshi-transcription-mcp",
            "roshi-recorder-mcp",
            "roshi-google-meet-mcp",
            "roshi-signal-mcp",
            "roshi-google-messages-mcp",
            "roshi-kempo-mcp",
            "roshi-speech-mcp",
            "roshi-server-manager-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-clinician-wellness",
            "title": "Private Clinical Notes & Session Audio Walkthrough",
            "duration_label": "Care Workflow Tour",
            "cta_label": "See Clinical Privacy Flow",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-clinician-wellness#bundles",
        },
        "highlights": [
            "Zero cloud audio upload—transcribe sessions, capture Meet notes & protect client messages locally",
            "Includes 100-scenario local AI ethics & safety verification for behavioral-health teams",
        ],
    },
    {
        "sku": "bundle-veteran-prose-care",
        "bundle_group": "clinician-veteran",
        "bundle_group_label": "Veterans & Pro Se",
        "name": "Veteran, Citizen & Pro Se Self-Help Care Pack",
        "price_usd": 39,
        "price_display": "$39/mo",
        "billing_interval": "monthly",
        "seat_model": "Individual / household (waiver eligible)",
        "plugin_limit": 8,
        "allowed_plugins": [
            "roshi-va-mcp",
            "roshi-echoaction-mcp",
            "roshi-chase-mcp",
            "roshi-google-messages-mcp",
            "roshi-signal-mcp",
            "roshi-recorder-mcp",
            "roshi-talkingparents-mcp",
            "roshi-meta-mcp",
        ],
        "video_slot": {
            "slot_id": "bundle-veteran-prose-care",
            "title": "Veteran Claims & Pro Se Evidence Vault Tour",
            "duration_label": "Self-Help Tour",
            "cta_label": "See How Records Organize",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-veteran-prose-care#bundles",
        },
        "highlights": [
            "Organize VA claims, benefit letters, texts, Signal logs, co-parenting records & payment receipts",
            "Pro Se Hardship & Veteran/Survivor Grant fee waivers available so cost is never a barrier",
        ],
    },
    {
        "sku": "bundle-geo-california-complete",
        "bundle_group": "geographic",
        "bundle_group_label": "Geographic Suite",
        "name": "California Complete Legal & Evidence Suite",
        "price_usd": 499,
        "price_display": "$499/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 5 team members",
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
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-geo-california-complete#bundles",
        },
        "highlights": [
            "Full 3/3 California court eFiling triad (One Legal, TrueFiling, Odyssey) + evidence & audio tools",
            "Works standalone or alongside Harvey AI, CoCounsel, Legora, Claude & ChatGPT",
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
        "seat_model": "Up to 10 team members",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-federal-appellate",
            "title": "Federal & Appellate Command Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-geo-federal-appellate#bundles",
        },
        "highlights": [
            "All 31 tools unlocked for appellate record preservation, conformed copies & exhibit verification",
            "Works standalone or alongside Harvey AI, CoCounsel, Legora, Claude & ChatGPT",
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
        "seat_model": "Up to 10 team members",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-intl-hague",
            "title": "10-Language Hague & Diplomatic Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-geo-intl-hague#bundles",
        },
        "highlights": [
            "10-language evidence vaults, Hague/embassy dossier packs & international oversight routing",
            "Works standalone or alongside Harvey AI, CoCounsel, Legora, Claude & ChatGPT",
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
        "seat_model": "Up to 20 team members",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-geo-us-50-state",
            "title": "U.S. 50-State Complete 31-Tool Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-geo-us-50-state#bundles",
        },
        "highlights": [
            "All 31 local-first tools unlocked across multi-state court filing, evidence, audio & oversight",
            "Works standalone or alongside Harvey AI, CoCounsel, Legora, Claude & ChatGPT",
        ],
    },
    {
        "sku": "bundle-firm-solo-pro",
        "bundle_group": "firm-size",
        "bundle_group_label": "Legal & Practice",
        "name": "Solo Practitioner Pro Legal & Evidence Suite",
        "price_usd": 299,
        "price_display": "$299/mo",
        "billing_interval": "monthly",
        "seat_model": "Single practitioner",
        "plugin_limit": 8,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-solo-pro",
            "title": "Solo Practitioner Pro Local Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-firm-solo-pro#bundles",
        },
        "highlights": [
            "Pick any 8 legal, eFiling, audio & evidence tools with non-discoverable local confidentiality",
            "Works standalone or plugs cleanly into Harvey AI, CoCounsel, Legora & Claude",
        ],
    },
    {
        "sku": "bundle-firm-small-team",
        "bundle_group": "firm-size",
        "bundle_group_label": "Legal & Practice",
        "name": "Small Law Firm Practice Suite (Up to 5 Seats)",
        "price_usd": 899,
        "price_display": "$899/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 5 seats",
        "plugin_limit": 16,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-small-team",
            "title": "Small Firm 5-Seat Office Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-firm-small-team#bundles",
        },
        "highlights": [
            "Shared office dashboards, 16 selectable tools, commercial non-AGPL rights & Harvey AI support",
            "Zero cloud document leaks; encrypted private HTTPS across up to 5 practitioners",
        ],
    },
    {
        "sku": "bundle-firm-mid-regional",
        "bundle_group": "firm-size",
        "bundle_group_label": "Legal & Practice",
        "name": "Mid-Size & Regional Firm Command Suite (Up to 20 Seats)",
        "price_usd": 2499,
        "price_display": "$2,499/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 20 seats",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-mid-regional",
            "title": "Mid-Size & Regional 20-Seat Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-firm-mid-regional#bundles",
        },
        "highlights": [
            "All 31 tools, custom studio attribution, multi-matter office vaults & priority onboarding",
            "Full Harvey AI, CoCounsel, Legora, Claude & ChatGPT compatibility",
        ],
    },
    {
        "sku": "bundle-firm-national-enterprise",
        "bundle_group": "firm-size",
        "bundle_group_label": "Legal & Practice",
        "name": "National & Global Enterprise Legal Suite (Multi-Office)",
        "price_usd": 6500,
        "price_display": "$6,500+/mo",
        "price_note": "Multi-office enterprise license scoped per office count & SLA",
        "billing_interval": "monthly",
        "seat_model": "Multi-office enterprise",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-firm-national-enterprise",
            "title": "National Enterprise Multi-Office Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-firm-national-enterprise#bundles",
        },
        "highlights": [
            "Unlimited offices & jurisdictions, sovereign on-site deployment & Harvey/Legora/CoCounsel support",
            "Multi-office private HTTPS sync & audit governance",
        ],
    },
    {
        "sku": "bundle-agency-csr-documentor",
        "bundle_group": "agency",
        "bundle_group_label": "CSR & Agency",
        "name": "CSR, LDA & Court Documentor Agency Suite",
        "price_usd": 599,
        "price_display": "$599/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 5 seats",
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
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-agency-csr-documentor#bundles",
        },
        "highlights": [
            "Full court-audio (.trm), universal speaker transcription & 3/3 CA eFiling suite",
            "Configurable 'Transcribed by Your Studio' branding with honest provenance footer",
        ],
    },
    {
        "sku": "bundle-agency-pi-forensics",
        "bundle_group": "agency",
        "bundle_group_label": "Investigations",
        "name": "Private Investigation & Digital Forensics Agency Suite",
        "price_usd": 1499,
        "price_display": "$1,499/mo",
        "billing_interval": "monthly",
        "seat_model": "Up to 10 investigators",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-agency-pi-forensics",
            "title": "PI & Digital Forensics Exhibit Suite Walkthrough",
            "duration_label": "Product Walkthrough",
            "cta_label": "Preview Suite Walkthrough",
            "url": f"{STOREFRONT_BASE_URL}/marketplace.html?suite=bundle-agency-pi-forensics#bundles",
        },
        "highlights": [
            "Read-only bank/Zelle forensics, messaging/audio vaults & SHA-256 exhibit dossiers",
            "All 31 tools unlocked for up to 10 investigators with offline QR & office evidence sharing",
        ],
    },
    {
        "sku": "bundle-hardware-turnkey-workstation",
        "bundle_group": "turnkey-hardware",
        "bundle_group_label": "On-Site Hardware",
        "name": "Turnkey On-Site Private AI Workstation (100% Local)",
        "price_usd": 12500,
        "price_display": "$12,500 one-time",
        "price_note": "Pre-loaded GPU workstation hardware + all 31 local tools & dashboards",
        "billing_interval": "one_time",
        "seat_model": "Dedicated workstation",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-hardware-turnkey-workstation",
            "title": "Turnkey On-Site Private AI Workstation Tour",
            "duration_label": "Hardware Tour",
            "cta_label": "Preview Hardware Tour",
            "url": WORKSTATION_PRODUCT_URL,
        },
        "highlights": [
            "Pre-configured 100% on-premises GPU workstation with all 31 tools, dashboards & local AI models",
            "Zero third-party cloud exposure for client records, clinical audio, or business strategy",
        ],
    },
    {
        "sku": "bundle-hardware-turnkey-firm-vault",
        "bundle_group": "turnkey-hardware",
        "bundle_group_label": "On-Site Hardware",
        "name": "Turnkey On-Site Sovereign Office Vault (Multi-Seat LAN)",
        "price_usd": 29000,
        "price_display": "$29,000+ one-time",
        "price_note": "Multi-seat office server rack scoped per storage/GPU capacity & office SLA",
        "billing_interval": "one_time",
        "seat_model": "Multi-seat office server",
        "plugin_limit": None,
        "allowed_plugins": ["*"],
        "video_slot": {
            "slot_id": "bundle-hardware-turnkey-firm-vault",
            "title": "Sovereign Office Vault Multi-Seat Rack Tour",
            "duration_label": "Hardware Tour",
            "cta_label": "Preview Hardware Tour",
            "url": WORKSTATION_PRODUCT_URL,
        },
        "highlights": [
            "Air-gapped on-premises server rack with private office HTTPS, full 31-tool suite & encrypted backups",
            "Eliminates third-party cloud subpoena and data-breach risk out of the box",
        ],
    },
]

DEFAULT_COMPATIBILITY: dict[str, Any] = {
    "standalone_studio": True,
    "byo_ai_stdio": True,
    "harvey_byomcp": True,
    "harvey_protocol": "Opt-in authenticated local bridge",
    "cocounsel_compatible": True,
    "legora_compatible": True,
    "local_only_default": True,
}


def resolve_icon_rel(plugin_id: str) -> str:
    candidate = SITE_ASSETS_DIR / "plugins" / f"{plugin_id}.webp"
    if candidate.exists():
        return f"assets/plugins/{plugin_id}.webp"
    raise FileNotFoundError(
        f"Missing dedicated WebP icon for {plugin_id}: expected {candidate}"
    )


def resolve_license_info(plugin_id: str) -> dict[str, str]:
    if plugin_id in MIT_VERIFIED_REPOS:
        return {
            "repo_license": "MIT",
            "commercial_license": "Signed Dashboard License via The Wizard Nexus LLC",
            "summary": "Public source notice (MIT) for non-commercial inspection · Commercial Signed Dashboard & Team Suite rights via The Wizard Nexus LLC",
        }
    return {
        "repo_license": "AGPL-3.0 / MIT",
        "commercial_license": "Signed Dashboard License via The Wizard Nexus LLC",
        "summary": "Public source notice (AGPL-3.0 / MIT) for non-commercial inspection · Commercial Signed Dashboard & Team Suite rights via The Wizard Nexus LLC",
    }


def matching_bundles_for_plugin(plugin_id: str) -> list[dict[str, Any]]:
    by_sku = {b["sku"]: b for b in COMMERCIAL_BUNDLES}
    vp = BUYER_VALUE_PROPS.get(plugin_id, {})
    preferred = vp.get("recommended_bundles") or []
    matched: list[dict[str, Any]] = []
    for sku in preferred:
        if sku in by_sku and by_sku[sku] not in matched:
            matched.append(by_sku[sku])
    for bundle in COMMERCIAL_BUNDLES:
        if len(matched) >= 3:
            break
        allowed = bundle.get("allowed_plugins") or []
        if plugin_id in allowed and bundle not in matched:
            matched.append(bundle)
    for fallback_sku in (
        "bundle-creator-everyday",
        "bundle-small-business-ops",
        "bundle-firm-solo-pro",
    ):
        if len(matched) >= 3:
            break
        if fallback_sku in by_sku and by_sku[fallback_sku] not in matched:
            matched.append(by_sku[fallback_sku])
    return matched[:3]


def build_enriched_catalog(raw_catalog: dict[str, Any]) -> dict[str, Any]:
    plugins = list(raw_catalog.get("plugins") or [])
    enriched_plugins: list[dict[str, Any]] = []

    for plugin in plugins:
        pid = str(plugin["id"])
        sku_info = MCP_PLUGIN_SKUS.get(pid)
        if not sku_info:
            # Fail-closed Hold Gate: only emit Storefront checkout pages for SKUs configured in Stripe-Server.
            continue
        value_props = BUYER_VALUE_PROPS.get(pid)
        if not value_props:
            raise KeyError(f"Missing buyer value proposition for catalog plugin '{pid}'")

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
        shot_id = {"roshi-diarization-mcp": "roshi-transcription-mcp"}.get(pid, pid)
        shot_exists = (SITE_ASSETS_DIR / "screenshots" / f"{shot_id}.webp").exists()
        enriched = {
            **plugin,
            "icon": icon_rel,
            "page_url": f"mcp/{pid}.html",
            "interactive_url": f"mcp.html?id={pid}",
            "personas": list(value_props["personas"]),
            "buyer_value": {
                "outcome_headline": value_props["outcome_headline"],
                "who_its_for": value_props["who_its_for"],
                "roi_impact": value_props["roi_impact"],
                "privacy_benefit": value_props["privacy_benefit"],
            },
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
                "checkout_url": f"{STOREFRONT_BASE_URL}/mcp/{pid}.html#checkout",
                "recommended_bundles": rec_bundles,
            },
            "screenshot": (
                f"assets/screenshots/{shot_id}.webp"
                if shot_exists
                else "assets/screenshots/roshi-environment-mcp.webp"
            ),
            "has_dedicated_screenshot": shot_exists,
        }
        enriched_plugins.append(enriched)

    return {
        "schema_version": raw_catalog.get("schema_version", "1.0.0"),
        "registry_id": raw_catalog.get("registry_id", "roshi-official"),
        "name": raw_catalog.get("name", "Roshi Private AI Suite"),
        "owner": raw_catalog.get("owner", {}),
        "updated_at": raw_catalog.get("updated_at", ""),
        "total_count": len(enriched_plugins),
        "industry_pathways": INDUSTRY_PATHWAYS,
        "commercial_policy": {
            "rights_owner": "The Wizard Nexus LLC",
            "checkout_endpoint": CHECKOUT_ENDPOINT,
            "storefront_url": STOREFRONT_BASE_URL,
            "workstation_url": WORKSTATION_PRODUCT_URL,
            "hardship_contact": HARDSHIP_EMAIL,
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
    icon_src = f"../{plugin['icon']}"
    comm = plugin["commercial"]
    lic = plugin["license"]
    bv = plugin["buyer_value"]

    is_core = bool(plugin.get("auto_start"))
    boot_badge = (
        '<span class="badge badge-core">Always-Ready Core Tool</span>'
        if is_core
        else '<span class="badge badge-ok">On-Demand Local App</span>'
    )
    hardship_badge = (
        '<span class="badge badge-ok">Hardship Waiver Eligible</span>'
        if comm["hardship_waiver_eligible"]
        else ""
    )
    grant_badge = (
        '<span class="badge">Veteran / Nonprofit Grant Eligible</span>'
        if comm["grant_eligible"]
        else ""
    )
    studio_badge = (
        '<span class="badge">Custom Studio Attribution</span>'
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

    bundles_cards = []
    for b_ref in comm["recommended_bundles"]:
        full_b = next((x for x in COMMERCIAL_BUNDLES if x["sku"] == b_ref["sku"]), None)
        if not full_b:
            continue
        b_highlights = "".join(f"<li>{_esc(item)}</li>" for item in full_b["highlights"])
        bundles_cards.append(
            f"""        <article class="plan-card">
          <div>
            <div class="badge-row">
              <span class="badge badge-core">{_esc(full_b["bundle_group_label"])}</span>
              <span class="badge">{_esc(full_b["seat_model"])}</span>
            </div>
            <h3>{_esc(full_b["name"])}</h3>
            <div class="plan-price">{_esc(full_b["price_display"])}</div>
            <ul class="compact-list">{b_highlights}</ul>
          </div>
          <div class="cta-row">
            <a class="btn btn-primary" href="{_esc(full_b["video_slot"]["url"])}" data-checkout-sku="{_esc(full_b["sku"])}" data-checkout-endpoint="{_esc(CHECKOUT_ENDPOINT)}" data-price-usd="{_esc(full_b["price_usd"])}">Get This Suite &rarr;</a>
            <a class="btn" href="../marketplace.html#bundles">Compare All Suites</a>
          </div>
        </article>"""
        )
    bundles_grid_html = "\n".join(bundles_cards)

    prev_link = (
        f'<a href="{_esc(prev_plugin["id"])}.html">&larr; {_esc(prev_plugin["display_name"])}</a>'
        if prev_plugin
        else '<a href="../marketplace.html">&larr; All 31 Toolkits</a>'
    )
    next_link = (
        f'<a href="{_esc(next_plugin["id"])}.html">{_esc(next_plugin["display_name"])} &rarr;</a>'
        if next_plugin
        else '<a href="../marketplace.html">Back to All Toolkits &rarr;</a>'
    )

    hardship_subject = quote(f"Hardship / Grant Waiver Request: {name}", safe="")
    hardship_cta = (
        f'<a class="btn" href="mailto:{_esc(HARDSHIP_EMAIL)}?subject={hardship_subject}">Request Fee Waiver</a>'
        if comm["hardship_waiver_eligible"] or comm["grant_eligible"]
        else ""
    )

    has_dedicated_shot = bool(plugin.get("has_dedicated_screenshot"))
    screenshot_rel = str(plugin.get("screenshot") or "assets/screenshots/roshi-environment-mcp.webp")
    is_transcription_alias = pid == "roshi-diarization-mcp" and screenshot_rel == "assets/screenshots/roshi-transcription-mcp.webp"
    if is_transcription_alias:
        screenshot_caption = (
            f"Live zero-PII Roshi's Transcription Studio Signed Desktop Dashboard capture (1120&times;665) &mdash; {name} routes legacy diarization workflows into Roshi's Transcription Studio."
        )
    elif has_dedicated_shot:
        screenshot_caption = f"Live zero-PII {name} Signed Desktop Dashboard capture (1120&times;665)."
    else:
        screenshot_caption = f"Unified Roshi Environment Signed Desktop Hub (1120&times;665) &mdash; installs, updates, and launches {name} locally while dedicated module captures roll out."
    page_title = f"{name} ({comm['price_display']}) — {bv['outcome_headline']}"
    meta_desc = f"{bv['outcome_headline']}. {bv['roi_impact']}"
    page_url = f"{STOREFRONT_BASE_URL}/mcp/{pid}.html"
    og_image_url = f"{STOREFRONT_BASE_URL}/{screenshot_rel}"
    og_image_alt = f"{name} Signed Desktop Dashboard Preview"
    license_url = (
        "https://opensource.org/license/mit"
        if lic["repo_license"] == "MIT"
        else "https://www.gnu.org/licenses/agpl-3.0.html"
    )
    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "SoftwareApplication",
                    "@id": page_url,
                    "name": name,
                    "description": meta_desc,
                    "url": page_url,
                    "applicationCategory": "BusinessApplication",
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
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": f"Who is {name} built for?",
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": bv["who_its_for"],
                            },
                        },
                        {
                            "@type": "Question",
                            "name": "Does my data leave my computer?",
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": f"No. {bv['privacy_benefit']}",
                            },
                        },
                        {
                            "@type": "Question",
                            "name": "Can I use it standalone or with my existing AI assistant?",
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": "Both. Run it as a standalone Private Local Desktop App or connect it directly to Claude, ChatGPT, Gemini, Cursor, Harvey AI, CoCounsel, or Legora.",
                            },
                        },
                    ],
                },
            ],
        },
        indent=2,
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(meta_desc)}" />
  <meta name="theme-color" content="#07101f" />
  <meta name="robots" content="index,follow" />
  <link rel="canonical" href="{_esc(page_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="Roshi Private AI Suite" />
  <meta property="og:title" content="{_esc(page_title)}" />
  <meta property="og:description" content="{_esc(meta_desc)}" />
  <meta property="og:url" content="{_esc(page_url)}" />
  <meta property="og:image" content="{_esc(og_image_url)}" />
  <meta property="og:image:width" content="1344" />
  <meta property="og:image:height" content="756" />
  <meta property="og:image:alt" content="{_esc(og_image_alt)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(page_title)}" />
  <meta name="twitter:description" content="{_esc(meta_desc)}" />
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
      <a class="brand" href="../index.html"><img src="../assets/logo.webp" alt="Roshi Private AI Suite" width="32" height="32" /> Roshi Private AI Suite</a>
      <button type="button" class="nav-toggle" aria-expanded="false" aria-controls="primary-nav" aria-label="Toggle navigation menu">
        <span aria-hidden="true">&#9776;</span> <span data-i18n="nav_menu">Menu</span>
      </button>
      <div id="primary-nav" class="nav-collapse">
        <nav class="nav" aria-label="Primary">
          <a href="../index.html" data-i18n="nav_home">Overview</a>
          <a class="active" aria-current="page" href="../marketplace.html" data-i18n="nav_marketplace">Solutions &amp; Catalog</a>
          <a href="../hosts.html" data-i18n="nav_hosts">AI Integrations</a>
          <a href="../tools.html" data-i18n="nav_tools">Capabilities</a>
          <a href="../cli.html" data-i18n="nav_cli">Developer Docs</a>
          <label class="sr-only" for="site-lang-select" data-i18n="lang_label">Language</label>
          <select id="site-lang-select" class="site-lang-select" aria-label="Language"></select>
        </nav>
      </div>
    </div>
  </header>

  <main id="main-content" class="wrap" tabindex="-1">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="../index.html">Overview</a> &rsaquo;
      <a href="../marketplace.html">All 31 Toolkits</a> &rsaquo;
      <span aria-current="page">{_esc(name)}</span>
    </nav>

    <section class="mcp-detail-hero">
      <div class="mcp-detail-head">
        <img class="mcp-detail-icon" src="{_esc(icon_src)}" alt="{_esc(name)} icon" width="76" height="76" />
        <div class="mcp-detail-title-wrap">
          <div class="eyebrow">{_esc(name)} &middot; {_esc(category)}</div>
          <h1>{_esc(bv["outcome_headline"])}</h1>
          <div class="badge-row">
            <span class="badge badge-price">Personal &amp; Commercial Plan: {_esc(comm["price_display"])}</span>
            {boot_badge}
            {hardship_badge}
            {grant_badge}
            {studio_badge}
          </div>
        </div>
      </div>

      <p class="mcp-card-tagline">{_esc(tagline)}</p>
      <p class="section-sub">{_esc(desc)}</p>

      <div id="checkout" class="checkout-panel">
        <div class="checkout-price-col">
          <div class="plan-price">{_esc(comm["price_display"])} <span class="plan-price-sub">À La Carte Signed Dashboard &middot; Auto-Installs Locally</span></div>
          <div class="mcp-card-meta">Auto-announces into Antigravity, Claude, Codex, Hermes &amp; Cursor &middot; Zero third-party cloud sharing &middot; Cancel anytime</div>
        </div>
        <div class="cta-row">
          <a class="btn btn-primary" href="#checkout" data-checkout-sku="{_esc(comm["sku"])}" data-checkout-endpoint="{_esc(CHECKOUT_ENDPOINT)}" data-price-usd="{_esc(comm["price_usd"])}">Get Signed Dashboard ({_esc(comm["price_display"])}) &rarr;</a>
          <a class="btn" href="../index.html#signed-dashboards">Compare 3 Signed Tiers</a>
          {hardship_cta}
        </div>
      </div>{decoupled_html}
    </section>

    <section class="section-block" aria-labelledby="roi-heading">
      <h2 id="roi-heading">Why People &amp; Teams Choose {_esc(name)}</h2>
      <div class="grid">
        <div class="card">
          <h3>Who It Is For</h3>
          <p>{_esc(bv["who_its_for"])}</p>
        </div>
        <div class="card">
          <h3>Time &amp; Bottom-Line ROI</h3>
          <p>{_esc(bv["roi_impact"])}</p>
        </div>
        <div class="card">
          <h3>Privacy &amp; Data Ownership</h3>
          <p>{_esc(bv["privacy_benefit"])}</p>
        </div>
      </div>
    </section>

    <section class="section-block" aria-labelledby="showcase-heading">
      <h2 id="showcase-heading">Inside Your Signed Desktop Dashboard</h2>
      <p class="section-sub">One click installs {_esc(name)} on your computer, configures the signed local web dashboard, and registers it automatically with your connected AI assistants.</p>
      <figure class="showcase-figure">
        <img src="../{_esc(screenshot_rel)}" alt="{_esc(name)} live signed desktop studio dashboard" width="1120" height="665" loading="lazy" decoding="async" />
        <figcaption class="mcp-card-meta">{screenshot_caption}</figcaption>
      </figure>
    </section>

    <section class="section-block" aria-labelledby="highlights-heading">
      <h2 id="highlights-heading">What You Can Do Right Away</h2>
      <ul>
{highlights_html}
      </ul>
    </section>

    <section class="section-block" aria-labelledby="compat-heading">
      <h2 id="compat-heading">Works Standalone OR Plugs Into Your Existing AI</h2>
      <p class="section-sub">Use {_esc(name)} on its own inside your Private Local Desktop App, or connect it directly to the AI tools your team already pays for.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>How You Use It</th><th>Availability</th><th>What It Means for You</th></tr>
          </thead>
          <tbody>
            <tr><td><strong>Standalone Local App / Dashboard</strong></td><td><span class="badge badge-ok">Included</span></td><td>Runs cleanly in its own private desktop window on your computer with zero cloud fees</td></tr>
            <tr><td><strong>Claude, ChatGPT, Gemini, Cursor &amp; Codex</strong></td><td><span class="badge badge-ok">Included</span></td><td>Lets your favorite AI assistant read, organize, and act directly on your local records safely</td></tr>
            <tr><td><strong>Harvey BYOMCP</strong></td><td><span class="badge badge-core">Opt-In Supported</span></td><td>Connects into Harvey AI via your private authenticated local bridge when needed</td></tr>
            <tr><td><strong>Thomson Reuters CoCounsel</strong></td><td><span class="badge badge-ok">Compatible</span></td><td>Exports clean, timestamped SHA-256 verified files ready for CoCounsel matter workflows</td></tr>
            <tr><td><strong>Legora</strong></td><td><span class="badge badge-ok">Compatible</span></td><td>Bridges local vault records and exhibits cleanly into Legora workflows</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="section-block" aria-labelledby="scope-heading">
      <h2 id="scope-heading">3 Ways to Unlock &amp; Use {_esc(name)}</h2>
      <div class="grid">
        <div class="card">
          <h3>Tier 1: À La Carte Signed Dashboard</h3>
          <p><strong>{_esc(comm["price_display"])}:</strong> Install {_esc(name)} on its own with automatic host sync and zero forced bundles.</p>
        </div>
        <div class="card">
          <h3>Tier 2: Integrated Industry Bundle</h3>
          <p><strong>Built for Your Role:</strong> Combine {_esc(name)} with companion workflows inside one unified studio vault.</p>
        </div>
        <div class="card">
          <h3>Tier 3: Full Roshi Environment</h3>
          <p><strong>All 31 Signed Dashboards:</strong> Master control center, GPU model routing, and one-click multi-AI auto-announce.</p>
        </div>
      </div>
      <details class="tech-drawer">
        <summary>Peek Under the Hood: Package ID, Auto-Announce Configs, Coverage &amp; Source License</summary>
        <div class="tech-drawer-body">
          <p><strong>Toolkit ID:</strong> <code>{_esc(pid)}</code> (v{_esc(version)}) &middot; <strong>Category:</strong> {_esc(category)} &middot; <strong>Areas:</strong> {_esc(practice_list)} &middot; <strong>Coverage:</strong> {_esc(jurisdiction_list)}</p>
          <p><strong>Auto-Install &amp; Auto-Announce:</strong> Installs locally on Windows, macOS, or Linux and registers cleanly into Antigravity (<code>~/.gemini/config/plugins/</code>), Claude (<code>~/.claude.json</code>), Codex (<code>~/.codex/config.toml</code>), Hermes (<code>~/.hermes/config.yaml</code>), and Cursor (<code>~/.cursor/mcp.json</code>) over local <code>stdio</code> or opt-in authenticated bridge.</p>
          <p><strong>Licensing Notice:</strong> Commercial Signed Dashboard licensing via The Wizard Nexus LLC; public source repository inspection/personal non-commercial notice governed by {_esc(lic["repo_license"])} (<a href="{_esc(license_url)}" target="_blank" rel="noopener">{_esc(lic["repo_license"])} License</a>).</p>
        </div>
      </details>
    </section>

    <section class="section-block" aria-labelledby="upsell-heading">
      <h2 id="upsell-heading">Save More With a Complete Industry Suite</h2>
      <p class="section-sub">Pair {_esc(name)} with companion tools built for your exact workflow—or step up to turnkey on-site office hardware.</p>
      <div class="license-grid">
{bundles_grid_html}
      </div>
    </section>

    <footer>
      <span>{prev_link}</span>
      <span><a href="../marketplace.html">All 31 Toolkits</a> &middot; <a href="https://roshi.thewizardnexus.com/">roshi.thewizardnexus.com</a></span>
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
    SITE_CATALOG_JSON.write_text(json.dumps(enriched, indent=2) + "\n", encoding="utf-8", newline="\n")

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
            newline="\n",
        )
        written_pages.append(str(out_path.relative_to(REPO_ROOT)))

    base_url = "https://roshi.thewizardnexus.com"
    robots_path = SITE_DIR / "robots.txt"
    robots_path.write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n",
        encoding="utf-8",
        newline="\n",
    )
    sitemap_urls: list[tuple[str, str]] = [
        (f"{base_url}/", "1.0"),
        (f"{base_url}/marketplace.html", "0.9"),
        (f"{base_url}/hosts.html", "0.8"),
        (f"{base_url}/tools.html", "0.8"),
        (f"{base_url}/cli.html", "0.7"),
        (f"{base_url}/mcp.html", "0.6"),
    ]
    for plugin in plugins:
        sitemap_urls.append((f"{base_url}/mcp/{plugin['id']}.html", "0.8"))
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
        newline="\n",
    )

    return {
        "plugins_count": len(plugins),
        "bundles_count": len(enriched["commercial_bundles"]),
        "pathways_count": len(enriched["industry_pathways"]),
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
        f"Generated {summary['plugins_count']} product pages + {summary['bundles_count']} suites + "
        f"{summary['pathways_count']} pathways -> {summary['catalog_json']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
