"""Multi-source marketplace catalog discovery & aggregation for Roshi MCPs.

Sources merged in priority order:
1. Bundled official catalog (`registry/catalog.json`)
2. Persisted/synced entries from remote JSON feeds & GitHub owner discovery (`RIAEvangelist`)
3. User-registered custom Roshi MCPs
4. Live local repository scan (`~/.gemini/antigravity/scratch`, `~/git`, `~/Documents/GitHub`, etc.)
"""

from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__
from .config import BUNDLED_CATALOG_PATH, ConfigStore, EnvironmentConfig
from .db import RegistryDB
from .profiles import (
    CORE_PROFILE_PLUGINS,
    FINANCE_PROFILE_PLUGINS,
    INSTALL_PROFILE_SPECS,
    LEGAL_PROFILE_PLUGINS,
    VALID_INSTALL_PROFILES,
    classify_plugin_profile,
    is_opt_in_profile,
    normalize_profile_name,
    resolve_profile_plugins,
    summarize_install_profiles,
)


def _safe_git_info(repo_dir: Path) -> dict[str, str]:
    """Read git branch, short commit, and origin remote directly from .git files (zero subprocesses)."""
    info = {"remote": "", "branch": "", "commit": "", "dirty": ""}
    git_entry = repo_dir / ".git"
    if not git_entry.exists():
        return info
    try:
        git_dir = git_entry
        if git_entry.is_file():
            # Support git worktrees / submodules (`gitdir: ...`)
            first = git_entry.read_text(encoding="utf-8", errors="replace").strip()
            if first.startswith("gitdir:"):
                raw = first[len("gitdir:") :].strip()
                git_dir = (repo_dir / raw).resolve() if not Path(raw).is_absolute() else Path(raw)

        # 1. Branch & commit from HEAD
        head_file = git_dir / "HEAD"
        if head_file.exists():
            head = head_file.read_text(encoding="utf-8", errors="replace").strip()
            if head.startswith("ref:"):
                ref_name = head[4:].strip()
                if ref_name.startswith("refs/heads/"):
                    info["branch"] = ref_name[len("refs/heads/") :]
                else:
                    info["branch"] = ref_name
                ref_file = git_dir / ref_name
                if ref_file.exists():
                    info["commit"] = ref_file.read_text(encoding="utf-8", errors="replace").strip()[:7]
                else:
                    packed = git_dir / "packed-refs"
                    if packed.exists():
                        for pline in packed.read_text(encoding="utf-8", errors="replace").splitlines():
                            if pline.startswith("#") or " " not in pline:
                                continue
                            sha, pname = pline.split(" ", 1)
                            if pname.strip() == ref_name:
                                info["commit"] = sha.strip()[:7]
                                break
            elif len(head) >= 7:
                info["branch"] = "HEAD"
                info["commit"] = head[:7]

        # 2. origin remote URL from .git/config
        cfg_file = git_dir / "config"
        if cfg_file.exists():
            in_origin = False
            for raw_line in cfg_file.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if line.startswith("["):
                    in_origin = line.lower() == '[remote "origin"]'
                    continue
                if in_origin and line.lower().startswith("url"):
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        info["remote"] = parts[1].strip()
                        break
    except Exception:
        pass
    return info


def _short_id_from_plugin_id(plugin_id: str) -> str:
    if plugin_id.endswith("-mcp"):
        return plugin_id[:-4]
    return plugin_id


def _normalize_repo_https(remote_url: str) -> str:
    if not remote_url:
        return ""
    if remote_url.startswith("git@github.com:"):
        slug = remote_url[len("git@github.com:") :]
        if slug.endswith(".git"):
            slug = slug[:-4]
        return f"https://github.com/{slug}"
    if remote_url.endswith(".git"):
        return remote_url[:-4]
    return remote_url


def load_bundled_catalog(catalog_path: Path | None = None) -> list[dict[str, Any]]:
    path = catalog_path or BUNDLED_CATALOG_PATH
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        plugins = raw.get("plugins", []) if isinstance(raw, dict) else []
        return [p for p in plugins if isinstance(p, dict) and p.get("id")]
    except Exception:
        return []


