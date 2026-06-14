from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Feed:
    id: int
    url: str
    title: str | None
    site_url: str | None
    description: str | None
    display_name: str | None
    enabled: bool
    created_at: datetime
    updated_at: datetime
    last_fetched_at: datetime | None


@dataclass(frozen=True)
class FeedItem:
    id: int
    feed_id: int
    title: str
    url: str
    published_at: datetime | None
    fetched_at: datetime
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class FeedFetchFailure:
    id: int
    feed_id: int
    failed_at: datetime
    error_message: str
    http_status: int | None


@dataclass(frozen=True)
class FetchedFeed:
    title: str | None
    site_url: str | None
    description: str | None
    items: list[FetchedFeedItem]


@dataclass(frozen=True)
class FetchedFeedItem:
    title: str
    url: str
    published_at: datetime | None


@dataclass(frozen=True)
class FeedBriefingItem:
    id: int
    title: str
    url: str
    published_at: datetime
    feed_name: str


@dataclass(frozen=True)
class FeedUpdateResult:
    feed_id: int
    feed_name: str
    added_items: int
    error_message: str | None


@dataclass(frozen=True)
class FeedHttpResponse:
    status_code: int
    body: str


@dataclass(frozen=True)
class FeedProperties:
    briefing_max_items: int = 3

    def __post_init__(self):
        if self.briefing_max_items <= 0:
            object.__setattr__(self, "briefing_max_items", 3)
