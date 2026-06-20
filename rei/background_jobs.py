from __future__ import annotations

from typing import Any


def register_feed_update_job(
    scheduler: Any,
    feed_update_job: Any,
    *,
    cron: str = "0 0 4 * * *",
    enabled: bool = True,
) -> None:
    scheduler.register("feed-update", cron, feed_update_job.run_once, enabled=enabled)
