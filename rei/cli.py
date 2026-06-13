from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from rei.agent import ReiAgent, build_agent_executor
from rei.settings import Settings, load_system_prompt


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


def main(
    argv: Sequence[str] | None = None,
    *,
    agent_factory: Callable[[], ReiAgent] = create_agent,
    stdout: TextIO = sys.stdout,
    stderr: TextIO = sys.stderr,
) -> int:
    parser = _ArgumentParser(prog="rei", stderr=stderr)
    parser.add_argument("prompt", nargs="+", help="メッセージ")

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as error:
        return int(error.code)

    agent = agent_factory()
    try:
        print(agent.chat(" ".join(args.prompt)), file=stdout)
    except Exception as error:
        print(f"[error] {error}", file=stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
