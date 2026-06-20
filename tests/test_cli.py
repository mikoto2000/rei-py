import io
import tempfile
import unittest
from pathlib import Path

from rei.chat_commands import ModelHolder
from rei.cli import create_agent, create_command_registry, main
from rei.database import SqliteConnectionFactory
from rei.interest import InterestUpdateService
from rei.paths import ReiPaths
from rei.shell import Shell
from rei.settings import Settings, SettingsError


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
            def __init__(
                self,
                agent,
                model_name,
                command_registry=None,
                memory_consolidator=None,
                completion_notifier=None,
                chat_response_narrator=None,
            ):
                created["agent"] = agent
                created["model_name"] = model_name
                created["command_registry"] = command_registry
                created["memory_consolidator"] = memory_consolidator
                created["completion_notifier"] = completion_notifier
                created["chat_response_narrator"] = chat_response_narrator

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
        self.assertIsNotNone(created["memory_consolidator"])
        self.assertIsNotNone(created["completion_notifier"])
        self.assertIsNotNone(created["chat_response_narrator"])

    def test_create_command_registry_registers_chat_and_model_commands(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        registry = create_command_registry(FakeAgent(), ModelHolder("model-a"))
        stdout = io.StringIO()

        self.assertEqual(0, registry.dispatch("/model", stdout=stdout, stderr=io.StringIO()))
        self.assertEqual("model-a\n", stdout.getvalue())

    def test_create_command_registry_registers_memory_command_when_enabled(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/memory list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("保存済みの記憶はありません\n", stdout.getvalue())

    def test_create_command_registry_registers_task_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        class FakeTaskService:
            def authorize(self):
                pass

        registry = create_command_registry(FakeAgent(), ModelHolder("model-a"), task_service=FakeTaskService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/task auth", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("Google Tasks の認可が完了しました\n", stdout.getvalue())

    def test_create_command_registry_registers_schedule_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        class FakeGoogleCalendarService:
            def authorize(self):
                pass

            def refresh_token(self):
                pass

        registry = create_command_registry(
            FakeAgent(),
            ModelHolder("model-a"),
            google_calendar_service=FakeGoogleCalendarService(),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/schedule auth", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("Google Calendar の認可が完了しました\n", stdout.getvalue())

    def test_create_command_registry_registers_reminder_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/reminder list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("未通知のリマインドはありません\n", stdout.getvalue())

    def test_create_command_registry_registers_feed_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/feed list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("登録済みフィードはありません\n", stdout.getvalue())

    def test_create_command_registry_registers_briefing_command(self):
        from datetime import date

        from rei.briefing_models import DailyBriefing

        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        class FakeBriefingService:
            def today(self):
                return DailyBriefing(
                    date=date(2026, 3, 27),
                    events=[],
                    open_tasks=[],
                    overdue_tasks=[],
                    related_documents=[],
                    feed_items=[],
                    interest_updates=[],
                    overview="今日は予定も未完了タスクもありません。",
                    caution_points=[],
                    next_actions=[],
                )

        registry = create_command_registry(
            FakeAgent(),
            ModelHolder("model-a"),
            briefing_service=FakeBriefingService(),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/briefing today", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertIn("日次ブリーフィング | 2026-03-27", stdout.getvalue())

    def test_create_command_registry_registers_default_briefing_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/briefing today", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertIn("日次ブリーフィング", stdout.getvalue())

    def test_default_briefing_command_includes_interest_updates_from_memory_db(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        class FakeCalendarService:
            def list_events_for_date(self, target_date):
                return []

        class FakeTaskService:
            def list_open(self):
                return []

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            embedding_model="embedding-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ReiPaths(Path(tmpdir))
            interest_updates = InterestUpdateService(
                SqliteConnectionFactory(paths.memory_db_path()),
            )
            interest_updates.save("Neovim 開発環境", "reason", "query", "Neovim docs", ["https://example.com/nvim"])
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=paths,
                task_service=FakeTaskService(),
                google_calendar_service=FakeCalendarService(),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/briefing today", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertIn("Neovim 開発環境 | Neovim docs | https://example.com/nvim", stdout.getvalue())

    def test_create_command_registry_registers_search_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                paths=ReiPaths(Path(tmpdir)),
            )
            stderr = io.StringIO()

            exit_code = registry.dispatch("/search spring ai", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(1, exit_code)
        self.assertIn("Web search is disabled", stderr.getvalue())

    def test_create_command_registry_registers_embed_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            embedding_model="embedding-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/embed list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("登録済み文書はありません\n", stdout.getvalue())

    def test_create_command_registry_registers_bsky_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
            bluesky_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/bsky history-users", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("会話履歴のあるユーザーはありません\n", stdout.getvalue())

    def test_create_command_registry_registers_interest_command(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            embedding_model="embedding-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
            )
            stdout = io.StringIO()

            exit_code = registry.dispatch("/interest list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("興味更新はありません\n", stdout.getvalue())

    def test_shell_help_after_startup_lists_registered_commands(self):
        class FakeAgent:
            def chat(self, message):
                return f"answer: {message}"

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            embedding_model="embedding-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = create_command_registry(
                FakeAgent(),
                ModelHolder("model-a"),
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
            )
            shell = Shell(agent=FakeAgent(), model_name="model-a", command_registry=registry, history_path=None)
            stdout = io.StringIO()
            inputs = iter(["/help", "/exit"])

            exit_code = shell.run(input_func=lambda prompt: next(inputs), stdout=stdout, stderr=io.StringIO())

        output = stdout.getvalue()
        self.assertEqual(0, exit_code)
        for command in ["/chat", "/config", "/memory", "/task", "/reminder", "/feed", "/briefing", "/search", "/embed", "/interest", "/bsky"]:
            self.assertIn(command, output)

    def test_create_agent_persists_chat_history_to_memory_db(self):
        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ReiPaths(Path(tmpdir))
            agent = create_agent(
                settings=settings,
                paths=paths,
                executor_factory=lambda settings, system_prompt: FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

            self.assertEqual("answer", agent.chat("hello"))

            import sqlite3

            with sqlite3.connect(paths.memory_db_path()) as connection:
                rows = connection.execute(
                    "SELECT content, type FROM SPRING_AI_CHAT_MEMORY ORDER BY timestamp"
                ).fetchall()

        self.assertEqual([("hello", "USER"), ("answer", "ASSISTANT")], rows)

    def test_create_agent_passes_memory_tools_to_executor_factory_when_enabled(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, memory_tools=None: captured.setdefault(
                    "memory_tools", memory_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["memory_tools"])

    def test_create_agent_passes_task_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, task_tools=None: captured.setdefault(
                    "task_tools", task_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["task_tools"])

    def test_create_agent_passes_google_calendar_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, google_calendar_tools=None: captured.setdefault(
                    "google_calendar_tools", google_calendar_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["google_calendar_tools"])

    def test_create_agent_passes_reminder_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, reminder_tools=None: captured.setdefault(
                    "reminder_tools", reminder_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["reminder_tools"])

    def test_create_agent_passes_feed_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, feed_tools=None: captured.setdefault(
                    "feed_tools", feed_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["feed_tools"])

    def test_create_agent_passes_briefing_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, briefing_tools=None: captured.setdefault(
                    "briefing_tools", briefing_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["briefing_tools"])

    def test_create_agent_passes_url_fetch_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, url_fetch_tools=None: captured.setdefault(
                    "url_fetch_tools", url_fetch_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["url_fetch_tools"])

    def test_create_agent_passes_web_search_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, web_search_tools=None: captured.setdefault(
                    "web_search_tools", web_search_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["web_search_tools"])

    def test_create_agent_passes_vector_document_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, vector_document_tools=None: captured.setdefault(
                    "vector_document_tools", vector_document_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["vector_document_tools"])

    def test_create_agent_passes_search_knowledge_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, search_knowledge_tools=None: captured.setdefault(
                    "search_knowledge_tools", search_knowledge_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["search_knowledge_tools"])

    def test_create_agent_passes_sound_notification_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
            sound_notification_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, sound_notification_tools=None: captured.setdefault(
                    "sound_notification_tools", sound_notification_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["sound_notification_tools"])

    def test_create_agent_passes_bluesky_post_tools_to_executor_factory(self):
        captured = {}

        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
            bluesky_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_agent(
                settings=settings,
                paths=ReiPaths(Path(tmpdir)),
                executor_factory=lambda settings, system_prompt, bluesky_post_tools=None: captured.setdefault(
                    "bluesky_post_tools", bluesky_post_tools
                )
                or FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertIsNotNone(captured["bluesky_post_tools"])

    def test_create_agent_injects_persisted_chat_history(self):
        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=2,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ReiPaths(Path(tmpdir))
            import sqlite3

            paths.memory_db_path().parent.mkdir(parents=True)
            with sqlite3.connect(paths.memory_db_path()) as connection:
                connection.execute(
                    """
                    CREATE TABLE SPRING_AI_CHAT_MEMORY (
                        conversation_id TEXT NOT NULL,
                        content TEXT NOT NULL,
                        type TEXT NOT NULL,
                        timestamp INTEGER NOT NULL
                    )
                    """
                )
                connection.executemany(
                    "INSERT INTO SPRING_AI_CHAT_MEMORY (conversation_id, content, type, timestamp) VALUES (?, ?, ?, ?)",
                    [
                        ("default", "old", "USER", 1000),
                        ("default", "old answer", "ASSISTANT", 1001),
                    ],
                )

            agent = create_agent(
                settings=settings,
                paths=paths,
                executor_factory=lambda settings, system_prompt: FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

        self.assertEqual(
            [
                {"role": "human", "content": "old"},
                {"role": "ai", "content": "old answer"},
            ],
            agent.chat_history,
        )

    def test_create_agent_does_not_persist_when_memory_is_disabled(self):
        class FakeExecutor:
            def invoke(self, payload):
                return {"output": "answer"}

        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ReiPaths(Path(tmpdir))
            agent = create_agent(
                settings=settings,
                paths=paths,
                executor_factory=lambda settings, system_prompt: FakeExecutor(),
                system_prompt_loader=lambda: "system",
            )

            self.assertEqual("answer", agent.chat("hello"))

            self.assertFalse(paths.memory_db_path().exists())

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
