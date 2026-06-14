from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from rei.feed_fetcher import FeedFetchError
from rei.feed_models import Feed, FeedUpdateResult


@dataclass(frozen=True)
class FeedUpdateService:
    feed_service: Any
    feed_fetcher: Any
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def update(self, feed_id: int) -> FeedUpdateResult:
        feed = self.feed_service.find_by_id(feed_id)
        fetched_at = self.now_factory()
        try:
            fetched = self.feed_fetcher.fetch(feed.url)
            self.feed_service.update_fetched_metadata(feed_id, fetched.title, fetched.site_url, fetched.description, fetched_at)
            added_items = self.feed_service.save_fetched_items(feed_id, fetched.items, fetched_at)
            return FeedUpdateResult(feed_id, _feed_display_name(feed, fetched.title), added_items, None)
        except FeedFetchError as error:
            self.feed_service.record_fetch_failure(feed_id, fetched_at, str(error), error.http_status)
            return FeedUpdateResult(feed_id, _feed_display_name(feed, None), 0, str(error))

    def update_all(self) -> list[FeedUpdateResult]:
        results: list[FeedUpdateResult] = []
        for feed in self.feed_service.list():
            if not feed.enabled:
                continue
            results.append(self.update(feed.id))
        return results


def _feed_display_name(feed: Feed, fetched_title: str | None) -> str:
    if feed.display_name is not None and feed.display_name.strip():
        return feed.display_name
    if fetched_title is not None and fetched_title.strip():
        return fetched_title
    return feed.url
