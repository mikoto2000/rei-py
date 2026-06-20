from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from rei.bluesky import (
    BlueskyApiClient,
    BlueskyAuthResult,
    BlueskyPostResult,
    BlueskyPostService,
    BlueskyPostTools,
    BlueskyProperties,
    BlueskyReplyTarget,
    BlueskyReplyProperties,
    BlueskyReplyService,
    BlueskyReplyScheduler,
    BlueskyReplyConversationRepository,
    BlueskyReplyTextGenerator,
    BlueskyReplyUser,
    BlueskyFeedPost,
    BlueskyReplyStateRepository,
    BlueskyRawPostResult,
)
from tests.database_fixtures import temporary_sqlite_database


class FakeBlueskyApiClient:
    def __init__(self, auth_result=None, post_result=None, error=None):
        self.auth_result = auth_result or BlueskyAuthResult(True, "jwt", "did:plc:abc")
        self.post_result = post_result or BlueskyRawPostResult(True, "at://did:plc:abc/app.bsky.feed.post/3kxyz")
        self.error = error
        self.calls = []

    def authenticate(self, handle, app_password):
        self.calls.append(("authenticate", handle, app_password))
        if self.error is not None:
            raise self.error
        return self.auth_result

    def create_post(self, access_jwt, did, text):
        self.calls.append(("create_post", access_jwt, did, text))
        return self.post_result

    def get_author_feed(self, did, limit, access_jwt=None):
        self.calls.append(("get_author_feed", did, limit, access_jwt))
        return []

    def create_reply(self, access_jwt, did, text, parent_uri, parent_cid, root_uri, root_cid):
        self.calls.append(("create_reply", access_jwt, did, text, parent_uri, parent_cid, root_uri, root_cid))
        return BlueskyRawPostResult(True, "at://did:plc:abc/app.bsky.feed.post/reply")

    def resolve_reply_target(self, access_jwt, target):
        self.calls.append(("resolve_reply_target", access_jwt, target))
        return BlueskyReplyTarget("at://target/post/1", "cid-parent", "at://target/post/1", "cid-parent", "target text")


class BlueskyPostServiceTest(unittest.TestCase):
    def test_post_returns_disabled_when_feature_off(self):
        client = FakeBlueskyApiClient()
        service = BlueskyPostService(BlueskyProperties(enabled=False), client)

        result = service.post("hello")

        self.assertEqual(BlueskyPostResult(False, "Bluesky posting is disabled", None, None), result)
        self.assertEqual([], client.calls)

    def test_post_returns_credentials_error_when_missing(self):
        service = BlueskyPostService(BlueskyProperties(enabled=True, handle="", app_password=""), FakeBlueskyApiClient())

        result = service.post("hello")

        self.assertEqual("Bluesky credentials are not configured", result.message)

    def test_post_validates_blank_and_too_long_text(self):
        properties = BlueskyProperties(enabled=True, handle="test.bsky.social", app_password="app-password", max_post_length=5)
        service = BlueskyPostService(properties, FakeBlueskyApiClient())

        self.assertEqual("Post text must not be blank", service.post("   ").message)
        self.assertEqual("Post text exceeds max length: 5", service.post("123456").message)

    def test_post_returns_auth_failed_when_authenticate_fails(self):
        service = BlueskyPostService(
            BlueskyProperties(enabled=True, handle="test.bsky.social", app_password="app-password"),
            FakeBlueskyApiClient(auth_result=BlueskyAuthResult(False, None, None)),
        )

        result = service.post("hello")

        self.assertEqual("Bluesky authentication failed", result.message)

    def test_post_returns_post_url_when_successful(self):
        client = FakeBlueskyApiClient()
        service = BlueskyPostService(
            BlueskyProperties(enabled=True, handle="test.bsky.social", app_password="app-password"),
            client,
        )

        result = service.post("hello")

        self.assertTrue(result.success)
        self.assertEqual("Bluesky post created", result.message)
        self.assertEqual("at://did:plc:abc/app.bsky.feed.post/3kxyz", result.post_uri)
        self.assertEqual("https://bsky.app/profile/did:plc:abc/post/3kxyz", result.post_url)
        self.assertEqual(
            [
                ("authenticate", "test.bsky.social", "app-password"),
                ("create_post", "jwt", "did:plc:abc", "hello"),
            ],
            client.calls,
        )

    def test_post_returns_unexpected_error_on_client_exception(self):
        service = BlueskyPostService(
            BlueskyProperties(enabled=True, handle="test.bsky.social", app_password="app-password"),
            FakeBlueskyApiClient(error=RuntimeError("network")),
        )

        result = service.post("hello")

        self.assertFalse(result.success)
        self.assertEqual("Bluesky post failed due to unexpected error", result.message)

    def test_reply_creates_reply_and_appends_conversation(self):
        client = FakeBlueskyApiClient()
        conversation = InMemoryConversationRepository()
        service = BlueskyPostService(
            BlueskyProperties(enabled=True, handle="test.bsky.social", app_password="app-password"),
            client,
            reply_text_generator=FakeReplyTextGenerator("生成返信"),
            conversation_repository=conversation,
        )

        result = service.reply("at://target/post/1", "hello")

        self.assertTrue(result.success)
        self.assertEqual("Bluesky reply created", result.message)
        self.assertEqual("https://bsky.app/profile/did:plc:abc/post/reply", result.post_url)
        self.assertIn(("user", "target", "target text"), conversation.messages)
        self.assertIn(("assistant", "target", "hello"), conversation.messages)


