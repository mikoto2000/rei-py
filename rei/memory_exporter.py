from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExportResult:
    latest_md: Path
    dated_md: Path
    dated_jsonl: Path
    count: int


@dataclass(frozen=True)
class MemoryExporter:
    memory_service: Any
    clock: Callable[[], datetime] = datetime.now

    def export(self, export_directory: Path) -> ExportResult:
        export_directory.mkdir(parents=True, exist_ok=True)
        memories = self.memory_service.list_active_with_expiry_check()
        timestamp = self.clock().strftime("%Y%m%d-%H%M%S")
        latest_md = export_directory / "latest.md"
        dated_md = export_directory / f"memory-{timestamp}.md"
        dated_jsonl = export_directory / f"memory-{timestamp}.jsonl"

        markdown = _to_markdown(memories)
        latest_md.write_text(markdown, encoding="utf-8")
        dated_md.write_text(markdown, encoding="utf-8")
        dated_jsonl.write_text(_to_jsonl(memories), encoding="utf-8")
        return ExportResult(latest_md, dated_md, dated_jsonl, len(memories))


def _to_markdown(memories) -> str:
    lines = ["# Memories", ""]
    for memory in memories:
        lines.append(f"- {memory.id} [{memory.type.value}] {memory.content}")
    return "\n".join(lines) + "\n"


def _to_jsonl(memories) -> str:
    return "".join(json.dumps(_jsonable(asdict(memory)), ensure_ascii=False) + "\n" for memory in memories)


def _jsonable(value):
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    return value
