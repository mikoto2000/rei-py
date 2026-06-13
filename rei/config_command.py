from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import TextIO

from rei.commands import CommandRegistry
from rei.paths import ReiPaths


@dataclass(frozen=True)
class ExternalConfigFileService:
    paths: ReiPaths

    def config_file_path(self) -> Path:
        return self.paths.config_file_path()

    def initialize_config_file(self, force: bool) -> Path:
        path = self.config_file_path()
        ReiPaths.ensure_parent_directory_exists(path)
        if path.exists() and not force:
            return path
        path.write_text(_template(), encoding="utf-8")
        return path


def register_config_commands(registry: CommandRegistry, service: ExternalConfigFileService) -> None:
    registry.register("config", "外部設定ファイルを操作します", _ConfigCommand(service).run)


@dataclass(frozen=True)
class _ConfigCommand:
    service: ExternalConfigFileService

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /config {path|init} [--force]", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "path":
            print(self.service.config_file_path(), file=stdout)
            return 0
        if subcommand == "init":
            force = "--force" in args[1:]
            path = self.service.initialize_config_file(force)
            print(f"設定テンプレートを作成しました: {path}", file=stdout)
            return 0
        print(f"[error] unknown command: /config {subcommand}", file=stderr)
        return 2


def _template() -> str:
    return resources.files("rei").joinpath("application.yaml").read_text(encoding="utf-8")
