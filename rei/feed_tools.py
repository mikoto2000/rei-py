from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FeedTools:
    feed_service: Any
    feed_update_service: Any
    feed_summary_service: Any

    def feed_list(self):
        return self.feed_service.list()

    def feed_add(self, url: str, displayName: str | None):
        return self.feed_service.add(url, displayName)

    def feed_delete(self, id: int) -> str:
        self.feed_service.delete(id)
        return f"削除: {id}"

    def feed_update(self, id: int | None):
        if id is None:
            return _format_update_results(self.feed_update_service.update_all())
        return _format_update_results([self.feed_update_service.update(id)])

    def feed_summarize_briefing(self) -> str:
        return self.feed_summary_service.summarize_briefing()

    def feed_summarize_item(self, itemId: int) -> str:
        return self.feed_summary_service.summarize_item(itemId)


def _format_update_results(results) -> str:
    if not results:
        return "更新対象のフィードはありません"
    lines = []
    for result in results:
        if result.error_message is None or not result.error_message.strip():
            lines.append(f"- {result.feed_name} | +{result.added_items}")
        else:
            lines.append(f"- {result.feed_name} | error={result.error_message}")
    return "\n".join(lines)
