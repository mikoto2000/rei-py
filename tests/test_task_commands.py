import io
import unittest
from datetime import date, datetime, timezone

from rei.commands import CommandRegistry
from rei.task_models import Task, TaskQuery, TaskStatus
from rei.task_commands import register_task_commands


class FakeTaskService:
    def __init__(self):
        self.calls = []

    def authorize(self):
        self.calls.append(("authorize",))

    def add(self, title, due_date, priority, tags):
        self.calls.append(("add", title, due_date, priority, tags))
        return _task(1, title, due_date, priority, tags)

    def list_open(self, query=None):
        self.calls.append(("list_open", query))
        return [_task(2, "定例MTG", None, 1, ["meeting"])]

    def complete(self, task_id):
        self.calls.append(("complete", task_id))
        return _task(task_id, "メール返信", status=TaskStatus.DONE)

    def delete(self, task_id):
        self.calls.append(("delete", task_id))


class TaskCommandsTest(unittest.TestCase):
    def test_task_auth_delegates_to_service(self):
        service = FakeTaskService()
        registry = CommandRegistry()
        register_task_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task auth", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("authorize",)], service.calls)
        self.assertEqual("Google Tasks の認可が完了しました\n", stdout.getvalue())

    def test_task_add_delegates_to_service(self):
        service = FakeTaskService()
        registry = CommandRegistry()
        register_task_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/task add --due 2026-03-31 --priority 2 --tag backend --tag review 設計 レビュー",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            [("add", "設計 レビュー", date(2026, 3, 31), 2, ["backend", "review"])],
            service.calls,
        )
        self.assertEqual("追加: 1 | 設計 レビュー\n", stdout.getvalue())

    def test_task_add_prints_user_facing_error(self):
        class FailingTaskService(FakeTaskService):
            def add(self, title, due_date, priority, tags):
                raise RuntimeError("Google Task integration is disabled")

        registry = CommandRegistry()
        register_task_commands(registry, FailingTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task add 設計レビュー", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(
            "[error] Google Tasks へのタスク追加に失敗しました: Google Task integration is disabled\n",
            stdout.getvalue(),
        )

    def test_task_list_prints_user_facing_error(self):
        class FailingTaskService(FakeTaskService):
            def list_open(self, query=None):
                raise RuntimeError("Google Tasks の一覧取得に失敗しました")

        registry = CommandRegistry()
        register_task_commands(registry, FailingTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("[error] Google Tasks の一覧取得に失敗しました\n", stdout.getvalue())

    def test_task_list_prints_tasks_and_builds_query(self):
        service = FakeTaskService()
        registry = CommandRegistry()
        register_task_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/task list --priority 2 --tag backend --due-before 2026-03-31",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            [("list_open", TaskQuery(priority=2, tag="backend", due_before=date(2026, 3, 31)))],
            service.calls,
        )
        self.assertEqual("2 | 1 |  | 定例MTG | meeting\n", stdout.getvalue())

    def test_task_list_prints_empty_message(self):
        class EmptyTaskService(FakeTaskService):
            def list_open(self, query=None):
                return []

        registry = CommandRegistry()
        register_task_commands(registry, EmptyTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("未完了タスクはありません\n", stdout.getvalue())

    def test_task_done_delegates_to_service(self):
        service = FakeTaskService()
        registry = CommandRegistry()
        register_task_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task done 10", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("complete", 10)], service.calls)
        self.assertEqual("完了: 10 | メール返信\n", stdout.getvalue())

    def test_task_done_prints_user_facing_error(self):
        class FailingTaskService(FakeTaskService):
            def complete(self, task_id):
                raise RuntimeError("Google Task was not found: 10")

        registry = CommandRegistry()
        register_task_commands(registry, FailingTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task done 10", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("[error] Google Tasks の完了更新に失敗しました: Google Task was not found: 10\n", stdout.getvalue())

    def test_task_delete_delegates_to_service(self):
        service = FakeTaskService()
        registry = CommandRegistry()
        register_task_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task delete 20", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("delete", 20)], service.calls)
        self.assertEqual("削除: 20\n", stdout.getvalue())

    def test_task_delete_prints_user_facing_error(self):
        class FailingTaskService(FakeTaskService):
            def delete(self, task_id):
                raise RuntimeError("Google Task was not found: 20")

        registry = CommandRegistry()
        register_task_commands(registry, FailingTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task delete 20", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("[error] Google Tasks の削除に失敗しました: Google Task was not found: 20\n", stdout.getvalue())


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
