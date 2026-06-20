from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduledJob:
    name: str
    cron: str
    run: Callable[[], None]
    enabled: bool = True


class ManualScheduler:
    def __init__(self):
        self.jobs: list[ScheduledJob] = []

    def register(self, name: str, cron: str, run: Callable[[], None], *, enabled: bool = True) -> None:
        self.jobs.append(ScheduledJob(name, cron, run, enabled))

    def run_once(self, name: str) -> bool:
        for job in self.jobs:
            if job.name == name:
                if not job.enabled:
                    return False
                job.run()
                return True
        return False
