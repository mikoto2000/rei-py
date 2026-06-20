from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import unquote, urlparse


@dataclass(frozen=True)
class McpServerDefinition:
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RunningMcpServer:
    definition: McpServerDefinition
    process: Any


class McpToolExecutionError(RuntimeError):
    pass


@dataclass(frozen=True)
class McpToolAdapter:
    server_name: str
    tool_name: str
    description: str
    call_tool: Any

    @property
    def name(self) -> str:
        return f"mcp_{self.server_name}_{self.tool_name}"

    def run(self, arguments: dict[str, Any] | None = None) -> Any:
        try:
            return self.call_tool(self.tool_name, arguments or {})
        except Exception as error:
            raise McpToolExecutionError(
                format_mcp_tool_execution_error(self.server_name, self.tool_name, error)
            ) from error


class McpStdioServerManager:
    def __init__(
        self,
        servers: list[McpServerDefinition],
        *,
        popen_factory=None,
        base_env: Mapping[str, str] | None = None,
    ):
        self.servers = servers
        self.popen_factory = popen_factory or subprocess.Popen
        self.base_env = dict(os.environ if base_env is None else base_env)
        self.running_servers: list[RunningMcpServer] = []

    def start_all(self) -> list[RunningMcpServer]:
        if self.running_servers:
            return list(self.running_servers)
        for server in self.servers:
            process = self.popen_factory(
                [server.command, *server.args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env={**self.base_env, **server.env},
            )
            self.running_servers.append(RunningMcpServer(server, process))
        return list(self.running_servers)

    def close(self) -> None:
        for running in reversed(self.running_servers):
            process = running.process
            process.terminate()
            try:
                process.wait(timeout=5)
            except (TimeoutError, subprocess.TimeoutExpired):
                process.kill()
        self.running_servers.clear()


def load_mcp_stdio_servers(config_location: str, *, cwd: Path | str | None = None) -> list[McpServerDefinition]:
    config_path = _resolve_file_location(config_location, Path.cwd() if cwd is None else Path(cwd))
    if not config_path.exists():
        return []
    loaded = json.loads(config_path.read_text(encoding="utf-8"))
    servers = loaded.get("mcpServers", {}) if isinstance(loaded, Mapping) else {}
    if not isinstance(servers, Mapping):
        return []
    return [
        _server_definition(name, value)
        for name, value in servers.items()
        if isinstance(value, Mapping) and str(value.get("command", "")).strip()
    ]


def _server_definition(name: str, value: Mapping[str, Any]) -> McpServerDefinition:
    args = value.get("args", [])
    env = value.get("env", {})
    return McpServerDefinition(
        name=str(name),
        command=str(value.get("command")),
        args=[str(arg) for arg in args] if isinstance(args, list) else [],
        env={str(key): str(item) for key, item in env.items()} if isinstance(env, Mapping) else {},
    )


def _resolve_file_location(location: str, cwd: Path) -> Path:
    if not location.startswith("file:"):
        raise ValueError("MCP stdio servers config must be a file: URI")
    raw = location.removeprefix("file:")
    parsed = urlparse(location)
    if parsed.scheme == "file" and parsed.netloc:
        path = Path(f"/{parsed.netloc}{unquote(parsed.path)}")
    else:
        path = Path(unquote(raw))
    return path if path.is_absolute() else cwd / path


def format_mcp_tool_execution_error(server_name: str, tool_name: str, error: Exception) -> str:
    return f"MCP tool execution failed: {server_name}/{tool_name}: {error}"
