import unittest

from rei.memory_consolidator import MemoryConsolidatorService
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class MemoryConsolidatorServiceTest(unittest.TestCase):
    def test_parse_candidates_parses_json_array(self):
        service = MemoryConsolidatorService()

        result = service.parse_candidates(
            '[{"content":"prefers vim","type":"USER_PREFERENCE","scope":"LONG_TERM","confidence":0.9}]'
        )

        self.assertEqual(1, len(result))
        self.assertEqual("prefers vim", result[0].content)
        self.assertEqual(MemoryType.USER_PREFERENCE, result[0].type)
        self.assertEqual(MemoryScope.LONG_TERM, result[0].scope)
        self.assertEqual(0.9, result[0].confidence)

    def test_parse_candidates_returns_empty_on_invalid_json(self):
        self.assertEqual([], MemoryConsolidatorService().parse_candidates("```json\n[]\n```"))

    def test_should_suggest_consolidation_by_thresholds(self):
        service = MemoryConsolidatorService(
            enabled=True,
            auto_trigger_message_threshold=20,
            auto_trigger_context_percent=80,
        )

        self.assertTrue(service.should_suggest_consolidation(20, 0, 0))
        self.assertFalse(service.should_suggest_consolidation(19, 0, 0))
        self.assertTrue(service.should_suggest_consolidation(1, 80, 100))

    def test_should_suggest_consolidation_now_uses_repository_message_count(self):
        class Repository:
            def count_messages(self):
                return 20

        service = MemoryConsolidatorService(
            conversation_history_repository=Repository(),
            auto_trigger_message_threshold=20,
        )

        self.assertTrue(service.should_suggest_consolidation_now())

    def test_select_prompt_memories_uses_active_high_confidence_limit(self):
        service = MemoryConsolidatorService(search_max_injected=2)

        selected = service.select_prompt_memories(
            [
                _memory("a", 0.1, MemoryStatus.ACTIVE),
                _memory("b", 0.9, MemoryStatus.ACTIVE),
                _memory("c", 1.0, MemoryStatus.DELETED),
                _memory("d", 0.8, MemoryStatus.ACTIVE),
            ]
        )

        self.assertEqual(["b", "d"], [memory.id for memory in selected])

    def test_summarize_uses_llm_and_truncates_to_max_length(self):
        service = MemoryConsolidatorService(llm_client=lambda prompt: "abcdef", summarize_max_length=3)

        self.assertEqual("abc", service.summarize(["one", "two"]))

    def test_summarize_returns_empty_for_empty_conversation(self):
        self.assertEqual("", MemoryConsolidatorService().summarize([]))

    def test_extract_candidates_uses_llm_json_from_recent_chat_history(self):
        class Repository:
            def find_recent_chat_history(self, *, limit):
                return [{"role": "human", "content": "prefers vim"}]

        service = MemoryConsolidatorService(
            conversation_history_repository=Repository(),
            llm_client=lambda prompt: '[{"content":"prefers vim","type":"USER_PREFERENCE","scope":"LONG_TERM"}]',
        )

        candidates = service.extract_candidates()

        self.assertEqual(["prefers vim"], [memory.content for memory in candidates])
        self.assertEqual(MemoryType.USER_PREFERENCE, candidates[0].type)

    def test_extract_candidates_falls_back_to_recent_messages_when_llm_returns_no_json(self):
        class Repository:
            def find_recent_chat_history(self, *, limit):
                return [
                    {"role": "human", "content": "old"},
                    {"role": "ai", "content": "new answer"},
                ]

        service = MemoryConsolidatorService(
            conversation_history_repository=Repository(),
            llm_client=lambda prompt: "not json",
        )

        candidates = service.extract_candidates()

        self.assertEqual(["new answer", "old"], [memory.content for memory in candidates])


def _memory(memory_id, confidence, status):
    return Memory(
        id=memory_id,
        content=memory_id,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=status,
        confidence=confidence,
        expires_at=None,
        created_at=None,
        updated_at=None,
    )


if __name__ == "__main__":
    unittest.main()
