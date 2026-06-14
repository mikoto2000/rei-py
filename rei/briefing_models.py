from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from rei.feed_models import FeedBriefingItem
from rei.google_calendar import GoogleCalendarEventSummary
from rei.reminder_models import Reminder
from rei.task_models import Task


@dataclass(frozen=True)
class BriefingContext:
    date: date
    events: list[GoogleCalendarEventSummary]
    open_tasks: list[Task]
    overdue_tasks: list[Task]
    related_documents: list[str]
    feed_items: list[FeedBriefingItem]
    interest_updates: list[str]
    reminders: list[Reminder] = field(default_factory=list)


@dataclass(frozen=True)
class BriefingNarration:
    overview: str
    caution_points: list[str]
    next_actions: list[str]


@dataclass(frozen=True)
class DailyBriefing:
    date: date
    events: list[GoogleCalendarEventSummary]
    open_tasks: list[Task]
    overdue_tasks: list[Task]
    related_documents: list[str]
    feed_items: list[FeedBriefingItem]
    interest_updates: list[str]
    overview: str
    caution_points: list[str]
    next_actions: list[str]
    reminders: list[Reminder] = field(default_factory=list)
