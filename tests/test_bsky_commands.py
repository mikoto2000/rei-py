from __future__ import annotations

import io
import unittest

from rei.bluesky import BlueskyConversationMessage, BlueskyPostResult
from rei.bsky_commands import register_bsky_commands
from rei.commands import CommandRegistry


class FakeBlueskyPostService:
    def __init__(self):
        self.calls = []

    def reply(self, target_post, text=None):
        self.calls.append((target_post, text))
        return BlueskyPostResult(True, "Bluesky reply created", "at://reply", "https://bsky.app/profile/reply")


class FakeConversationRepository:
    def __init__(self):
        self.messages = [
            BlueskyConversationMessage("user", "hello", "2026-03-28T00:00:00Z"),
            BlueskyConversationMessage("assistant", "hi", "2026-03-28T00:01:00Z"),
        ]

    def list_handles(self):
        return ["alice.bsky.social"]

    def find_recent(self, handle, limit):
        return self.messages[:limit]


class BskyCommandTest(unittest.TestCase):
    def test_reply_delegates_to_service_and_prints_result(self):
        service = FakeBlueskyPostService()
        registry = CommandRegistry()
        register_bsky_commands(registry, service, FakeConversationRepository())
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/bsky reply at://did:plc:alice/app.bsky.feed.post/1 hello world",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual([("at://did:plc:alice/app.bsky.feed.post/1", "hello world")], service.calls)
        self.assertIn("Bluesky reply created", stdout.getvalue())
        self.assertIn("postUrl: https://bsky.app/profile/reply", stdout.getvalue())

    def test_history_users_prints_handles(self):
        registry = CommandRegistry()
        register_bsky_commands(registry, FakeBlueskyPostService(), FakeConversationRepository())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/bsky history-users", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("alice.bsky.social\n", stdout.getvalue())

    def test_history_prints_recent_messages(self):
        registry = CommandRegistry()
        register_bsky_commands(registry, FakeBlueskyPostService(), FakeConversationRepository())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/bsky history --limit 1 alice.bsky.social", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("2026-03-28T00:00:00Z | user | hello\n", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
