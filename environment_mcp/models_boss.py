"""Boss of the Model Work Day — Full Model CRUD & Workday Orchestration for Roshi's Environment MCP.

Delegates live local GPU/NPU/VRAM governance, runner execution, and Hugging Face / Ollama
downloads to Roshi's Model Manager (https://roshi.models.local/), while giving Roshi's Environment
MCP full Create/Read/Update/Delete (CRUD) control, self-healing auto-start/install of Model Manager,
reinstall/repair workflows, and reusable Workday Model Stacks.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .config import ConfigStore
from .roshi_ecosystem import (
    MODEL_MANAGER_URL,
    SERVER_MANAGER_URL,
    _MODEL_MANAGER_FALLBACK,
    _SERVER_MANAGER_FALLBACK,
    build_local_opener,
    http_json_with_fallback,
    is_model_manager_running,
    is_server_manager_running,
    publish_agent_board_event,
)

DEFAULT_WORKDAY_STACKS: dict[str, dict[str, Any]] = {
    "daily-dev": {
        "name": "daily-dev",
        "description": "Everyday local coding LLM + fast embeddings",
        "items": ["coding", "embeddings"],
        "auto_install": False,
        "builtin": True,
    },
    "voice-studio": {
        "name": "voice-studio",
        "description": "Local speech-to-text (ASR) + neural text-to-speech (TTS)",
        "items": ["asr", "tts"],
        "auto_install": False,
        "builtin": True,
    },
    "multimodal-studio": {
        "name": "multimodal-studio",
        "description": "Coding LLM + Vision (VLM) + Embeddings",
        "items": ["coding", "vlm", "embeddings"],
        "auto_install": False,
        "builtin": True,
    },
}


def _mm_request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: float = 20.0,
) -> tuple[int, dict[str, Any]]:
    """Call Roshi's Model Manager via canonical HTTPS first, silently falling back to loopback."""
    clean_path = path if path.startswith("/") else f"/{path}"
    qs = ""
    if params:
        filtered = {k: v for k, v in params.items() if v is not None and v != ""}
        if filtered:
            qs = "?" + urllib.parse.urlencode(filtered)

    urls = [
        f"{MODEL_MANAGER_URL}{clean_path}{qs}",
        f"{_MODEL_MANAGER_FALLBACK}{clean_path}{qs}",
    ]
    token = os.environ.get("ROSHI_MODEL_DAEMON_TOKEN", "").strip()
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    opener = build_local_opener()
    last_err = "Model Manager unreachable"
    for url in urls:
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                parsed = json.loads(raw) if raw else {"status": "ok"}
                return (resp.status, parsed if isinstance(parsed, dict) else {"data": parsed})
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace").strip()
            try:
                parsed = json.loads(raw) if raw else {"error": str(exc)}
            except Exception:
                parsed = {"error": raw or str(exc)}
            return (exc.code, parsed if isinstance(parsed, dict) else {"error": str(parsed)})
        except Exception as exc:
            last_err = str(exc)
            continue
    return (503, {"status": "offline", "error": last_err, "model_manager_url": MODEL_MANAGER_URL})


def _looks_like_model_uri(value: str) -> bool:
    s = (value or "").strip()
    if not s:
        return False
    low = s.lower()
    if low.startswith(("hf://", "huggingface://", "ollama://", "http://", "https://")):
        return True
    if "/" in s and " " not in s:
        return True
    if ":" in s and " " not in s and len(s.split(":")) == 2:
        return True
    return False


