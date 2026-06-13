import io
import unittest

from rei.commands import CommandRegistry


class CommandRegistryTest(unittest.TestCase):
    def test_dispatches_registered_slash_command_with_arguments(self):
        registry = CommandRegistry()
        calls = []
        stdout = io.StringIO()

        registry.register("echo", "echo arguments", lambda args, stdout, stderr: calls.append(args) or 0)

        exit_code = registry.dispatch("/echo hello rei", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([["hello", "rei"]], calls)

    def test_dispatches_quoted_arguments(self):
        registry = CommandRegistry()
        calls = []

        registry.register("echo", "echo arguments", lambda args, stdout, stderr: calls.append(args) or 0)

        registry.dispatch('/echo "hello rei"', stdout=io.StringIO(), stderr=io.StringIO())

        self.assertEqual([["hello rei"]], calls)

    def test_unknown_command_reports_error(self):
        registry = CommandRegistry()
        stderr = io.StringIO()

        exit_code = registry.dispatch("/missing", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(2, exit_code)
        self.assertEqual("[error] unknown command: /missing\n", stderr.getvalue())

    def test_help_lists_registered_commands(self):
        registry = CommandRegistry()
        registry.register("config", "設定を管理します", lambda args, stdout, stderr: 0)

        self.assertIn("/config  設定を管理します", registry.format_help())


if __name__ == "__main__":
    unittest.main()
