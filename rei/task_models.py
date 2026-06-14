from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum


class TaskStatus(Enum):
    OPEN = "OPEN"
    DONE = "DONE"


@dataclass(frozen=True)
class Task:
    id: int
    title: str
    due_date: date | None
    priority: int
    status: TaskStatus
    tags: list[str]
    created_at: datetime | None
    completed_at: datetime | None


@dataclass(frozen=True)
class TaskQuery:
    priority: int | None = None
    tag: str | None = None
    due_before: date | None = None
