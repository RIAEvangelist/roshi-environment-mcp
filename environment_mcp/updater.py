"""Lightweight conditional ETag / If-None-Match auto-update checker for Roshi's Environment MCP.

Checks:
  1. Remote catalog JSON feed (`ETag` / `If-None-Match` + `If-Modified-Since`)
  2. Per-plugin GitHub `main` branch head commit (`commits/main`) & latest release (`releases/latest`)
  3. Compares remote commit/version against installed `source_commit` across `registry.db` (and
     optional `plugins.db` / managed tools) cleanly without ever silently restarting active sessions.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Any, Callable

from .catalog import CatalogManager, conditional_http_get
from .config import ConfigStore
from .db import RegistryDB
from .tracker import EnvironmentTracker, commits_match, compare_versions

DEFAULT_GITHUB_API_BASE = os.environ.get("ROSHI_GITHUB_API_BASE", "https://api.github.com").rstrip("/")


def parse_github_owner_repo(repo_url: str) -> tuple[str, str] | None:
    """Extract (owner, repo) from a GitHub HTTPS or SSH repository URL."""
    raw = (repo_url or "").strip()
    if not raw:
        return None
    m = re.match(r"^(?:https?://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", raw)
    if not m:
        return None
    return (m.group(1), m.group(2))


class AutoUpdateChecker:
    """Conditional ETag/If-None-Match updater checking main HEAD + latest release without restarting active sessions."""

    def __init__(
        self,
        config_store: ConfigStore,
        db: RegistryDB,
        catalog: CatalogManager,
        tracker: EnvironmentTracker,
        *,
        github_api_base: str = DEFAULT_GITHUB_API_BASE,
        http_get_fn: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.config_store = config_store
        self.db = db
        self.catalog = catalog
        self.tracker = tracker
        self.github_api_base = github_api_base.rstrip("/")
        self.http_get_fn = http_get_fn or conditional_http_get

    def _github_headers(self) -> dict[str, str]:
        token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
        return {"Authorization": f"Bearer {token}"} if token else {}

    def _check_feed(
        self,
        *,
        plugin_id: str,
        feed_kind: str,
        url: str,
        force: bool = False,
        timeout: float = 4.5,
    ) -> dict[str, Any]:
        prev = self.db.get_update_feed(plugin_id, feed_kind) or {}
        prev_etag = "" if force else str(prev.get("etag") or "")
        prev_lm = "" if force else str(prev.get("last_modified") or "")

        res = self.http_get_fn(
            url,
            etag=prev_etag,
            last_modified=prev_lm,
            extra_headers=self._github_headers(),
            timeout=timeout,
        )
        status = int(res.get("status") or 0)
        not_modified = bool(res.get("not_modified")) or status == 304

        remote_commit = str(prev.get("remote_commit") or "")
        remote_version = str(prev.get("remote_version") or "")
        release_tag = str(prev.get("release_tag") or "")
        release_url = str(prev.get("release_url") or "")
        published_at = str(prev.get("published_at") or "")
        changed = False

        data = res.get("data")
        if status == 200 and not not_modified:
            if feed_kind == "main_head" and isinstance(data, dict):
                new_sha = str(data.get("sha") or ((data.get("object") or {}).get("sha") if isinstance(data.get("object"), dict) else "") or "").strip()
                if new_sha:
                    changed = not commits_match(remote_commit, new_sha)
                    remote_commit = new_sha
            elif feed_kind == "release_latest" and isinstance(data, dict):
                tag = str(data.get("tag_name") or "").strip()
                ver = tag.lstrip("vV").strip()
                new_url = str(data.get("html_url") or "").strip()
                new_pub = str(data.get("published_at") or "").strip()
                if tag:
                    changed = (tag != release_tag) or (ver != remote_version)
                    release_tag = tag
                    remote_version = ver
                    release_url = new_url
                    published_at = new_pub
                    target_commit = str(data.get("target_commitish") or "").strip()
                    if re.fullmatch(r"[0-9a-fA-F]{7,40}", target_commit):
                        remote_commit = target_commit

        self.db.upsert_update_feed(
            plugin_id=plugin_id,
            feed_kind=feed_kind,
            feed_url=url,
            etag=str(res.get("etag") or prev_etag),
            last_modified=str(res.get("last_modified") or prev_lm),
            remote_commit=remote_commit,
            remote_version=remote_version,
            release_tag=release_tag,
            release_url=release_url,
            published_at=published_at,
            last_http_status=status,
            not_modified=not_modified,
            changed=changed,
            last_error="" if status in (200, 304, 404) else str(res.get("error") or f"HTTP {status}"),
        )
        return {
            "feed_kind": feed_kind,
            "url": url,
            "status": status,
            "not_modified": not_modified,
            "changed": changed,
            "etag": str(res.get("etag") or prev_etag),
            "remote_commit": remote_commit,
            "remote_version": remote_version,
            "release_tag": release_tag,
            "release_url": release_url,
            "error": "" if status in (200, 304, 404) else str(res.get("error") or ""),
        }

    def check_updates(
        self,
        *,
        plugin_id: str | None = None,
        include_catalog: bool = True,
        force: bool = False,
        timeout: float = 4.5,
    ) -> dict[str, Any]:
        """Run conditional ETag/If-None-Match check on catalog + installed/managed tools.

        Compares remote `main` commit and release version against installed `source_commit`
        and `installed_version` across `registry.db` / `plugins.db` without silently restarting
        any active daemon or MCP sessions.
        """
        catalog_sync: dict[str, Any] | None = None
        if include_catalog:
            catalog_sync = self.catalog.sync_all_feeds(include_remote=True, force=force)

        snap = self.tracker.get_snapshot(probe_daemons=False, compute_drift=True, force_refresh=True)
        installed_commits = self.db.get_installed_source_commits(
            plugin_id=plugin_id or None,
            extra_plugins_db=self.config_store.plugins_db_path,
        )

        targets: list[dict[str, Any]] = []
        for p in snap["plugins"]:
            if plugin_id:
                if p["id"] == plugin_id or p["short_id"] == plugin_id:
                    targets.append(p)
            elif p["installed"] or p["id"] == "roshi-environment-mcp":
                targets.append(p)

        not_modified_count = 0
        checked_plugins: list[dict[str, Any]] = []
        for p in targets:
            pid = p["id"]
            owner_repo = parse_github_owner_repo(p.get("repository") or "")
            main_res: dict[str, Any] | None = None
            rel_res: dict[str, Any] | None = None
            if owner_repo:
                owner, repo = owner_repo
                main_url = f"{self.github_api_base}/repos/{owner}/{repo}/commits/main"
                rel_url = f"{self.github_api_base}/repos/{owner}/{repo}/releases/latest"
                main_res = self._check_feed(
                    plugin_id=pid,
                    feed_kind="main_head",
                    url=main_url,
                    force=force,
                    timeout=timeout,
                )
                rel_res = self._check_feed(
                    plugin_id=pid,
                    feed_kind="release_latest",
                    url=rel_url,
                    force=force,
                    timeout=timeout,
                )
                if main_res["not_modified"]:
                    not_modified_count += 1
                if rel_res["not_modified"]:
                    not_modified_count += 1

            inst_commit = (
                p.get("installed_commit")
                or installed_commits.get(pid, {}).get("source_commit", "")
                or p.get("local_repo_commit", "")
            )
            remote_commit = (main_res or {}).get("remote_commit", "") or p.get("remote_commit", "")
            remote_rel_ver = (rel_res or {}).get("remote_version", "") or p.get("remote_release_version", "")
            installed_ver = p.get("installed_version", "")
            commit_behind = bool(inst_commit and remote_commit and not commits_match(inst_commit, remote_commit))
            rel_ahead = bool(installed_ver and remote_rel_ver and compare_versions(installed_ver, remote_rel_ver) < 0)

            checked_plugins.append(
                {
                    "id": pid,
                    "installed": bool(p.get("installed")),
                    "installed_version": installed_ver,
                    "latest_version": p.get("latest_version", ""),
                    "installed_commit": inst_commit,
                    "remote_commit": remote_commit,
                    "remote_release_version": remote_rel_ver,
                    "remote_release_tag": (rel_res or {}).get("release_tag", ""),
                    "commit_behind": commit_behind,
                    "release_ahead": rel_ahead,
                    "main_feed": main_res,
                    "release_feed": rel_res,
                }
            )

        # Refresh tracker snapshot so `update_available` & `install_state` reflect newly recorded remote metadata
        self.tracker.invalidate_cache()
        final_snap = self.tracker.get_snapshot(probe_daemons=False, compute_drift=True, force_refresh=True)
        outdated = [
            {
                "id": p["id"],
                "display_name": p["display_name"],
                "installed_version": p["installed_version"],
                "latest_version": p["latest_version"],
                "installed_commit": p.get("installed_commit", ""),
                "remote_commit": p.get("remote_commit", ""),
                "remote_release_tag": p.get("remote_release_tag", ""),
                "remote_release_version": p.get("remote_release_version", ""),
                "install_state": p["install_state"],
                "update_available": p.get("update_available", False),
                "update_reason": p.get("update_reason", ""),
                "files_drifted": p["files_drifted"],
                "installed_hosts": p["installed_hosts"],
            }
            for p in final_snap["plugins"]
            if p["installed"] and p["needs_update"]
        ]

        return {
            "status": "ok",
            "checked_at": time.time(),
            "checked_count": len(checked_plugins),
            "not_modified_count": not_modified_count,
            "updates_available_count": len(outdated),
            "updates_available": outdated,
            "active_sessions_restarted": False,
            "plugins": checked_plugins,
            "catalog_sync": catalog_sync,
        }


class BackgroundUpdateCheckLoop:
    """Lightweight daemon timer running conditional ETag update checks without restarting active sessions."""

    def __init__(
        self,
        updater: AutoUpdateChecker,
        config_store: ConfigStore,
    ) -> None:
        self.updater = updater
        self.config_store = config_store
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if os.environ.get("ROSHI_DISABLE_AUTO_UPDATE_CHECK", "").strip().lower() in ("1", "true", "yes"):
            return
        if os.environ.get("CI", "").strip().lower() in ("1", "true", "yes") or os.environ.get("PYTEST_CURRENT_TEST"):
            return
        cfg = self.config_store.load()
        if not cfg.auto_check_updates:
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="roshi-env-etag-updater", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        # Initial short settle delay so daemon startup stays fast
        if self._stop.wait(15.0):
            return
        while True:
            try:
                cfg = self.config_store.load()
                if cfg.auto_check_updates:
                    self.updater.check_updates(include_catalog=True, force=False, timeout=4.5)
                interval = max(60, int(cfg.update_check_interval_seconds or 1800))
            except Exception:
                interval = 1800
            if self._stop.wait(interval):
                return
