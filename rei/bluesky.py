from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Callable


CREATE_SESSION_URL = "https://bsky.social/xrpc/com.atproto.server.createSession"
CREATE_RECORD_URL = "https://bsky.social/xrpc/com.atproto.repo.createRecord"


@dataclass(frozen=True)
class BlueskyProperties:
    enabled: bool = False
    handle: str = ""
    app_password: str = ""
    max_post_length: int = 300
    reply: "BlueskyReplyProperties" = None


@dataclass(frozen=True)
class BlueskyReplyUser:
    handle: str
    probability: float = 1.0
    max_replies_per_day: int = 0


@dataclass(frozen=True)
class BlueskyReplyProperties:
    enabled: bool = False
    dry_run: bool = False
    check_interval_seconds: int = 300
    fetch_limit: int = 30
    exclude_replies: bool = True
    exclude_reposts: bool = True
    max_post_age_minutes: int = 120
    users: list[BlueskyReplyUser] = None


@dataclass(frozen=True)
class BlueskyFeedPost:
    uri: str
    cid: str
    text: str
    indexed_at: datetime
    repost: bool
    reply: bool
    root_uri: str | None
    root_cid: str | None


@dataclass(frozen=True)
class BlueskyReplyTarget:
    parent_uri: str
    parent_cid: str
    root_uri: str
    root_cid: str
    target_text: str


@dataclass(frozen=True)
class BlueskyAuthResult:
    success: bool
    access_jwt: str | None
    did: str | None


@dataclass(frozen=True)
class BlueskyRawPostResult:
    success: bool
    post_uri: str | None


@dataclass(frozen=True)
class BlueskyPostResult:
    success: bool
    message: str
    post_uri: str | None
    post_url: str | None


class BlueskyApiClient:
    def __init__(self, http_client: Any | None = None, now_factory: Callable[[], str] | None = None):
        self.http_client = http_client or _UrllibJsonHttpClient()
        self.now_factory = now_factory or _now_iso

    def authenticate(self, handle: str, app_password: str) -> BlueskyAuthResult:
        response = self.http_client.post_json(
            CREATE_SESSION_URL,
            {"identifier": handle, "password": app_password},
        )
        access_jwt = response.get("accessJwt") if isinstance(response, dict) else None
        did = response.get("did") if isinstance(response, dict) else None
        return BlueskyAuthResult(bool(access_jwt and did), access_jwt, did)

    def create_post(self, access_jwt: str, did: str, text: str) -> BlueskyRawPostResult:
        response = self.http_client.post_json(
            CREATE_RECORD_URL,
            {
                "repo": did,
                "collection": "app.bsky.feed.post",
                "record": {
                    "$type": "app.bsky.feed.post",
                    "text": text,
                    "createdAt": self.now_factory(),
                },
            },
            headers={"Authorization": f"Bearer {access_jwt}"},
        )
        post_uri = response.get("uri") if isinstance(response, dict) else None
        return BlueskyRawPostResult(bool(post_uri), post_uri)

    def create_reply(
        self,
        access_jwt: str,
        did: str,
        text: str,
        parent_uri: str,
        parent_cid: str,
        root_uri: str,
        root_cid: str,
    ) -> BlueskyRawPostResult:
        response = self.http_client.post_json(
            CREATE_RECORD_URL,
            {
                "repo": did,
                "collection": "app.bsky.feed.post",
                "record": {
                    "$type": "app.bsky.feed.post",
                    "text": text,
                    "createdAt": self.now_factory(),
                    "reply": {
                        "parent": {"uri": parent_uri, "cid": parent_cid},
                        "root": {"uri": root_uri, "cid": root_cid},
                    },
                },
            },
            headers={"Authorization": f"Bearer {access_jwt}"},
        )
        post_uri = response.get("uri") if isinstance(response, dict) else None
        return BlueskyRawPostResult(bool(post_uri), post_uri)


