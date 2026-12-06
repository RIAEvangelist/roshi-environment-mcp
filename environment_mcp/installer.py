"""Safe cross-platform install, reinstall, update, and uninstall engine for Roshi MCPs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path
from typing import Any

from .catalog import CatalogManager
from .config import ConfigStore
from .db import RegistryDB
from .hosts import (
    SUPPORTED_HOSTS,
    get_host_paths,
    register_in_codex,
    register_in_hermes,
    register_in_json_host,
    unregister_from_codex,
    unregister_from_hermes,
    unregister_from_json_host,
)
from .roshi_ecosystem import publish_agent_board_event
from .tracker import EnvironmentTracker, compute_plugin_manifest_hash

SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "dist",
    "build",
    "site",
    "tests",
}

SKIP_SUFFIXES = (".pyc", ".pyo", ".egg-info", ".log")


def _should_copy_entry(name: str) -> bool:
    if name in SKIP_DIR_NAMES:
        return False
    if any(name.endswith(sfx) for sfx in SKIP_SUFFIXES):
        return False
    return True


def _copy_plugin_tree(src: Path, dst: Path) -> list[str]:
    """Copy a Roshi MCP plugin cleanly into dst, preserving plugin runtime files and skipping dev artifacts."""
    dst.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []

    # Remove stale runtime items before copying fresh ones (never touch unknown user files outside plugin)
    for item in sorted(src.iterdir()):
        if not _should_copy_entry(item.name):
            continue
        target = dst / item.name
        if target.exists():
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        if item.is_dir():
            shutil.copytree(
                item,
                target,
                ignore=shutil.ignore_patterns(
                    "__pycache__",
                    "*.pyc",
                    "*.pyo",
                    ".pytest_cache",
                    ".git",
                    ".venv",
                    "venv",
                ),
            )
        else:
            shutil.copy2(item, target)
        copied.append(item.name)

    return copied


def _read_plugin_version(plugin_dir: Path) -> str:
    pjson = plugin_dir / "plugin.json"
    if pjson.exists():
        try:
            data = json.loads(pjson.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("version"):
                return str(data["version"])
        except Exception:
            pass
    return ""


def _read_git_commit(repo_dir: Path) -> str:
    if not (repo_dir / ".git").exists():
        return ""
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def _warm_or_rebuild_venv(
    plugin_id: str,
    plugin_dir: Path,
    *,
    rebuild: bool = False,
    home_dir: Path | None = None,
) -> dict[str, Any]:
    home = (home_dir or Path.home()).resolve()
    venv_dir = home / ".cache" / plugin_id / "venv"
    py = venv_dir / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")

    if rebuild and venv_dir.exists():
        shutil.rmtree(venv_dir, ignore_errors=True)

    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    if not py.exists():
        venv.create(venv_dir, with_pip=True)

    # Determine requirements from pyproject.toml or default to mcp>=2.0.0
    reqs = ["mcp>=2.0.0"]
    pyproject = plugin_dir / "pyproject.toml"
    if pyproject.exists():
        text = pyproject.read_text(encoding="utf-8", errors="replace")
        # Light parse of dependencies array
        import re

        m = re.search(r"dependencies\s*=\s*\[(.*?)\]", text, flags=re.DOTALL)
        if m:
            found = re.findall(r'["\']([^"\']+)["\']', m.group(1))
            if found:
                reqs = found

    proc = subprocess.run(
        [str(py), "-m", "pip", "install", "--quiet", *reqs],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        return {
            "status": "error",
            "venv_dir": str(venv_dir),
            "requirements": reqs,
            "stderr": proc.stderr[-1000:],
        }
    (venv_dir / ".deps_ready_v1").write_text("ok\n", encoding="utf-8")
    return {
        "status": "ok",
        "venv_dir": str(venv_dir),
        "requirements": reqs,
        "rebuilt": rebuild,
    }


class PluginInstaller:
    def __init__(
        self,
        config_store: ConfigStore,
        db: RegistryDB,
        catalog: CatalogManager,
        tracker: EnvironmentTracker,
        *,
        home_dir: Path | None = None,
        antigravity_plugins_dir: Path | None = None,
    ) -> None:
        self.config_store = config_store
        self.db = db
        self.catalog = catalog
        self.tracker = tracker
        self.home_dir = home_dir
        self.antigravity_plugins_dir = antigravity_plugins_dir

    def _normalize_hosts(self, hosts: list[str] | None) -> list[str]:
        if not hosts:
            cfg = self.config_store.load()
            hosts = list(cfg.default_install_hosts or ["antigravity"])
        out: list[str] = []
        for h in hosts:
            h_clean = h.strip().lower().replace("-", "_")
            if h_clean == "claude":
                h_clean = "claude_code"
            if h_clean == "all":
                host_paths = get_host_paths(
                    home_dir=self.home_dir,
                    antigravity_plugins_dir=self.antigravity_plugins_dir,
                )
                return [k for k, v in host_paths.items() if v["detected"]] or ["antigravity"]
            if h_clean not in SUPPORTED_HOSTS:
                raise ValueError(f"Unsupported host '{h}'. Supported: {', '.join(SUPPORTED_HOSTS)}")
            if h_clean not in out:
                out.append(h_clean)
        return out

    def _resolve_source(
        self,
        plugin: dict[str, Any],
        *,
        source_override: str = "",
        pull_remote: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Resolve local source directory (from override, discovered local repo, or git clone/pull)."""
        pid = plugin["id"]
        if source_override:
            p = Path(source_override).expanduser().resolve()
            if p.exists() and p.is_dir():
                return {
                    "source_type": "custom_path",
                    "source_dir": p,
                    "source_ref": str(p),
                    "commit": _read_git_commit(p),
                }
            raise FileNotFoundError(f"source_override path does not exist: {p}")

        local_repo = plugin.get("local_repo_path", "")
        if local_repo and Path(local_repo).is_dir():
            p = Path(local_repo).resolve()
            pulled = False
            pull_note = ""
            if pull_remote and (p / ".git").exists() and not dry_run:
                res = subprocess.run(
                    ["git", "-C", str(p), "pull", "--ff-only"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                pulled = res.returncode == 0
                pull_note = (res.stdout or res.stderr).strip()[:300]
            return {
                "source_type": "local_repo",
                "source_dir": p,
                "source_ref": str(p),
                "commit": _read_git_commit(p),
                "pulled": pulled,
                "pull_note": pull_note,
            }

        # Fall back to git clone / pull into ~/.roshi-environment-mcp/sources/<id>
        repo_urls = [u for u in (plugin.get("repository"), plugin.get("git_ssh")) if u]
        if not repo_urls:
            raise FileNotFoundError(
                f"No local repository or remote Git URL found for '{pid}'. "
                "Provide source_override or register a repository URL in the catalog."
            )

        self.config_store.ensure_dirs()
        clone_dir = self.config_store.sources_dir / pid
        if dry_run:
            return {
                "source_type": "git",
                "source_dir": clone_dir,
                "source_ref": repo_urls[0],
                "commit": _read_git_commit(clone_dir) if clone_dir.exists() else "",
                "would_clone": not clone_dir.exists(),
            }

        if clone_dir.exists() and (clone_dir / ".git").exists():
            res = subprocess.run(
                ["git", "-C", str(clone_dir), "pull", "--ff-only"],
                capture_output=True,
                text=True,
                timeout=60,
            )
            return {
                "source_type": "git",
                "source_dir": clone_dir,
                "source_ref": repo_urls[0],
                "commit": _read_git_commit(clone_dir),
                "pulled": res.returncode == 0,
                "pull_note": (res.stdout or res.stderr).strip()[:300],
            }

        last_err = ""
        for url in repo_urls:
            clone_url = url if (url.endswith(".git") or url.startswith("git@")) else f"{url}.git"
            if clone_dir.exists():
                shutil.rmtree(clone_dir, ignore_errors=True)
            res = subprocess.run(
                ["git", "clone", "--depth", "1", clone_url, str(clone_dir)],
                capture_output=True,
                text=True,
                timeout=90,
            )
            if res.returncode == 0 and clone_dir.exists():
                return {
                    "source_type": "git",
                    "source_dir": clone_dir,
                    "source_ref": clone_url,
                    "commit": _read_git_commit(clone_dir),
                    "cloned": True,
                }
            last_err = (res.stderr or res.stdout).strip()[:400]

        raise RuntimeError(f"Failed to clone '{pid}' from {repo_urls}: {last_err}")

    def _register_on_non_antigravity_host(
        self,
        host_id: str,
        plugin_id: str,
        short_id: str,
        bootstrap_path: Path,
        host_paths: dict[str, dict[str, Any]],
        dry_run: bool,
    ) -> dict[str, Any]:
        h = host_paths[host_id]
        cfg_file: Path = h["config_file"]
        backups_dir = self.config_store.backups_dir
        if host_id == "codex":
            return register_in_codex(
                short_id=short_id,
                plugin_id=plugin_id,
                bootstrap_path=bootstrap_path,
                config_file=cfg_file,
                backups_dir=backups_dir,
                dry_run=dry_run,
            )
        if host_id == "hermes":
            return register_in_hermes(
                short_id=short_id,
                plugin_id=plugin_id,
                bootstrap_path=bootstrap_path,
                config_file=cfg_file,
                backups_dir=backups_dir,
                dry_run=dry_run,
            )
        root_key = "servers" if host_id == "vscode" else "mcpServers"
        return register_in_json_host(
            host_id=host_id,
            root_key=root_key,
            short_id=short_id,
            plugin_id=plugin_id,
            bootstrap_path=bootstrap_path,
            config_file=cfg_file,
            backups_dir=backups_dir,
            dry_run=dry_run,
        )

    def _unregister_from_non_antigravity_host(
        self,
        host_id: str,
        plugin_id: str,
        short_id: str,
        host_paths: dict[str, dict[str, Any]],
        dry_run: bool,
    ) -> dict[str, Any]:
        h = host_paths[host_id]
        cfg_file: Path = h["config_file"]
        backups_dir = self.config_store.backups_dir
        if host_id == "codex":
            return unregister_from_codex(
                short_id=short_id,
                plugin_id=plugin_id,
                config_file=cfg_file,
                backups_dir=backups_dir,
                dry_run=dry_run,
            )
        if host_id == "hermes":
            return unregister_from_hermes(
                short_id=short_id,
                plugin_id=plugin_id,
                config_file=cfg_file,
                backups_dir=backups_dir,
                dry_run=dry_run,
            )
        root_key = "servers" if host_id == "vscode" else "mcpServers"
        return unregister_from_json_host(
            host_id=host_id,
            root_key=root_key,
            short_id=short_id,
            plugin_id=plugin_id,
            config_file=cfg_file,
            backups_dir=backups_dir,
            dry_run=dry_run,
        )

    def install_plugin(
        self,
        plugin_id: str,
        *,
        hosts: list[str] | None = None,
        source_override: str = "",
        warm_venv: bool = False,
        rebuild_venv: bool = False,
        pull_remote: bool = False,
        dry_run: bool = False,
        action_label: str = "install",
    ) -> dict[str, Any]:
        """Install or reinstall a Roshi MCP into one or more AI hosts."""
        plugin = self.tracker.get_plugin(plugin_id, probe_daemons=False)
        if not plugin:
            raise ValueError(f"Plugin '{plugin_id}' was not found in the Roshi catalog or local repositories.")

        pid = plugin["id"]
        short_id = plugin["short_id"]
        target_hosts = self._normalize_hosts(hosts)
        host_paths = get_host_paths(
            home_dir=self.home_dir,
            antigravity_plugins_dir=self.antigravity_plugins_dir,
        )
        ag_target_dir: Path = host_paths["antigravity"]["plugins_dir"] / pid
        version_before = plugin.get("installed_version", "")

        source = self._resolve_source(
            plugin,
            source_override=source_override,
            pull_remote=pull_remote,
            dry_run=dry_run,
        )
        source_dir: Path = source["source_dir"]

        # Choose the bootstrap_mcp.py location for non-Antigravity hosts:
        # If installing to Antigravity (or already installed there), point to the installed plugin dir;
        # otherwise point to the resolved source dir.
        needs_plugin_copy = "antigravity" in target_hosts or ag_target_dir.exists()
        runtime_dir = ag_target_dir if needs_plugin_copy else source_dir
        bootstrap_path = runtime_dir / "bootstrap_mcp.py"
        if not bootstrap_path.exists() and (source_dir / "bootstrap_mcp.py").exists():
            bootstrap_path = runtime_dir / "bootstrap_mcp.py"

        if dry_run:
            host_previews: list[dict[str, Any]] = []
            if "antigravity" in target_hosts:
                host_previews.append(
                    {
                        "host": "antigravity",
                        "action": action_label,
                        "dry_run": True,
                        "target_dir": str(ag_target_dir),
                        "source_dir": str(source_dir),
                        "note": "Copies plugin bundle to Antigravity plugins dir; never modifies ~/.gemini/config/config.json.",
                    }
                )
            for h in target_hosts:
                if h != "antigravity":
                    host_previews.append(
                        self._register_on_non_antigravity_host(
                            h, pid, short_id, bootstrap_path, host_paths, dry_run=True
                        )
                    )
            self.db.log_history(
                plugin_id=pid,
                action=action_label,
                hosts=target_hosts,
                version_before=version_before,
                version_after=plugin.get("latest_version", ""),
                source_ref=source["source_ref"],
                status="dry_run",
                summary=f"Dry-run {action_label} for {pid} -> {', '.join(target_hosts)}",
                details={"host_previews": host_previews},
            )
            return {
                "status": "dry_run",
                "action": action_label,
                "plugin_id": pid,
                "hosts": target_hosts,
                "source": {k: str(v) if isinstance(v, Path) else v for k, v in source.items()},
                "warm_venv": warm_venv or rebuild_venv,
                "rebuild_venv": rebuild_venv,
                "host_results": host_previews,
            }

        copied_items: list[str] = []
        host_results: list[dict[str, Any]] = []

        if needs_plugin_copy:
            copied_items = _copy_plugin_tree(source_dir, ag_target_dir)
            if "antigravity" in target_hosts:
                host_results.append(
                    {
                        "host": "antigravity",
                        "action": action_label,
                        "status": "ok",
                        "install_path": str(ag_target_dir),
                        "copied_items": copied_items,
                        "antigravity_link": f"customization://{pid}",
                    }
                )

        # Register in other requested hosts
        final_bootstrap = (ag_target_dir / "bootstrap_mcp.py") if (ag_target_dir / "bootstrap_mcp.py").exists() else (source_dir / "bootstrap_mcp.py")
        for h in target_hosts:
            if h == "antigravity":
                continue
            res = self._register_on_non_antigravity_host(
                h, pid, short_id, final_bootstrap, host_paths, dry_run=False
            )
            host_results.append(res)

        venv_result: dict[str, Any] | None = None
        if warm_venv or rebuild_venv:
            venv_result = _warm_or_rebuild_venv(
                pid,
                runtime_dir if runtime_dir.exists() else source_dir,
                rebuild=rebuild_venv,
                home_dir=self.home_dir,
            )

        version_after = _read_plugin_version(runtime_dir) or _read_plugin_version(source_dir) or plugin.get("latest_version", "")
        manifest_hash = compute_plugin_manifest_hash(runtime_dir if runtime_dir.exists() else source_dir)

        for h in target_hosts:
            self.db.upsert_install_record(
                plugin_id=pid,
                host=h,
                installed_version=version_after,
                install_path=str(ag_target_dir) if h == "antigravity" else str(host_paths[h]["config_file"]),
                source_type=source["source_type"],
                source_ref=source["source_ref"],
                source_commit=source.get("commit", ""),
                manifest_hash=manifest_hash,
            )

        summary = f"{action_label.capitalize()}ed {pid} v{version_after or '?'} on {', '.join(target_hosts)}"
        self.tracker.invalidate_cache()
        self.db.log_history(
            plugin_id=pid,
            action=action_label,
            hosts=target_hosts,
            version_before=version_before,
            version_after=version_after,
            source_ref=source["source_ref"],
            status="ok",
            summary=summary,
            details={"host_results": host_results, "venv": venv_result},
        )

        cfg = self.config_store.load()
        branded_launcher = ""
        boot_autostart_sync: dict[str, Any] | None = None
        if not self.home_dir:
            # Stamp branded per-MCP launcher (custom Task Manager icon + name / POSIX symlink)
            try:
                from .process_identity import ensure_branded_launcher
                from .roshi_ecosystem import CORE_BOOT_QUARTET, ensure_core_boot_quartet_autostart

                venv_dir = Path.home() / ".cache" / pid / "venv"
                if venv_dir.exists():
                    logo_png = (runtime_dir / "assets" / "logo.png") if (runtime_dir / "assets" / "logo.png").exists() else None
                    exe, _ = ensure_branded_launcher(
                        plugin_id=pid,
                        display_name=plugin.get("display_name") or pid,
                        venv_dir=venv_dir,
                        logo_png_path=logo_png,
                        version=version_after or "0.1.0",
                    )
                    branded_launcher = str(exe)
                if pid in {s["server_id"] for s in CORE_BOOT_QUARTET} or pid == "roshi-server-manager-mcp":
                    boot_autostart_sync = ensure_core_boot_quartet_autostart()
            except Exception:
                pass

        if cfg.announce_to_agent_board and not self.home_dir:
            publish_agent_board_event(
                subject=f"Roshi Environment: {summary}",
                body=f"Plugin `{pid}` ({version_before or 'none'} -> {version_after or 'latest'}) was {action_label}ed for hosts: {', '.join(target_hosts)}.",
                topic=f"environment.{action_label}",
            )

        return {
            "status": "ok",
            "action": action_label,
            "plugin_id": pid,
            "version_before": version_before,
            "version_after": version_after,
            "manifest_hash": manifest_hash,
            "hosts": target_hosts,
            "source": {k: str(v) if isinstance(v, Path) else v for k, v in source.items()},
            "host_results": host_results,
            "venv": venv_result,
            "branded_launcher": branded_launcher,
            "boot_autostart_sync": boot_autostart_sync,
            "summary": summary,
        }

    def reinstall_plugin(
        self,
        plugin_id: str,
        *,
        hosts: list[str] | None = None,
        source_override: str = "",
        rebuild_venv: bool = False,
        pull_remote: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        plugin = self.tracker.get_plugin(plugin_id, probe_daemons=False)
        if not plugin:
            raise ValueError(f"Plugin '{plugin_id}' not found.")
        effective_hosts = hosts or plugin.get("installed_hosts") or None
        return self.install_plugin(
            plugin["id"],
            hosts=effective_hosts,
            source_override=source_override,
            warm_venv=rebuild_venv,
            rebuild_venv=rebuild_venv,
            pull_remote=pull_remote,
            dry_run=dry_run,
            action_label="reinstall",
        )

    def uninstall_plugin(
        self,
        plugin_id: str,
        *,
        hosts: list[str] | None = None,
        purge_venv: bool = False,
        allow_self_uninstall: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Safely uninstall a Roshi MCP from selected host(s), always preserving user data vaults."""
        plugin = self.tracker.get_plugin(plugin_id, probe_daemons=False)
        if not plugin:
            raise ValueError(f"Plugin '{plugin_id}' not found.")

        pid = plugin["id"]
        short_id = plugin["short_id"]
        if pid == "roshi-environment-mcp" and not allow_self_uninstall:
            return {
                "status": "blocked",
                "plugin_id": pid,
                "reason": (
                    "Self-uninstall of roshi-environment-mcp is protected while running. "
                    "Pass allow_self_uninstall=True or uninstall via CLI if you really intend to remove the manager itself."
                ),
            }

        target_hosts = (
            self._normalize_hosts(hosts)
            if hosts
            else (list(plugin.get("installed_hosts") or []) or ["antigravity"])
        )
        host_paths = get_host_paths(
            home_dir=self.home_dir,
            antigravity_plugins_dir=self.antigravity_plugins_dir,
        )
        ag_target_dir: Path = host_paths["antigravity"]["plugins_dir"] / pid
        home = (self.home_dir or Path.home()).resolve()
        venv_cache_dir = home / ".cache" / pid
        version_before = plugin.get("installed_version", "")

        host_results: list[dict[str, Any]] = []
        if "antigravity" in target_hosts:
            if dry_run:
                host_results.append(
                    {
                        "host": "antigravity",
                        "action": "uninstall",
                        "dry_run": True,
                        "would_remove_dir": str(ag_target_dir),
                        "exists": ag_target_dir.exists(),
                        "preserved_data_dirs": plugin.get("data_dirs", []),
                    }
                )
            else:
                if ag_target_dir.exists():
                    shutil.rmtree(ag_target_dir)
                    host_results.append(
                        {
                            "host": "antigravity",
                            "action": "uninstall",
                            "status": "ok",
                            "removed_dir": str(ag_target_dir),
                        }
                    )
                else:
                    host_results.append(
                        {
                            "host": "antigravity",
                            "action": "uninstall",
                            "status": "not_present",
                            "removed_dir": str(ag_target_dir),
                        }
                    )

        for h in target_hosts:
            if h == "antigravity":
                continue
            host_results.append(
                self._unregister_from_non_antigravity_host(h, pid, short_id, host_paths, dry_run=dry_run)
            )

        venv_removed = False
        if purge_venv:
            if not dry_run and venv_cache_dir.exists():
                shutil.rmtree(venv_cache_dir, ignore_errors=True)
                venv_removed = True

        if dry_run:
            self.db.log_history(
                plugin_id=pid,
                action="uninstall",
                hosts=target_hosts,
                version_before=version_before,
                status="dry_run",
                summary=f"Dry-run uninstall of {pid} from {', '.join(target_hosts)}",
                details={"host_results": host_results, "purge_venv": purge_venv},
            )
            return {
                "status": "dry_run",
                "action": "uninstall",
                "plugin_id": pid,
                "hosts": target_hosts,
                "host_results": host_results,
                "would_purge_venv": purge_venv and venv_cache_dir.exists(),
                "preserved_data_dirs": plugin.get("data_dirs", []),
            }

        for h in target_hosts:
            self.db.delete_install_record(pid, host=h)

        summary = f"Uninstalled {pid} from {', '.join(target_hosts)} (user data preserved)"
        self.tracker.invalidate_cache()
        self.db.log_history(
            plugin_id=pid,
            action="uninstall",
            hosts=target_hosts,
            version_before=version_before,
            status="ok",
            summary=summary,
            details={"host_results": host_results, "venv_removed": venv_removed},
        )

        cfg = self.config_store.load()
        if cfg.announce_to_agent_board and not self.home_dir:
            publish_agent_board_event(
                subject=f"Roshi Environment: {summary}",
                body=f"Plugin `{pid}` was uninstalled from hosts: {', '.join(target_hosts)}. User data vaults were preserved.",
                topic="environment.uninstall",
            )

        return {
            "status": "ok",
            "action": "uninstall",
            "plugin_id": pid,
            "version_before": version_before,
            "hosts": target_hosts,
            "host_results": host_results,
            "venv_removed": venv_removed,
            "preserved_data_dirs": plugin.get("data_dirs", []),
            "summary": summary,
        }

    def update_plugins(
        self,
        *,
        plugin_id: str | None = None,
        update_all: bool = False,
        pull_remote: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Update one specific installed plugin or all outdated/drifted Roshi MCPs."""
        snap = self.tracker.get_snapshot(probe_daemons=False, compute_drift=True)
        targets: list[dict[str, Any]] = []
        if plugin_id:
            match = next(
                (p for p in snap["plugins"] if p["id"] == plugin_id or p["short_id"] == plugin_id),
                None,
            )
            if not match:
                raise ValueError(f"Plugin '{plugin_id}' not found.")
            targets = [match]
        elif update_all:
            targets = [p for p in snap["plugins"] if p["installed"] and p["needs_update"]]
        else:
            # Return check-only report
            outdated = [
                {
                    "id": p["id"],
                    "installed_version": p["installed_version"],
                    "latest_version": p["latest_version"],
                    "install_state": p["install_state"],
                    "files_drifted": p["files_drifted"],
                    "installed_hosts": p["installed_hosts"],
                }
                for p in snap["plugins"]
                if p["installed"] and p["needs_update"]
            ]
            return {
                "status": "check_only",
                "updates_available": len(outdated),
                "outdated_plugins": outdated,
            }

        results: list[dict[str, Any]] = []
        for p in targets:
            try:
                res = self.install_plugin(
                    p["id"],
                    hosts=p.get("installed_hosts") or ["antigravity"],
                    pull_remote=pull_remote,
                    dry_run=dry_run,
                    action_label="update",
                )
                results.append(res)
            except Exception as exc:
                results.append({"plugin_id": p["id"], "status": "error", "error": str(exc)})

        return {
            "status": "dry_run" if dry_run else "ok",
            "updated_count": sum(1 for r in results if r.get("status") in ("ok", "dry_run")),
            "results": results,
        }

    def sync_installed_to_host(self, host: str, *, dry_run: bool = False) -> dict[str, Any]:
        """Register all currently installed Roshi MCPs into a target AI host (e.g., codex, hermes, claude_code)."""
        target_host = self._normalize_hosts([host])[0]
        snap = self.tracker.get_snapshot(probe_daemons=False, compute_drift=False)
        installed = [p for p in snap["plugins"] if p["installed"] and p["status"] != "legacy"]
        results: list[dict[str, Any]] = []
        for p in installed:
            if target_host in p.get("installed_hosts", []):
                results.append({"plugin_id": p["id"], "status": "already_registered"})
                continue
            try:
                res = self.install_plugin(
                    p["id"],
                    hosts=[target_host],
                    dry_run=dry_run,
                    action_label="sync_hosts",
                )
                results.append(res)
            except Exception as exc:
                results.append({"plugin_id": p["id"], "status": "error", "error": str(exc)})
        return {
            "status": "dry_run" if dry_run else "ok",
            "host": target_host,
            "processed": len(results),
            "results": results,
        }
