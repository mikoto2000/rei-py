from __future__ import annotations

from dataclasses import dataclass
from typing import TextIO

from rei.agent import ReiAgent
from rei.commands import CommandRegistry


@dataclass
class ModelHolder:
    current_model: str

    def get(self) -> str:
        return self.current_model

    def set(self, model: str) -> None:
        self.current_model = model


def register_chat_commands(registry: CommandRegistry, agent: ReiAgent, model_holder: ModelHolder) -> None:
    registry.register("chat", "Chat with AI", _ChatCommand(agent).run)
    registry.register("model", "使用する chat モデルを確認・指定します", _ModelCommand(model_holder).run)


@dataclass(frozen=True)
class _ChatCommand:
    agent: ReiAgent

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /chat PROMPT", file=stderr)
            return 2
        print(self.agent.chat(" ".join(args)), file=stdout)
        return 0


@dataclass(frozen=True)
class _ModelCommand:
    model_holder: ModelHolder

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if args:
            self.model_holder.set(args[0])
        print(self.model_holder.get(), file=stdout)
        return 0