@dataclass(frozen=True)
class BlueskyPostService:
    properties: BlueskyProperties
    bluesky_api_client: Any
    reply_text_generator: Any | None = None
    conversation_repository: Any | None = None

    def post(self, text: str | None) -> BlueskyPostResult:
        try:
            validation = self._validate_post_request(text)
            if validation is not None:
                return validation
            assert text is not None
            auth_result = self.bluesky_api_client.authenticate(self.properties.handle, self.properties.app_password)
            if not auth_result.success:
                return BlueskyPostResult(False, "Bluesky authentication failed", None, None)
            post_result = self.bluesky_api_client.create_post(auth_result.access_jwt, auth_result.did, text)
            if not post_result.success:
                return BlueskyPostResult(False, "Bluesky post failed", None, None)
            return BlueskyPostResult(
                True,
                "Bluesky post created",
                post_result.post_uri,
                _to_post_url(post_result.post_uri),
            )
        except Exception:
            return BlueskyPostResult(False, "Bluesky post failed due to unexpected error", None, None)

    def reply(self, target_post_uri_or_url: str, text: str | None = None) -> BlueskyPostResult:
        try:
            if text is None and self.reply_text_generator is None:
                return BlueskyPostResult(False, "Reply text generator is not configured", None, None)
            validation = self._validate_post_request(text if text is not None else "placeholder")
            if validation is not None:
                return validation
            if not target_post_uri_or_url or not target_post_uri_or_url.strip():
                return BlueskyPostResult(False, "Target post URI/URL must not be blank", None, None)
            auth_result = self.bluesky_api_client.authenticate(self.properties.handle, self.properties.app_password)
            if not auth_result.success:
                return BlueskyPostResult(False, "Bluesky authentication failed", None, None)
            target = self.bluesky_api_client.resolve_reply_target(auth_result.access_jwt, target_post_uri_or_url)
            if target is None or not target.parent_uri or not target.parent_cid or not target.root_uri or not target.root_cid:
                return BlueskyPostResult(False, "Failed to resolve reply target", None, None)
            reply_text = text
            if reply_text is None:
                reply_text = self.reply_text_generator.generate_for_manual_reply(target.target_text)
            validation = self._validate_post_request(reply_text)
            if validation is not None:
                return validation
            result = self.bluesky_api_client.create_reply(
                auth_result.access_jwt,
                auth_result.did,
                reply_text,
                target.parent_uri,
                target.parent_cid,
                target.root_uri,
                target.root_cid,
            )
            if not result.success:
                return BlueskyPostResult(False, "Bluesky reply failed", None, None)
            self._append_conversation(target, reply_text)
            return BlueskyPostResult(True, "Bluesky reply created", result.post_uri, _to_post_url(result.post_uri))
        except Exception:
            return BlueskyPostResult(False, "Bluesky reply failed due to unexpected error", None, None)

    def _validate_post_request(self, text: str | None) -> BlueskyPostResult | None:
        if not self.properties.enabled:
            return BlueskyPostResult(False, "Bluesky posting is disabled", None, None)
        if not self.properties.handle.strip() or not self.properties.app_password.strip():
            return BlueskyPostResult(False, "Bluesky credentials are not configured", None, None)
        if text is None or not text.strip():
            return BlueskyPostResult(False, "Post text must not be blank", None, None)
        if len(text) > self.properties.max_post_length:
            return BlueskyPostResult(False, f"Post text exceeds max length: {self.properties.max_post_length}", None, None)
        return None

    def _append_conversation(self, target: BlueskyReplyTarget, reply_text: str) -> None:
        if self.conversation_repository is None:
            return
        handle = _conversation_handle(target.parent_uri)
        if not handle:
            return
        self.conversation_repository.append_user_message(handle, target.target_text or "")
        self.conversation_repository.append_assistant_message(handle, reply_text or "")


