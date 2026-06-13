from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


@dataclass(frozen=True)
class MemoryConsolidatorService:
    enabled: bool = True
    auto_trigger_message_threshold: int = 20
    auto_trigger_context_percent: int = 80
    search_max_injected: int = 3
    summarize_max_length: int = 2000
    conflict_timeout_seconds: int = 60

    def parse_candidates(self, llm_text: str | None) -> list[Memory]:
        if llm_text is None or not llm_text.strip():
            return []
        trimmed = llm_text.strip()
        if not trimmed.startswith("["):
            return []
        try:
            rows = json.loads(trimmed)
        except json.JSONDecodeError:
            return []
        if not isinstance(rows, list):
            return []
        now = datetime.now(timezone.utc)
        memories = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            content = _string_value(row.get("content"))
            if not content or not content.strip():
                continue
            memories.append(
                Memory(
                    id=None,
                    content=content,
                    type=_parse_type(_string_value(row.get("type"))),
                    scope=_parse_scope(_string_value(row.get("scope"))),
                    status=MemoryStatus.CANDIDATE,
                    confidence=_parse_confidence(row.get("confidence")),
                    expires_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )
        return memories

    def should_suggest_consolidation(self, message_count: int, context_length: int, context_limit: int) -> bool:
        if not self.enabled:
            return False
        if message_count >= self.auto_trigger_message_threshold:
            return True
        if context_limit <= 0:
            return False
        used_percent = int((context_length * 100.0) / context_limit)
        return used_percent >= self.auto_trigger_context_percent

    def select_prompt_memories(self, memories: list[Memory] | None) -> list[Memory]:
        if not memories:
            return []
        limit = max(1, self.search_max_injected)
        active = [memory for memory in memories if memory is not None and memory.status == MemoryStatus.ACTIVE]
        return sorted(active, key=lambda memory: memory.confidence, reverse=True)[:limit]


def _parse_type(value: str | None) -> MemoryType:
    try:
        return MemoryType(value.strip()) if value is not None else MemoryType.KNOWLEDGE
    except (AttributeError, ValueError):
        return MemoryType.KNOWLEDGE


def _parse_scope(value: str | None) -> MemoryScope:
    try:
        return MemoryScope(value.strip()) if value is not None else MemoryScope.SHORT_TERM
    except (AttributeError, ValueError):
        return MemoryScope.SHORT_TERM


def _parse_confidence(value: Any) -> float:
    if isinstance(value, (int, float)):
        return max(0.0, min(1.0, float(value)))
    return 0.7


def _string_value(value: Any) -> str | None:
    return None if value is None else str(value)
