import unittest
from datetime import date, datetime, timezone

from rei.task_models import Task, TaskQuery, TaskStatus
from rei.task_service import TASK_PERSISTENCE_BACKEND, TaskService, TaskServiceError


class FakeTaskClient:
    def __init__(self):
        self.calls = []
        self.tasks = [
            _task(1, "open soon", date(2026, 1, 2)),
            _task(2, "open late", date(2026, 2, 1)),
        ]
        self.error = None

    def add(self, title, due_date, priority, tags):
        self.calls.append(("add", title, due_date, priority, tags))
        if self.error:
            raise self.error
        return _task(3, title, due_date, priority=priority, tags=tags)

    def list_open(self):
        self.calls.append(("list_open",))
        if self.error:
            raise self.error
        return self.tasks

    def complete(self, task_id):
        self.calls.append(("complete", task_id))
        if self.error:
            raise self.error
        return _task(task_id, "done", status=TaskStatus.DONE)

    def update(self, task_id, title, due_date, priority, tags):
        self.calls.append(("update", task_id, title, due_date, priority, tags))
        if self.error:
            raise self.error
        return _task(task_id, title or "existing", due_date, priority=priority or 3, tags=tags or [])

    def update_deadline(self, task_id, due_date):
        self.calls.append(("update_deadline", task_id, due_date))
        if self.error:
            raise self.error
        return _task(task_id, "updated", due_date)

    def delete(self, task_id):
        self.calls.append(("delete", task_id))
        if self.error:
            raise self.error

    def authorize(self):
        self.calls.append(("authorize",))
        if self.error:
            raise self.error

    def refresh_token(self):
        self.calls.append(("refresh_token",))
        if self.error:
            raise self.error


class TaskServiceTest(unittest.TestCase):
    def test_persistence_policy_uses_google_tasks_as_authoritative_store(self):
        self.assertEqual("google_tasks", TASK_PERSISTENCE_BACKEND)

    def test_add_delegates_to_google_tasks_client(self):
        client = FakeTaskClient()
        service = TaskService(client)

        task = service.add("write tests", date(2026, 1, 3), 2, ["dev"])

        self.assertEqual("write tests", task.title)
        self.assertEqual([("add", "write tests", date(2026, 1, 3), 2, ["dev"])], client.calls)

    def test_list_open_applies_java_due_before_filter(self):
        client = FakeTaskClient()
        service = TaskService(client)

        tasks = service.list_open(TaskQuery(priority=1, tag="ignored", due_before=date(2026, 1, 31)))

        self.assertEqual([1], [task.id for task in tasks])
        self.assertEqual([("list_open",)], client.calls)

    def test_update_operations_delegate_to_client(self):
        client = FakeTaskClient()
        service = TaskService(client)

        service.complete(1)
        service.update(1, "renamed", date(2026, 1, 4), 1, ["home"])
        service.update_deadline(1, None)
        service.delete(1)

        self.assertEqual(
            [
                ("complete", 1),
                ("update", 1, "renamed", date(2026, 1, 4), 1, ["home"]),
                ("update_deadline", 1, None),
                ("delete", 1),
            ],
            client.calls,
        )

    def test_auth_operations_delegate_to_client(self):
        client = FakeTaskClient()
        service = TaskService(client)

        service.authorize()
        service.refresh_google_token()

        self.assertEqual([("authorize",), ("refresh_token",)], client.calls)

    def test_google_failures_are_wrapped_with_java_messages(self):
        client = FakeTaskClient()
        client.error = RuntimeError("boom")
        service = TaskService(client)

        with self.assertRaisesRegex(TaskServiceError, "Google Tasks へのタスク追加に失敗しました") as raised:
            service.add("fails", None, 3, [])

        self.assertIsInstance(raised.exception.__cause__, RuntimeError)

    def test_disabled_service_reports_java_disabled_message(self):
        service = TaskService(enabled=False)

        with self.assertRaisesRegex(TaskServiceError, "Google Task integration is disabled"):
            service.authorize()


def _task(task_id, title, due_date=None, priority=3, tags=None, status=TaskStatus.OPEN):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return Task(
        id=task_id,
        title=title,
        due_date=due_date,
        priority=priority,
        status=status,
        tags=tags or [],
        created_at=now,
        completed_at=now if status is TaskStatus.DONE else None,
    )


if __name__ == "__main__":
    unittest.main()