class BlueskyPostToolsTest(unittest.TestCase):
    def test_post_returns_uri_and_url_on_success(self):
        class FakeService:
            def post(self, text):
                return BlueskyPostResult(True, "Bluesky post created", "at://a/b/c", "https://bsky.app/profile/a/post/c")

        self.assertEqual(
            "Bluesky post created\npostUri: at://a/b/c\npostUrl: https://bsky.app/profile/a/post/c",
            BlueskyPostTools(FakeService()).bluesky_post("hello"),
        )

    def test_post_returns_message_on_error(self):
        class FakeService:
            def post(self, text):
                return BlueskyPostResult(False, "Bluesky post failed", None, None)

        self.assertEqual("Bluesky post failed", BlueskyPostTools(FakeService()).bluesky_post("hello"))


class FakeHttpClient:
    def __init__(self, responses):
        self.responses = responses
        self.requests = []

    def post_json(self, url, payload, headers=None):
        self.requests.append((url, payload, headers or {}))
        return self.responses.pop(0)


class BlueskyApiClientTest(unittest.TestCase):
    def test_authenticate_and_create_post_call_at_protocol_endpoints(self):
        http_client = FakeHttpClient(
            [
                {"accessJwt": "jwt", "did": "did:plc:abc"},
                {"uri": "at://did:plc:abc/app.bsky.feed.post/3kxyz"},
            ]
        )
        client = BlueskyApiClient(http_client=http_client, now_factory=lambda: "2026-03-28T00:00:00Z")

        auth = client.authenticate("test.bsky.social", "app-password")
        post = client.create_post(auth.access_jwt, auth.did, "hello")

        self.assertEqual(BlueskyAuthResult(True, "jwt", "did:plc:abc"), auth)
        self.assertEqual(BlueskyRawPostResult(True, "at://did:plc:abc/app.bsky.feed.post/3kxyz"), post)
        self.assertEqual(
            (
                "https://bsky.social/xrpc/com.atproto.server.createSession",
                {"identifier": "test.bsky.social", "password": "app-password"},
                {},
            ),
            http_client.requests[0],
        )
        self.assertEqual("Bearer jwt", http_client.requests[1][2]["Authorization"])
        self.assertEqual("app.bsky.feed.post", http_client.requests[1][1]["collection"])


class BlueskyReplyConversationRepositoryTest(unittest.TestCase):
    def test_stores_conversation_per_handle_and_lists_handles(self):
        with temporary_sqlite_database() as database:
            repository = BlueskyReplyConversationRepository(database.factory)
            repository.initialize_schema()

            repository.append_user_message("alice.bsky.social", "hello")
            repository.append_assistant_message("alice.bsky.social", "hi")
            repository.append_user_message("bob.bsky.social", "yo")

            alice = repository.find_recent("alice.bsky.social", 10)
            bob = repository.find_recent("bob.bsky.social", 10)
            handles = repository.list_handles()

        self.assertEqual(["user", "assistant"], [message.role for message in alice])
        self.assertEqual(["hello", "hi"], [message.content for message in alice])
        self.assertEqual(["yo"], [message.content for message in bob])
        self.assertEqual(["alice.bsky.social", "bob.bsky.social"], handles)


class BlueskyReplyStateRepositoryTest(unittest.TestCase):
    def test_tracks_last_seen_replied_posts_and_daily_count(self):
        with temporary_sqlite_database() as database:
            repository = BlueskyReplyStateRepository(database.factory)
            repository.initialize_schema()

            repository.save_last_seen("alice.bsky.social", "at://post/1", "2026-03-28T00:00:00Z")
            state = repository.find_last_seen("alice.bsky.social")
            already_before = repository.is_already_replied("at://post/2")
            repository.mark_replied("at://post/2", "alice.bsky.social", "at://reply/2")
            already_after = repository.is_already_replied("at://post/2")
            repository.increment_today("alice.bsky.social", date(2026, 3, 28))
            repository.increment_today("alice.bsky.social", date(2026, 3, 28))
            count = repository.count_today("alice.bsky.social", date(2026, 3, 28))

        self.assertEqual("at://post/1", state.last_seen_post_uri)
        self.assertFalse(already_before)
        self.assertTrue(already_after)
        self.assertEqual(2, count)


