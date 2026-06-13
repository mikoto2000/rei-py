import unittest
from datetime import datetime, timezone

from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class MemoryModelsTest(unittest.TestCase):
    def test_memory_enums_match_java_names(self):
        self.assertEqual(
            ["SESSION", "SHORT_TERM", "PROJECT", "LONG_TERM", "PERMANENT"],
            [item.value for item in MemoryScope],
        )
        self.assertEqual(
            ["CANDIDATE", "ACTIVE", "DEPRECATED", "ARCHIVED", "DELETED"],
            [item.value for item in MemoryStatus],
        )
        self.assertEqual(
            [
                "USER_PREFERENCE",
                "PROJECT_CONTEXT",
                "DECISION",
                "TASK",
                "KNOWLEDGE",
                "EPISODE_SUMMARY",
                "TEMPORARY_CONTEXT",
            ],
            [item.value for item in MemoryType],
        )

    def test_memory_holds_java_record_fields(self):
        now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
        memory = Memory(
            id="memory-1",
            content="prefers Japanese",
            type=MemoryType.USER_PREFERENCE,
            scope=MemoryScope.LONG_TERM,
            status=MemoryStatus.ACTIVE,
            confidence=0.9,
            expires_at=None,
            created_at=now,
            updated_at=now,
        )

        self.assertEqual("memory-1", memory.id)
        self.assertEqual(MemoryType.USER_PREFERENCE, memory.type)
        self.assertEqual(MemoryScope.LONG_TERM, memory.scope)
        self.assertEqual(MemoryStatus.ACTIVE, memory.status)


if __name__ == "__main__":
    unittest.main()
