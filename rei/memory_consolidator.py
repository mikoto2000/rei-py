from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


@dataclass(frozen=True)
class MemoryConsolidatorService:
    llm_client: Callable[[str], str] | None = None
    conversation_history_repository: Any | None = None
    enabled: bool = True
    auto_trigger_message_threshold: int = 20
    auto_trigger_context_percent: int = 80
    search_max_injected: int = 3
    summarize_max_length: int = 2000
    conflict_timeout_seconds: int = 60

    def extract_candidates(self) -> list[Memory]:
        if self.conversation_history_repository is None:
            return []
        history = self.conversation_history_repository.find_recent_chat_history(limit=200)
        messages = [item.get("content", "") for item in history if item.get("content")]
        if not messages:
            return []
        llm_text = self._call_llm("次の会話から保存候補をJSON配列で返してください:\n" + "\n".join(messages))
        candidates = self.parse_candidates(llm_text)
        if candidates:
            return candidates
        return self._fallback_candidates(messages)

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

    def should_suggest_consolidation_now(self) -> bool:
        if self.conversation_history_repository is None:
            return False
        return self.should_suggest_consolidation(
            self.conversation_history_repository.count_messages(),
            0,
            0,
        )

    def select_prompt_memories(self, memories: list[Memory] | None) -> list[Memory]:
        if not memories:
            return []
        limit = max(1, self.search_max_injected)
        active = [memory for memory in memories if memory is not None and memory.status == MemoryStatus.ACTIVE]
        return sorted(active, key=lambda memory: memory.confidence, reverse=True)[:limit]

    def summarize(self, conversation: list[str] | None) -> str:
        if not conversation:
            return ""
        summary = self._call_llm("会話を要約してください:\n" + "\n".join(conversation))
        if summary is None:
            summary = ""
        return summary[: self.summarize_max_length]

    def _call_llm(self, prompt: str) -> str:
        if self.llm_client is None:
            return ""
        try:
            return self.llm_client(prompt)
        except Exception as error:
            raise RuntimeError("LLM 呼び出しに失敗しました") from error

    def _fallback_candidates(self, messages: list[str]) -> list[Memory]:
        now = datetime.now(timezone.utc)
        candidates = []
        for content in reversed(messages[-5:]):
            if content is None or not content.strip():
                continue
            candidates.append(
                Memory(
                    id=None,
                    content=content[:400],
                    type=MemoryType.KNOWLEDGE,
                    scope=MemoryScope.SHORT_TERM,
                    status=MemoryStatus.CANDIDATE,
                    confidence=0.7,
                    expires_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )
        return candidates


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
