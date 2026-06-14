import io
import unittest

from rei.commands import CommandRegistry
from rei.task_commands import register_task_commands


class FakeTaskService:
    def __init__(self):
        self.calls = []

    def authorize(self):
        self.calls.append(("authorize",))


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


if __name__ == "__main__":
    unittest.main()
