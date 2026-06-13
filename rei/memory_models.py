from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MemoryScope(Enum):
    SESSION = "SESSION"
    SHORT_TERM = "SHORT_TERM"
    PROJECT = "PROJECT"
    LONG_TERM = "LONG_TERM"
    PERMANENT = "PERMANENT"


class MemoryStatus(Enum):
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    ARCHIVED = "ARCHIVED"
    DELETED = "DELETED"


class MemoryType(Enum):
    USER_PREFERENCE = "USER_PREFERENCE"
    PROJECT_CONTEXT = "PROJECT_CONTEXT"
    DECISION = "DECISION"
    TASK = "TASK"
    KNOWLEDGE = "KNOWLEDGE"
    EPISODE_SUMMARY = "EPISODE_SUMMARY"
    TEMPORARY_CONTEXT = "TEMPORARY_CONTEXT"


@dataclass(frozen=True)
class Memory:
    id: str
    content: str
    type: MemoryType
    scope: MemoryScope
    status: MemoryStatus
    confidence: float
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime
