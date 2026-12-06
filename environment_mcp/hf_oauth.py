"""Zero-dependency Hugging Face OAuth 2.0 + PKCE (S256) client for Roshi's Environment MCP.

Purpose:
  Provides a shared public Hugging Face OAuth Client ID for the Roshi MCP ecosystem so end users
  can click "Sign in with Hugging Face" from their localhost Marketplace Dashboard without having
  to manually create their own Hugging Face OAuth app or copy-paste personal access tokens.

Security:
  - Uses OAuth 2.0 Authorization Code Flow with PKCE (S256) — zero client secret embedded in code.
  - Stores user tokens strictly outside source repositories in ~/.roshi-environment-mcp/hf_auth.json
    with restrictive file permissions (0600 on POSIX).
  - Never returns or logs raw access_token / refresh_token values in status responses or MCP tools.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HF_AUTHORIZE_URL = "https://huggingface.co/oauth/authorize"
HF_TOKEN_URL = "https://huggingface.co/oauth/token"
HF_USERINFO_URL = "https://huggingface.co/oauth/userinfo"

# Public PKCE OAuth Client ID registered for Roshi's Environment MCP (safe to ship publicly; uses PKCE S256).
# Registered at https://huggingface.co/settings/applications/6b14799820b8464499d505bb (RIAEvangelist).
# Can be overridden via ROSHI_HF_OAUTH_CLIENT_ID env var or ~/.roshi-environment-mcp/config.json.
DEFAULT_HF_OAUTH_CLIENT_ID = "5993942b-855e-4856-bfc8-dcefdb55f47f"
DEFAULT_HF_OAUTH_SCOPES = ["openid", "profile", "read-repos"]


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def generate_pkce_pair() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


class HuggingFaceOAuthManager:
    def __init__(self, state_dir: Path, client_id: str = "") -> None:
        self.state_dir = state_dir
        self.auth_path = state_dir / "hf_auth.json"
        self._explicit_client_id = client_id
        self._pending: dict[str, dict[str, Any]] = {}

    def get_client_id(self) -> str:
        return (
            os.environ.get("ROSHI_HF_OAUTH_CLIENT_ID")
            or self._explicit_client_id
            or DEFAULT_HF_OAUTH_CLIENT_ID
        ).strip()

    def build_authorize_url(
        self,
        *,
        redirect_uri: str,
        scopes: list[str] | None = None,
        return_to: str = "dashboard",
    ) -> dict[str, Any]:
        client_id = self.get_client_id()
        if not client_id:
            return {
                "configured": False,
                "error": (
                    "Hugging Face OAuth Client ID is not configured yet. "
                    "Set ROSHI_HF_OAUTH_CLIENT_ID or deploy the official Roshi Environment Hugging Face OAuth app."
                ),
            }

        verifier, challenge = generate_pkce_pair()
        state = _b64url(secrets.token_bytes(24))
        scope_list = list(scopes or DEFAULT_HF_OAUTH_SCOPES)
        now = time.time()

        # Prune stale pending flows (> 15 min)
        for k in [k for k, v in self._pending.items() if now - v["created_at"] > 900]:
            self._pending.pop(k, None)

        self._pending[state] = {
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "scopes": scope_list,
            "return_to": (return_to or "dashboard").strip().lower(),
            "created_at": now,
        }

        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scope_list),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        url = f"{HF_AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"
        return {
            "configured": True,
            "authorize_url": url,
            "state": state,
            "redirect_uri": redirect_uri,
            "scopes": scope_list,
        }

    def exchange_code(self, *, code: str, state: str) -> dict[str, Any]:
        pending = self._pending.pop(state, None)
        if not pending:
            raise ValueError("Invalid or expired OAuth state parameter. Please restart Sign in with Hugging Face.")

        client_id = self.get_client_id()
        if not client_id:
            raise RuntimeError("Hugging Face OAuth Client ID is not configured.")

        form = urllib.parse.urlencode(
            {
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": code,
                "redirect_uri": pending["redirect_uri"],
                "code_verifier": pending["code_verifier"],
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            HF_TOKEN_URL,
            data=form,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-Agent": "roshi-environment-mcp/0.1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))

        access_token = str(token_data.get("access_token") or "")
        if not access_token:
            raise RuntimeError("Hugging Face token response did not include an access_token.")

        # Fetch user profile using the newly issued token
        userinfo: dict[str, Any] = {}
        try:
            u_req = urllib.request.Request(
                HF_USERINFO_URL,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                    "User-Agent": "roshi-environment-mcp/0.1.0",
                },
            )
            with urllib.request.urlopen(u_req, timeout=10) as u_resp:
                userinfo = json.loads(u_resp.read().decode("utf-8"))
        except Exception:
            userinfo = {}

        now = time.time()
        expires_in = int(token_data.get("expires_in") or 0)
        record = {
            "provider": "huggingface",
            "client_id": client_id,
            "access_token": access_token,
            "refresh_token": str(token_data.get("refresh_token") or ""),
            "token_type": str(token_data.get("token_type") or "Bearer"),
            "scope": str(token_data.get("scope") or " ".join(pending["scopes"])),
            "obtained_at": now,
            "expires_at": (now + expires_in) if expires_in else None,
            "user": {
                "sub": userinfo.get("sub", ""),
                "name": userinfo.get("name", ""),
                "preferred_username": userinfo.get("preferred_username", ""),
                "picture": userinfo.get("picture", ""),
                "profile": userinfo.get("profile", ""),
            },
        }
        self._save_record(record)
        out = self.get_public_status()
        out["return_to"] = pending.get("return_to", "dashboard")
        return out

    def save_manual_token(self, token: str) -> dict[str, Any]:
        """Verify and save a user-supplied Hugging Face Read token locally (0600)."""
        tok = (token or "").strip()
        if not tok:
            raise ValueError("Hugging Face token cannot be empty.")
        userinfo: dict[str, Any] = {}
        try:
            req = urllib.request.Request(
                "https://huggingface.co/api/whoami-v2",
                headers={
                    "Authorization": f"Bearer {tok}",
                    "Accept": "application/json",
                    "User-Agent": "roshi-environment-mcp/0.1.0",
                },
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
                if isinstance(raw, dict):
                    userinfo = {
                        "sub": str(raw.get("id") or ""),
                        "name": str(raw.get("fullname") or raw.get("name") or ""),
                        "preferred_username": str(raw.get("name") or ""),
                        "picture": str(raw.get("avatarUrl") or ""),
                    }
        except Exception as exc:
            raise RuntimeError(f"Could not verify Hugging Face token with huggingface.co: {exc}") from exc
        record = {
            "provider": "huggingface",
            "client_id": self.get_client_id(),
            "access_token": tok,
            "refresh_token": "",
            "token_type": "Bearer",
            "scope": "manual-token",
            "obtained_at": time.time(),
            "expires_at": None,
            "user": userinfo,
        }
        self._save_record(record)
        return self.get_public_status()

    def _save_record(self, record: dict[str, Any]) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.auth_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except Exception:
            pass
        tmp.replace(self.auth_path)

    def _load_record(self) -> dict[str, Any] | None:
        if not self.auth_path.exists():
            return None
        try:
            data = json.loads(self.auth_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def get_public_status(self) -> dict[str, Any]:
        """Return safe, secret-free Hugging Face OAuth status."""
        client_id = self.get_client_id()
        rec = self._load_record()
        if not rec or not rec.get("access_token"):
            return {
                "configured": bool(client_id),
                "client_id": client_id,
                "authenticated": False,
                "username": "",
                "name": "",
                "scopes": [],
                "expires_at": None,
                "auth_file": str(self.auth_path),
            }
        expires_at = rec.get("expires_at")
        expired = bool(expires_at and time.time() >= float(expires_at))
        user = rec.get("user") if isinstance(rec.get("user"), dict) else {}
        return {
            "configured": bool(client_id),
            "client_id": client_id,
            "authenticated": not expired,
            "expired": expired,
            "username": user.get("preferred_username") or user.get("name") or "",
            "name": user.get("name") or "",
            "picture": user.get("picture") or "",
            "profile": user.get("profile") or "",
            "scopes": str(rec.get("scope") or "").split(),
            "obtained_at": rec.get("obtained_at"),
            "expires_at": expires_at,
            "auth_file": str(self.auth_path),
        }

    def logout(self) -> dict[str, Any]:
        removed = False
        if self.auth_path.exists():
            self.auth_path.unlink(missing_ok=True)
            removed = True
        return {"status": "ok", "logged_out": True, "removed_local_token": removed}
