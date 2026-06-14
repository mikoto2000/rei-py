from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from rei.task_models import Task, TaskStatus


DEFAULT_TASK_LIST_ID = "@default"


@dataclass(frozen=True)
class GoogleTasksClient:
    api: Any
    task_list_id: str = DEFAULT_TASK_LIST_ID

    def add(self, title: str, due_date: date | None, priority: int, tags: list[str]) -> Task:
        payload = {"title": title}
        if due_date is not None:
            payload["due"] = _format_due_date(due_date)
        return _to_task(self.api.insert_task(self.task_list_id, payload))

    def list_open(self) -> list[Task]:
        return [_to_task(task) for task in self.api.list_tasks(self.task_list_id, False)]

    def complete(self, task_id: int) -> Task:
        provider_id = self._provider_id(task_id)
        return _to_task(self.api.update_task(self.task_list_id, provider_id, {"status": "completed"}))

    def update(
        self,
        task_id: int,
        title: str | None,
        due_date: date | None,
        priority: int | None,
        tags: list[str] | None,
    ) -> Task:
        provider_id = self._provider_id(task_id)
        payload: dict[str, Any] = {}
        if title is not None and title.strip():
            payload["title"] = title
        if due_date is not None:
            payload["due"] = _format_due_date(due_date)
        return _to_task(self.api.update_task(self.task_list_id, provider_id, payload))

    def update_deadline(self, task_id: int, due_date: date | None) -> Task:
        provider_id = self._provider_id(task_id)
        return _to_task(self.api.update_task(self.task_list_id, provider_id, {"due": _format_due_date(due_date)}))

    def delete(self, task_id: int) -> None:
        provider_id = self._provider_id(task_id)
        self.api.delete_task(self.task_list_id, provider_id)

    def authorize(self) -> None:
        if hasattr(self.api, "authorize"):
            self.api.authorize()

    def refresh_token(self) -> None:
        if hasattr(self.api, "refresh_token"):
            self.api.refresh_token()

    def _provider_id(self, task_id: int) -> str:
        for task in self.api.list_tasks(self.task_list_id, True):
            provider_id = str(task.get("id", ""))
            if stable_task_id(provider_id) == task_id:
                return provider_id
        raise RuntimeError(f"Google Task was not found: {task_id}")


def stable_task_id(task_id: str) -> int:
    value = 0
    for char in task_id:
        value = (31 * value + ord(char)) & 0xFFFFFFFF
    return value


def _to_task(task: dict[str, Any]) -> Task:
    status = TaskStatus.DONE if str(task.get("status", "")).lower() == "completed" else TaskStatus.OPEN
    return Task(
        id=stable_task_id(str(task.get("id", ""))),
        title=str(task.get("title") or "(no title)"),
        due_date=_parse_due_date(task.get("due")),
        priority=3,
        status=status,
        tags=[],
        created_at=_parse_datetime(task.get("updated")),
        completed_at=_parse_datetime(task.get("completed")),
    )


def _format_due_date(value: date | None) -> str | None:
    if value is None:
        return None
    return f"{value.isoformat()}T00:00:00.000Z"


def _parse_due_date(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
