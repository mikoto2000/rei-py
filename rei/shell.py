from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import time, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TextIO

from rei.agent import ReiAgent
from rei.chat_errors import build_chat_error_message, is_chat_cancellation, is_chat_timeout
from rei.chat_commands import print_chat_stream_events
from rei.commands import CommandRegistry
from rei.inline_attachments import InlineAttachmentResolver
from rei.paths import ReiPaths

COMMAND_COMPLETION_MESSAGE = "コマンド実行が完了しました"


def package_version() -> str:
    try:
        return version("rei")
    except PackageNotFoundError:
        return "v0.1.0"


@dataclass
class Shell:
    agent: ReiAgent
    model_name: str | Callable[[], str]
    version: str = package_version()
    clock: Callable[[], time] = lambda: datetime.now().time()
    command_registry: CommandRegistry | None = None
    history_path: Path | None = ReiPaths().history_file_path()
    attachment_resolver: InlineAttachmentResolver = InlineAttachmentResolver()
    completion_notifier: Callable[[str], None] | None = None
    memory_consolidator: object | None = None
    chat_response_narrator: object | None = None
    background_job_monitor: object | None = None

    def run(
        self,
        *,
        input_func: Callable[[str], str] = input,
        stdout: TextIO = sys.stdout,
        stderr: TextIO = sys.stderr,
    ) -> int:
        self._print_banner(stdout)
        while True:
            try:
                line = input_func(self.prompt())
            except KeyboardInterrupt:
                print(file=stdout)
                continue
            except EOFError:
                print(file=stdout)
                return 0

            if line is None:
                return 0

            self._append_history(line)
            line = self._read_possibly_multiline_input(line, input_func)
            text = line.strip()
            if not text:
                continue
            if text in ("/exit", "/quit"):
                if self._should_keep_running_for_background_jobs(input_func, stdout):
                    continue
                return 0
            if text == "/help":
                print(format_user_input(text), end="", file=stdout)
                self._print_help(stdout)
                continue
            if text == "/version":
                print(format_user_input(text), end="", file=stdout)
                print(self.version, file=stdout)
                continue
            if text == "/paste":
                pasted = self._read_paste_block(input_func)
                if pasted.strip():
                    print(format_user_input(pasted), end="", file=stdout)
                    self._chat(pasted, stdout, stderr)
                continue
            if text.startswith("/"):
                registry = self.command_registry or CommandRegistry()
                print(format_user_input(text), end="", file=stdout)
                registry.dispatch(text, stdout=stdout, stderr=stderr)
                continue

            print(format_user_input(line), end="", file=stdout)
            self._chat(line, stdout, stderr)

    def _chat(self, message: str, stdout: TextIO, stderr: TextIO) -> None:
        try:
            if self.chat_response_narrator is not None:
                self.chat_response_narrator.reset()
            resolved = self.attachment_resolver.resolve(message)
            for warning in resolved.warnings:
                print(warning, file=stderr)
            prompt = resolved.to_prompt_text()
            if hasattr(self.agent, "stream_chat_events"):
                answer = self._print_chat_stream_events_and_collect_answer(
                    self.agent.stream_chat_events(prompt),
                    stdout,
                )
                self._narrate_if_possible(answer)
                self._notify_completion()
                self._print_memory_consolidation_suggestion(stdout)
                return
            if hasattr(self.agent, "stream_chat"):
                answer_chunks = []
                for chunk in self.agent.stream_chat(prompt):
                    print(chunk, end="", file=stdout)
                    answer_chunks.append(str(chunk))
                print(file=stdout)
                self._narrate_if_possible("".join(answer_chunks))
                self._notify_completion()
                self._print_memory_consolidation_suggestion(stdout)
                return
            answer = self.agent.chat(prompt)
            print(answer, file=stdout)
            self._narrate_if_possible(str(answer))
            self._notify_completion()
            self._print_memory_consolidation_suggestion(stdout)
        except BaseException as error:
            if is_chat_cancellation(error):
                print("[cancelled]", file=stderr)
                return
            if is_chat_timeout(error):
                print("[error] 回答の取得がタイムアウトしました", file=stderr)
                return
            print(f"[error] {build_chat_error_message(error)}", file=stderr)

    def _should_keep_running_for_background_jobs(self, input_func: Callable[[str], str], stdout: TextIO) -> bool:
        if self.background_job_monitor is None:
            return False
        has_running_jobs = getattr(self.background_job_monitor, "has_running_jobs", None)
        if not callable(has_running_jobs) or not has_running_jobs():
            return False
        answer = input_func("実行中のジョブがあります。終了しますか? [y/N] ")
        print("実行中のジョブがあります。終了しますか? [y/N]", file=stdout)
        return answer.strip().lower() not in ("y", "yes")

    def prompt(self) -> str:
        model_name = self.model_name() if callable(self.model_name) else self.model_name
        return f"{self.clock().strftime('%H:%M')} {model_name}> "

    def _read_paste_block(self, input_func: Callable[[str], str]) -> str:
        lines: list[str] = []
        while True:
            line = input_func("paste> ")
            if line is None or line == ".":
                break
            lines.append(line)
        return "\n".join(lines)

    def _read_possibly_multiline_input(self, first_line: str, input_func: Callable[[str], str]) -> str:
        if not first_line.endswith("\\"):
            return first_line

        lines: list[str] = []
        line = first_line
        while line.endswith("\\"):
            lines.append(line[:-1])
            try:
                line = input_func("...> ")
            except EOFError:
                return "\n".join(lines)
            if line is None:
                return "\n".join(lines)
        lines.append(line)
        return "\n".join(lines)

    def _print_banner(self, stdout: TextIO) -> None:
        print("AI Shell", file=stdout)
        print("通常入力は chat として扱います。/exit で終了します。", file=stdout)
        print("/paste で複数行入力モード（終了は単独行の . ）", file=stdout)

    def _print_help(self, stdout: TextIO) -> None:
        print("Commands:", file=stdout)
        print("/help     show this help", file=stdout)
        print("/version  show version", file=stdout)
        print("/paste    enter multiline paste mode", file=stdout)
        print("/exit     exit", file=stdout)
        print("/quit     exit", file=stdout)
        if self.command_registry is not None:
            for line in self.command_registry.format_help().splitlines()[1:]:
                print(line, file=stdout)

    def _append_history(self, line: str) -> None:
        if self.history_path is None:
            return
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        with self.history_path.open("a", encoding="utf-8") as history:
            history.write(line)
            history.write("\n")

    def _notify_completion(self) -> None:
        if self.chat_response_narrator is not None and self.chat_response_narrator.was_narrated():
            return
        if self.completion_notifier is not None:
            self.completion_notifier(COMMAND_COMPLETION_MESSAGE)

    def _narrate_if_possible(self, answer: str) -> None:
        if self.chat_response_narrator is not None:
            self.chat_response_narrator.narrate_if_completed(answer)

    def _print_chat_stream_events_and_collect_answer(self, events, stdout: TextIO) -> str:
        thinking_started = False
        answer_started = False
        answer_chunks = []
        for event in events:
            if event.kind == "thinking":
                if not thinking_started:
                    print("=== thinking ===", file=stdout)
                    thinking_started = True
                print(event.text, end="", file=stdout)
            elif event.kind == "answer":
                if not answer_started:
                    if thinking_started:
                        print(file=stdout)
                    print("=== answer ===", file=stdout)
                    answer_started = True
                print(event.text, end="", file=stdout)
                answer_chunks.append(event.text)
        if thinking_started or answer_started:
            print(file=stdout)
        return "".join(answer_chunks)

    def _print_memory_consolidation_suggestion(self, stdout: TextIO) -> None:
        if self.memory_consolidator is None:
            return
        should_suggest = getattr(self.memory_consolidator, "should_suggest_consolidation_now", None)
        if should_suggest is not None and should_suggest():
            print("[memory] 会話履歴の整理候補があります: /memory consolidate", file=stdout)


def format_user_input(input_text: str) -> str:
    lines = ["", "┌ User"]
    lines.extend(input_text.splitlines())
    lines.extend(["└", ""])
    return "\n".join(lines) + "\n"
