from __future__ import annotations

import json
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
