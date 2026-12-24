"""Safe cross-platform install, reinstall, update, and uninstall engine for Roshi MCPs."""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

from .catalog import CatalogManager, normalize_profile_name, resolve_profile_plugins
from .config import ConfigStore
from .db import RegistryDB
from .hosts import (
    SUPPORTED_HOSTS,
    get_host_paths,
    register_in_codex,
    register_in_hermes,
    register_in_json_host,
    resolve_base_python,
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


def _extract_bracket_list_body(text: str, start_pattern: str) -> str | None:
    """Return the interior of `[...]` starting at `start_pattern` (which must end at `[`).

    Properly ignores `[` / `]` inside quoted strings, triple-quoted strings, and `#` comments.
    """
    m = re.search(start_pattern, text, flags=re.DOTALL)
    if not m:
        return None
    i = m.end()
    start = i
    n = len(text)
    depth = 1
    in_quote: str | None = None
    in_comment = False

    while i < n:
        ch = text[i]
        if in_comment:
            if ch == "\n":
                in_comment = False
            i += 1
            continue
        if in_quote is not None:
            if ch == "\\":
                i += 2
                continue
            qlen = len(in_quote)
            if text[i : i + qlen] == in_quote:
                in_quote = None
                i += qlen
                continue
            i += 1
            continue
        if ch == "#":
            in_comment = True
            i += 1
            continue
        if text[i : i + 3] in ('"""', "'''"):
            in_quote = text[i : i + 3]
            i += 3
            continue
        if ch in ('"', "'"):
            in_quote = ch
            i += 1
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return text[start:i]
        i += 1
    return None


def _extract_bootstrap_requirements(btext: str) -> list[str] | None:
    """Extract REQUIREMENTS string items from bootstrap_mcp.py using AST with balanced-scanner fallback."""
    try:
        tree = ast.parse(btext)
        for node in ast.walk(tree):
            target_names: list[str] = []
            value_node = None
            if isinstance(node, ast.Assign):
                target_names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value_node = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                target_names = [node.target.id]
                value_node = node.value
            if "REQUIREMENTS" in target_names and isinstance(value_node, (ast.List, ast.Tuple)):
                if all(isinstance(elt, ast.Constant) and isinstance(elt.value, str) for elt in value_node.elts):
                    return [str(elt.value) for elt in value_node.elts]  # type: ignore[union-attr]
    except SyntaxError:
        pass
    body = _extract_bracket_list_body(btext, r"REQUIREMENTS\s*=\s*\[")
    return _extract_quoted_list_items(body) if body is not None else None


def _extract_quoted_list_items(block: str) -> list[str]:
    """Extract string items from a Python/TOML list body without splitting on inner quotes."""
    try:
        parsed = ast.literal_eval(f"[{block}]")
        if isinstance(parsed, (list, tuple)):
            return [str(x) for x in parsed if isinstance(x, str) and x.strip()]
    except Exception:
        pass
    out: list[str] = []
    for dq, sq in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"|\'([^\'\\]*(?:\\.[^\'\\]*)*)\'', block):
        val = dq or sq
        if val:
            out.append(val)
    return out


def _extract_plugin_requirements(plugin_dir: Path) -> tuple[list[str], bool]:
    """Merge runtime pip requirements from bootstrap_mcp.py and pyproject.toml.

    Returns (requirements, needs_editable_install).
    """
    raw_reqs: list[str] = []
    needs_editable = False

    bootstrap = plugin_dir / "bootstrap_mcp.py"
    if bootstrap.exists():
        btext = bootstrap.read_text(encoding="utf-8", errors="replace")
        req_items = _extract_bootstrap_requirements(btext)
        if req_items is not None:
            raw_reqs.extend(req_items)
        else:
            # Fallback for scripts that inline pip package specs like roshi-ftr-mcp
            for dq, sq in re.findall(
                r'"([a-zA-Z0-9_.\-]+(?:>=|==|~=)[^"]*)"|\'([a-zA-Z0-9_.\-]+(?:>=|==|~=)[^\']*)\'',
                btext,
            ):
                spec = dq or sq
                if spec:
                    raw_reqs.append(spec)
        if '"-e"' in btext or "'-e'" in btext:
            needs_editable = True

    pyproject = plugin_dir / "pyproject.toml"
    if pyproject.exists():
        ptext = pyproject.read_text(encoding="utf-8", errors="replace")
        parsed_deps: list[str] | None = None
        if tomllib is not None:
            try:
                tdata = tomllib.loads(ptext)
                proj_deps = (tdata.get("project") or {}).get("dependencies")
                top_deps = tdata.get("dependencies")
                raw_list = proj_deps if isinstance(proj_deps, list) else top_deps
                if isinstance(raw_list, list):
                    parsed_deps = [str(x) for x in raw_list if isinstance(x, str) and x.strip()]
            except Exception:
                parsed_deps = None
        if parsed_deps is not None:
            raw_reqs.extend(parsed_deps)
        else:
            dep_body = _extract_bracket_list_body(ptext, r"(?m)^\s*dependencies\s*=\s*\[")
            if dep_body is not None:
                raw_reqs.extend(_extract_quoted_list_items(dep_body))

    # Deduplicate by normalized package name while preserving first-seen constraint
    deduped: list[str] = []
    seen_pkgs: set[str] = set()
    for spec in raw_reqs:
        clean = spec.strip()
        if not clean or clean.startswith("-"):
            continue
        pkg = re.split(r"[<>=!~;\[\s]", clean, maxsplit=1)[0].lower().replace("_", "-")
        if not pkg or pkg in seen_pkgs:
            continue
        seen_pkgs.add(pkg)
        deduped.append(clean)

    return (deduped or ["mcp>=2.0.0"], needs_editable)


def _detect_venv_markers(plugin_dir: Path) -> list[str]:
    """Inspect bootstrap_mcp.py for its exact readiness marker filename(s)."""
    markers: list[str] = []
    bootstrap = plugin_dir / "bootstrap_mcp.py"
    if bootstrap.exists():
        btext = bootstrap.read_text(encoding="utf-8", errors="replace")
        for m in re.findall(r'["\'](\.(?:deps_ready|installed_)[A-Za-z0-9_.-]*)["\']', btext):
            if m not in markers:
                markers.append(m)
    if not markers:
        markers.append(".deps_ready_v1")
    return markers


def _localize_plugin_mcp_config(plugin_dir: Path, python_cmd: str) -> dict[str, Any]:
    """Patch installed plugin's mcp_config.json (never source repo) with verified Python & absolute bootstrap path.

    Prevents 'MCP error' on fresh Windows/macOS/Linux machines where bare `python` is missing
    from GUI PATH, hits the Windows Store stub, or where `${plugin_dir}` is not expanded.
    """
    mcp_cfg = plugin_dir / "mcp_config.json"
    if not mcp_cfg.exists():
        return {"patched": False, "reason": "no_mcp_config"}
    try:
        data = json.loads(mcp_cfg.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"patched": False, "reason": f"invalid_json: {exc}"}

    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return {"patched": False, "reason": "no_mcp_servers"}

    changed = False
    abs_bootstrap = str((plugin_dir / "bootstrap_mcp.py").resolve()).replace("\\", "/")
    has_bootstrap = (plugin_dir / "bootstrap_mcp.py").exists()

    for _name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        cmd = str(cfg.get("command") or "")
        if cmd in ("python", "python3", "py") and python_cmd:
            cfg["command"] = python_cmd
            changed = True
        args = cfg.get("args")
        if isinstance(args, list) and has_bootstrap:
            new_args = []
            for a in args:
                s = str(a).replace("\\", "/")
                if s in ("bootstrap_mcp.py", "${plugin_dir}/bootstrap_mcp.py", "./bootstrap_mcp.py"):
                    new_args.append(abs_bootstrap)
                    changed = True
                else:
                    new_args.append(a)
            cfg["args"] = new_args

    if changed:
        mcp_cfg.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"patched": changed, "python_cmd": python_cmd, "mcp_config": str(mcp_cfg)}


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
    markers = _detect_venv_markers(plugin_dir)

    # Fast-path skip if venv & all expected markers are already intact and not rebuilding
    if not rebuild and py.exists() and all((venv_dir / m).exists() for m in markers):
        return {
            "status": "already_ready",
            "venv_dir": str(venv_dir),
            "markers": markers,
            "rebuilt": False,
        }

    if rebuild and venv_dir.exists():
        shutil.rmtree(venv_dir, ignore_errors=True)

    # Detect corrupt/interrupted half-created venvs (e.g. from an earlier MCP startup timeout)
    if py.exists():
        pip_check = subprocess.run(
            [str(py), "-m", "pip", "--version"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if pip_check.returncode != 0:
            shutil.rmtree(venv_dir, ignore_errors=True)

    base_python = resolve_base_python()
    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    if not py.exists():
        create_proc = subprocess.run(
            [base_python, "-m", "venv", str(venv_dir)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if create_proc.returncode != 0 or not py.exists():
            return {
                "status": "error",
                "step": "venv_create",
                "base_python": base_python,
                "venv_dir": str(venv_dir),
                "stderr": (create_proc.stderr or create_proc.stdout)[-1000:],
            }

    reqs, needs_editable = _extract_plugin_requirements(plugin_dir)
    proc = subprocess.run(
        [str(py), "-m", "pip", "install", "--quiet", *reqs],
        capture_output=True,
        text=True,
        timeout=240,
    )
    if proc.returncode != 0:
        return {
            "status": "error",
            "step": "pip_install",
            "base_python": base_python,
            "venv_dir": str(venv_dir),
            "requirements": reqs,
            "stderr": (proc.stderr or proc.stdout)[-1000:],
        }

    if needs_editable and (plugin_dir / "pyproject.toml").exists():
        ed_proc = subprocess.run(
            [str(py), "-m", "pip", "install", "--quiet", "--no-deps", "-e", str(plugin_dir)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if ed_proc.returncode != 0:
            return {
                "status": "error",
                "step": "pip_editable_install",
                "venv_dir": str(venv_dir),
                "stderr": (ed_proc.stderr or ed_proc.stdout)[-1000:],
            }

    for m in markers:
        (venv_dir / m).write_text("ok\n", encoding="utf-8")
    return {
        "status": "ok",
        "base_python": base_python,
        "venv_dir": str(venv_dir),
        "requirements": reqs,
        "markers": markers,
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
        warm_venv: bool | None = None,
        rebuild_venv: bool = False,
        pull_remote: bool = False,
        dry_run: bool = False,
        action_label: str = "install",
    ) -> dict[str, Any]:
        """Install or reinstall a Roshi MCP into one or more AI hosts."""
        plugin = self.tracker.get_plugin(plugin_id, probe_daemons=False)
        if not plugin:
            raise ValueError(f"Plugin '{plugin_id}' was not found in the Roshi catalog or local repositories.")

        cfg = self.config_store.load()
        effective_warm_venv = bool(
            rebuild_venv
            or (
                warm_venv
                if warm_venv is not None
                else (self.home_dir is None and bool(cfg.warm_venv_on_install))
            )
        )
        base_python = resolve_base_python()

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
                "warm_venv": effective_warm_venv,
                "rebuild_venv": rebuild_venv,
                "host_results": host_previews,
            }

        copied_items: list[str] = []
        host_results: list[dict[str, Any]] = []
        mcp_config_patch: dict[str, Any] | None = None

        if needs_plugin_copy:
            copied_items = _copy_plugin_tree(source_dir, ag_target_dir)
            mcp_config_patch = _localize_plugin_mcp_config(ag_target_dir, base_python)
            if "antigravity" in target_hosts:
                host_results.append(
                    {
                        "host": "antigravity",
                        "action": action_label,
                        "status": "ok",
                        "install_path": str(ag_target_dir),
                        "copied_items": copied_items,
                        "mcp_config_patch": mcp_config_patch,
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
        if effective_warm_venv:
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
            # Resolve unmodified launcher & sync Core Boot Quartet autostart (zero runtime PE .exe mutation)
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
            "source_commit": source.get("commit", ""),
            "manifest_hash": manifest_hash,
            "hosts": target_hosts,
            "source": {k: str(v) if isinstance(v, Path) else v for k, v in source.items()},
            "host_results": host_results,
            "venv": venv_result,
            "branded_launcher": branded_launcher,
            "boot_autostart_sync": boot_autostart_sync,
            "summary": summary,
        }

    def install_profile(
        self,
        profile: str,
        *,
        hosts: list[str] | None = None,
        warm_venv: bool | None = None,
        pull_remote: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Install an explicit `install_profile` pack (`core`, `standard`, `legal`, `finance`, `full`).

        Court/Legal and Finance plugins are strictly excluded from `core` and `standard` packs
        and require explicit `legal`, `finance`, or `full` profile selection.
        """
        norm = normalize_profile_name(profile)
        target_hosts = self._normalize_hosts(hosts)
        merged = self.catalog.get_merged_catalog(self.config_store.load())
        selected = resolve_profile_plugins(norm, merged)
        plugin_ids = [p["id"] for p in selected]

        if dry_run:
            results: list[dict[str, Any]] = []
            for p in selected:
                try:
                    results.append(
                        self.install_plugin(
                            p["id"],
                            hosts=target_hosts,
                            warm_venv=warm_venv,
                            pull_remote=pull_remote,
                            dry_run=True,
                            action_label="install",
                        )
                    )
                except Exception as exc:
                    results.append({"plugin_id": p["id"], "status": "error", "error": str(exc)})
            return {
                "status": "dry_run",
                "install_profile": norm,
                "hosts": target_hosts,
                "plugin_ids": plugin_ids,
                "plugin_count": len(plugin_ids),
                "results": results,
            }

        results = []
        for p in selected:
            try:
                results.append(
                    self.install_plugin(
                        p["id"],
                        hosts=target_hosts,
                        warm_venv=warm_venv,
                        pull_remote=pull_remote,
                        dry_run=False,
                        action_label="install",
                    )
                )
            except Exception as exc:
                results.append({"plugin_id": p["id"], "status": "error", "error": str(exc)})

        if norm in ("core", "standard", "full"):
            self.config_store.update(install_profile=norm)

        ok_count = sum(1 for r in results if r.get("status") == "ok")
        self.db.log_history(
            plugin_id=f"*profile:{norm}*",
            action="install_profile",
            hosts=target_hosts,
            status="ok" if ok_count == len(results) else "partial",
            summary=f"Installed profile '{norm}' ({ok_count}/{len(results)} plugins) -> {', '.join(target_hosts)}",
            details={"install_profile": norm, "plugin_ids": plugin_ids},
        )
        return {
            "status": "ok" if ok_count == len(results) else "partial",
            "install_profile": norm,
            "hosts": target_hosts,
            "plugin_ids": plugin_ids,
            "installed_count": ok_count,
            "total": len(results),
            "results": results,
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
            warm_venv=True if (rebuild_venv or self.home_dir is None) else False,
            rebuild_venv=rebuild_venv,
            pull_remote=pull_remote,
            dry_run=dry_run,
            action_label="reinstall",
        )

    def repair_installed_plugins(
        self,
        *,
        rebuild_venv: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Repair all installed Antigravity Roshi plugins (patch mcp_config.json + warm/repair missing venvs)."""
        host_paths = get_host_paths(
            home_dir=self.home_dir,
            antigravity_plugins_dir=self.antigravity_plugins_dir,
        )
        ag_plugins_dir: Path = host_paths["antigravity"]["plugins_dir"]
        base_python = resolve_base_python()
        results: list[dict[str, Any]] = []
        if ag_plugins_dir.is_dir():
            for child in sorted(ag_plugins_dir.iterdir()):
                if not child.is_dir() or not child.name.startswith("roshi-"):
                    continue
                if not (child / "plugin.json").exists() and not (child / "bootstrap_mcp.py").exists():
                    continue
                pid = child.name
                if dry_run:
                    results.append(
                        {
                            "plugin_id": pid,
                            "status": "dry_run",
                            "path": str(child),
                            "base_python": base_python,
                            "would_rebuild_venv": rebuild_venv,
                        }
                    )
                    continue
                patch_res = _localize_plugin_mcp_config(child, base_python)
                venv_res = (
                    _warm_or_rebuild_venv(pid, child, rebuild=rebuild_venv, home_dir=self.home_dir)
                    if (child / "bootstrap_mcp.py").exists()
                    else {"status": "skipped", "reason": "no_bootstrap"}
                )
                status = "ok" if venv_res.get("status") in ("ok", "already_ready", "skipped") else "error"
                results.append(
                    {
                        "plugin_id": pid,
                        "status": status,
                        "mcp_config_patch": patch_res,
                        "venv": venv_res,
                    }
                )
        self.tracker.invalidate_cache()
        return {
            "status": "dry_run" if dry_run else ("ok" if all(r["status"] == "ok" for r in results) else "partial"),
            "base_python": base_python,
            "repaired_count": sum(1 for r in results if r["status"] == "ok"),
            "total": len(results),
            "results": results,
        }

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
        plugin_ids: list[str] | None = None,
        update_all: bool = False,
        pull_remote: bool = True,
        dry_run: bool = False,
        probe_daemons: bool = False,
    ) -> dict[str, Any]:
        """Update one, selected, or all outdated/drifted Roshi MCPs without silently restarting active sessions."""
        snap = self.tracker.get_snapshot(probe_daemons=probe_daemons, compute_drift=True, force_refresh=True)
        targets: list[dict[str, Any]] = []
        if plugin_id:
            match = next(
                (p for p in snap["plugins"] if p["id"] == plugin_id or p["short_id"] == plugin_id),
                None,
            )
            if not match:
                raise ValueError(f"Plugin '{plugin_id}' not found.")
            targets = [match]
        elif plugin_ids:
            wanted = {x.strip() for x in plugin_ids if x and x.strip()}
            targets = [p for p in snap["plugins"] if p["id"] in wanted or p["short_id"] in wanted]
            if not targets:
                raise ValueError("No matching plugins found for plugin_ids.")
        elif update_all:
            targets = [p for p in snap["plugins"] if p["installed"] and p["needs_update"]]
        else:
            # Return check-only report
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
                    "daemon_online": p.get("daemon_online", False),
                }
                for p in snap["plugins"]
                if p["installed"] and p["needs_update"]
            ]
            return {
                "status": "check_only",
                "updates_available": len(outdated),
                "outdated_plugins": outdated,
                "active_sessions_restarted": False,
            }

        results: list[dict[str, Any]] = []
        restart_recommended_for: list[str] = []
        for p in targets:
            daemon_online = bool(p.get("daemon_online", False))
            try:
                res = self.install_plugin(
                    p["id"],
                    hosts=p.get("installed_hosts") or ["antigravity"],
                    pull_remote=pull_remote,
                    dry_run=dry_run,
                    action_label="update",
                )
                res["active_session_running"] = daemon_online
                res["restart_recommended"] = daemon_online and not dry_run
                if res["restart_recommended"]:
                    restart_recommended_for.append(p["id"])
                results.append(res)
            except Exception as exc:
                results.append({"plugin_id": p["id"], "status": "error", "error": str(exc)})

        return {
            "status": "dry_run" if dry_run else "ok",
            "updated_count": sum(1 for r in results if r.get("status") in ("ok", "dry_run")),
            "active_sessions_preserved": True,
            "active_sessions_restarted": False,
            "restart_recommended_for": restart_recommended_for,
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
