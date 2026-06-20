from __future__ import annotations

import json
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


@dataclass(frozen=True)
class BlueskyPostService:
    properties: BlueskyProperties
    bluesky_api_client: Any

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


@dataclass(frozen=True)
class BlueskyPostTools:
    bluesky_post_service: Any

    def bluesky_post(self, text: str) -> str:
        result = self.bluesky_post_service.post(text)
        if not result.success:
            return result.message
        return f"{result.message}\npostUri: {result.post_uri}\npostUrl: {result.post_url}"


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
