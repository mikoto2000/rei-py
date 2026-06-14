from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any, TextIO


@dataclass(frozen=True)
class FeedUpdateJob:
    feed_update_service: Any

    def run_once(self, stdout: TextIO = sys.stdout) -> None:
        for result in self.feed_update_service.update_all():
            if result.error_message is None or not result.error_message.strip():
                print(f"feed update | {result.feed_name} | +{result.added_items}", file=stdout)
            else:
                print(f"feed update | {result.feed_name} | error | {result.error_message}", file=stdout)
