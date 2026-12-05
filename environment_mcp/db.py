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
    last_synced_at REAL,
    last_status TEXT DEFAULT '',
    last_error TEXT DEFAULT '',
    created_at REAL NOT NULL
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

    def update_feed_sync_status(self, feed_id: str, status: str, error: str = "") -> None:
        with self._connect() as conn:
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
