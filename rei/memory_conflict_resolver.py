from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from rei.memory_models import Memory


class ConflictType(Enum):
    NONE = "NONE"
    DUPLICATE = "DUPLICATE"
    CONTRADICTION = "CONTRADICTION"


@dataclass(frozen=True)
class ConflictResult:
    type: ConflictType
    conflicting: Memory | None
    similarity_score: float


class MemoryConflictResolver:
    def check(self, candidate: Memory | None, existing_memories: list[Memory] | None) -> ConflictResult:
        if candidate is None or not existing_memories:
            return ConflictResult(ConflictType.NONE, None, 0.0)
        best = None
        best_score = 0.0
        for memory in existing_memories:
            score = self.compute_similarity(candidate.content, memory.content)
            if score > best_score:
                best_score = score
                best = memory
        if best_score >= 0.95:
            return ConflictResult(ConflictType.DUPLICATE, best, best_score)
        if best_score >= 0.8:
            return ConflictResult(ConflictType.CONTRADICTION, best, best_score)
        return ConflictResult(ConflictType.NONE, best, best_score)

    def compute_similarity(self, left: str | None, right: str | None) -> float:
        left_terms = _terms(left)
        right_terms = _terms(right)
        if not left_terms and not right_terms:
            return 1.0
        union = left_terms | right_terms
        if not union:
            return 0.0
        return len(left_terms & right_terms) / len(union)


def _terms(content: str | None) -> set[str]:
    if content is None or not content.strip():
        return set()
    return {token for token in re.split(r"[^\w]+", content.lower()) if token}