@dataclass(frozen=True)
class BlueskyPostTools:
    bluesky_post_service: Any

    def bluesky_post(self, text: str) -> str:
        result = self.bluesky_post_service.post(text)
        if not result.success:
            return result.message
        return f"{result.message}\npostUri: {result.post_uri}\npostUrl: {result.post_url}"


class BlueskyReplyTextGenerator:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def generate(self, handle: str, post_text: str, history: list[Any]) -> str:
        if self.llm_client is None:
            return ""
        return self.llm_client(f"Bluesky reply to {handle}: {post_text}")

    def generate_for_manual_reply(self, target_text: str) -> str:
        if self.llm_client is None:
            return ""
        return self.llm_client(f"Bluesky manual reply: {target_text}")


@dataclass(frozen=True)
class BlueskyAuthorFeedClient:
    bluesky_api_client: Any

    def resolve_did(self, handle: str) -> str | None:
        return self.bluesky_api_client.resolve_handle(handle)

    def get_author_feed(self, actor_did: str, limit: int):
        return self.bluesky_api_client.get_author_feed(actor_did, limit)


class BlueskyReplyPropertiesValidator:
    def validate(self, reply: BlueskyReplyProperties | None) -> None:
        if reply is None:
            raise RuntimeError("Bluesky reply configuration is missing")
        if reply.check_interval_seconds < 10:
            raise RuntimeError("rei.bluesky.reply.check-interval-seconds must be >= 10")
        if reply.fetch_limit < 1 or reply.fetch_limit > 100:
            raise RuntimeError("rei.bluesky.reply.fetch-limit must be between 1 and 100")
        if reply.max_post_age_minutes < 1:
            raise RuntimeError("rei.bluesky.reply.max-post-age-minutes must be >= 1")
        for user in reply.users or []:
            if not user.handle.strip():
                raise RuntimeError("rei.bluesky.reply.users[].handle must not be blank")
            if user.probability < 0.0 or user.probability > 1.0:
                raise RuntimeError("rei.bluesky.reply.users[].probability must be between 0.0 and 1.0")
            if user.max_replies_per_day < 0:
                raise RuntimeError("rei.bluesky.reply.users[].max-replies-per-day must be >= 0")


