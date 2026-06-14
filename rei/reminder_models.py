from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ReminderType(Enum):
    AT_TIME = "AT_TIME"
    BEFORE_TARGET = "BEFORE_TARGET"


@dataclass(frozen=True)
class Reminder:
    id: int
    message: str
    type: ReminderType
    remind_at: datetime
    target_at: datetime | None
    minutes_before: int | None
    notified: bool
    created_at: datetime
    notified_at: datetime | None
