import unittest

from rei.memory_models import MemoryScope, MemoryStatus, MemoryType
from rei.memory_tools import MemoryTools


class FakeMemoryService:
    def __init__(self):
        self.saved = []
        self.search_calls = []
        self.updated = []

    def list_active_with_expiry_check(self):
        return ["memory"]

    def search(self, query, limit):
        self.search_calls.append((query, limit))
        return ["result"]

    def save(self, memory):
        self.saved.append(memory)
        return memory

    def update_status(self, memory_id, status):
        self.updated.append((memory_id, status))
        return True


class MemoryToolsTest(unittest.TestCase):
    def test_memory_tools_delegate_to_service(self):
        service = FakeMemoryService()
        tools = MemoryTools(service)

        self.assertEqual(["memory"], tools.memory_list())
        self.assertEqual(["result"], tools.memory_search("java", 3))
        saved = tools.memory_save("content", "KNOWLEDGE", "LONG_TERM", 0.9)
        self.assertEqual("content", saved.content)
        self.assertEqual(MemoryType.KNOWLEDGE, saved.type)
        self.assertEqual(MemoryScope.LONG_TERM, saved.scope)
        self.assertEqual(MemoryStatus.CANDIDATE, saved.status)
        self.assertTrue(tools.memory_forget("memory-1"))
        self.assertEqual([("memory-1", MemoryStatus.DELETED)], service.updated)


if __name__ == "__main__":
    unittest.main()