class FakeAuthorFeedClient:
    def __init__(self, did="did:plc:alice"):
        self.did = did
        self.calls = []

    def resolve_did(self, handle):
        self.calls.append(("resolve_did", handle))
        return self.did


class FakeReplyTextGenerator:
    def __init__(self, text="生成返信"):
        self.text = text
        self.calls = []

    def generate(self, handle, post_text, history):
        self.calls.append((handle, post_text, history))
        return self.text

    def generate_for_manual_reply(self, target_text):
        self.calls.append(("manual", target_text))
        return self.text


class InMemoryReplyStateRepository:
    def __init__(self):
        self.last_seen = {}
        self.replied = set()
        self.counts = {}
        self.calls = []

    def find_last_seen(self, handle):
        return self.last_seen.get(handle)

    def save_last_seen(self, handle, post_uri, indexed_at):
        self.calls.append(("save_last_seen", handle, post_uri, indexed_at))
        self.last_seen[handle] = type(
            "State",
            (),
            {"last_seen_post_uri": post_uri, "last_seen_indexed_at": indexed_at},
        )()

    def is_already_replied(self, post_uri):
        return post_uri in self.replied

    def mark_replied(self, post_uri, handle, replied_post_uri):
        self.calls.append(("mark_replied", post_uri, handle, replied_post_uri))
        self.replied.add(post_uri)

    def count_today(self, handle, target_date):
        return self.counts.get((handle, target_date), 0)

    def increment_today(self, handle, target_date):
        self.calls.append(("increment_today", handle, target_date))
        self.counts[(handle, target_date)] = self.count_today(handle, target_date) + 1


class InMemoryConversationRepository:
    def __init__(self):
        self.messages = []

    def append_user_message(self, handle, content):
        self.messages.append(("user", handle, content))

    def append_assistant_message(self, handle, content):
        self.messages.append(("assistant", handle, content))

    def find_recent(self, handle, limit):
        return []


class BlueskyReplyServiceTest(unittest.TestCase):
    def test_run_once_replies_to_new_post_and_updates_state(self):
        post = BlueskyFeedPost(
            uri="at://did:plc:alice/app.bsky.feed.post/1",
            cid="cid-1",
            text="hello",
            indexed_at=datetime(2026, 3, 28, 0, 0, tzinfo=timezone.utc),
            repost=False,
            reply=False,
            root_uri=None,
            root_cid=None,
        )
        client = FakeBlueskyApiClient()
        client.get_author_feed = lambda did, limit, access_jwt=None: [post]
        repository = InMemoryReplyStateRepository()
        conversation = InMemoryConversationRepository()
        generator = FakeReplyTextGenerator("返信します")
        service = BlueskyReplyService(
            BlueskyProperties(
                enabled=True,
                handle="rei.bsky.social",
                app_password="app-password",
                reply=BlueskyReplyProperties(
                    enabled=True,
                    users=[BlueskyReplyUser("alice.bsky.social", probability=1.0, max_replies_per_day=1)],
                ),
            ),
            FakeAuthorFeedClient(),
            repository,
            conversation,
            generator,
            client,
            random_source=lambda: 0.0,
            today_factory=lambda: date(2026, 3, 28),
            now_factory=lambda: datetime(2026, 3, 28, 0, 30, tzinfo=timezone.utc),
        )

        service.run_once()

        self.assertIn(("user", "alice.bsky.social", "hello"), conversation.messages)
        self.assertIn(("assistant", "alice.bsky.social", "返信します"), conversation.messages)
        self.assertIn(("mark_replied", post.uri, "alice.bsky.social", "at://did:plc:abc/app.bsky.feed.post/reply"), repository.calls)
        self.assertIn(("increment_today", "alice.bsky.social", date(2026, 3, 28)), repository.calls)
        self.assertIn(("save_last_seen", "alice.bsky.social", post.uri, post.indexed_at), repository.calls)

    def test_run_once_does_nothing_when_reply_is_disabled(self):
        author_feed = FakeAuthorFeedClient()
        service = BlueskyReplyService(
            BlueskyProperties(reply=BlueskyReplyProperties(enabled=False)),
            author_feed,
            InMemoryReplyStateRepository(),
            InMemoryConversationRepository(),
            FakeReplyTextGenerator(),
            FakeBlueskyApiClient(),
        )

        service.run_once()

        self.assertEqual([], author_feed.calls)


class BlueskyReplySchedulerTest(unittest.TestCase):
    def test_run_delegates_to_service(self):
        calls = []

        class FakeService:
            def run_once(self):
                calls.append("run_once")

        BlueskyReplyScheduler(FakeService()).run()

        self.assertEqual(["run_once"], calls)


if __name__ == "__main__":
    unittest.main()
