import unittest

from rei.memory_conflict_resolver import ConflictType, MemoryConflictResolver
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class MemoryConflictResolverTest(unittest.TestCase):
    def setUp(self):
        self.resolver = MemoryConflictResolver()

    def test_duplicate_when_highly_similar(self):
        result = self.resolver.check(_memory("1", "alpha beta gamma"), [_memory("2", "alpha beta gamma")])

        self.assertEqual(ConflictType.DUPLICATE, result.type)
        self.assertEqual("2", result.conflicting.id)
        self.assertEqual(1.0, result.similarity_score)

    def test_contradiction_when_similar_but_not_duplicate(self):
        result = self.resolver.check(
            _memory("1", "alpha beta gamma delta"),
            [_memory("2", "alpha beta gamma delta epsilon")],
        )

        self.assertEqual(ConflictType.CONTRADICTION, result.type)

    def test_none_when_dissimilar(self):
        result = self.resolver.check(_memory("1", "java spring"), [_memory("2", "football soccer")])

        self.assertEqual(ConflictType.NONE, result.type)


def _memory(memory_id, content):
    return Memory(
        id=memory_id,
        content=content,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=MemoryStatus.CANDIDATE,
        confidence=0.8,
        expires_at=None,
        created_at=None,
        updated_at=None,
    )


if __name__ == "__main__":
    unittest.main()
