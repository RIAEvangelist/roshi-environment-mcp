"""Configuration & path conventions for Roshi's Environment MCP."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_CATALOG_PATH = PLUGIN_ROOT / "registry" / "catalog.json"

DEFAULT_PORT = 8795
DEFAULT_HOST = "127.0.0.1"
CANONICAL_HOSTNAME = "roshi.env.local"
CANONICAL_BASE_URL = "https://roshi.env.local"
CANONICAL_DASHBOARD_URL = "https://roshi.env.local/"
OFFICIAL_REMOTE_CATALOG_URL = (
    "https://raw.githubusercontent.com/RIAEvangelist/roshi-environment-mcp/main/registry/catalog.json"
)


def default_state_dir() -> Path:
    env_dir = os.environ.get("ROSHI_ENVIRONMENT_STATE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".roshi-environment-mcp").resolve()


def default_antigravity_plugins_dir() -> Path:
    env_dir = os.environ.get("ROSHI_ANTIGRAVITY_PLUGINS_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".gemini" / "config" / "plugins").resolve()


def default_repo_scan_dirs() -> list[str]:
    candidates = [
        Path.home() / ".gemini" / "antigravity" / "scratch",
        Path.home() / "git",
        Path.home() / "Documents" / "GitHub",
        Path.home() / "Projects",
    ]
    seen: list[str] = []
    for p in candidates:
        s = str(p.resolve())
        if s not in seen:
            seen.append(s)
    return seen


@dataclass
class EnvironmentConfig:
    daemon_host: str = DEFAULT_HOST
    daemon_port: int = DEFAULT_PORT
    local_hostname: str = CANONICAL_HOSTNAME
    require_auth: bool = False
    mcp_http_enabled: bool = False
    default_install_hosts: list[str] = field(default_factory=lambda: ["antigravity"])
    repo_scan_dirs: list[str] = field(default_factory=default_repo_scan_dirs)
    github_owners: list[str] = field(default_factory=lambda: ["RIAEvangelist"])
    remote_catalog_urls: list[str] = field(default_factory=lambda: [OFFICIAL_REMOTE_CATALOG_URL])
    announce_to_agent_board: bool = True
    register_with_server_manager: bool = True
    warm_venv_on_install: bool = True
    preserve_data_on_uninstall: bool = True
    hf_oauth_client_id: str = ""
    install_profile: str = "core"
    auto_check_updates: bool = True
    update_check_interval_seconds: int = 1800
    auto_restart_on_update: bool = False

    @property
    def canonical_base_url(self) -> str:
        hn = (self.local_hostname or CANONICAL_HOSTNAME).strip().rstrip("/")
        return f"https://{hn}"

    @property
    def dashboard_url(self) -> str:
        return f"{self.canonical_base_url}/"

    @property
    def loopback_base_url(self) -> str:
        host = "127.0.0.1" if self.daemon_host in ("0.0.0.0", "::", "") else self.daemon_host
        return f"http://{host}:{self.daemon_port}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EnvironmentConfig":
        defaults = cls().to_dict()
        merged = {**defaults, **{k: v for k, v in data.items() if k in defaults}}
        return cls(**merged)


class ConfigStore:
    def __init__(self, state_dir: Path | None = None) -> None:
        self.state_dir = (state_dir or default_state_dir()).resolve()
        self.config_path = self.state_dir / "config.json"
        self.db_path = self.state_dir / "registry.db"
        self.plugins_db_path = self.state_dir / "plugins.db"
        self.sources_dir = self.state_dir / "sources"
        self.backups_dir = self.state_dir / "backups"
        self.pid_path = self.state_dir / "daemon.pid"
        self.log_path = self.state_dir / "daemon.log"

    def ensure_dirs(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.sources_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> EnvironmentConfig:
        self.ensure_dirs()
        if not self.config_path.exists():
            cfg = EnvironmentConfig()
            self.save(cfg)
            return cfg
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return EnvironmentConfig.from_dict(raw)
        except Exception:
            pass
        return EnvironmentConfig()

    def save(self, cfg: EnvironmentConfig) -> EnvironmentConfig:
        self.ensure_dirs()
        tmp = self.config_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cfg.to_dict(), indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.config_path)
        return cfg

    def update(self, **kwargs: Any) -> EnvironmentConfig:
        cfg = self.load()
        data = cfg.to_dict()
        for k, v in kwargs.items():
            if k in data and v is not None:
                data[k] = v
        return self.save(EnvironmentConfig.from_dict(data))
