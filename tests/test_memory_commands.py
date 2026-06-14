import io
import unittest

from rei.commands import CommandRegistry
from rei.memory_commands import register_memory_commands
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class FakeMemoryService:
    def __init__(self, memories):
        self.memories = memories

    def list_active_with_expiry_check(self):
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
