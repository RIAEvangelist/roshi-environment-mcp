"""Opt-in MCP Streamable HTTP (/mcp) JSON-RPC 2.0 handler for Harvey BYOMCP & remote AI hosts.

Security & compliance contract:
  - Disabled by default (`mcp_http_enabled=False` / `ROSHI_ENVIRONMENT_MCP_HTTP` unset).
  - When enabled, loopback connections follow standard daemon auth; ANY non-loopback
    connection (LAN / remote Harvey BYOMCP / OAuth gateway) requires `intranet` mode AND
    a valid `Authorization: Bearer <token>` header (fail-closed, even if `require_auth` is off).
  - Supports MCP Streamable HTTP (`POST /mcp`, `DELETE /mcp`, `405` on `GET /mcp`) with
    `Mcp-Session-Id` lifecycle and full tool discovery/invocation bound to the daemon context.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import uuid
from typing import Any, Mapping

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - fallback for mcp 1.x environments
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[assignment]

from . import __version__

SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")


def is_mcp_http_enabled(ctx: Any, *, explicit_flag: bool | None = None) -> bool:
    """Return True only when Streamable HTTP `/mcp` is explicitly opted in."""
    if explicit_flag is not None:
        return bool(explicit_flag)
    env_raw = os.environ.get("ROSHI_ENVIRONMENT_MCP_HTTP", "").strip().lower()
    if env_raw in ("1", "true", "yes", "on"):
        return True
    if env_raw in ("0", "false", "no", "off"):
        return False
    return bool(getattr(ctx.config_store.load(), "mcp_http_enabled", False))


class StreamableHttpMcpHandler:
    """JSON-RPC 2.0 MCP Streamable HTTP dispatcher bound to an `EnvironmentDaemonContext`."""

    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx
        self._lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}
        self._mcp: Any = None
        self._tools: dict[str, Any] = {}
        self._tool_schemas: list[dict[str, Any]] | None = None

    def _ensure_server(self) -> None:
        if self._mcp is not None:
            return
        with self._lock:
            if self._mcp is not None:
                return
            from .server import MCP_INSTRUCTIONS, register_tools

            mcp_inst = MCPServer(name="roshi-environment-mcp", instructions=MCP_INSTRUCTIONS)
            tools_map = register_tools(
                mcp_inst,
                config_store=self.ctx.config_store,
                db=self.ctx.db,
                catalog=self.ctx.catalog,
                tracker=self.ctx.tracker,
                installer=self.ctx.installer,
                updater=self.ctx.updater,
                models_boss=self.ctx.models_boss,
                hf_oauth=self.ctx.hf_oauth,
                dynamic_config_store=False,
            )
            self._mcp = mcp_inst
            self._tools = tools_map

    def list_tool_descriptors(self) -> list[dict[str, Any]]:
        self._ensure_server()
        if self._tool_schemas is not None:
            return list(self._tool_schemas)
        listed = asyncio.run(self._mcp.list_tools())
        descriptors: list[dict[str, Any]] = []
        for tool in listed:
            schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {
                "type": "object",
                "properties": {},
            }
            item: dict[str, Any] = {
                "name": str(tool.name),
                "description": str(getattr(tool, "description", "") or ""),
                "inputSchema": schema,
            }
            ann = getattr(tool, "annotations", None)
            if ann is not None and hasattr(ann, "model_dump"):
                dumped = ann.model_dump(exclude_none=True)
                if dumped:
                    item["annotations"] = dumped
            descriptors.append(item)
        self._tool_schemas = descriptors
        return list(descriptors)

    def _jsonrpc_error(self, req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        err: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": err}

    def _dispatch_single(
        self,
        msg: Any,
        incoming_session_id: str,
    ) -> tuple[dict[str, Any] | None, str]:
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            req_id = msg.get("id") if isinstance(msg, dict) else None
            return self._jsonrpc_error(req_id, -32600, "Invalid Request: expected JSON-RPC 2.0 object."), incoming_session_id

        method = msg["method"].strip()
        params = msg.get("params")
        if params is None:
            params = {}
        has_id = "id" in msg
        req_id = msg.get("id")

        if method.startswith("notifications/"):
            return None, incoming_session_id

        if not has_id:
            return None, incoming_session_id

        if not isinstance(params, dict):
            return self._jsonrpc_error(req_id, -32602, "Invalid params: expected JSON object."), incoming_session_id

        if method == "initialize":
            client_proto = str(params.get("protocolVersion") or "").strip()
            proto = client_proto if client_proto in SUPPORTED_PROTOCOL_VERSIONS else "2025-03-26"
            sid = uuid.uuid4().hex
            with self._lock:
                self._sessions[sid] = {
                    "protocolVersion": proto,
                    "clientInfo": params.get("clientInfo") or {},
                }
            self._ensure_server()
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": proto,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {
                            "name": "roshi-environment-mcp",
                            "title": "Roshi's Environment MCP",
                            "version": __version__,
                        },
                        "instructions": str(getattr(self._mcp, "instructions", "") or ""),
                    },
                },
                sid,
            )

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}, incoming_session_id

        if method == "tools/list":
            tools = self.list_tool_descriptors()
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}, incoming_session_id

        if method == "tools/call":
            self._ensure_server()
            tool_name = str(params.get("name") or "").strip()
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not tool_name or tool_name not in self._tools:
                return self._jsonrpc_error(req_id, -32602, f"Unknown MCP tool '{tool_name}'."), incoming_session_id
            if not isinstance(arguments, dict):
                return self._jsonrpc_error(req_id, -32602, "Tool arguments must be a JSON object."), incoming_session_id
            fn = self._tools[tool_name]
            try:
                out = fn(**arguments)
                structured = out if isinstance(out, dict) else {"result": out}
                text_body = json.dumps(out, indent=2, default=str)
                return (
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": text_body}],
                            "structuredContent": structured,
                            "isError": False,
                        },
                    },
                    incoming_session_id,
                )
            except TypeError as exc:
                return self._jsonrpc_error(req_id, -32602, f"Invalid tool arguments: {exc}"), incoming_session_id
            except Exception as exc:
                return (
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": str(exc)}],
                            "isError": True,
                        },
                    },
                    incoming_session_id,
                )

        return self._jsonrpc_error(req_id, -32601, f"Method '{method}' not found."), incoming_session_id

    def handle_post(
        self,
        raw_body: bytes,
        headers: Mapping[str, Any],
    ) -> tuple[int, dict[str, str], bytes]:
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            err = self._jsonrpc_error(None, -32700, f"Parse error: {exc}")
            return 400, {"Content-Type": "application/json; charset=utf-8"}, json.dumps(err).encode("utf-8")

        incoming_sid = str(headers.get("Mcp-Session-Id") or headers.get("mcp-session-id") or "").strip()
        session_id = incoming_sid

        if isinstance(payload, list):
            if not payload:
                err = self._jsonrpc_error(None, -32600, "Invalid Request: empty JSON-RPC batch.")
                return 400, {"Content-Type": "application/json; charset=utf-8"}, json.dumps(err).encode("utf-8")
            responses: list[dict[str, Any]] = []
            for item in payload:
                resp, session_id = self._dispatch_single(item, session_id)
                if resp is not None:
                    responses.append(resp)
            extra = {"Mcp-Session-Id": session_id} if session_id else {}
            if not responses:
                return 202, extra, b""
            return (
                200,
                {"Content-Type": "application/json; charset=utf-8", **extra},
                json.dumps(responses).encode("utf-8"),
            )

        resp, session_id = self._dispatch_single(payload, session_id)
        extra = {"Mcp-Session-Id": session_id} if session_id else {}
        if resp is None:
            return 202, extra, b""

        accept = str(headers.get("Accept") or "").lower()
        if "text/event-stream" in accept and "application/json" not in accept:
            sse_bytes = f"event: message\ndata: {json.dumps(resp)}\n\n".encode("utf-8")
            return 200, {"Content-Type": "text/event-stream; charset=utf-8", **extra}, sse_bytes

        return (
            200,
            {"Content-Type": "application/json; charset=utf-8", **extra},
            json.dumps(resp).encode("utf-8"),
        )

    def handle_delete(self, headers: Mapping[str, Any]) -> tuple[int, dict[str, str], bytes]:
        sid = str(headers.get("Mcp-Session-Id") or headers.get("mcp-session-id") or "").strip()
        if sid:
            with self._lock:
                self._sessions.pop(sid, None)
        return 200, {"Content-Type": "application/json; charset=utf-8"}, json.dumps({"status": "closed"}).encode("utf-8")
