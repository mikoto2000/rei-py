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


def register_reminder_job(
    scheduler: Any,
    reminder_job: Any,
    *,
    cron: str = "* * * * *",
    enabled: bool = True,
) -> None:
    scheduler.register("reminder", cron, reminder_job.run_once, enabled=enabled)


def register_interest_discovery_job(
    scheduler: Any,
    interest_discovery_job: Any,
    *,
    cron: str = "0 0 7 * * *",
    enabled: bool = True,
) -> None:
    scheduler.register("interest-discovery", cron, interest_discovery_job.run, enabled=enabled)


def register_bluesky_reply_scheduler(
    scheduler: Any,
    bluesky_reply_scheduler: Any,
    *,
    cron: str = "*/15 * * * *",
    enabled: bool = True,
) -> None:
    scheduler.register("bluesky-reply", cron, bluesky_reply_scheduler.run, enabled=enabled)
