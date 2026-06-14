from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ReminderService:
    connection_factory: Any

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
