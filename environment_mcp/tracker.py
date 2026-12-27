"""Live system tracker combining Marketplace catalog, installed plugins, multi-host state, venv health, drift & daemons."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from .catalog import (
    CatalogManager,
    classify_plugin_profile,
    is_opt_in_profile,
    summarize_install_profiles,
)
from .config import ConfigStore, PLUGIN_ROOT, default_antigravity_plugins_dir
from .db import RegistryDB
from .hosts import SUPPORTED_HOSTS, inspect_host_registrations, is_registered_in_host
from .roshi_ecosystem import probe_daemon
from .taxonomy import normalize_plugin_taxonomy, summarize_catalog_facets


def commits_match(installed_commit: str, remote_commit: str) -> bool:
    """Compare two git commit SHAs safely, supporting short (>=7 char) and full 40-char prefixes."""
    a = (installed_commit or "").strip().lower()
    b = (remote_commit or "").strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) >= 7 and len(b) >= 7:
        return a.startswith(b) or b.startswith(a)
    return False


def parse_semver(ver: str) -> tuple[int, int, int, str]:
    """Parse a semantic version string into a comparable tuple."""
    if not ver:
        return (0, 0, 0, "")
    m = re.match(r"^\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(.*)$", str(ver))
    if not m:
        return (0, 0, 0, str(ver))
    return (
        int(m.group(1) or 0),
        int(m.group(2) or 0),
        int(m.group(3) or 0),
        (m.group(4) or "").strip(),
    )


def compare_versions(installed: str, target: str) -> int:
    """Return -1 if installed < target, 0 if equal, 1 if installed > target."""
    a = parse_semver(installed)
    b = parse_semver(target)
    if a[:3] < b[:3]:
        return -1
    if a[:3] > b[:3]:
        return 1
    if a[3] == b[3]:
        return 0
    # Release version > pre-release suffix
    if not a[3] and b[3]:
        return 1
    if a[3] and not b[3]:
        return -1
    return -1 if a[3] < b[3] else 1


def _canonicalize_mcp_config_bytes(raw_bytes: bytes) -> bytes:
    """Normalize machine-localized Python paths in mcp_config.json so drift checks stay accurate."""
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
        servers = data.get("mcpServers") if isinstance(data, dict) else None
        if isinstance(servers, dict):
            for _name, cfg in servers.items():
                if not isinstance(cfg, dict):
                    continue
                cmd = str(cfg.get("command") or "")
                cmd_base = Path(cmd.replace("\\", "/")).name.lower()
                if cmd_base in ("python", "python.exe", "python3", "python3.exe", "py", "py.exe") or (
                    cmd_base.startswith("python3.") and cmd_base.replace(".", "").replace("exe", "").isalnum()
                ):
                    cfg["command"] = "python"
                args = cfg.get("args")
                if isinstance(args, list):
                    norm_args = []
                    for a in args:
                        s = str(a).replace("\\", "/")
                        if s == "bootstrap_mcp.py" or s.endswith("/bootstrap_mcp.py"):
                            norm_args.append("bootstrap_mcp.py")
                        else:
                            norm_args.append(a)
                    cfg["args"] = norm_args
            return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except Exception:
        pass
    return raw_bytes.replace(b"\r\n", b"\n")


def compute_plugin_manifest_hash(plugin_dir: Path) -> str:
    """Compute a fast deterministic hash of core plugin files for drift detection."""
    if not plugin_dir.exists() or not plugin_dir.is_dir():
        return ""
    hasher = hashlib.sha256()
    watched_files = [
        "plugin.json",
        "mcp_config.json",
        "hooks.json",
        "pyproject.toml",
        "bootstrap_mcp.py",
        "run_mcp.py",
        "run_cli.py",
        "rules/AGENTS.md",
    ]
    count = 0
    for rel in watched_files:
        fp = plugin_dir / rel
        if fp.exists() and fp.is_file():
            try:
                raw = fp.read_bytes()
                content = _canonicalize_mcp_config_bytes(raw) if rel == "mcp_config.json" else raw.replace(b"\r\n", b"\n")
                hasher.update(rel.encode("utf-8"))
                hasher.update(b"\0")
                hasher.update(content)
                hasher.update(b"\0")
                count += 1
            except Exception:
                pass
    # Also hash Python source files inside top-level *_mcp packages
    for child in sorted(plugin_dir.iterdir()):
        if child.is_dir() and child.name.endswith("_mcp") and not child.name.startswith("."):
            for py in sorted(child.rglob("*.py")):
                if "__pycache__" in py.parts:
                    continue
                try:
                    rel = str(py.relative_to(plugin_dir)).replace("\\", "/")
                    hasher.update(rel.encode("utf-8"))
                    hasher.update(b"\0")
                    hasher.update(py.read_bytes().replace(b"\r\n", b"\n"))
                    hasher.update(b"\0")
                    count += 1
                except Exception:
                    pass
    if count == 0:
        return ""
    return hasher.hexdigest()[:16]


def inspect_venv_health(plugin_id: str, install_path: str = "", home_dir: Path | None = None) -> dict[str, Any]:
    home = (home_dir or Path.home()).resolve()
    cache_venv = home / ".cache" / plugin_id / "venv"
    local_venv = Path(install_path) / ".venv" if install_path else None

    for kind, vdir in (("local_venv", local_venv), ("cached_venv", cache_venv)):
        if not vdir or not vdir.exists():
            continue
        py = vdir / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
        markers = sorted(
            [*vdir.glob(".deps_ready*"), *vdir.glob(".installed_*")],
            key=lambda p: p.name,
        )
        if py.exists():
            return {
                "ready": bool(markers),
                "exists": True,
                "kind": kind,
                "path": str(vdir),
                "python": str(py),
                "markers": [m.name for m in markers],
            }
    return {
        "ready": False,
        "exists": False,
        "kind": "none",
        "path": str(cache_venv),
        "python": "",
        "markers": [],
    }


class EnvironmentTracker:
    def __init__(
        self,
        config_store: ConfigStore,
        db: RegistryDB,
        catalog: CatalogManager,
        *,
        home_dir: Path | None = None,
        antigravity_plugins_dir: Path | None = None,
    ) -> None:
        self.config_store = config_store
        self.db = db
        self.catalog = catalog
        self.home_dir = home_dir
        self.antigravity_plugins_dir = antigravity_plugins_dir
        self._cache_lock = threading.Lock()
        self._snapshot_cache: dict[tuple[bool, bool], tuple[float, dict[str, Any]]] = {}
        self._logo_cache: dict[str, tuple[float, Path | None]] = {}

    def invalidate_cache(self) -> None:
        with self._cache_lock:
            self._snapshot_cache.clear()
            self._logo_cache.clear()

    def resolve_logo_file(self, plugin_id: str) -> Path | None:
        """O(1) fast logo path lookup without running git, drift hashing, or full snapshots."""
        pid = (plugin_id or "").strip()
        if not pid or "/" in pid or "\\" in pid or ".." in pid:
            return None
        now = time.monotonic()
        with self._cache_lock:
            cached = self._logo_cache.get(pid)
            if cached and (now - cached[0]) < 60.0:
                if cached[1] is None or cached[1].exists():
                    return cached[1]

        ag_dir = (
            self.antigravity_plugins_dir
            if self.antigravity_plugins_dir is not None
            else (self.home_dir / ".gemini" / "config" / "plugins" if self.home_dir else default_antigravity_plugins_dir())
        )
        candidates: list[Path] = [
            ag_dir / pid / "assets" / "logo.png",
            PLUGIN_ROOT / "assets" / "plugins" / f"{pid}.png",
            ag_dir / pid / "assets" / "logo.svg",
        ]
        try:
            cfg = self.config_store.load()
            for raw_dir in cfg.repo_scan_dirs:
                base = Path(raw_dir).expanduser()
                candidates.append(base / pid / "assets" / "logo.png")
                candidates.append(base / pid / "assets" / "logo.svg")
        except Exception:
            pass
        candidates.append(PLUGIN_ROOT / "assets" / "logo.png")

        found: Path | None = None
        for cand in candidates:
            if cand.exists() and cand.is_file():
                found = cand
                break

        with self._cache_lock:
            self._logo_cache[pid] = (now, found)
        return found

    def get_snapshot(
        self,
        *,
        probe_daemons: bool = True,
        compute_drift: bool = True,
        force_refresh: bool = False,
        cache_ttl_seconds: float = 4.0,
    ) -> dict[str, Any]:
        """Build the complete live marketplace & system inventory snapshot."""
        cache_key = (bool(probe_daemons), bool(compute_drift))
        if not force_refresh and cache_ttl_seconds > 0:
            now = time.monotonic()
            with self._cache_lock:
                cached = self._snapshot_cache.get(cache_key)
                if cached and (now - cached[0]) < cache_ttl_seconds:
                    return cached[1]

        cfg = self.config_store.load()
        merged_catalog = self.catalog.get_merged_catalog(cfg)
        host_map = inspect_host_registrations(
            home_dir=self.home_dir,
            antigravity_plugins_dir=self.antigravity_plugins_dir,
        )
        records_by_plugin: dict[str, list[dict[str, Any]]] = {}
        for rec in self.db.get_install_records():
            records_by_plugin.setdefault(rec["plugin_id"], []).append(rec)
        installed_commits = self.db.get_installed_source_commits(
            extra_plugins_db=self.config_store.plugins_db_path,
        )
        update_feeds_by_plugin: dict[str, dict[str, dict[str, Any]]] = {}
        last_update_check_at: float | None = None
        for urow in self.db.list_update_feeds():
            update_feeds_by_plugin.setdefault(urow["plugin_id"], {})[urow["feed_kind"]] = urow
            chk = urow.get("last_checked_at")
            if chk and (last_update_check_at is None or float(chk) > last_update_check_at):
                last_update_check_at = float(chk)

        ag_installed = host_map["antigravity"]["registered_plugins"]

        # Include any Antigravity-installed roshi-* plugin even if not in catalog yet
        all_ids = sorted(set(merged_catalog.keys()) | set(ag_installed.keys()))

        # Probe all daemon ports concurrently so dead/live daemons finish in ~100-250ms total
        daemon_probe_results: dict[str, dict[str, Any]] = {}
        if probe_daemons:
            to_probe: list[tuple[str, int, str, str]] = []
            for pid in all_ids:
                cat = merged_catalog.get(pid) or {}
                dport = cat.get("daemon_port")
                if dport:
                    to_probe.append(
                        (
                            pid,
                            int(dport),
                            str(cat.get("health_path") or "/api/v1/health"),
                            str(cat.get("local_hostname") or "").strip(),
                        )
                    )
            if to_probe:
                with ThreadPoolExecutor(max_workers=min(8, len(to_probe))) as pool:
                    futs = {
                        pool.submit(probe_daemon, dport, health_path=hpath, local_hostname=lhn): pid
                        for pid, dport, hpath, lhn in to_probe
                    }
                    for fut, pid in futs.items():
                        try:
                            daemon_probe_results[pid] = fut.result(timeout=1.5)
                        except Exception:
                            pass

        plugins_out: list[dict[str, Any]] = []

        for pid in all_ids:
            cat = dict(merged_catalog.get(pid) or {})
            ag_info = ag_installed.get(pid)
            short_id = cat.get("short_id") or (pid[:-4] if pid.endswith("-mcp") else pid)

            # Per-host registration status
            hosts_status: dict[str, dict[str, Any]] = {}
            installed_hosts: list[str] = []
            for h_id in SUPPORTED_HOSTS:
                h_info = host_map[h_id]
                reg = is_registered_in_host(h_info, pid, short_id)
                if reg:
                    installed_hosts.append(h_id)
                hosts_status[h_id] = {
                    "host": h_id,
                    "name": h_info["name"],
                    "host_detected": h_info["detected"],
                    "installed": reg,
                }

            installed_any = bool(installed_hosts)
            install_path = ag_info["path"] if ag_info else ""
            installed_version = (ag_info.get("version") or "") if ag_info else ""
            if not installed_version and records_by_plugin.get(pid):
                installed_version = records_by_plugin[pid][0].get("installed_version", "")

            catalog_version = str(cat.get("version") or "")
            local_repo_path = str(cat.get("local_repo_path") or "")
            local_repo_version = str(cat.get("local_repo_version") or "")

            ufeeds = update_feeds_by_plugin.get(pid, {})
            main_feed = ufeeds.get("main_head") or {}
            rel_feed = ufeeds.get("release_latest") or {}
            remote_commit = str(main_feed.get("remote_commit") or "").strip()
            remote_release_version = str(rel_feed.get("remote_version") or "").strip()
            remote_release_tag = str(rel_feed.get("release_tag") or "").strip()
            remote_release_url = str(rel_feed.get("release_url") or "").strip()
            remote_etag = str(main_feed.get("etag") or rel_feed.get("etag") or "").strip()
            checked_candidates = [
                float(x)
                for x in (main_feed.get("last_checked_at"), rel_feed.get("last_checked_at"))
                if x
            ]
            update_checked_at = max(checked_candidates) if checked_candidates else None

            installed_commit = (
                installed_commits.get(pid, {}).get("source_commit", "")
                or (records_by_plugin.get(pid, [{}])[0].get("source_commit", "") if records_by_plugin.get(pid) else "")
            )
            if not installed_version and installed_commits.get(pid, {}).get("installed_version"):
                installed_version = installed_commits[pid]["installed_version"]

            latest_version = catalog_version
            if local_repo_version and (not latest_version or compare_versions(latest_version, local_repo_version) < 0):
                latest_version = local_repo_version
            if remote_release_version and (not latest_version or compare_versions(latest_version, remote_release_version) < 0):
                latest_version = remote_release_version

            # Drift & update state
            installed_hash = ""
            repo_hash = ""
            files_drifted = False
            if compute_drift and install_path:
                installed_hash = compute_plugin_manifest_hash(Path(install_path))
                if local_repo_path:
                    repo_hash = compute_plugin_manifest_hash(Path(local_repo_path))
                    if installed_hash and repo_hash and installed_hash != repo_hash:
                        files_drifted = True

            version_cmp = (
                compare_versions(installed_version, latest_version)
                if (installed_version and latest_version)
                else 0
            )
            commit_behind = bool(
                installed_any
                and installed_commit
                and remote_commit
                and not commits_match(installed_commit, remote_commit)
            )
            release_behind = bool(
                installed_any
                and installed_version
                and remote_release_version
                and compare_versions(installed_version, remote_release_version) < 0
            )
            status_tag = cat.get("status") or ("installed_unlisted" if ag_info else "official")
            install_profile = str(cat.get("install_profile") or classify_plugin_profile(cat))
            opt_in_required = bool(cat.get("opt_in_required", is_opt_in_profile(install_profile)))

            update_reason = ""
            if not installed_any:
                install_state = "not_installed"
            elif status_tag == "legacy":
                install_state = "legacy_installed"
            elif version_cmp < 0 or release_behind:
                install_state = "update_available"
                update_reason = "new_release" if release_behind else "new_version"
            elif commit_behind:
                install_state = "update_available"
                update_reason = "new_main_commit"
            elif files_drifted:
                install_state = "drifted"
                update_reason = "local_drift"
            elif version_cmp > 0:
                install_state = "local_ahead"
            else:
                install_state = "up_to_date"

            # Venv health
            venv_health = inspect_venv_health(pid, install_path=install_path, home_dir=self.home_dir)

            # Daemon liveness (pre-probed in parallel above)
            daemon_port = cat.get("daemon_port")
            local_hn = str(cat.get("local_hostname") or "").strip()
            if probe_daemons and daemon_port and pid in daemon_probe_results:
                daemon_status = daemon_probe_results[pid]
            else:
                daemon_status = {
                    "online": False,
                    "url": f"https://{local_hn}/" if (daemon_port and local_hn) else "",
                    "health_url": "",
                }

            # Resolve best logo file on disk for dashboard rendering
            logo_file = ""
            for candidate in (
                Path(install_path) / "assets" / "logo.png" if install_path else None,
                Path(cat.get("local_logo_path", "")) if cat.get("local_logo_path") else None,
                Path(local_repo_path) / "assets" / "logo.png" if local_repo_path else None,
                PLUGIN_ROOT / "assets" / "plugins" / f"{pid}.png",
                Path(install_path) / "assets" / "logo.svg" if install_path else None,
                Path(local_repo_path) / "assets" / "logo.svg" if local_repo_path else None,
            ):
                if candidate and candidate.exists() and candidate.is_file():
                    logo_file = str(candidate)
                    break

            display_name = (
                cat.get("display_name")
                or (ag_info.get("display_name") if ag_info else "")
                or pid.replace("-", " ").title()
            )
            description = (
                cat.get("description")
                or (ag_info.get("manifest", {}).get("description") if ag_info else "")
                or ""
            )
            tagline = cat.get("tagline") or (description[:115] + ("..." if len(description) > 115 else ""))

            tax = normalize_plugin_taxonomy(cat)
            plugins_out.append(
                {
                    "id": pid,
                    "short_id": short_id,
                    "display_name": display_name,
                    "category": tax["category"],
                    "practice_areas": tax["practice_areas"],
                    "jurisdiction_scope": tax["jurisdiction_scope"],
                    "jurisdiction_tiers": tax["jurisdiction_tiers"],
                    "jurisdictions": tax["jurisdictions"],
                    "standalone": bool(cat.get("standalone", False)),
                    "tagline": tagline,
                    "description": description,
                    "status": status_tag,
                    "replaced_by": cat.get("replaced_by", ""),
                    "catalog_source": cat.get("catalog_source", "installed-only"),
                    "is_custom": bool(cat.get("is_custom", False)),
                    "catalog_version": catalog_version,
                    "local_repo_version": local_repo_version,
                    "latest_version": latest_version,
                    "installed_version": installed_version,
                    "installed": installed_any,
                    "install_state": install_state,
                    "update_available": install_state == "update_available",
                    "update_reason": update_reason,
                    "needs_update": install_state in ("update_available", "drifted"),
                    "files_drifted": files_drifted,
                    "installed_commit": installed_commit,
                    "remote_commit": remote_commit,
                    "remote_release_tag": remote_release_tag,
                    "remote_release_version": remote_release_version,
                    "remote_release_url": remote_release_url,
                    "remote_etag": remote_etag,
                    "update_checked_at": update_checked_at,
                    "commit_behind": commit_behind,
                    "install_profile": install_profile,
                    "opt_in_required": opt_in_required,
                    "installed_hash": installed_hash,
                    "repo_hash": repo_hash,
                    "disabled_in_antigravity": bool(ag_info.get("disabled", False)) if ag_info else False,
                    "install_path": install_path,
                    "local_repo_path": local_repo_path,
                    "local_repo_commit": cat.get("local_repo_commit", ""),
                    "local_repo_branch": cat.get("local_repo_branch", ""),
                    "repository": cat.get("repository") or (ag_info.get("manifest", {}).get("repository", "") if ag_info else ""),
                    "git_ssh": cat.get("git_ssh") or cat.get("local_repo_remote", ""),
                    "homepage": cat.get("homepage") or (ag_info.get("manifest", {}).get("homepage", "") if ag_info else ""),
                    "local_hostname": cat.get("local_hostname") or "",
                    "localhost_alias": (
                        cat["local_hostname"][:-6] + ".localhost"
                        if str(cat.get("local_hostname", "")).endswith(".local")
                        else ""
                    ),
                    "has_daemon": bool(cat.get("has_daemon", False) or daemon_port),
                    "daemon_port": daemon_port,
                    "daemon_online": bool(daemon_status.get("online", False)),
                    "daemon_url": daemon_status.get("url", ""),
                    "core_boot": pid in (
                        "roshi-environment-mcp",
                        "roshi-server-manager-mcp",
                        "roshi-model-manager-mcp",
                        "roshi-agent-board-mcp",
                    ),
                    "auto_start": bool(
                        cat.get("auto_start", False)
                        or pid
                        in (
                            "roshi-environment-mcp",
                            "roshi-server-manager-mcp",
                            "roshi-model-manager-mcp",
                            "roshi-agent-board-mcp",
                        )
                    ),
                    "uses_local_models": bool(cat.get("uses_local_models", False)),
                    "has_hooks": bool(cat.get("has_hooks", False) or (ag_info.get("has_hooks") if ag_info else False)),
                    "skills": ag_info.get("skills", []) if ag_info else [],
                    "has_rules": bool(ag_info.get("has_rules", False)) if ag_info else False,
                    "data_dirs": list(cat.get("data_dirs") or []),
                    "tags": list(cat.get("tags") or []),
                    "suggested_prompts": list(
                        cat.get("suggested_prompts")
                        or (ag_info.get("manifest", {}).get("suggestedPrompts") if ag_info else [])
                        or []
                    ),
                    "installed_hosts": installed_hosts,
                    "hosts": hosts_status,
                    "venv": venv_health,
                    "logo_file": logo_file,
                    "logo_url": f"/api/v1/plugins/{pid}/logo",
                    "install_records": records_by_plugin.get(pid, []),
                    "antigravity_link": f"customization://{pid}" if ag_info else "",
                }
            )

        # Sort: Core Infrastructure first, then installed, then alphabetical
        cat_order = {
            "Core Infrastructure": 0,
            "AI & Models": 1,
            "Legal & Courts": 2,
            "Audio & Voice": 3,
            "Messaging & Evidence": 4,
            "Finance & Banking": 5,
            "Veterans & Civic": 6,
            "Social & Analytics": 7,
            "System & Storage": 8,
            "Mobility & Road Trip": 9,
            "Local / Custom": 10,
            "Custom": 11,
            "Community / GitHub": 12,
        }
        plugins_out.sort(
            key=lambda p: (
                1 if p["status"] == "legacy" else 0,
                cat_order.get(p["category"], 12),
                0 if p["installed"] else 1,
                p["id"],
            )
        )

        installed_ids = {p["id"] for p in plugins_out if p["installed"]}
        profile_summaries = summarize_install_profiles(merged_catalog, installed_ids=installed_ids)
        facet_summary = summarize_catalog_facets(plugins_out)

        # Summary metrics
        summary = {
            "total_catalog": len(plugins_out),
            "official_count": sum(1 for p in plugins_out if p["status"] == "official"),
            "installed_count": sum(1 for p in plugins_out if p["installed"]),
            "available_count": sum(1 for p in plugins_out if not p["installed"] and p["status"] != "legacy"),
            "updates_available_count": sum(1 for p in plugins_out if p["install_state"] == "update_available"),
            "updates_or_drift_count": sum(1 for p in plugins_out if p["needs_update"]),
            "daemons_online_count": sum(1 for p in plugins_out if p["daemon_online"]),
            "legacy_installed_count": sum(1 for p in plugins_out if p["install_state"] == "legacy_installed"),
            "detected_hosts": [h["id"] for h in host_map.values() if h["detected"]],
            "categories": facet_summary["categories"],
            "practice_areas": facet_summary["practice_areas"],
            "jurisdiction_tiers": facet_summary["jurisdiction_tiers"],
            "jurisdiction_scope_labels": facet_summary["jurisdiction_scope_labels"],
            "jurisdictions": facet_summary["jurisdictions"],
            "facet_counts": facet_summary["facet_counts"],
            "active_install_profile": cfg.install_profile,
            "last_update_check_at": last_update_check_at,
        }

        result = {
            "summary": summary,
            "hosts": host_map,
            "plugins": plugins_out,
            "feeds": self.db.list_feeds(),
            "profiles": profile_summaries,
        }
        with self._cache_lock:
            self._snapshot_cache[cache_key] = (time.monotonic(), result)
        return result

    def get_plugin(self, plugin_id: str, *, probe_daemons: bool = True, force_refresh: bool = True) -> dict[str, Any] | None:
        snap = self.get_snapshot(probe_daemons=probe_daemons, compute_drift=True, force_refresh=force_refresh)
        for p in snap["plugins"]:
            if p["id"] == plugin_id or p["short_id"] == plugin_id:
                p["history"] = self.db.get_history(plugin_id=p["id"], limit=25)
                return p
        return None