class BlueskyReplyService:
    def __init__(
        self,
        properties: BlueskyProperties,
        author_feed_client: Any,
        repository: Any,
        conversation_repository: Any,
        reply_text_generator: Any,
        bluesky_api_client: Any,
        *,
        validator: BlueskyReplyPropertiesValidator | None = None,
        random_source: Callable[[], float] | None = None,
        today_factory: Callable[[], date] | None = None,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.properties = properties
        self.author_feed_client = author_feed_client
        self.repository = repository
        self.conversation_repository = conversation_repository
        self.reply_text_generator = reply_text_generator
        self.bluesky_api_client = bluesky_api_client
        self.validator = validator or BlueskyReplyPropertiesValidator()
        self.random_source = random_source or (lambda: 0.0)
        self.today_factory = today_factory or date.today
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    def run_once(self) -> None:
        reply = self.properties.reply
        if reply is None or not reply.enabled:
            return
        self.validator.validate(reply)
        for user in reply.users or []:
            self._process_user(user, reply)

    def _process_user(self, user: BlueskyReplyUser, reply: BlueskyReplyProperties) -> None:
        did = self.author_feed_client.resolve_did(user.handle)
        if not did:
            return
        auth = self._authenticate_bot()
        if not auth.success:
            return
        feed = self.bluesky_api_client.get_author_feed(did, reply.fetch_limit, auth.access_jwt)
        newest = max((post for post in feed if post.indexed_at is not None), key=lambda post: post.indexed_at, default=None)
        candidates = sorted((post for post in feed if self._is_new_post(user.handle, post)), key=lambda post: post.indexed_at)
        for post in candidates:
            force_reply = self._mentions_rei(post.text)
            if self._skip_reason(post, user, reply, force_reply) is not None:
                continue
            if reply.dry_run:
                continue
            self.conversation_repository.append_user_message(user.handle, post.text or "")
            history = self.conversation_repository.find_recent(user.handle, 10)
            text = self.reply_text_generator.generate(user.handle, post.text, history)
            result = self.bluesky_api_client.create_reply(
                auth.access_jwt,
                auth.did,
                text,
                post.uri,
                post.cid,
                post.root_uri or post.uri,
                post.root_cid or post.cid,
            )
            if result.success:
                self.repository.mark_replied(post.uri, user.handle, result.post_uri)
                self.repository.increment_today(user.handle, self.today_factory())
                self.conversation_repository.append_assistant_message(user.handle, text)
        if newest is not None:
            self.repository.save_last_seen(user.handle, newest.uri, newest.indexed_at)

    def _authenticate_bot(self):
        if not self.properties.handle.strip() or not self.properties.app_password.strip():
            return BlueskyAuthResult(False, None, None)
        try:
            return self.bluesky_api_client.authenticate(self.properties.handle, self.properties.app_password)
        except Exception:
            return BlueskyAuthResult(False, None, None)

    def _is_new_post(self, handle: str, post: BlueskyFeedPost) -> bool:
        if post is None or not post.uri or post.indexed_at is None:
            return False
        state = self.repository.find_last_seen(handle)
        if state is None or getattr(state, "last_seen_indexed_at", None) is None:
            return True
        last_indexed = state.last_seen_indexed_at
        if isinstance(last_indexed, str):
            last_indexed = datetime.fromisoformat(last_indexed)
        return post.indexed_at > last_indexed or (
            post.indexed_at == last_indexed and post.uri != state.last_seen_post_uri
        )

    def _mentions_rei(self, text: str | None) -> bool:
        if not text or not self.properties.handle.strip():
            return False
        handle = self.properties.handle.lower()
        short_handle = handle.split(".", 1)[0]
        return re.search(rf"(?i)(?<![\w])@({re.escape(handle)}|{re.escape(short_handle)})(?![\w])", text) is not None

    def _skip_reason(
        self,
        post: BlueskyFeedPost,
        user: BlueskyReplyUser,
        reply: BlueskyReplyProperties,
        force_reply: bool,
    ) -> str | None:
        if reply.exclude_replies and post.reply:
            return "reply"
        if reply.exclude_reposts and post.repost:
            return "repost"
        cutoff = self.now_factory() - __import__("datetime").timedelta(minutes=reply.max_post_age_minutes)
        if not force_reply and post.indexed_at < cutoff:
            return "old"
        if self.repository.is_already_replied(post.uri):
            return "already_replied"
        if not force_reply:
            if self.random_source() >= user.probability:
                return "probability"
            if user.max_replies_per_day > 0 and self.repository.count_today(user.handle, self.today_factory()) >= user.max_replies_per_day:
                return "daily_limit"
        return None


@dataclass(frozen=True)
class BlueskyReplyScheduler:
    bluesky_reply_service: Any

    def run(self) -> None:
        self.bluesky_reply_service.run_once()


@dataclass(frozen=True)
class BlueskyConversationMessage:
    role: str
    content: str
    created_at: str


@dataclass(frozen=True)
class BlueskyUserState:
    handle: str
    last_seen_post_uri: str | None
    last_seen_indexed_at: str | None
    updated_at: str


@dataclass(frozen=True)
class BlueskyReplyConversationRepository:
    connection_factory: Any

    def initialize_schema(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bluesky_reply_conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    handle TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def append_user_message(self, handle: str, content: str) -> None:
        self._append(handle, "user", content)

    def append_assistant_message(self, handle: str, content: str) -> None:
        self._append(handle, "assistant", content)

    def find_recent(self, handle: str, limit: int) -> list[BlueskyConversationMessage]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT role, content, created_at
                FROM bluesky_reply_conversations
                WHERE handle = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (handle, max(1, limit)),
            ).fetchall()
        return [BlueskyConversationMessage(row[0], row[1], row[2]) for row in reversed(rows)]

    def list_handles(self) -> list[str]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                "SELECT DISTINCT handle FROM bluesky_reply_conversations ORDER BY handle"
            ).fetchall()
        return [row[0] for row in rows]

    def _append(self, handle: str, role: str, content: str) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                INSERT INTO bluesky_reply_conversations(handle, role, content, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (handle, role, content, _now_iso()),
            )
            connection.commit()


