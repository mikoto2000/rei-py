from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from rei.settings import Settings


@dataclass(frozen=True)
class GoogleCalendarEventSummary:
    id: str
    summary: str
    start: str
    end: str
    location: str
    status: str


@dataclass(frozen=True)
class GoogleCalendarService:
    settings: Settings
    client: Any

    def authorize(self, force_reauthorize: bool = True) -> None:
        self._ensure_enabled()
        self.client.authorize(force_reauthorize)

    def refresh_token(self) -> None:
        self._ensure_enabled()
        self.client.refresh_token()

    def list_events(self, start: datetime, end: datetime) -> list[GoogleCalendarEventSummary]:
        self._ensure_enabled()
        return list(self.client.list_events(self.default_calendar_id(), start, end))

    def list_events_for_date(self, target_date: date) -> list[GoogleCalendarEventSummary]:
        start = datetime.combine(target_date, time.min, tzinfo=self.zone_info())
        end = start + timedelta(days=1)
        return self.list_events(start, end)

    def create_event(
        self,
        summary: str,
        start: datetime,
        end: datetime,
        location: str | None,
        description: str | None,
    ) -> GoogleCalendarEventSummary:
        self._ensure_enabled()
        if not end > start:
            raise ValueError("end must be after start")
        return self.client.create_event(
            self.default_calendar_id(),
            summary,
            start,
            end,
            _blank_to_none(location),
            _blank_to_none(description),
        )

    def parse_datetime(self, value: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError(
                "日時の形式が不正です。ISO-8601 形式で指定してください。例: "
                "2026-03-23T09:00:00+09:00 または 2026-03-23T09:00:00"
            ) from error
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=self.zone_info())
        return parsed

    def zone_info(self):
        if self.settings.google_calendar_time_zone.strip():
            return ZoneInfo(self.settings.google_calendar_time_zone)
        return datetime.now().astimezone().tzinfo or timezone.utc

    def default_calendar_id(self) -> str:
        configured = self.settings.google_calendar_default_calendar_id
        return configured if configured.strip() else "primary"

    def _ensure_enabled(self) -> None:
        if not self.settings.google_calendar_enabled:
            raise RuntimeError("Google Calendar integration is disabled")


def _blank_to_none(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return value
