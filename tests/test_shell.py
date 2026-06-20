import io
import tempfile
import unittest
from datetime import time
from pathlib import Path

from rei.agent import ChatStreamEvent
from rei.commands import CommandRegistry
from rei.chat_commands import ModelHolder, register_chat_commands
from rei.shell import Shell, format_user_input, package_version


class FakeAgent:
    def __init__(self):
        self.messages = []

    def chat(self, message):
        self.messages.append(message)
        return f"answer: {message}"

    def stream_chat(self, message):
        self.messages.append(message)
        yield "answer:"
        yield " "
        yield message


def make_shell(**kwargs):
    defaults = {"agent": FakeAgent(), "model_name": "test-model", "history_path": None}
    defaults.update(kwargs)
    return Shell(**defaults)


class FakeMemoryConsolidator:
    def __init__(self, should_suggest):
        self.should_suggest = should_suggest

    def should_suggest_consolidation_now(self):
        return self.should_suggest


class FakeChatResponseNarrator:
    def __init__(self, narrated):
        self.narrated = narrated
        self.reset_calls = 0
        self.messages = []

    def reset(self):
        self.reset_calls += 1

    def narrate_if_completed(self, message):
        self.messages.append(message)

    def was_narrated(self):
        return self.narrated


class FakeBackgroundJobMonitor:
    def __init__(self, running):
        self.running = running

    def has_running_jobs(self):
        return self.running