class ModelWorkdayBoss:
    """Full CRUD Model & Workday Orchestrator owned by Roshi's Environment MCP."""

    def __init__(
        self,
        config_store: ConfigStore,
        installer: Any | None = None,
    ) -> None:
        self.config_store = config_store
        self.installer = installer
        self.stacks_path = config_store.state_dir / "workday_stacks.json"

    # ── Self-Healing Model Manager Bootstrap ──────────────────────────────────

    def _find_model_manager_dir(self) -> Path | None:
        candidates = [
            Path.home() / ".gemini" / "config" / "plugins" / "roshi-model-manager-mcp",
            Path.home() / "git" / "roshi-model-manager-mcp",
            Path.home() / ".gemini" / "antigravity" / "scratch" / "roshi-model-manager-mcp",
        ]
        for cand in candidates:
            if (cand / "model_manager_mcp" / "daemon.py").exists():
                return cand
        return None

    def ensure_model_manager_ready(
        self,
        *,
        auto_start: bool = True,
        auto_install: bool = False,
    ) -> dict[str, Any]:
        """Ensure Roshi's Model Manager daemon (https://roshi.models.local/) is running."""
        if is_model_manager_running():
            return {
                "ready": True,
                "online": True,
                "already_running": True,
                "url": f"{MODEL_MANAGER_URL}/",
            }

        if not auto_start:
            return {
                "ready": False,
                "online": False,
                "url": f"{MODEL_MANAGER_URL}/",
                "error": "Roshi's Model Manager daemon is offline.",
                "hint": "Call manage_models(action='ensure_daemon') or start roshi-model-manager-mcp in Server Manager.",
            }

        # 1. Try starting via Roshi's Server Manager first (clean persistent supervision)
        if is_server_manager_running():
            sm_res = http_json_with_fallback(
                "POST",
                f"{SERVER_MANAGER_URL}/api/v1/servers/roshi-model-manager-mcp/start",
                f"{_SERVER_MANAGER_FALLBACK}/api/v1/servers/roshi-model-manager-mcp/start",
                payload={},
                timeout=3.0,
            )
            if sm_res:
                for _ in range(18):
                    time.sleep(0.25)
                    if is_model_manager_running():
                        return {
                            "ready": True,
                            "online": True,
                            "started_via": "server_manager",
                            "url": f"{MODEL_MANAGER_URL}/",
                        }

        # 2. Check if installed locally; if missing and auto_install=True, install plugin via Environment MCP
        mm_dir = self._find_model_manager_dir()
        if not mm_dir and auto_install and self.installer is not None:
            try:
                self.installer.install_plugin(
                    "roshi-model-manager-mcp",
                    hosts=["antigravity"],
                    warm_venv=True,
                    dry_run=False,
                )
                mm_dir = self._find_model_manager_dir()
            except Exception as exc:
                return {
                    "ready": False,
                    "online": False,
                    "error": f"Failed to auto-install roshi-model-manager-mcp: {exc}",
                    "url": f"{MODEL_MANAGER_URL}/",
                }

        if not mm_dir:
            return {
                "ready": False,
                "online": False,
                "installed": False,
                "url": f"{MODEL_MANAGER_URL}/",
                "error": "roshi-model-manager-mcp is not installed on this machine.",
                "hint": "Install it with install_plugin(plugin_id='roshi-model-manager-mcp') or pass auto_install=True.",
            }

        # 3. Spawn daemon directly from its isolated venv (or fallback Python)
        venv_py = Path.home() / ".cache" / "roshi-model-manager-mcp" / "venv" / (
            "Scripts/python.exe" if os.name == "nt" else "bin/python"
        )
        py_exe = str(venv_py if venv_py.exists() else Path(sys.executable))
        env = dict(os.environ)
        env["PYTHONPATH"] = str(mm_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        kwargs: dict[str, Any] = {
            "cwd": str(mm_dir),
            "env": env,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
                | getattr(subprocess, "DETACHED_PROCESS", 0x8)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
        else:
            kwargs["start_new_session"] = True

        try:
            subprocess.Popen(
                [py_exe, "-m", "model_manager_mcp.daemon", "--host", "127.0.0.1", "--port", "8780"],
                **kwargs,
            )
        except Exception as exc:
            return {
                "ready": False,
                "online": False,
                "error": f"Could not spawn Model Manager daemon: {exc}",
                "url": f"{MODEL_MANAGER_URL}/",
            }

        for _ in range(24):
            time.sleep(0.25)
            if is_model_manager_running():
                return {
                    "ready": True,
                    "online": True,
                    "started_via": "direct_spawn",
                    "url": f"{MODEL_MANAGER_URL}/",
                }

        return {
            "ready": False,
            "online": False,
            "url": f"{MODEL_MANAGER_URL}/",
            "error": "Model Manager daemon was launched but did not answer /api/v1/health in time.",
        }

    def _require_mm(self, *, auto_start: bool = True, auto_install: bool = False) -> dict[str, Any] | None:
        ready = self.ensure_model_manager_ready(auto_start=auto_start, auto_install=auto_install)
        if not ready.get("ready"):
            return {"status": "model_manager_unavailable", **ready}
        return None

    # ── READ / DISCOVERY ──────────────────────────────────────────────────────

    def status(self, *, auto_start: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=auto_start)
        stacks = self.list_workday_stacks()
        if err:
            return {
                **err,
                "model_manager_online": False,
                "workday_stacks": stacks,
            }
        _, st = _mm_request("GET", "/api/v1/status", timeout=8.0)
        _, mods = _mm_request("GET", "/api/v1/models", timeout=8.0)
        _, runners = _mm_request("GET", "/api/v1/runners", timeout=8.0)
        return {
            "status": "ok",
            "model_manager_online": True,
            "model_manager_url": f"{MODEL_MANAGER_URL}/",
            "telemetry": st.get("telemetry", {}),
            "managed_instances": st.get("managed_instances", []),
            "external_gpu_processes": st.get("external_gpu_processes", []),
            "external_running_models": st.get("external_running_models", []),
            "leases": st.get("leases", []),
            "queue": st.get("queue", []),
            "installed_models_count": int(mods.get("count", len(mods.get("models", [])))),
            "installed_models": mods.get("models", []),
            "runners": runners.get("runners", []),
            "workday_stacks": stacks,
        }

    def list_models(
        self,
        *,
        modality: str = "",
        runner: str = "",
        source: str = "",
        query: str = "",
        auto_start: bool = True,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=auto_start)
        if err:
            return err
        code, data = _mm_request(
            "GET",
            "/api/v1/models",
            params={"modality": modality, "runner": runner, "source": source, "query": query},
            timeout=10.0,
        )
        return {**data, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

    def search_models(
        self,
        *,
        need: str = "",
        modality: str = "",
        include_online: bool = True,
        only_compatible: bool = True,
        prefer_installed_runners: bool = False,
        max_vram_mb: int | None = None,
        limit: int = 15,
        auto_start: bool = True,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=auto_start)
        if err:
            return err
        params: dict[str, Any] = {
            "need": need,
            "modality": modality,
            "include_online": "true" if include_online else "false",
            "only_compatible": "true" if only_compatible else "false",
            "prefer_installed_runners": "true" if prefer_installed_runners else "false",
            "limit": int(limit),
        }
        if max_vram_mb is not None:
            params["max_vram_mb"] = int(max_vram_mb)
        code, data = _mm_request("GET", "/api/v1/models/search-compatible", params=params, timeout=20.0)
        return {**data, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

    def resolve_task(
        self,
        *,
        task: str,
        runner: str = "",
        max_vram_mb: int | None = None,
        auto_start: bool = True,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=auto_start)
        if err:
            return err
        params: dict[str, Any] = {"task": task, "runner": runner}
        if max_vram_mb is not None:
            params["max_vram_mb"] = int(max_vram_mb)
        code, data = _mm_request("GET", "/api/v1/tasks/resolve", params=params, timeout=10.0)
        return {**data, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

    def list_runners(self, *, auto_start: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=auto_start)
        if err:
            return err
        code, data = _mm_request("GET", "/api/v1/runners", timeout=10.0)
        return {**data, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

    def get_logs(self, *, instance_id: str, lines: int = 80) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "GET",
            "/api/v1/models/logs",
            params={"instance_id": instance_id, "lines": int(lines)},
            timeout=10.0,
        )
        return {**data, "http_status": code}

    # ── CREATE / INSTALL / SCAN ───────────────────────────────────────────────

    def scan_models(self, *, extra_dirs: list[str] | None = None, prune_missing: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/scan",
            payload={"extra_dirs": extra_dirs, "prune_missing": bool(prune_missing)},
            timeout=60.0,
        )
        return {**data, "http_status": code}

    def install_model(
        self,
        *,
        source_uri: str,
        modality: str = "",
        filename: str = "",
        auto_start_model: bool = False,
        owner: str = "roshi-environment-mcp",
        strategy: str = "check",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Pull/install a local model (Ollama tag, hf://org/repo, or GGUF URL), optionally starting it."""
        err = self._require_mm(auto_start=True, auto_install=(not dry_run))
        if err:
            return err
        uri = (source_uri or "").strip()
        if not uri:
            return {"status": "error", "error": "source_uri is required (e.g. 'ollama://qwen2.5-coder:7b' or 'hf://owner/repo')."}

        # If caller gave a plain search phrase instead of a URI, resolve best hardware-compatible candidate
        resolved_note = ""
        if not _looks_like_model_uri(uri):
            sr = self.search_models(need=uri, modality=modality, include_online=True, only_compatible=True, limit=5)
            candidates = sr.get("results") or (sr.get("curated_recommendations") or []) + (sr.get("hf_results") or [])
            if candidates:
                top = candidates[0]
                picked = top.get("source_uri") or top.get("pull_uri") or top.get("repo_id") or ""
                if picked:
                    if "/" in picked and not picked.startswith(("hf://", "ollama://", "http://", "https://")):
                        picked = f"hf://{picked}"
                    resolved_note = f"Resolved '{uri}' to hardware-compatible candidate '{picked}'."
                    uri = picked

        code, pull_res = _mm_request(
            "POST",
            "/api/v1/models/pull",
            payload={
                "source_uri": uri,
                "modality": modality or None,
                "filename": filename or None,
                "dry_run": bool(dry_run),
            },
            timeout=600.0,
        )
        out: dict[str, Any] = {
            **pull_res,
            "resolved_source_uri": uri,
            "http_status": code,
            "model_manager_url": f"{MODEL_MANAGER_URL}/",
        }
        if resolved_note:
            out["note"] = resolved_note

        if not dry_run and code == 200 and pull_res.get("status") not in ("error", "failed"):
            _mm_request("POST", "/api/v1/scan", payload={"prune_missing": False}, timeout=30.0)
            if auto_start_model:
                model_hint = pull_res.get("model_id") or uri.split("://", 1)[-1]
                out["start_result"] = self.start_model(
                    model_id_or_name=str(model_hint),
                    owner=owner,
                    strategy=strategy,
                )
            publish_agent_board_event(
                subject=f"Model installed: {uri}",
                body=f"Roshi Environment Boss installed model `{uri}` via Model Manager.",
                topic="environment.model",
            )
        return out

    def install_runner(
        self,
        *,
        runner_id: str,
        build_from_source: bool = False,
        cuda_arch: str = "",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/runners/install",
            payload={
                "runner_id": runner_id,
                "dry_run": bool(dry_run),
                "build_from_source": bool(build_from_source),
                "cuda_arch": cuda_arch or None,
            },
            timeout=300.0,
        )
        return {**data, "http_status": code}

    def uninstall_runner(self, *, runner_id: str, dry_run: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/runners/uninstall",
            payload={"runner_id": runner_id, "dry_run": bool(dry_run)},
            timeout=60.0,
        )
        return {**data, "http_status": code}

    # ── UPDATE / START / ENSURE / STOP / RESTART / REINSTALL ──────────────────

    def _find_model_record(self, model_id_or_name: str) -> dict[str, Any] | None:
        target = (model_id_or_name or "").strip().lower()
        if not target:
            return None
        _, data = _mm_request("GET", "/api/v1/models", timeout=10.0)
        models = data.get("models") or []
        for m in models:
            if str(m.get("model_id", "")).lower() == target or str(m.get("display_name", "")).lower() == target:
                return m
        for m in models:
            blob = f"{m.get('model_id','')} {m.get('display_name','')} {m.get('file_path','')}".lower()
            if target in blob:
                return m
        return None

    def _resolve_instance_id(self, instance_id_or_model: str) -> str:
        target = (instance_id_or_model or "").strip()
        if not target:
            return ""
        _, st = _mm_request("GET", "/api/v1/status", timeout=8.0)
        instances = st.get("managed_instances") or []
        for inst in instances:
            if inst.get("instance_id") == target:
                return target
        low = target.lower()
        for inst in instances:
            if (
                str(inst.get("model_id", "")).lower() == low
                or low in str(inst.get("model_name", "")).lower()
                or low in str(inst.get("model_id", "")).lower()
            ):
                return str(inst.get("instance_id", ""))
        return target

    def start_model(
        self,
        *,
        model_id_or_name: str,
        runner_id: str = "",
        profile_name: str = "",
        port: int | None = None,
        pinned: bool = False,
        idle_ttl_sec: int | None = None,
        strategy: str = "check",
        owner: str = "roshi-environment-mcp",
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        payload: dict[str, Any] = {
            "model_id_or_name": model_id_or_name,
            "pinned": bool(pinned),
            "strategy": strategy or "check",
            "owner": owner or "roshi-environment-mcp",
        }
        if runner_id:
            payload["runner_id"] = runner_id
        if profile_name:
            payload["profile_name"] = profile_name
        if port is not None:
            payload["port"] = int(port)
        if idle_ttl_sec is not None:
            payload["idle_ttl_sec"] = int(idle_ttl_sec)
        code, data = _mm_request("POST", "/api/v1/models/start", payload=payload, timeout=120.0)
        return {**data, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

    def stop_model(
        self,
        *,
        instance_id_or_model: str,
        reason: str = "environment_boss_stop",
        force: bool = False,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        iid = self._resolve_instance_id(instance_id_or_model)
        code, data = _mm_request(
            "POST",
            "/api/v1/models/stop",
            payload={"instance_id": iid, "reason": reason, "force": bool(force)},
            timeout=30.0,
        )
        return {**data, "resolved_instance_id": iid, "http_status": code}

    def restart_model(
        self,
        *,
        instance_id_or_model: str,
        strategy: str = "check",
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        iid = self._resolve_instance_id(instance_id_or_model)
        code, data = _mm_request(
            "POST",
            "/api/v1/models/restart",
            payload={"instance_id": iid, "strategy": strategy or "check"},
            timeout=120.0,
        )
        return {**data, "resolved_instance_id": iid, "http_status": code}

    def ensure_model(
        self,
        *,
        task_or_model: str,
        owner: str = "roshi-environment-mcp",
        runner_id: str = "",
        auto_install: bool = False,
        auto_start: bool = True,
        strategy: str = "check",
        pinned: bool = False,
        idle_ttl_sec: int | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Ensure a needed model or task capability is installed & running (the Workday Boss verb)."""
        err = self._require_mm(auto_start=True, auto_install=(auto_install and not dry_run))
        if err:
            return err

        target = (task_or_model or "").strip()
        if not target:
            return {"status": "error", "error": "task_or_model is required (e.g. 'coding', 'asr', 'tts', or a model name/URI)."}

        # 1. Check if it directly matches an installed local model
        existing = self._find_model_record(target)
        if existing:
            if not auto_start:
                return {"status": "installed_ready", "model": existing, "model_manager_url": f"{MODEL_MANAGER_URL}/"}
            return self.start_model(
                model_id_or_name=existing["model_id"],
                runner_id=runner_id,
                pinned=pinned,
                idle_ttl_sec=idle_ttl_sec,
                strategy=strategy,
                owner=owner,
            )

        # 2. If not a raw URI, ask Model Manager's ensure_task_model first (handles running + installed task models)
        if not _looks_like_model_uri(target):
            payload: dict[str, Any] = {
                "task": target,
                "owner": owner,
                "strategy": strategy,
                "auto_start": bool(auto_start),
            }
            if runner_id:
                payload["preferred_runner"] = runner_id
            code, ensure_res = _mm_request("POST", "/api/v1/tasks/ensure", payload=payload, timeout=120.0)
            if code == 200 and ensure_res.get("status") in ("running", "started", "ready", "insufficient_vram", "queued", "candidates_found"):
                return {**ensure_res, "http_status": code, "model_manager_url": f"{MODEL_MANAGER_URL}/"}

        # 3. Not installed locally -> discover best hardware-compatible candidate or use URI directly
        pull_uri = target if _looks_like_model_uri(target) else ""
        recommended: dict[str, Any] | None = None
        if not pull_uri:
            sr = self.search_models(need=target, include_online=True, only_compatible=True, limit=5)
            cands = sr.get("results") or (sr.get("curated_recommendations") or []) + (sr.get("hf_results") or [])
            if cands:
                recommended = cands[0]
                picked = recommended.get("source_uri") or recommended.get("pull_uri") or recommended.get("repo_id") or ""
                if picked and "/" in picked and not picked.startswith(("hf://", "ollama://", "http://", "https://")):
                    picked = f"hf://{picked}"
                pull_uri = picked

        if not pull_uri:
            return {
                "status": "not_found",
                "task_or_model": target,
                "error": f"No local or compatible online model found for '{target}'.",
                "model_manager_url": f"{MODEL_MANAGER_URL}/",
            }

        if not auto_install or dry_run:
            return {
                "status": "install_required",
                "task_or_model": target,
                "recommended_source_uri": pull_uri,
                "recommended_model": recommended,
                "auto_install": False,
                "next_step": (
                    f"Call manage_models(action='ensure', task_or_model='{target}', auto_install=True, dry_run=False) "
                    "to download and start it automatically."
                ),
                "model_manager_url": f"{MODEL_MANAGER_URL}/",
            }

        # 4. Auto-install & start!
        return self.install_model(
            source_uri=pull_uri,
            auto_start_model=auto_start,
            owner=owner,
            strategy=strategy,
            dry_run=False,
        )

    def reinstall_model(
        self,
        *,
        model_id_or_name: str,
        source_uri: str = "",
        modality: str = "",
        filename: str = "",
        delete_file: bool = True,
        restart_if_running: bool = True,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Stop, remove stale weights/entry, and pull a fresh copy of a model (reinstall/repair)."""
        err = self._require_mm(auto_start=True)
        if err:
            return err

        existing = self._find_model_record(model_id_or_name)
        pull_uri = (source_uri or "").strip()
        if not pull_uri and existing:
            meta = existing.get("metadata") if isinstance(existing.get("metadata"), dict) else {}
            pull_uri = str(
                meta.get("source_uri")
                or existing.get("source_uri")
                or (
                    f"ollama://{existing.get('display_name')}"
                    if existing.get("source") == "ollama"
                    else ""
                )
            ).strip()
        if not pull_uri and _looks_like_model_uri(model_id_or_name):
            pull_uri = model_id_or_name.strip()

        if not pull_uri:
            return {
                "status": "source_uri_required",
                "model": existing,
                "error": (
                    "Could not infer original download URI for this local model. "
                    "Pass source_uri (e.g. 'ollama://...' or 'hf://org/repo') to reinstall."
                ),
            }

        _, st = _mm_request("GET", "/api/v1/status", timeout=8.0)
        was_running_iids = [
            i["instance_id"]
            for i in (st.get("managed_instances") or [])
            if existing and i.get("model_id") == existing.get("model_id")
        ]

        if dry_run:
            return {
                "status": "dry_run",
                "action": "reinstall",
                "existing_model": existing,
                "will_stop_instances": was_running_iids,
                "will_delete_file": bool(delete_file and existing),
                "will_pull_source_uri": pull_uri,
                "will_restart": bool(restart_if_running and was_running_iids),
                "warning": "Pass dry_run=False to execute this model reinstall.",
            }

        stopped: list[dict[str, Any]] = []
        for iid in was_running_iids:
            stopped.append(self.stop_model(instance_id_or_model=iid, reason="reinstalling_model"))

        removed: dict[str, Any] | None = None
        if existing:
            removed = self.remove_model(
                model_id=existing["model_id"],
                delete_file=delete_file,
                dry_run=False,
            )

        installed = self.install_model(
            source_uri=pull_uri,
            modality=modality or (existing.get("modality", "") if existing else ""),
            filename=filename,
            auto_start_model=bool(restart_if_running and was_running_iids),
            dry_run=False,
        )
        return {
            "status": "reinstalled" if installed.get("http_status") == 200 else "error",
            "stopped_instances": stopped,
            "removed_previous": removed,
            "install_result": installed,
        }

    def update_model(
        self,
        *,
        model_id: str,
        modality: str = "",
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
        quality_tier: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/models/tag",
            payload={
                "model_id": model_id,
                "modality": modality or None,
                "add_tags": add_tags,
                "remove_tags": remove_tags,
                "quality_tier": quality_tier or None,
                "notes": notes or None,
            },
            timeout=15.0,
        )
        return {**data, "http_status": code}

    def quantize_model(self, *, model_id: str, target_quant: str = "Q4_K_M", dry_run: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/models/quantize",
            payload={"model_id": model_id, "target_quant": target_quant, "dry_run": bool(dry_run)},
            timeout=600.0,
        )
        return {**data, "http_status": code}

    def deduplicate_models(self, *, action: str = "hardlink", dry_run: bool = True) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        code, data = _mm_request(
            "POST",
            "/api/v1/models/dedup",
            payload={"action": action, "dry_run": bool(dry_run)},
            timeout=120.0,
        )
        return {**data, "http_status": code}

    # ── DELETE / REMOVE ───────────────────────────────────────────────────────

    def remove_model(
        self,
        *,
        model_id: str,
        delete_file: bool = False,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        err = self._require_mm(auto_start=True)
        if err:
            return err
        rec = self._find_model_record(model_id)
        resolved_id = rec["model_id"] if rec else model_id

        if not dry_run:
            # Stop any active managed instances for this model before removing
            _, st = _mm_request("GET", "/api/v1/status", timeout=8.0)
            for inst in (st.get("managed_instances") or []):
                if inst.get("model_id") == resolved_id:
                    self.stop_model(instance_id_or_model=inst["instance_id"], reason="removing_model")

        code, data = _mm_request(
            "POST",
            "/api/v1/models/remove",
            payload={"model_id": resolved_id, "delete_file": bool(delete_file), "dry_run": bool(dry_run)},
            timeout=30.0,
        )
        return {**data, "http_status": code}

    # ── WORKDAY STACKS ("BOSS OF THE MODEL WORK DAY") ─────────────────────────

    def _load_custom_stacks(self) -> dict[str, dict[str, Any]]:
        if not self.stacks_path.exists():
            return {}
        try:
            raw = json.loads(self.stacks_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except Exception:
            pass
        return {}

    def _save_custom_stacks(self, stacks: dict[str, dict[str, Any]]) -> None:
        self.config_store.ensure_dirs()
        self.stacks_path.write_text(json.dumps(stacks, indent=2), encoding="utf-8")

    def list_workday_stacks(self) -> list[dict[str, Any]]:
        merged = {k: dict(v) for k, v in DEFAULT_WORKDAY_STACKS.items()}
        for k, v in self._load_custom_stacks().items():
            merged[k] = {**v, "name": k, "builtin": k in DEFAULT_WORKDAY_STACKS}
        return list(merged.values())

    def save_workday_stack(
        self,
        *,
        name: str,
        items: list[str],
        description: str = "",
        auto_install: bool = False,
    ) -> dict[str, Any]:
        clean = (name or "").strip().lower().replace(" ", "-")
        if not clean:
            return {"status": "error", "error": "Stack name is required."}
        clean_items = [str(x).strip() for x in (items or []) if str(x).strip()]
        if not clean_items:
            return {"status": "error", "error": "At least one task or model is required in items."}
        custom = self._load_custom_stacks()
        entry = {
            "name": clean,
            "description": description.strip() or f"Custom workday model stack ({', '.join(clean_items)})",
            "items": clean_items,
            "auto_install": bool(auto_install),
            "updated_at": time.time(),
        }
        custom[clean] = entry
        self._save_custom_stacks(custom)
        return {"status": "saved", "stack": entry, "workday_stacks": self.list_workday_stacks()}

    def delete_workday_stack(self, *, name: str) -> dict[str, Any]:
        clean = (name or "").strip().lower()
        custom = self._load_custom_stacks()
        if clean not in custom:
            return {"status": "not_found", "name": clean, "note": "Built-in stacks cannot be deleted (you can override them via save_workday_stack)."}
        custom.pop(clean, None)
        self._save_custom_stacks(custom)
        return {"status": "deleted", "name": clean, "workday_stacks": self.list_workday_stacks()}

    def start_workday(
        self,
        *,
        stack_name: str = "daily-dev",
        items: list[str] | None = None,
        owner: str = "roshi-workday-boss",
        auto_install: bool = False,
        strategy: str = "check",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Start a full workday stack of models (or custom list) via Model Manager."""
        err = self._require_mm(auto_start=True, auto_install=(auto_install and not dry_run))
        if err:
            return err

        target_items = list(items or [])
        chosen_stack: dict[str, Any] | None = None
        if not target_items:
            all_stacks = {s["name"]: s for s in self.list_workday_stacks()}
            chosen_stack = all_stacks.get((stack_name or "daily-dev").strip().lower())
            if not chosen_stack:
                return {
                    "status": "not_found",
                    "error": f"Workday stack '{stack_name}' not found.",
                    "available_stacks": list(all_stacks.keys()),
                }
            target_items = list(chosen_stack.get("items") or [])
            if chosen_stack.get("auto_install"):
                auto_install = True

        results: list[dict[str, Any]] = []
        for item in target_items:
            res = self.ensure_model(
                task_or_model=item,
                owner=owner,
                auto_install=auto_install,
                auto_start=True,
                strategy=strategy,
                dry_run=dry_run,
            )
            results.append({"item": item, "result": res})

        ready_count = sum(
            1 for r in results if r["result"].get("status") in ("running", "started", "ready", "ok")
        )
        return {
            "status": "ok" if ready_count == len(results) else "partial",
            "stack": chosen_stack["name"] if chosen_stack else "custom",
            "requested": target_items,
            "ready_count": ready_count,
            "total": len(results),
            "results": results,
            "model_manager_url": f"{MODEL_MANAGER_URL}/",
        }

    def stop_workday(self, *, force: bool = False) -> dict[str, Any]:
        """End-of-day clean shutdown: stop all managed running model instances and reclaim GPU VRAM."""
        err = self._require_mm(auto_start=False)
        if err:
            return {"status": "ok", "stopped": [], "note": "Model Manager is already offline; nothing running."}
        _, st = _mm_request("GET", "/api/v1/status", timeout=8.0)
        instances = st.get("managed_instances") or []
        stopped: list[dict[str, Any]] = []
        for inst in instances:
            iid = inst.get("instance_id", "")
            if iid:
                stopped.append({
                    "instance_id": iid,
                    "model_name": inst.get("model_name", ""),
                    "result": self.stop_model(instance_id_or_model=iid, reason="workday_stop", force=force),
                })
        return {
            "status": "ok",
            "stopped_count": len(stopped),
            "stopped": stopped,
            "model_manager_url": f"{MODEL_MANAGER_URL}/",
        }
