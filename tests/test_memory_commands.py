import io
import unittest

from rei.commands import CommandRegistry
from rei.memory_commands import register_memory_commands
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class FakeMemoryService:
    def __init__(self, memories):
        self.memories = memories
        self.search_calls = []

    def list_active_with_expiry_check(self):
        return self.memories

    def search(self, query, limit):
        self.search_calls.append((query, limit))
        return self.memories


class MemoryCommandsTest(unittest.TestCase):
    def test_memory_list_shows_empty_message_when_no_memory(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("保存済みの記憶はありません\n", stdout.getvalue())

    def test_memory_list_shows_preview_when_memories_exist(self):
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            FakeMemoryService([_memory("1", "abc")]),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("1 | KNOWLEDGE | abc\n", stdout.getvalue())

    def test_memory_search_validates_empty_query(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch('/memory search ""', stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("検索クエリを入力してください\n", stdout.getvalue())

    def test_memory_search_validates_too_long_query(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search " + ("a" * 201), stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("検索クエリは 200 文字以内で入力してください\n", stdout.getvalue())

    def test_memory_search_shows_no_result_message(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search java", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("該当する記憶が見つかりませんでした\n", stdout.getvalue())

    def test_memory_search_shows_results_and_uses_limit(self):
        service = FakeMemoryService([_memory("1", "java tips")])
        registry = CommandRegistry()
        register_memory_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search --limit 3 java", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("java", 3)], service.search_calls)
        self.assertEqual("1 | KNOWLEDGE | java tips\n", stdout.getvalue())


def _memory(memory_id, content):
    return Memory(
        id=memory_id,
        content=content,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=MemoryStatus.ACTIVE,
        confidence=0.8,
        expires_at=None,
        created_at=None,
        updated_at=None,
    )


if __name__ == "__main__":
    unittest.main()
