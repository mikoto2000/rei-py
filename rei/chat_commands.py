from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol
from typing import TextIO

from rei.agent import ChatStreamEvent, ReiAgent
from rei.chat_errors import build_chat_error_message, is_chat_cancellation, is_chat_timeout
from rei.commands import CommandRegistry
from rei.inline_attachments import InlineAttachmentResolver
from rei.settings import Settings


@dataclass
class ModelHolder:
    current_model: str

    def get(self) -> str:
        return self.current_model

    def set(self, model: str) -> None:
        self.current_model = model


class ModelsClient(Protocol):
    def list_models(self) -> list[str]:
        pass


@dataclass(frozen=True)
class OpenAiCompatibleModelsService:
    client_factory: Callable[[], ModelsClient]

    def list_model_ids(self) -> list[str]:
        return sorted(self.client_factory().list_models())


@dataclass(frozen=True)
class OpenAiModelsClient:
    settings: Settings

    def list_models(self) -> list[str]:
        try:
            from openai import OpenAI
        except ModuleNotFoundError as error:
            raise RuntimeError("openai is not installed. Install rei dependencies first.") from error
        client = OpenAI(api_key=self.settings.openai_api_key, base_url=self.settings.openai_base_url)
        return [model.id for model in client.models.list().data]


def register_chat_commands(
    registry: CommandRegistry,
    agent: ReiAgent,
    model_holder: ModelHolder,
    models_service: OpenAiCompatibleModelsService | None = None,
) -> None:
    registry.register("chat", "Chat with AI", _ChatCommand(agent).run)
    registry.register("model", "使用する chat モデルを確認・指定します", _ModelCommand(model_holder).run)
    if models_service is not None:
        registry.register("models", "OpenAI 互換 API で利用可能なモデル一覧を表示します", _ModelsCommand(models_service).run)


@dataclass(frozen=True)
class _ChatCommand:
    agent: ReiAgent
    attachment_resolver: InlineAttachmentResolver = InlineAttachmentResolver()

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /chat PROMPT", file=stderr)
            return 2
        resolved = self.attachment_resolver.resolve(" ".join(args))
        for warning in resolved.warnings:
            print(warning, file=stderr)
        prompt = resolved.to_prompt_text()
        try:
            if hasattr(self.agent, "stream_chat_events"):
                print_chat_stream_events(self.agent.stream_chat_events(prompt), stdout)
                return 0
            if hasattr(self.agent, "stream_chat"):
                for chunk in self.agent.stream_chat(prompt):
                    print(chunk, end="", file=stdout)
                print(file=stdout)
                return 0
            print(self.agent.chat(prompt), file=stdout)
            return 0
        except BaseException as error:
            if is_chat_cancellation(error):
                print("[cancelled]", file=stderr)
                return 130
            if is_chat_timeout(error):
                print("[error] 回答の取得がタイムアウトしました", file=stderr)
                return 1
            print(f"[error] {build_chat_error_message(error)}", file=stderr)
            return 1


@dataclass(frozen=True)
class _ModelCommand:
    model_holder: ModelHolder

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if args:
            self.model_holder.set(args[0])
        print(self.model_holder.get(), file=stdout)
        return 0


@dataclass(frozen=True)
class _ModelsCommand:
    models_service: OpenAiCompatibleModelsService

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        for model_id in self.models_service.list_model_ids():
            print(model_id, file=stdout)
        return 0


def print_chat_stream_events(events, stdout: TextIO) -> None:
    thinking_started = False
    answer_started = False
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
    if thinking_started or answer_started:
        print(file=stdout)
