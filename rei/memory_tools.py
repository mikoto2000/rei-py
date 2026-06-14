from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


@dataclass(frozen=True)
class MemoryTools:
    memory_service: Any

    def memory_list(self):
        return self.memory_service.list_active_with_expiry_check()

    def memory_search(self, query: str, limit: int = 10):
        return self.memory_service.search(query, limit)

    def memory_save(
        self,
        content: str,
        type: str = "KNOWLEDGE",
        scope: str = "SHORT_TERM",
        confidence: float = 0.8,
    ):
        return self.memory_service.save(
            Memory(
                id=None,
                content=content,
                type=MemoryType(type),
                scope=MemoryScope(scope),
                status=MemoryStatus.CANDIDATE,
                confidence=confidence,
                expires_at=None,
                created_at=None,
                updated_at=None,
            )
        )

    def memory_forget(self, memory_id: str) -> bool:
        return self.memory_service.update_status(memory_id, MemoryStatus.DELETED)