def scan_local_repos(scan_dirs: list[str]) -> dict[str, dict[str, Any]]:
    """Scan local directories for Roshi MCP repositories (`roshi-*-mcp` or `plugin.json`)."""
    found: dict[str, dict[str, Any]] = {}
    for raw_dir in scan_dirs:
        root = Path(raw_dir).expanduser()
        if not root.exists() or not root.is_dir():
            continue
        try:
            children = sorted(root.iterdir())
        except Exception:
            continue
        for child in children:
            if not child.is_dir():
                continue
            pjson = child / "plugin.json"
            is_roshi_dir = child.name.startswith("roshi-") and child.name.endswith("-mcp")
            if not is_roshi_dir and not pjson.exists():
                continue
            manifest: dict[str, Any] = {}
            if pjson.exists():
                try:
                    manifest = json.loads(pjson.read_text(encoding="utf-8"))
                except Exception:
                    manifest = {}
            plugin_id = str(manifest.get("name") or child.name).strip()
            if not plugin_id.startswith("roshi-"):
                continue
            # Prefer earlier scan dir (e.g. ~/.gemini/antigravity/scratch before ~/git)
            if plugin_id in found:
                continue
            git_info = _safe_git_info(child)
            repo_url = str(manifest.get("repository") or _normalize_repo_https(git_info["remote"]))
            logo_rel = str(manifest.get("logo") or "assets/logo.png")
            logo_path = (child / logo_rel) if (child / logo_rel).exists() else (
                (child / "assets" / "logo.png") if (child / "assets" / "logo.png").exists() else None
            )
            found[plugin_id] = {
                "id": plugin_id,
                "short_id": _short_id_from_plugin_id(plugin_id),
                "display_name": manifest.get("displayName") or plugin_id.replace("-", " ").title(),
                "local_repo_version": str(manifest.get("version") or ""),
                "local_repo_path": str(child.resolve()),
                "local_repo_commit": git_info["commit"],
                "local_repo_branch": git_info["branch"],
                "local_repo_remote": git_info["remote"],
                "description": str(manifest.get("description") or ""),
                "homepage": str(manifest.get("homepage") or ""),
                "repository": repo_url,
                "has_plugin_json": pjson.exists(),
                "has_bootstrap": (child / "bootstrap_mcp.py").exists(),
                "has_hooks": (child / "hooks.json").exists(),
                "has_site": (child / "site").is_dir(),
                "logo_path": str(logo_path) if logo_path else "",
                "suggested_prompts": list(manifest.get("suggestedPrompts") or []),
            }
    return found


