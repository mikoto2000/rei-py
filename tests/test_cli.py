import io
import unittest

from rei.chat_commands import ModelHolder
from rei.cli import create_command_registry, main
from rei.settings import SettingsError


class CliTest(unittest.TestCase):
    def test_main_sends_prompt_to_agent_factory(self):
        created = {}

        class FakeAgent:
            def chat(self, message):
                created["message"] = message
                return "response text"

        def agent_factory():
            created["called"] = True
            return FakeAgent()

        stdout = io.StringIO()
        exit_code = main(["hello", "rei"], agent_factory=agent_factory, stdout=stdout)

        self.assertEqual(0, exit_code)
        self.assertTrue(created["called"])
        self.assertEqual("hello rei", created["message"])
        self.assertEqual("response text\n", stdout.getvalue())

    def test_main_without_prompt_starts_shell_loop(self):
        created = {}

        class FakeAgent:
            pass

        class FakeShell:
            def __init__(self, agent, model_name, command_registry=None):
                created["agent"] = agent
                created["model_name"] = model_name
                created["command_registry"] = command_registry

            def run(self, stdout, stderr):
                created["ran"] = True
                return 0

        def agent_factory():
            return FakeAgent()

        exit_code = main(
            [],
            agent_factory=agent_factory,
            shell_factory=FakeShell,
            model_name="test-model",
        )

        self.assertEqual(0, exit_code)
        self.assertTrue(created["ran"])
        self.assertEqual("test-model", created["model_name"])
        self.assertIsNotNone(created["command_registry"])

    def test_create_command_registry_registers_chat_and_model_commands(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        registry = create_command_registry(FakeAgent(), ModelHolder("model-a"))
        stdout = io.StringIO()

        self.assertEqual(0, registry.dispatch("/model", stdout=stdout, stderr=io.StringIO()))
        self.assertEqual("model-a\n", stdout.getvalue())

    def test_main_requires_prompt(self):
        stderr = io.StringIO()

        exit_code = main(["--bad"], agent_factory=lambda: None, stderr=stderr)

        self.assertEqual(2, exit_code)
        self.assertIn("usage: rei", stderr.getvalue())

    def test_main_reports_chat_error_without_traceback(self):
        class FailingAgent:
            def chat(self, message):
                raise RuntimeError("404 page not found")

        stderr = io.StringIO()
        exit_code = main(["hello"], agent_factory=lambda: FailingAgent(), stderr=stderr)

        self.assertEqual(1, exit_code)
        self.assertEqual("[error] 404 page not found\n", stderr.getvalue())

    def test_main_reports_agent_creation_settings_error_without_traceback(self):
        stderr = io.StringIO()

        exit_code = main(
            ["hello"],
            agent_factory=lambda: (_ for _ in ()).throw(SettingsError("bad config")),
            stderr=stderr,
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("[error] bad config\n", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
