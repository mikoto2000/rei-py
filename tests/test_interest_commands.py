from __future__ import annotations

import io
import unittest

from rei.commands import CommandRegistry
from rei.interest import InterestUpdate
from rei.interest_commands import register_interest_commands


class FakeInterestUpdateService:
    def __init__(self, updates=None):
        self.updates = updates or []
        self.calls = []

    def list_recent(self, recent_hours):
        self.calls.append(recent_hours)
        return self.updates


class FakeInterestDiscoveryJob:
    def __init__(self, updates=None):
        self.updates = updates or []
        self.progress_messages = ["候補トピックを抽出しています...", "1/2 件目を検索しています: Neovim 開発環境"]

    def discover_now(self, progress_listener=None):
        for message in self.progress_messages:
            progress_listener(message)
        return self.updates


class InterestCommandTest(unittest.TestCase):
    def test_list_prints_recent_interest_updates(self):
        service = FakeInterestUpdateService(
            [
                InterestUpdate(
                    1,
                    "Neovim 開発環境",
                    "繰り返し話題",
                    "Neovim devcontainer best practices",
                    "Neovim docs",
                    ["https://example.com/nvim"],
                    "2026-04-18T00:00:00+00:00",
                )
            ]
        )
        registry = CommandRegistry()
        register_interest_commands(registry, service, FakeInterestDiscoveryJob())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/interest list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([24], service.calls)
        self.assertIn("Neovim 開発環境", stdout.getvalue())
        self.assertIn("Neovim docs", stdout.getvalue())
        self.assertIn("https://example.com/nvim", stdout.getvalue())

    def test_list_accepts_hours_option(self):
        service = FakeInterestUpdateService([])
        registry = CommandRegistry()
        register_interest_commands(registry, service, FakeInterestDiscoveryJob())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/interest list --hours 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([1], service.calls)
        self.assertIn("興味更新はありません", stdout.getvalue())

    def test_discover_runs_job_and_prints_saved_topics(self):
        updates = [
            InterestUpdate(1, "Neovim 開発環境", "reason", "query", "Neovim docs", [], "2026-04-18T00:00:00+00:00"),
            InterestUpdate(2, "GitHub Actions 最適化", "reason", "query2", "GitHub Actions docs", [], "2026-04-18T00:05:00+00:00"),
        ]
        registry = CommandRegistry()
        register_interest_commands(registry, FakeInterestUpdateService(), FakeInterestDiscoveryJob(updates))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/interest discover", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        output = stdout.getvalue()
        self.assertIn("候補トピックを抽出しています...", output)
        self.assertIn("1/2 件目を検索しています: Neovim 開発環境", output)
        self.assertIn("興味更新を 2 件追加しました", output)
        self.assertIn("- Neovim 開発環境 | Neovim docs", output)
        self.assertIn("- GitHub Actions 最適化 | GitHub Actions docs", output)


if __name__ == "__main__":
    unittest.main()
