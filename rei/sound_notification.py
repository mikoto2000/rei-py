from __future__ import annotations

import re
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from typing import Callable, TextIO


MESSAGE_PLACEHOLDER = "{{MESSAGE}}"


@dataclass(frozen=True)
class SoundNotificationProperties:
    enabled: bool = False
    command: list[str] = field(default_factory=list)
    timeout_seconds: int = 300


class SoundNotificationService:
    def __init__(
        self,
        properties: SoundNotificationProperties,
        *,
        command_runner: Callable[[list[str], int], int] | None = None,
        stdout: TextIO = sys.stdout,
    ):
        self.properties = properties
        self.command_runner = command_runner or _run_command
        self.stdout = stdout
        self._lock = threading.Lock()

    def notify(self, message: str) -> None:
        with self._lock:
            if not self.properties.enabled or not self.properties.command:
                self._fallback_to_console(message)
                return
            command = [part.replace(MESSAGE_PLACEHOLDER, message) for part in self.properties.command]
            try:
                exit_code = self.command_runner(command, self.properties.timeout_seconds)
            except Exception:
                self._fallback_to_console(message)
                return
            if exit_code != 0:
                self._fallback_to_console(message)

    def _fallback_to_console(self, message: str) -> None:
        print(f"[notification] {message}", file=self.stdout)


@dataclass(frozen=True)
class SoundNotificationTools:
    sound_notification_service: object

    def sound_notify(self, message: str) -> str:
        try:
            self.sound_notification_service.notify(message)
            return f"通知しました: {message}"
        except Exception as error:
            return f"通知に失敗しました: {error}"


class ChatResponseNarrator:
    def __init__(self, sound_notification_service: object):
        self.sound_notification_service = sound_notification_service
        self._was_narrated = False

    def reset(self) -> None:
        self._was_narrated = False

    def narrate_if_completed(self, response_text: str | None) -> None:
        if response_text is None or not response_text.strip():
            self._was_narrated = False
            return
        sanitized = self.sanitize(response_text)
        if not sanitized.strip():
            self._was_narrated = False
            return
        self.sound_notification_service.notify(sanitized)
        self._was_narrated = True

    def was_narrated(self) -> bool:
        return self._was_narrated

    @staticmethod
    def sanitize(text: str) -> str:
        value = re.sub(r"```[\s\S]*?```", "", text)
        value = re.sub(r"(?m)^[ \t]*(-{3,}|\*{3,})[ \t]*$", "", value)
        value = re.sub(r"(?m)^#{1,6}\s+", "", value)
        value = re.sub(r"(?m)^>+\s?", "", value)
        value = re.sub(r"(?m)^([ \t]*)\*\s", r"\1- ", value)
        value = re.sub(r"\*\*(.+?)\*\*", r"\1", value)
        value = re.sub(r"__(.+?)__", r"\1", value)
        value = re.sub(r"\*(.+?)\*", r"\1", value)
        value = re.sub(r"_(.+?)_", r"\1", value)
        value = re.sub(r"`(.+?)`", r"\1", value)
        value = re.sub(r"\[(.+?)\]\(.*?\)", r"\1", value)
        value = "".join(character for character in value if character in "\n\r\t" or ord(character) >= 32)
        return value


def _run_command(command: list[str], timeout_seconds: int) -> int:
    completed = subprocess.run(command, timeout=timeout_seconds, check=False)
    return completed.returncode
