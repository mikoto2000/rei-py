from __future__ import annotations

import io
import unittest

from rei.sound_notification import (
    ChatResponseNarrator,
    SoundNotificationProperties,
    SoundNotificationService,
    SoundNotificationTools,
)


class SoundNotificationServiceTest(unittest.TestCase):
    def test_notify_falls_back_to_stdout_when_disabled(self):
        stdout = io.StringIO()
        service = SoundNotificationService(SoundNotificationProperties(enabled=False), stdout=stdout)

        service.notify("disabled message")

        self.assertEqual("[notification] disabled message\n", stdout.getvalue())

    def test_notify_replaces_message_placeholder_in_command(self):
        calls = []
        service = SoundNotificationService(
            SoundNotificationProperties(enabled=True, command=["say", "{{MESSAGE}}"]),
            command_runner=lambda command, timeout: calls.append((command, timeout)) or 0,
        )

        service.notify("hello world")

        self.assertEqual([(["say", "hello world"], 300)], calls)

    def test_notify_falls_back_to_stdout_when_command_fails(self):
        stdout = io.StringIO()
        service = SoundNotificationService(
            SoundNotificationProperties(enabled=True, command=["say", "{{MESSAGE}}"]),
            command_runner=lambda command, timeout: 1,
            stdout=stdout,
        )

        service.notify("failure message")

        self.assertEqual("[notification] failure message\n", stdout.getvalue())


class SoundNotificationToolsTest(unittest.TestCase):
    def test_sound_notify_delegates_to_service_and_returns_message(self):
        calls = []

        class FakeService:
            def notify(self, message):
                calls.append(message)

        tools = SoundNotificationTools(FakeService())

        self.assertEqual("通知しました: テストメッセージ", tools.sound_notify("テストメッセージ"))
        self.assertEqual(["テストメッセージ"], calls)


class ChatResponseNarratorTest(unittest.TestCase):
    def test_narrate_if_completed_sanitizes_markdown_and_marks_narrated(self):
        calls = []
        narrator = ChatResponseNarrator(type("Service", (), {"notify": lambda self, message: calls.append(message)})())

        narrator.narrate_if_completed("# 見出し\n```python\nprint('x')\n```\n**本文** [リンク](https://example.com)")

        self.assertEqual(["見出し\n\n本文 リンク"], calls)
        self.assertTrue(narrator.was_narrated())

    def test_narrate_if_completed_skips_blank_text(self):
        narrator = ChatResponseNarrator(type("Service", (), {"notify": lambda self, message: None})())

        narrator.narrate_if_completed("   ")

        self.assertFalse(narrator.was_narrated())


if __name__ == "__main__":
    unittest.main()