def conditional_http_get(
    url: str,
    *,
    etag: str = "",
    last_modified: str = "",
    extra_headers: dict[str, str] | None = None,
    timeout: float = 5.0,
    opener: urllib.request.OpenerDirector | None = None,
) -> dict[str, Any]:
    """Perform a conditional HTTP GET with `ETag` / `If-None-Match` and `If-Modified-Since`."""
    headers: dict[str, str] = {
        "User-Agent": f"roshi-environment-mcp/{__version__}",
        "Accept": "application/vnd.github+json, application/json",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    if extra_headers:
        headers.update(extra_headers)

    req = urllib.request.Request(url, headers=headers, method="GET")
    http_opener = opener or urllib.request.build_opener()
    try:
        with http_opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data: Any = None
            if raw.strip():
                try:
                    data = json.loads(raw)
                except Exception:
                    data = raw.strip()
            return {
                "status": int(getattr(resp, "status", 200)),
                "not_modified": False,
                "etag": resp.headers.get("ETag") or etag,
                "last_modified": resp.headers.get("Last-Modified") or last_modified,
                "data": data,
                "error": "",
            }
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return {
                "status": 304,
                "not_modified": True,
                "etag": exc.headers.get("ETag") or etag,
                "last_modified": exc.headers.get("Last-Modified") or last_modified,
                "data": None,
                "error": "",
            }
        return {
            "status": int(exc.code),
            "not_modified": False,
            "etag": etag,
            "last_modified": last_modified,
            "data": None,
            "error": str(exc),
        }
    except Exception as exc:
        return {
            "status": 0,
            "not_modified": False,
            "etag": etag,
            "last_modified": last_modified,
            "data": None,
            "error": str(exc),
        }


def _fetch_json_url(url: str, timeout: float = 5.0) -> Any:
    res = conditional_http_get(url, timeout=timeout)
    if res["status"] == 200:
        return res["data"]
    raise RuntimeError(res["error"] or f"HTTP {res['status']}")


class CatalogManager:
    def __init__(
        self,
        config_store: ConfigStore,
        db: RegistryDB,
        bundled_catalog_path: Path | None = None,
    ) -> None:
        self.config_store = config_store
        self.db = db
        self.bundled_catalog_path = bundled_catalog_path or BUNDLED_CATALOG_PATH
        self._ensure_default_feeds()

    def _ensure_default_feeds(self) -> None:
        cfg = self.config_store.load()
        self.db.upsert_feed(
            feed_id="bundled-official",
            name="Bundled Roshi Official Catalog",
            kind="bundled",
            target=str(self.bundled_catalog_path),
            enabled=True,
        )
        for url in cfg.remote_catalog_urls:
            fid = "remote-" + re.sub(r"[^a-z0-9]+", "-", url.lower()).strip("-")[:48]
            self.db.upsert_feed(
                feed_id=fid,
                name="Remote Roshi Catalog",
                kind="remote_json",
                target=url,
                enabled=True,
            )
        for owner in cfg.github_owners:
            self.db.upsert_feed(
                feed_id=f"github-{owner.lower()}",
                name=f"GitHub Owner ({owner})",
                kind="github_owner",
                target=owner,
                enabled=True,
            )

    def get_merged_catalog(self, cfg: EnvironmentConfig | None = None) -> dict[str, dict[str, Any]]:
        """Merge bundled catalog + SQLite cached/custom entries + live local repo discovery."""
        cfg = cfg or self.config_store.load()
        merged: dict[str, dict[str, Any]] = {}

        # 1. Bundled official catalog
        for entry in load_bundled_catalog(self.bundled_catalog_path):
            pid = entry["id"]
            item = dict(entry)
            item.setdefault("short_id", _short_id_from_plugin_id(pid))
            item["catalog_source"] = "bundled-official"
            item["is_custom"] = False
            merged[pid] = item

        # 2. Cached / synced / custom entries from SQLite
        for entry in self.db.list_catalog_plugins():
            pid = entry.get("id")
            if not pid:
                continue
            source_feed = entry.pop("_source_feed", "cached")
            is_custom = bool(entry.pop("_is_custom", False))
            entry.pop("_cached_at", None)
            if pid in merged:
                base = dict(merged[pid])
                # Only overwrite non-empty fields, preserving bundled official category over generic cache labels
                for k, v in entry.items():
                    if v in (None, "", []):
                        continue
                    if (
                        k == "category"
                        and not is_custom
                        and str(v).strip().lower() in ("community / github", "local / custom", "custom", "other")
                    ):
                        continue
                    base[k] = v
                if is_custom:
                    base["is_custom"] = True
                    base["catalog_source"] = source_feed
                merged[pid] = base
            else:
                item = dict(entry)
                item.setdefault("short_id", _short_id_from_plugin_id(pid))
                item["catalog_source"] = source_feed
                item["is_custom"] = is_custom
                merged[pid] = item

        # 3. Live local repo discovery
        local_repos = scan_local_repos(cfg.repo_scan_dirs)
        for pid, linfo in local_repos.items():
            if pid in merged:
                item = dict(merged[pid])
                item["local_repo_path"] = linfo["local_repo_path"]
                item["local_repo_version"] = linfo["local_repo_version"]
                item["local_repo_commit"] = linfo["local_repo_commit"]
                item["local_repo_branch"] = linfo["local_repo_branch"]
                item["local_repo_remote"] = linfo["local_repo_remote"]
                item["local_logo_path"] = linfo["logo_path"]
                item["has_site"] = linfo["has_site"]
                if linfo["suggested_prompts"]:
                    item["suggested_prompts"] = linfo["suggested_prompts"]
                merged[pid] = item
            else:
                # Unlisted / WIP local Roshi MCP discovered on disk!
                merged[pid] = {
                    "id": pid,
                    "short_id": linfo["short_id"],
                    "display_name": linfo["display_name"],
                    "version": linfo["local_repo_version"] or "0.0.0-local",
                    "category": "Local / Custom",
                    "tagline": (linfo["description"][:110] + "...") if len(linfo["description"]) > 110 else (linfo["description"] or "Local Roshi MCP repository discovered on disk."),
                    "description": linfo["description"] or "Local Roshi MCP repository discovered on this machine.",
                    "repository": linfo["repository"],
                    "git_ssh": linfo["local_repo_remote"],
                    "homepage": linfo["homepage"],
                    "local_hostname": f"roshi.{linfo['short_id'].replace('roshi-', '')}.local",
                    "daemon_port": None,
                    "health_path": "",
                    "uses_local_models": False,
                    "has_daemon": False,
                    "has_hooks": linfo["has_hooks"],
                    "data_dirs": [],
                    "supported_hosts": ["antigravity", "hermes", "codex", "claude_code", "openclaw", "cursor", "vscode", "generic"],
                    "tags": ["local-repo", "roshi-mcp"],
                    "status": "local_wip" if not linfo["has_plugin_json"] else "local",
                    "catalog_source": "local-repo-scan",
                    "is_custom": False,
                    "local_repo_path": linfo["local_repo_path"],
                    "local_repo_version": linfo["local_repo_version"],
                    "local_repo_commit": linfo["local_repo_commit"],
                    "local_repo_branch": linfo["local_repo_branch"],
                    "local_repo_remote": linfo["local_repo_remote"],
                    "local_logo_path": linfo["logo_path"],
                    "has_site": linfo["has_site"],
                    "suggested_prompts": linfo["suggested_prompts"],
                }

        for pid, item in merged.items():
            prof = classify_plugin_profile(item)
            item["install_profile"] = prof
            item["opt_in_required"] = is_opt_in_profile(prof)

        return merged

    def sync_all_feeds(self, include_remote: bool = True, *, force: bool = False) -> dict[str, Any]:
        """Refresh catalog from bundled file, local repos, remote JSON feeds (with ETag), and GitHub owners."""
        results: list[dict[str, Any]] = []
        discovered_count = 0

        # Always refresh bundled
        bundled = load_bundled_catalog(self.bundled_catalog_path)
        for p in bundled:
            self.db.upsert_catalog_plugin(p["id"], p, source_feed="bundled-official", is_custom=False)
        self.db.update_feed_sync_status("bundled-official", "ok")
        results.append({"feed_id": "bundled-official", "kind": "bundled", "status": "ok", "count": len(bundled)})
        discovered_count += len(bundled)

        if include_remote:
            for feed in self.db.list_feeds():
                if not feed.get("enabled") or feed["kind"] == "bundled":
                    continue
                fid = feed["feed_id"]
                kind = feed["kind"]
                target = feed["target"]
                prev_etag = "" if force else str(feed.get("etag") or "")
                prev_lm = "" if force else str(feed.get("last_modified") or "")
                if kind == "remote_json":
                    res = conditional_http_get(
                        target,
                        etag=prev_etag,
                        last_modified=prev_lm,
                        timeout=4.5,
                    )
                    if res["status"] == 304 or res["not_modified"]:
                        self.db.update_feed_sync_status(
                            fid,
                            "not_modified",
                            etag=res.get("etag") or prev_etag,
                            last_modified=res.get("last_modified") or prev_lm,
                        )
                        results.append(
                            {
                                "feed_id": fid,
                                "kind": kind,
                                "target": target,
                                "status": "not_modified",
                                "not_modified": True,
                                "etag": res.get("etag") or prev_etag,
                                "count": 0,
                            }
                        )
                    elif res["status"] == 200:
                        data = res["data"]
                        plugins = data.get("plugins", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                        cnt = 0
                        for p in plugins:
                            if isinstance(p, dict) and p.get("id"):
                                self.db.upsert_catalog_plugin(p["id"], p, source_feed=fid, is_custom=False)
                                cnt += 1
                        self.db.update_feed_sync_status(
                            fid,
                            "ok",
                            etag=res.get("etag") or prev_etag,
                            last_modified=res.get("last_modified") or prev_lm,
                        )
                        results.append(
                            {
                                "feed_id": fid,
                                "kind": kind,
                                "target": target,
                                "status": "ok",
                                "not_modified": False,
                                "etag": res.get("etag") or prev_etag,
                                "count": cnt,
                            }
                        )
                        discovered_count += cnt
                    else:
                        err = str(res.get("error") or f"HTTP {res['status']}")
                        self.db.update_feed_sync_status(fid, "error", err)
                        results.append({"feed_id": fid, "kind": kind, "target": target, "status": "offline_or_error", "error": err})

                elif kind == "github_owner":
                    url = f"https://api.github.com/users/{target}/repos?per_page=100&sort=updated"
                    res = conditional_http_get(
                        url,
                        etag=prev_etag,
                        last_modified=prev_lm,
                        timeout=4.5,
                    )
                    if res["status"] == 304 or res["not_modified"]:
                        self.db.update_feed_sync_status(
                            fid,
                            "not_modified",
                            etag=res.get("etag") or prev_etag,
                            last_modified=res.get("last_modified") or prev_lm,
                        )
                        results.append(
                            {
                                "feed_id": fid,
                                "kind": kind,
                                "target": target,
                                "status": "not_modified",
                                "not_modified": True,
                                "etag": res.get("etag") or prev_etag,
                                "count": 0,
                            }
                        )
                    elif res["status"] == 200:
                        repos = res["data"]
                        cnt = 0
                        if isinstance(repos, list):
                            for r in repos:
                                name = str(r.get("name") or "")
                                topics = r.get("topics") or []
                                if not (name.startswith("roshi-") and name.endswith("-mcp")) and "roshi-mcp" not in topics:
                                    continue
                                entry = {
                                    "id": name,
                                    "short_id": _short_id_from_plugin_id(name),
                                    "display_name": name.replace("-", " ").title(),
                                    "description": str(r.get("description") or ""),
                                    "repository": str(r.get("html_url") or ""),
                                    "git_ssh": str(r.get("ssh_url") or ""),
                                    "homepage": str(r.get("homepage") or ""),
                                    "category": "Community / GitHub",
                                    "tags": list(set(["roshi-mcp", *topics])),
                                    "status": "official" if target.lower() == "riaevangelist" else "community",
                                }
                                self.db.upsert_catalog_plugin(name, entry, source_feed=fid, is_custom=False)
                                cnt += 1
                        self.db.update_feed_sync_status(
                            fid,
                            "ok",
                            etag=res.get("etag") or prev_etag,
                            last_modified=res.get("last_modified") or prev_lm,
                        )
                        results.append(
                            {
                                "feed_id": fid,
                                "kind": kind,
                                "target": target,
                                "status": "ok",
                                "not_modified": False,
                                "etag": res.get("etag") or prev_etag,
                                "count": cnt,
                            }
                        )
                        discovered_count += cnt
                    else:
                        err = str(res.get("error") or f"HTTP {res['status']}")
                        self.db.update_feed_sync_status(fid, "error", err)
                        results.append({"feed_id": fid, "kind": kind, "target": target, "status": "offline_or_error", "error": err})

        cfg = self.config_store.load()
        local_repos = scan_local_repos(cfg.repo_scan_dirs)
        results.append({
            "feed_id": "local-repo-scan",
            "kind": "local_dir",
            "targets": cfg.repo_scan_dirs,
            "status": "ok",
            "count": len(local_repos),
        })

        self.db.log_history(
            plugin_id="*catalog*",
            action="catalog_sync",
            hosts=[],
            status="ok",
            summary=f"Synced {len(results)} source(s); {len(local_repos)} local repo(s) found.",
            details={"results": results},
        )
        return {
            "status": "ok",
            "synced_at": time.time(),
            "local_repos_found": len(local_repos),
            "feed_results": results,
        }

    def register_custom_plugin(self, plugin: dict[str, Any]) -> dict[str, Any]:
        pid = str(plugin.get("id") or "").strip()
        if not pid:
            raise ValueError("Plugin 'id' is required (e.g. 'roshi-my-tool-mcp').")
        entry = {
            "id": pid,
            "short_id": plugin.get("short_id") or _short_id_from_plugin_id(pid),
            "display_name": plugin.get("display_name") or pid.replace("-", " ").title(),
            "version": plugin.get("version") or "0.1.0",
            "category": plugin.get("category") or "Custom",
            "tagline": plugin.get("tagline") or plugin.get("description", "")[:110],
            "description": plugin.get("description") or "Custom Roshi MCP plugin.",
            "repository": plugin.get("repository") or "",
            "git_ssh": plugin.get("git_ssh") or "",
            "homepage": plugin.get("homepage") or "",
            "local_hostname": plugin.get("local_hostname") or f"roshi.{_short_id_from_plugin_id(pid).replace('roshi-', '')}.local",
            "daemon_port": plugin.get("daemon_port"),
            "health_path": plugin.get("health_path") or "/api/v1/health",
            "tags": list(plugin.get("tags") or ["custom", "roshi-mcp"]),
            "status": "custom",
            "supported_hosts": list(
                plugin.get("supported_hosts")
                or ["antigravity", "hermes", "codex", "claude_code", "openclaw", "cursor", "vscode", "generic"]
            ),
        }
        self.db.upsert_catalog_plugin(pid, entry, source_feed="custom-user", is_custom=True)
        return entry
