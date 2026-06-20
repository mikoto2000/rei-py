from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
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
