import unittest
from datetime import date, datetime, timezone

from rei.task_models import Task, TaskStatus
from rei.task_tools import TaskTools


class FakeTaskService:
    def __init__(self):
        self.calls = []
        self.task = _task(1, "資料作成", date(2026, 4, 3), 2, ["sales", "document"])

    def list_open(self):
        self.calls.append(("list_open",))
        return [self.task]

    def add(self, title, due_date, priority, tags):
        self.calls.append(("add", title, due_date, priority, tags))
        return self.task

    def update(self, task_id, title, due_date, priority, tags):
        self.calls.append(("update", task_id, title, due_date, priority, tags))
        return self.task

    def complete(self, task_id):
        self.calls.append(("complete", task_id))
        return self.task

    def update_deadline(self, task_id, due_date):
        self.calls.append(("update_deadline", task_id, due_date))
        return self.task

    def delete(self, task_id):
        self.calls.append(("delete", task_id))


class TaskToolsTest(unittest.TestCase):
    def test_task_create_and_list_delegate_to_service(self):
        service = FakeTaskService()
        tools = TaskTools(service)

        created = tools.task_create("資料作成", "2026-04-03", 2, ["sales", "document"])
        listed = tools.task_list()

        self.assertIs(service.task, created)
        self.assertEqual([service.task], listed)
        self.assertEqual(
            [
                ("add", "資料作成", date(2026, 4, 3), 2, ["sales", "document"]),
                ("list_open",),
            ],
            service.calls,
        )

    def test_task_create_uses_empty_tag_list_when_none(self):
        service = FakeTaskService()
        tools = TaskTools(service)

        tools.task_create("タグなし", None, 3, None)

        self.assertEqual([("add", "タグなし", None, 3, [])], service.calls)

    def test_task_update_passes_none_values_as_is(self):
        service = FakeTaskService()
        tools = TaskTools(service)

        tools.task_update(7, None, None, 1, None)

        self.assertEqual([("update", 7, None, None, 1, None)], service.calls)

    def test_update_complete_deadline_and_delete_delegate_to_service(self):
        service = FakeTaskService()
        tools = TaskTools(service)

        tools.task_update(3, "要件更新", "2026-04-10", 1, ["urgent"])
        tools.task_complete(2)
        tools.task_update_deadline(4, "")
        tools.task_delete(5)

        self.assertEqual(
            [
                ("update", 3, "要件更新", date(2026, 4, 10), 1, ["urgent"]),
                ("complete", 2),
                ("update_deadline", 4, None),
                ("delete", 5),
            ],
            service.calls,
        )

    def test_task_create_rethrows_service_failure(self):
        class FailingTaskService(FakeTaskService):
            def add(self, title, due_date, priority, tags):
                raise RuntimeError("Google Task integration is disabled")

        tools = TaskTools(FailingTaskService())

        with self.assertRaisesRegex(RuntimeError, "Google Task integration is disabled"):
            tools.task_create("資料作成", None, 3, None)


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
