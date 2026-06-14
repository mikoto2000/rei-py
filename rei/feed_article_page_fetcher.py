from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rei.feed_models import FeedBriefingItem


@dataclass(frozen=True)
class DefaultFeedArticlePageFetcher:
    web_page_fetcher: Any

    def fetch(self, item: FeedBriefingItem):
        try:
            return self.web_page_fetcher.fetch(
                {
                    "title": item.title,
                    "url": item.url,
                    "snippet": "",
                    "published_at": None if item.published_at is None else item.published_at.isoformat(),
                }
            )
        except Exception as error:
            raise RuntimeError(f"記事本文の取得に失敗しました: {item.url}") from error
