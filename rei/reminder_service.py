from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from rei.reminder_models import Reminder, ReminderType


@dataclass
class ReminderService:
    connection_factory: Any
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def initialize_schema(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message TEXT NOT NULL,
                    type TEXT NOT NULL,
                    remind_at TEXT NOT NULL,
                    remind_at_epoch INTEGER,
                    target_at TEXT,
                    minutes_before INTEGER,
                    notified INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    notified_at TEXT
                )
                """
            )
            connection.commit()

    def add_at(self, message: str, remind_at: datetime) -> Reminder:
        return self._insert(message, ReminderType.AT_TIME, remind_at, None, None)

    def add_before(self, message: str, target_at: datetime, minutes_before: int) -> Reminder:
        return self._insert(
            message,
            ReminderType.BEFORE_TARGET,
            target_at - _minutes(minutes_before),
            target_at,
            minutes_before,
        )

    def list_active(self) -> list[Reminder]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, message, type, remind_at, remind_at_epoch, target_at, minutes_before, notified, created_at, notified_at
                FROM reminders
                WHERE notified = 0
                ORDER BY remind_at_epoch ASC, id ASC
                """
            ).fetchall()
        return [_map_reminder(row) for row in rows]

    def find_due(self, now: datetime) -> list[Reminder]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, message, type, remind_at, remind_at_epoch, target_at, minutes_before, notified, created_at, notified_at
                FROM reminders
                WHERE notified = 0 AND remind_at_epoch <= ?
                ORDER BY remind_at_epoch ASC, id ASC
                """,
                (_to_epoch_millis(now),),
            ).fetchall()
        return [_map_reminder(row) for row in rows]

    def mark_notified(self, reminder_id: int, notified_at: datetime) -> Reminder:
        with self.connection_factory.connect() as connection:
            connection.execute(
                "UPDATE reminders SET notified = 1, notified_at = ? WHERE id = ?",
                (_format_datetime(notified_at), reminder_id),
            )
            connection.commit()
        return self._find_by_id(reminder_id)

    def delete(self, reminder_id: int) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            connection.commit()

    def _insert(
        self,
        message: str,
        reminder_type: ReminderType,
        remind_at: datetime,
        target_at: datetime | None,
        minutes_before: int | None,
    ) -> Reminder:
        created_at = self.now_factory()
        with self.connection_factory.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO reminders (message, type, remind_at, remind_at_epoch, target_at, minutes_before, notified, created_at, notified_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?, NULL)
                """,
                (
                    message,
                    reminder_type.value,
                    _format_datetime(remind_at),
                    _to_epoch_millis(remind_at),
                    None if target_at is None else _format_datetime(target_at),
                    minutes_before,
                    _format_datetime(created_at),
                ),
            )
            connection.commit()
            reminder_id = cursor.lastrowid
        return Reminder(reminder_id, message, reminder_type, remind_at, target_at, minutes_before, False, created_at, None)

    def _find_by_id(self, reminder_id: int) -> Reminder:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                """
                SELECT id, message, type, remind_at, remind_at_epoch, target_at, minutes_before, notified, created_at, notified_at
                FROM reminders
                WHERE id = ?
                """,
                (reminder_id,),
            ).fetchone()
        if row is None:
            raise RuntimeError(f"Reminder was not found: {reminder_id}")
        return _map_reminder(row)


def _map_reminder(row) -> Reminder:
    return Reminder(
        id=row[0],
        message=row[1],
        type=ReminderType(row[2]),
        remind_at=_parse_datetime(row[3]),
        target_at=None if row[5] is None else _parse_datetime(row[5]),
        minutes_before=row[6],
        notified=bool(row[7]),
        created_at=_parse_datetime(row[8]),
        notified_at=None if row[9] is None else _parse_datetime(row[9]),
    )


def _format_datetime(value: datetime) -> str:
    return value.isoformat()


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _to_epoch_millis(value: datetime) -> int:
    return int(value.timestamp() * 1000)


def _minutes(value: int):
    from datetime import timedelta

    return timedelta(minutes=value)
