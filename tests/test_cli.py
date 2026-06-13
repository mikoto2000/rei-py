import io
import unittest

from rei.cli import main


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

    def test_main_requires_prompt(self):
        stderr = io.StringIO()

        exit_code = main([], agent_factory=lambda: None, stderr=stderr)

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


if __name__ == "__main__":
    unittest.main()
