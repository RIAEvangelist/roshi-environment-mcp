"""SQLite WAL state & history tracker for Roshi's Environment MCP."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS registry_feeds (
    feed_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,           -- bundled | remote_json | github_owner | local_dir
    target TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    etag TEXT DEFAULT '',
    last_modified TEXT DEFAULT '',
    last_synced_at REAL,
    last_status TEXT DEFAULT '',
    last_error TEXT DEFAULT '',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS update_feeds (
    plugin_id TEXT NOT NULL,
    feed_kind TEXT NOT NULL,      -- main_head | release_latest | catalog_feed
    feed_url TEXT NOT NULL,
    etag TEXT DEFAULT '',
    last_modified TEXT DEFAULT '',
    remote_commit TEXT DEFAULT '',
    remote_version TEXT DEFAULT '',
    release_tag TEXT DEFAULT '',
    release_url TEXT DEFAULT '',
    published_at TEXT DEFAULT '',
    last_http_status INTEGER DEFAULT 0,
    not_modified INTEGER NOT NULL DEFAULT 0,
    last_checked_at REAL,
    last_changed_at REAL,
    last_error TEXT DEFAULT '',
    PRIMARY KEY (plugin_id, feed_kind)
);

CREATE TABLE IF NOT EXISTS catalog_plugins (
    plugin_id TEXT PRIMARY KEY,
    source_feed TEXT NOT NULL,
    is_custom INTEGER NOT NULL DEFAULT 0,
    data_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS install_records (
    plugin_id TEXT NOT NULL,
    host TEXT NOT NULL,
    installed_version TEXT DEFAULT '',
    install_path TEXT DEFAULT '',
    source_type TEXT DEFAULT '',  -- local_repo | git | custom
    source_ref TEXT DEFAULT '',
    source_commit TEXT DEFAULT '',
    manifest_hash TEXT DEFAULT '',
    installed_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (plugin_id, host)
);

CREATE TABLE IF NOT EXISTS install_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plugin_id TEXT NOT NULL,
    action TEXT NOT NULL,         -- install | reinstall | update | uninstall | sync_hosts | catalog_sync
    hosts_json TEXT NOT NULL DEFAULT '[]',
    version_before TEXT DEFAULT '',
    version_after TEXT DEFAULT '',
    source_ref TEXT DEFAULT '',
    status TEXT NOT NULL,         -- ok | error | dry_run
    summary TEXT DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_history_created ON install_history(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_history_plugin ON install_history(plugin_id, created_at DESC);
"""


class RegistryDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            # Safe additive migrations for existing registry.db instances
            cols = {r[1] for r in conn.execute("PRAGMA table_info(registry_feeds)").fetchall()}
            if "etag" not in cols:
                conn.execute("ALTER TABLE registry_feeds ADD COLUMN etag TEXT DEFAULT ''")
            if "last_modified" not in cols:
                conn.execute("ALTER TABLE registry_feeds ADD COLUMN last_modified TEXT DEFAULT ''")

    # ---- Registry Feeds ----

    def upsert_feed(
        self,
        *,
        feed_id: str,
        name: str,
        kind: str,
        target: str,
        enabled: bool = True,
    ) -> dict[str, Any]:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO registry_feeds (feed_id, name, kind, target, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(feed_id) DO UPDATE SET
                    name = excluded.name,
                    kind = excluded.kind,
                    target = excluded.target,
                    enabled = excluded.enabled
                """,
                (feed_id, name, kind, target, 1 if enabled else 0, now),
            )
            row = conn.execute("SELECT * FROM registry_feeds WHERE feed_id = ?", (feed_id,)).fetchone()
        return dict(row) if row else {}

    def get_feed(self, feed_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM registry_feeds WHERE feed_id = ?", (feed_id,)).fetchone()
        if not row:
            return None
        return {**dict(row), "enabled": bool(row["enabled"])}

    def update_feed_sync_status(
        self,
        feed_id: str,
        status: str,
        error: str = "",
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> None:
        with self._connect() as conn:
            if etag is not None or last_modified is not None:
                conn.execute(
                    """
                    UPDATE registry_feeds
                    SET last_synced_at = ?,
                        last_status = ?,
                        last_error = ?,
                        etag = COALESCE(?, etag),
                        last_modified = COALESCE(?, last_modified)
                    WHERE feed_id = ?
                    """,
                    (time.time(), status, error, etag, last_modified, feed_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE registry_feeds
                    SET last_synced_at = ?, last_status = ?, last_error = ?
                    WHERE feed_id = ?
                    """,
                    (time.time(), status, error, feed_id),
                )

    def remove_feed(self, feed_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM registry_feeds WHERE feed_id = ?", (feed_id,))
            return cur.rowcount > 0

    def list_feeds(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM registry_feeds ORDER BY created_at ASC").fetchall()
        return [
            {
                **dict(r),
                "enabled": bool(r["enabled"]),
            }
            for r in rows
        ]

    # ---- Catalog Plugins ----

    def upsert_catalog_plugin(
        self,
        plugin_id: str,
        data: dict[str, Any],
        *,
        source_feed: str = "bundled",
        is_custom: bool = False,
    ) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO catalog_plugins (plugin_id, source_feed, is_custom, data_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(plugin_id) DO UPDATE SET
                    source_feed = CASE WHEN catalog_plugins.is_custom = 1 AND excluded.is_custom = 0
                                       THEN catalog_plugins.source_feed ELSE excluded.source_feed END,
                    is_custom = MAX(catalog_plugins.is_custom, excluded.is_custom),
                    data_json = excluded.data_json,
                    updated_at = excluded.updated_at
                """,
                (plugin_id, source_feed, 1 if is_custom else 0, json.dumps(data), now),
            )

    def list_catalog_plugins(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM catalog_plugins ORDER BY plugin_id ASC").fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                data = json.loads(r["data_json"])
            except Exception:
                continue
            data["_source_feed"] = r["source_feed"]
            data["_is_custom"] = bool(r["is_custom"])
            data["_cached_at"] = r["updated_at"]
            out.append(data)
        return out

    def remove_custom_plugin(self, plugin_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM catalog_plugins WHERE plugin_id = ? AND is_custom = 1",
                (plugin_id,),
            )
            return cur.rowcount > 0

    # ---- Install Records ----

    def upsert_install_record(
        self,
        *,
        plugin_id: str,
        host: str,
        installed_version: str,
        install_path: str,
        source_type: str,
        source_ref: str,
        source_commit: str = "",
        manifest_hash: str = "",
    ) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO install_records
                    (plugin_id, host, installed_version, install_path, source_type, source_ref, source_commit, manifest_hash, installed_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(plugin_id, host) DO UPDATE SET
                    installed_version = excluded.installed_version,
                    install_path = excluded.install_path,
                    source_type = excluded.source_type,
                    source_ref = excluded.source_ref,
                    source_commit = excluded.source_commit,
                    manifest_hash = excluded.manifest_hash,
                    updated_at = excluded.updated_at
                """,
                (
                    plugin_id,
                    host,
                    installed_version,
                    install_path,
                    source_type,
                    source_ref,
                    source_commit,
                    manifest_hash,
                    now,
                    now,
                ),
            )

    def delete_install_record(self, plugin_id: str, host: str | None = None) -> None:
        with self._connect() as conn:
            if host:
                conn.execute(
                    "DELETE FROM install_records WHERE plugin_id = ? AND host = ?",
                    (plugin_id, host),
                )
            else:
                conn.execute("DELETE FROM install_records WHERE plugin_id = ?", (plugin_id,))

    def get_install_records(self, plugin_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if plugin_id:
                rows = conn.execute(
                    "SELECT * FROM install_records WHERE plugin_id = ? ORDER BY host ASC",
                    (plugin_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM install_records ORDER BY plugin_id ASC, host ASC"
                ).fetchall()
        return [dict(r) for r in rows]

    def get_installed_source_commits(
        self,
        plugin_id: str | None = None,
        extra_plugins_db: Path | None = None,
    ) -> dict[str, dict[str, str]]:
        """Return installed source_commit & installed_version keyed by plugin_id across registry.db and optional plugins.db."""
        out: dict[str, dict[str, str]] = {}
        for rec in self.get_install_records(plugin_id=plugin_id):
            pid = str(rec.get("plugin_id") or "")
            if not pid:
                continue
            cur = out.setdefault(pid, {"source_commit": "", "installed_version": ""})
            if not cur["source_commit"] and rec.get("source_commit"):
                cur["source_commit"] = str(rec["source_commit"])
            if not cur["installed_version"] and rec.get("installed_version"):
                cur["installed_version"] = str(rec["installed_version"])

        plugins_db = extra_plugins_db or (self.db_path.parent / "plugins.db")
        if plugins_db and plugins_db.exists() and plugins_db.resolve() != self.db_path.resolve():
            try:
                pconn = sqlite3.connect(f"file:{plugins_db}?mode=ro", uri=True, timeout=3.0)
                pconn.row_factory = sqlite3.Row
                try:
                    tables = {
                        r[0]
                        for r in pconn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    }
                    for tbl in ("install_records", "plugins"):
                        if tbl not in tables:
                            continue
                        cols = {r[1] for r in pconn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                        id_col = "plugin_id" if "plugin_id" in cols else ("id" if "id" in cols else "")
                        if not id_col:
                            continue
                        rows = (
                            pconn.execute(f"SELECT * FROM {tbl} WHERE {id_col} = ?", (plugin_id,)).fetchall()
                            if plugin_id
                            else pconn.execute(f"SELECT * FROM {tbl}").fetchall()
                        )
                        for r in rows:
                            rd = dict(r)
                            pid = str(rd.get(id_col) or "")
                            if not pid:
                                continue
                            cur = out.setdefault(pid, {"source_commit": "", "installed_version": ""})
                            sc = str(rd.get("source_commit") or "").strip()
                            iv = str(rd.get("installed_version") or rd.get("version") or "").strip()
                            if not cur["source_commit"] and sc:
                                cur["source_commit"] = sc
                            if not cur["installed_version"] and iv:
                                cur["installed_version"] = iv
                finally:
                    pconn.close()
            except Exception:
                pass
        return out

    # ---- Conditional ETag Update Feeds ----

    def upsert_update_feed(
        self,
        *,
        plugin_id: str,
        feed_kind: str,
        feed_url: str,
        etag: str = "",
        last_modified: str = "",
        remote_commit: str = "",
        remote_version: str = "",
        release_tag: str = "",
        release_url: str = "",
        published_at: str = "",
        last_http_status: int = 0,
        not_modified: bool = False,
        changed: bool = False,
        last_error: str = "",
    ) -> dict[str, Any]:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO update_feeds (
                    plugin_id, feed_kind, feed_url, etag, last_modified,
                    remote_commit, remote_version, release_tag, release_url, published_at,
                    last_http_status, not_modified, last_checked_at, last_changed_at, last_error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(plugin_id, feed_kind) DO UPDATE SET
                    feed_url = excluded.feed_url,
                    etag = CASE WHEN excluded.etag != '' THEN excluded.etag ELSE update_feeds.etag END,
                    last_modified = CASE WHEN excluded.last_modified != '' THEN excluded.last_modified ELSE update_feeds.last_modified END,
                    remote_commit = CASE WHEN excluded.remote_commit != '' THEN excluded.remote_commit ELSE update_feeds.remote_commit END,
                    remote_version = CASE WHEN excluded.remote_version != '' THEN excluded.remote_version ELSE update_feeds.remote_version END,
                    release_tag = CASE WHEN excluded.release_tag != '' THEN excluded.release_tag ELSE update_feeds.release_tag END,
                    release_url = CASE WHEN excluded.release_url != '' THEN excluded.release_url ELSE update_feeds.release_url END,
                    published_at = CASE WHEN excluded.published_at != '' THEN excluded.published_at ELSE update_feeds.published_at END,
                    last_http_status = excluded.last_http_status,
                    not_modified = excluded.not_modified,
                    last_checked_at = excluded.last_checked_at,
                    last_changed_at = CASE WHEN ? = 1 THEN excluded.last_checked_at ELSE update_feeds.last_changed_at END,
                    last_error = excluded.last_error
                """,
                (
                    plugin_id,
                    feed_kind,
                    feed_url,
                    etag,
                    last_modified,
                    remote_commit,
                    remote_version,
                    release_tag,
                    release_url,
                    published_at,
                    int(last_http_status),
                    1 if not_modified else 0,
                    now,
                    now if changed else None,
                    last_error,
                ),
                # Note: extra param for CASE WHEN ? = 1
            ) if False else None
            # Execute cleanly with exact parameter count
            conn.execute(
                """
                INSERT INTO update_feeds (
                    plugin_id, feed_kind, feed_url, etag, last_modified,
                    remote_commit, remote_version, release_tag, release_url, published_at,
                    last_http_status, not_modified, last_checked_at, last_changed_at, last_error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(plugin_id, feed_kind) DO UPDATE SET
                    feed_url = excluded.feed_url,
                    etag = CASE WHEN excluded.etag != '' THEN excluded.etag ELSE update_feeds.etag END,
                    last_modified = CASE WHEN excluded.last_modified != '' THEN excluded.last_modified ELSE update_feeds.last_modified END,
                    remote_commit = CASE WHEN excluded.remote_commit != '' THEN excluded.remote_commit ELSE update_feeds.remote_commit END,
                    remote_version = CASE WHEN excluded.remote_version != '' THEN excluded.remote_version ELSE update_feeds.remote_version END,
                    release_tag = CASE WHEN excluded.release_tag != '' THEN excluded.release_tag ELSE update_feeds.release_tag END,
                    release_url = CASE WHEN excluded.release_url != '' THEN excluded.release_url ELSE update_feeds.release_url END,
                    published_at = CASE WHEN excluded.published_at != '' THEN excluded.published_at ELSE update_feeds.published_at END,
                    last_http_status = excluded.last_http_status,
                    not_modified = excluded.not_modified,
                    last_checked_at = excluded.last_checked_at,
                    last_changed_at = CASE WHEN excluded.last_changed_at IS NOT NULL THEN excluded.last_changed_at ELSE update_feeds.last_changed_at END,
                    last_error = excluded.last_error
                """,
                (
                    plugin_id,
                    feed_kind,
                    feed_url,
                    etag,
                    last_modified,
                    remote_commit,
                    remote_version,
                    release_tag,
                    release_url,
                    published_at,
                    int(last_http_status),
                    1 if not_modified else 0,
                    now,
                    now if changed else None,
                    last_error,
                ),
            )
            row = conn.execute(
                "SELECT * FROM update_feeds WHERE plugin_id = ? AND feed_kind = ?",
                (plugin_id, feed_kind),
            ).fetchone()
        return {**dict(row), "not_modified": bool(row["not_modified"])} if row else {}

    def get_update_feed(self, plugin_id: str, feed_kind: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM update_feeds WHERE plugin_id = ? AND feed_kind = ?",
                (plugin_id, feed_kind),
            ).fetchone()
        if not row:
            return None
        return {**dict(row), "not_modified": bool(row["not_modified"])}

    def list_update_feeds(self, plugin_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if plugin_id:
                rows = conn.execute(
                    "SELECT * FROM update_feeds WHERE plugin_id = ? ORDER BY feed_kind ASC",
                    (plugin_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM update_feeds ORDER BY plugin_id ASC, feed_kind ASC"
                ).fetchall()
        return [{**dict(r), "not_modified": bool(r["not_modified"])} for r in rows]

    # ---- Install History ----

    def log_history(
        self,
        *,
        plugin_id: str,
        action: str,
        hosts: list[str],
        version_before: str = "",
        version_after: str = "",
        source_ref: str = "",
        status: str = "ok",
        summary: str = "",
        details: dict[str, Any] | None = None,
    ) -> int:
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO install_history
                    (plugin_id, action, hosts_json, version_before, version_after, source_ref, status, summary, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plugin_id,
                    action,
                    json.dumps(list(hosts)),
                    version_before,
                    version_after,
                    source_ref,
                    status,
                    summary,
                    json.dumps(details or {}),
                    now,
                ),
            )
            return int(cur.lastrowid or 0)

    def get_history(self, plugin_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 500))
        with self._connect() as conn:
            if plugin_id:
                rows = conn.execute(
                    "SELECT * FROM install_history WHERE plugin_id = ? ORDER BY created_at DESC LIMIT ?",
                    (plugin_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM install_history ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["hosts"] = json.loads(item.pop("hosts_json", "[]"))
            except Exception:
                item["hosts"] = []
            try:
                item["details"] = json.loads(item.pop("details_json", "{}"))
            except Exception:
                item["details"] = {}
            out.append(item)
        return out
