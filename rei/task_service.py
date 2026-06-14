from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from datetime import date
from typing import Protocol, TypeVar

from rei.task_models import Task, TaskQuery


TASK_PERSISTENCE_BACKEND = "google_tasks"

T = TypeVar("T")


class TaskClient(Protocol):
    def add(self, title: str, due_date: date | None, priority: int, tags: Sequence[str]) -> Task:
        raise NotImplementedError

    def list_open(self) -> Iterable[Task]:
        raise NotImplementedError

    def complete(self, task_id: int) -> Task:
        raise NotImplementedError

    def update(
        self,
        task_id: int,
        title: str | None,
        due_date: date | None,
        priority: int | None,
        tags: Sequence[str] | None,
    ) -> Task:
        raise NotImplementedError

    def update_deadline(self, task_id: int, due_date: date | None) -> Task:
        raise NotImplementedError

    def delete(self, task_id: int) -> None:
        raise NotImplementedError

    def authorize(self) -> None:
        raise NotImplementedError

    def refresh_token(self) -> None:
        raise NotImplementedError


class TaskServiceError(RuntimeError):
    pass


class DisabledTaskClient:
    def _raise_disabled(self):
        raise RuntimeError("Google Task integration is disabled")

    def add(self, title, due_date, priority, tags):
        self._raise_disabled()

    def list_open(self):
        self._raise_disabled()

    def complete(self, task_id):
        self._raise_disabled()

    def update(self, task_id, title, due_date, priority, tags):
        self._raise_disabled()

    def update_deadline(self, task_id, due_date):
        self._raise_disabled()

    def delete(self, task_id):
        self._raise_disabled()

    def authorize(self):
        self._raise_disabled()

    def refresh_token(self):
        self._raise_disabled()


class TaskService:
    def __init__(self, client: TaskClient | None = None, enabled: bool = True):
        self.client = client if enabled else DisabledTaskClient()
        if self.client is None:
            self.client = DisabledTaskClient()

    def add(self, title: str, due_date: date | None, priority: int, tags: Sequence[str]) -> Task:
        return self._wrap(
            "Google Tasks へのタスク追加に失敗しました",
            lambda: self.client.add(title, due_date, priority, list(tags)),
        )

    def list_open(self, query: TaskQuery | None = None) -> list[Task]:
        query = query or TaskQuery()
        tasks = self._wrap("Google Tasks の一覧取得に失敗しました", lambda: list(self.client.list_open()))
        if query.due_before is None:
            return tasks
        return [task for task in tasks if task.due_date is not None and task.due_date <= query.due_before]

    def complete(self, task_id: int) -> Task:
        return self._wrap("Google Tasks の完了更新に失敗しました", lambda: self.client.complete(task_id))

    def update(
        self,
        task_id: int,
        title: str | None,
        due_date: date | None,
        priority: int | None,
        tags: Sequence[str] | None,
    ) -> Task:
        normalized_tags = list(tags) if tags is not None else None
        return self._wrap(
            "Google Tasks の更新に失敗しました",
            lambda: self.client.update(task_id, title, due_date, priority, normalized_tags),
        )

    def update_deadline(self, task_id: int, due_date: date | None) -> Task:
        return self._wrap("Google Tasks の期限更新に失敗しました", lambda: self.client.update_deadline(task_id, due_date))

    def delete(self, task_id: int) -> None:
        return self._wrap("Google Tasks の削除に失敗しました", lambda: self.client.delete(task_id))

    def authorize(self) -> None:
        return self._wrap("Google Task integration is disabled", self.client.authorize)

    def refresh_google_token(self) -> None:
        return self._wrap("Google Tasks のトークン更新に失敗しました", self.client.refresh_token)

    def _wrap(self, message: str, operation: Callable[[], T]) -> T:
        try:
            return operation()
        except Exception as error:
            if str(error) == "Google Task integration is disabled":
                raise TaskServiceError(str(error)) from error
            raise TaskServiceError(message) from error
