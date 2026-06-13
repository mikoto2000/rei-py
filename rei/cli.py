from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from rei.agent import ReiAgent, build_agent_executor
from rei.chat_commands import ModelHolder, OpenAiCompatibleModelsService, OpenAiModelsClient, register_chat_commands
from rei.commands import CommandRegistry
from rei.config_command import ExternalConfigFileService, register_config_commands
from rei.paths import ReiPaths
from rei.settings import Settings, load_system_prompt
from rei.shell import Shell


class _ArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO = sys.stderr, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def create_agent() -> ReiAgent:
    settings = Settings.from_env()
    executor = build_agent_executor(settings, load_system_prompt())
    return ReiAgent(executor=executor, max_messages=settings.chat_memory_max_messages)


def create_command_registry(
    agent: ReiAgent,
    model_holder: ModelHolder,
    settings: Settings | None = None,
    paths: ReiPaths | None = None,
) -> CommandRegistry:
    registry = CommandRegistry()
    resolved_paths = paths or ReiPaths()
    models_service = None
    if settings is not None:
        models_service = OpenAiCompatibleModelsService(lambda: OpenAiModelsClient(settings))
    register_chat_commands(registry, agent, model_holder, models_service=models_service)
    register_config_commands(registry, ExternalConfigFileService(resolved_paths))
    return registry


def main(
    argv: Sequence[str] | None = None,
    *,
    agent_factory: Callable[[], ReiAgent] = create_agent,
    shell_factory: type[Shell] = Shell,
    model_name: str | None = None,
    stdout: TextIO = sys.stdout,
    stderr: TextIO = sys.stderr,
) -> int:
    parser = _ArgumentParser(prog="rei", stderr=stderr)
    parser.add_argument("prompt", nargs="*", help="メッセージ")

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as error:
        return int(error.code)

    try:
        agent = agent_factory()
    except Exception as error:
        print(f"[error] {error}", file=stderr)
        return 1
    if not args.prompt:
        settings = Settings.from_env()
        model_holder = ModelHolder(settings.chat_model)
        shell = shell_factory(
            agent=agent,
            model_name=model_name or model_holder.get,
            command_registry=create_command_registry(agent, model_holder, settings=settings),
        )
        return shell.run(stdout=stdout, stderr=stderr)

    try:
        print(agent.chat(" ".join(args.prompt)), file=stdout)
    except Exception as error:
        print(f"[error] {error}", file=stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