class ShellTest(unittest.TestCase):
    def test_normal_input_is_sent_to_chat_until_exit(self):
        agent = FakeAgent()
        shell = make_shell(agent=agent)
        inputs = iter(["hello", "/exit"])
        stdout = io.StringIO()

        exit_code = shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertEqual(0, exit_code)
        self.assertEqual(["hello"], agent.messages)
        self.assertIn("通常入力は chat として扱います。/exit で終了します。", stdout.getvalue())
        self.assertIn("┌ User\nhello\n└", stdout.getvalue())
        self.assertIn("answer: hello", stdout.getvalue())

    def test_normal_input_uses_streaming_when_available(self):
        class StreamingOnlyAgent:
            def stream_chat(self, message):
                yield "a"
                yield "b"

            def chat(self, message):
                raise AssertionError("chat should not be called")

        shell = make_shell(agent=StreamingOnlyAgent())
        inputs = iter(["hello", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertIn("ab\n", stdout.getvalue())

    def test_normal_input_prints_thinking_before_answer(self):
        class ThinkingAgent:
            def stream_chat_events(self, message):
                yield ChatStreamEvent("thinking", "考え中")
                yield ChatStreamEvent("answer", "答え")

        shell = make_shell(agent=ThinkingAgent())
        inputs = iter(["hello", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertIn("=== thinking ===\n考え中\n=== answer ===\n答え\n", stdout.getvalue())

    def test_normal_input_resolves_inline_text_file_attachment(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "memo.txt"
            path.write_text("file body", encoding="utf-8")
            agent = FakeAgent()
            shell = make_shell(agent=agent)
            inputs = iter([f"read `@file:{path}`", "/exit"])

            shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO(), stderr=io.StringIO())

            self.assertIn("file body", agent.messages[0])

    def test_chat_completion_notifier_is_called_after_successful_chat(self):
        calls = []
        shell = make_shell(completion_notifier=lambda message: calls.append(message))
        inputs = iter(["hello", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(["コマンド実行が完了しました"], calls)

    def test_chat_response_narrator_receives_answer_and_suppresses_completion_notification(self):
        calls = []
        narrator = FakeChatResponseNarrator(narrated=True)
        shell = make_shell(
            chat_response_narrator=narrator,
            completion_notifier=lambda message: calls.append(message),
        )
        inputs = iter(["hello", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(1, narrator.reset_calls)
        self.assertEqual(["answer: hello"], narrator.messages)
        self.assertEqual([], calls)

    def test_completion_notification_runs_when_chat_response_was_not_narrated(self):
        calls = []
        narrator = FakeChatResponseNarrator(narrated=False)
        shell = make_shell(
            chat_response_narrator=narrator,
            completion_notifier=lambda message: calls.append(message),
        )
        inputs = iter(["hello", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(["コマンド実行が完了しました"], calls)

    def test_chat_prints_memory_consolidation_suggestion_when_auto_triggered(self):
        shell = make_shell(memory_consolidator=FakeMemoryConsolidator(True))
        inputs = iter(["hello", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertIn("/memory consolidate", stdout.getvalue())

    def test_chat_does_not_print_memory_suggestion_when_not_triggered(self):
        shell = make_shell(memory_consolidator=FakeMemoryConsolidator(False))
        inputs = iter(["hello", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertNotIn("[memory]", stdout.getvalue())

    def test_chat_completion_notifier_is_not_called_after_failed_chat(self):
        class FailingAgent:
            def chat(self, message):
                raise RuntimeError("boom")

        calls = []
        shell = make_shell(agent=FailingAgent(), completion_notifier=lambda message: calls.append(message))
        inputs = iter(["hello", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO(), stderr=io.StringIO())

        self.assertEqual([], calls)

    def test_normal_input_formats_chat_timeout(self):
        class FailingAgent:
            def chat(self, message):
                raise TimeoutError()

        shell = make_shell(agent=FailingAgent())
        inputs = iter(["hello", "/exit"])
        stderr = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO(), stderr=stderr)

        self.assertEqual("[error] 回答の取得がタイムアウトしました\n", stderr.getvalue())

    def test_normal_input_formats_chat_cancellation(self):
        class FailingAgent:
            def chat(self, message):
                raise KeyboardInterrupt()

        shell = make_shell(agent=FailingAgent())
        inputs = iter(["hello", "/exit"])
        stderr = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO(), stderr=stderr)

        self.assertEqual("[cancelled]\n", stderr.getvalue())

    def test_quit_exits_loop(self):
        shell = make_shell()
        inputs = iter(["/quit"])

        self.assertEqual(0, shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO()))

    def test_exit_confirms_when_background_job_is_running(self):
        shell = make_shell(background_job_monitor=FakeBackgroundJobMonitor(True))
        inputs = iter(["/exit", "n", "/exit", "y"])
        stdout = io.StringIO()

        self.assertEqual(0, shell.run(input_func=lambda prompt: next(inputs), stdout=stdout))

        self.assertIn("実行中のジョブがあります。終了しますか? [y/N]", stdout.getvalue())

    def test_help_prints_available_commands(self):
        shell = make_shell()
        inputs = iter(["/help", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        output = stdout.getvalue()
        self.assertIn("/exit", output)
        self.assertIn("/paste", output)

    def test_version_prints_version(self):
        shell = make_shell(version="v-test")
        inputs = iter(["/version", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertIn("v-test", stdout.getvalue())

    def test_default_version_comes_from_package_metadata(self):
        shell = make_shell()

        self.assertEqual(package_version(), shell.version)

    def test_paste_reads_until_single_dot_and_sends_block_to_chat(self):
        agent = FakeAgent()
        shell = make_shell(agent=agent)
        inputs = iter(["/paste", "line 1", "line 2", ".", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(["line 1\nline 2"], agent.messages)

    def test_trailing_backslash_continues_multiline_input(self):
        agent = FakeAgent()
        shell = make_shell(agent=agent)
        inputs = iter(["line 1\\", "line 2", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(["line 1\nline 2"], agent.messages)

    def test_multiple_trailing_backslashes_continue_multiline_input(self):
        agent = FakeAgent()
        shell = make_shell(agent=agent)
        inputs = iter(["line 1\\", "line 2\\", "line 3", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual(["line 1\nline 2\nline 3"], agent.messages)

    def test_unknown_slash_command_reports_error(self):
        shell = make_shell()
        inputs = iter(["/missing", "/exit"])
        stderr = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO(), stderr=stderr)

        self.assertEqual("[error] unknown command: /missing\n", stderr.getvalue())

    def test_registered_slash_command_is_dispatched(self):
        agent = FakeAgent()
        registry = CommandRegistry()
        calls = []
        registry.register("echo", "echo arguments", lambda args, stdout, stderr: calls.append(args) or 0)
        shell = make_shell(agent=agent, command_registry=registry)
        inputs = iter(["/echo hello", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual([["hello"]], calls)
        self.assertEqual([], agent.messages)

    def test_help_includes_registered_commands(self):
        registry = CommandRegistry()
        registry.register("config", "設定を管理します", lambda args, stdout, stderr: 0)
        shell = make_shell(command_registry=registry)
        inputs = iter(["/help", "/exit"])
        stdout = io.StringIO()

        shell.run(input_func=lambda prompt: next(inputs), stdout=stdout)

        self.assertIn("/config  設定を管理します", stdout.getvalue())

    def test_eof_exits_loop(self):
        shell = make_shell()

        self.assertEqual(
            0,
            shell.run(input_func=lambda prompt: (_ for _ in ()).throw(EOFError()), stdout=io.StringIO()),
        )

    def test_keyboard_interrupt_cancels_current_line_and_continues(self):
        agent = FakeAgent()
        shell = make_shell(agent=agent)
        calls = iter([KeyboardInterrupt(), "hello", "/exit"])

        def input_func(prompt):
            value = next(calls)
            if isinstance(value, BaseException):
                raise value
            return value

        exit_code = shell.run(input_func=input_func, stdout=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(["hello"], agent.messages)

    def test_input_history_is_appended_to_history_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            history_path = Path(tmpdir) / ".rei" / "history"
            shell = Shell(agent=FakeAgent(), model_name="test-model", history_path=history_path)
            inputs = iter(["hello", "/help", "/exit"])

            shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

            self.assertEqual("hello\n/help\n/exit\n", history_path.read_text(encoding="utf-8"))

    def test_prompt_contains_time_and_model_name(self):
        shell = make_shell(clock=lambda: time(9, 5))

        self.assertEqual("09:05 test-model> ", shell.prompt())

    def test_prompt_uses_callable_model_name(self):
        model_holder = ModelHolder("model-a")
        shell = make_shell(model_name=model_holder.get, clock=lambda: time(9, 5))
        model_holder.set("model-b")

        self.assertEqual("09:05 model-b> ", shell.prompt())

    def test_model_command_updates_later_prompt(self):
        model_holder = ModelHolder("model-a")
        registry = CommandRegistry()
        register_chat_commands(registry, FakeAgent(), model_holder)
        shell = make_shell(model_name=model_holder.get, command_registry=registry, clock=lambda: time(9, 5))
        inputs = iter(["/model model-b", "/exit"])

        shell.run(input_func=lambda prompt: next(inputs), stdout=io.StringIO())

        self.assertEqual("09:05 model-b> ", shell.prompt())

    def test_format_user_input_matches_java_shape(self):
        self.assertEqual("\n┌ User\nhello\nworld\n└\n\n", format_user_input("hello\nworld"))


if __name__ == "__main__":
    unittest.main()
