from __future__ import annotations

from typing import Any


def register_configured_background_jobs(
    scheduler: Any,
    settings: Any,
    *,
    feed_update_job: Any,
    reminder_job: Any,
    interest_discovery_job: Any,
    bluesky_reply_scheduler: Any,
) -> None:
    register_feed_update_job(
        scheduler,
        feed_update_job,
        cron=settings.feed_cron,
        enabled=settings.feed_job_enabled,
    )
    register_reminder_job(
        scheduler,
        reminder_job,
        cron=settings.reminder_cron,
        enabled=settings.reminder_job_enabled,
    )
    register_interest_discovery_job(
        scheduler,
        interest_discovery_job,
        cron=settings.interest_cron,
        enabled=settings.interest_enabled,
    )
    register_bluesky_reply_scheduler(
        scheduler,
        bluesky_reply_scheduler,
        cron=_cron_from_interval_seconds(settings.bluesky_reply_check_interval_seconds),
        enabled=settings.bluesky_reply_enabled,
    )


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


def _cron_from_interval_seconds(interval_seconds: int) -> str:
    minutes = max(1, interval_seconds // 60)
    return "* * * * *" if minutes == 1 else f"*/{minutes} * * * *"
