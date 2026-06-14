from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class TaskTools:
    task_service: Any

    def task_list(self):
        return self.task_service.list_open()

    def task_create(self, title: str, dueDate: str | None, priority: int, tags: list[str] | None):
        return self.task_service.add(title, _parse_optional_date(dueDate), priority, [] if tags is None else tags)

    def task_update(
        self,
        id: int,
        title: str | None,
        dueDate: str | None,
        priority: int | None,
        tags: list[str] | None,
    ):
        return self.task_service.update(id, title, _parse_optional_date(dueDate), priority, tags)

    def task_complete(self, id: int):
        return self.task_service.complete(id)

    def task_update_deadline(self, id: int, dueDate: str | None):
        return self.task_service.update_deadline(id, _parse_optional_date(dueDate))

    def task_delete(self, id: int) -> None:
        self.task_service.delete(id)


def _parse_optional_date(value: str | None) -> date | None:
    if value is None or not value.strip():
        return None
    return date.fromisoformat(value)
