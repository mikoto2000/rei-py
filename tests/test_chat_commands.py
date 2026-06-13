import io
import tempfile
import unittest
from pathlib import Path

from rei.agent import ChatStreamEvent
from rei.chat_commands import ModelHolder, OpenAiCompatibleModelsService, register_chat_commands
from rei.commands import CommandRegistry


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


class ChatCommandsTest(unittest.TestCase):
    def test_chat_command_sends_arguments_to_agent(self):
        registry = CommandRegistry()
        agent = FakeAgent()
        register_chat_commands(registry, agent, ModelHolder("model-a"))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/chat hello rei", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(["hello rei"], agent.messages)
        self.assertEqual("answer: hello rei\n", stdout.getvalue())

    def test_chat_command_uses_streaming_when_available(self):
        class StreamingOnlyAgent:
            def stream_chat(self, message):
                yield "a"
                yield "b"

            def chat(self, message):
                raise AssertionError("chat should not be called")

        registry = CommandRegistry()
        register_chat_commands(registry, StreamingOnlyAgent(), ModelHolder("model-a"))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/chat hello", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("ab\n", stdout.getvalue())

    def test_chat_command_prints_thinking_before_answer(self):
        class ThinkingAgent:
            def stream_chat_events(self, message):
                yield ChatStreamEvent("thinking", "考え中")
                yield ChatStreamEvent("answer", "答え")

        registry = CommandRegistry()
        register_chat_commands(registry, ThinkingAgent(), ModelHolder("model-a"))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/chat hello", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("=== thinking ===\n考え中\n=== answer ===\n答え\n", stdout.getvalue())

    def test_chat_command_resolves_inline_text_file_attachment(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "memo.txt"
            path.write_text("file body", encoding="utf-8")
            agent = FakeAgent()
            registry = CommandRegistry()
            register_chat_commands(registry, agent, ModelHolder("model-a"))

            exit_code = registry.dispatch(f"/chat read `@file:{path}`", stdout=io.StringIO(), stderr=io.StringIO())

            self.assertEqual(0, exit_code)
            self.assertIn("file body", agent.messages[0])

    def test_chat_command_prints_inline_attachment_warnings(self):
        registry = CommandRegistry()
        register_chat_commands(registry, FakeAgent(), ModelHolder("model-a"))
        stderr = io.StringIO()

        exit_code = registry.dispatch("/chat read `@file:/missing/nope.txt`", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(0, exit_code)
        self.assertEqual("[warn] 添付ファイルが存在しません: /missing/nope.txt\n", stderr.getvalue())

    def test_chat_command_formats_chat_errors(self):
        class FailingAgent:
            def stream_chat_events(self, message):
                root = RuntimeError("404 page not found")
                wrapped = RuntimeError("wrapper")
                wrapped.__cause__ = root
                raise wrapped

        registry = CommandRegistry()
        register_chat_commands(registry, FailingAgent(), ModelHolder("model-a"))
        stderr = io.StringIO()

        exit_code = registry.dispatch("/chat hello", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(1, exit_code)
        self.assertEqual("[error] 回答の取得に失敗しました: 404 page not found\n", stderr.getvalue())

    def test_chat_command_formats_timeout(self):
        class FailingAgent:
            def stream_chat_events(self, message):
                raise TimeoutError()

        registry = CommandRegistry()
        register_chat_commands(registry, FailingAgent(), ModelHolder("model-a"))
        stderr = io.StringIO()

        exit_code = registry.dispatch("/chat hello", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(1, exit_code)
        self.assertEqual("[error] 回答の取得がタイムアウトしました\n", stderr.getvalue())

    def test_chat_command_formats_cancellation(self):
        class FailingAgent:
            def stream_chat_events(self, message):
                raise KeyboardInterrupt()

        registry = CommandRegistry()
        register_chat_commands(registry, FailingAgent(), ModelHolder("model-a"))
        stderr = io.StringIO()

        exit_code = registry.dispatch("/chat hello", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(130, exit_code)
        self.assertEqual("[cancelled]\n", stderr.getvalue())

    def test_model_command_prints_current_model(self):
        registry = CommandRegistry()
        register_chat_commands(registry, FakeAgent(), ModelHolder("model-a"))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/model", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("model-a\n", stdout.getvalue())

    def test_model_command_updates_current_model(self):
        registry = CommandRegistry()
        model_holder = ModelHolder("model-a")
        register_chat_commands(registry, FakeAgent(), model_holder)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/model model-b", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("model-b", model_holder.get())
        self.assertEqual("model-b\n", stdout.getvalue())

    def test_models_command_prints_available_model_ids(self):
        class FakeClient:
            def list_models(self):
                return ["model-b", "model-a"]

        registry = CommandRegistry()
        register_chat_commands(
            registry,
            FakeAgent(),
            ModelHolder("model-a"),
            models_service=OpenAiCompatibleModelsService(lambda: FakeClient()),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/models", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("model-a\nmodel-b\n", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