@dataclass(frozen=True)
class BlueskyReplyStateRepository:
    connection_factory: Any

    def initialize_schema(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bluesky_reply_user_state (
                    handle TEXT PRIMARY KEY,
                    last_seen_post_uri TEXT,
                    last_seen_indexed_at TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bluesky_replied_posts (
                    post_uri TEXT PRIMARY KEY,
                    handle TEXT NOT NULL,
                    replied_post_uri TEXT,
                    replied_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bluesky_reply_daily_count (
                    handle TEXT NOT NULL,
                    date TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    PRIMARY KEY(handle, date)
                )
                """
            )
            connection.commit()

    def find_last_seen(self, handle: str) -> BlueskyUserState | None:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                """
                SELECT handle, last_seen_post_uri, last_seen_indexed_at, updated_at
                FROM bluesky_reply_user_state
                WHERE handle = ?
                """,
                (handle,),
            ).fetchone()
        if row is None:
            return None
        return BlueskyUserState(row[0], row[1], row[2], row[3])

    def save_last_seen(self, handle: str, post_uri: str, indexed_at: str | None) -> None:
        now = _now_iso()
        with self.connection_factory.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE bluesky_reply_user_state
                SET last_seen_post_uri = ?, last_seen_indexed_at = ?, updated_at = ?
                WHERE handle = ?
                """,
                (post_uri, indexed_at, now, handle),
            )
            if cursor.rowcount == 0:
                connection.execute(
                    """
                    INSERT INTO bluesky_reply_user_state(handle, last_seen_post_uri, last_seen_indexed_at, updated_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (handle, post_uri, indexed_at, now),
                )
            connection.commit()

    def is_already_replied(self, post_uri: str) -> bool:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM bluesky_replied_posts WHERE post_uri = ?",
                (post_uri,),
            ).fetchone()
        return row is not None and int(row[0]) > 0

    def mark_replied(self, post_uri: str, handle: str, replied_post_uri: str) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO bluesky_replied_posts(post_uri, handle, replied_post_uri, replied_at)
                VALUES (?, ?, ?, ?)
                """,
                (post_uri, handle, replied_post_uri, _now_iso()),
            )
            connection.commit()

    def count_today(self, handle: str, target_date: date) -> int:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                "SELECT count FROM bluesky_reply_daily_count WHERE handle = ? AND date = ?",
                (handle, target_date.isoformat()),
            ).fetchone()
        return 0 if row is None else int(row[0])

    def increment_today(self, handle: str, target_date: date) -> None:
        with self.connection_factory.connect() as connection:
            cursor = connection.execute(
                "UPDATE bluesky_reply_daily_count SET count = count + 1 WHERE handle = ? AND date = ?",
                (handle, target_date.isoformat()),
            )
            if cursor.rowcount == 0:
                connection.execute(
                    "INSERT INTO bluesky_reply_daily_count(handle, date, count) VALUES (?, ?, 1)",
                    (handle, target_date.isoformat()),
                )
            connection.commit()


class _UrllibJsonHttpClient:
    def post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_post_url(post_uri: str | None) -> str | None:
    if post_uri is None or not post_uri.strip():
        return None
    parts = post_uri.split("/")
    if len(parts) < 3:
        return None
    did = parts[2]
    rkey = parts[-1]
    return f"https://bsky.app/profile/{did}/post/{rkey}"


def _conversation_handle(parent_uri: str | None) -> str | None:
    if parent_uri is None or not parent_uri.strip():
        return None
    parts = parent_uri.split("/")
    if len(parts) < 3:
        return None
    return parts[2]
