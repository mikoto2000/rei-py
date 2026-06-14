from __future__ import annotations

import random
import re
import shutil
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path


class CoreTools:
    def __init__(
        self,
        working_directory: Path | str = ".",
        clock: Callable[[], datetime] | None = None,
        random_source: Callable[[], float] | None = None,
    ) -> None:
        self.working_directory = Path(working_directory)
        self._clock = clock or datetime.now
        self._random_source = random_source or random.random

    def execute_external_program(self, command: str, args: list[str] | None = None) -> str:
        if command is None or not command.strip():
            raise ValueError("command は空にできません")
        if " " in command:
            raise ValueError(
                "外部コマンドの指定が不正です。command には curl のような実行ファイル名だけを指定し、引数は args に分けて指定してください。"
            )

        command_line = [command, *(list(args or []))]
        completed = subprocess.run(
            command_line,
            cwd=self.working_directory,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
        output = completed.stdout.rstrip("\n")
        if output:
            return f"終了コード: {completed.returncode}\n{output}"
        return f"終了コード: {completed.returncode}"

    def roll_dice(self, sides: int) -> int:
        if sides <= 0:
            raise ValueError("sides must be positive")
        return int(self._random_source() * sides) + 1

    def today(self) -> str:
        return self._clock().date().isoformat()

    def now(self) -> str:
        return self._clock().isoformat()

    def find_file(self, file_name: str) -> list[str]:
        return [path for path in self._listed_files() if path.endswith(file_name)]

    def find_file_tool(self, fileName: str) -> list[str]:
        return self.find_file(fileName)

    def list_file(self, base_dir: str) -> list[str]:
        normalized_base = self._normalize_relative(Path(base_dir))
        return [
            path
            for path in self._listed_files()
            if path == normalized_base or path.startswith(f"{normalized_base}/")
        ]

    def list_file_tool(self, baseDir: str) -> list[str]:
        return self.list_file(baseDir)

    def grep(self, pattern: str, base_dir: str) -> list[str]:
        if pattern is None or not pattern.strip():
            raise ValueError("pattern must not be blank")
        if base_dir is None or not base_dir.strip():
            raise ValueError("baseDir must not be blank")

        compiled = re.compile(pattern)
        matches: list[str] = []
        for relative_path in self.list_file(base_dir):
            path = self.working_directory / relative_path
            if not path.is_file():
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for index, line in enumerate(lines, start=1):
                if compiled.search(line):
                    matches.append(f"{relative_path}:{index}:{line}")
        return matches

    def grep_tool(self, pattern: str, baseDir: str) -> list[str]:
        return self.grep(pattern, baseDir)

    def read_text_file(self, path: str) -> list[str]:
        return self._resolve(path).read_text(encoding="utf-8").splitlines()

    def read_text_file_tool(self, pathStr: str) -> list[str]:
        return self.read_text_file(pathStr)

    def read_pdf_file(self, path: str) -> str:
        data = self._resolve(path).read_bytes()
        text = data.decode("latin-1", errors="ignore")
        literals = re.findall(r"\(((?:\\.|[^\\)])*)\)\s*Tj", text)
        return "\n".join(_decode_pdf_literal(literal) for literal in literals if literal)

    def read_pdf_file_tool(self, pathStr: str) -> str:
        return self.read_pdf_file(pathStr)

    def write_text_file(self, path: str, contents: str, append: bool) -> None:
        destination = self._resolve(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with destination.open(mode, encoding="utf-8") as file:
            file.write(contents)

    def write_text_file_tool(self, pathStr: str, contents: str, append: bool) -> None:
        self.write_text_file(pathStr, contents, append)

    def read_binary_file(self, path: str) -> bytes:
        return self._resolve(path).read_bytes()

    def read_binary_file_tool(self, pathStr: str) -> bytes:
        return self.read_binary_file(pathStr)

    def write_binary_file(self, path: str, contents: bytes, append: bool) -> None:
        destination = self._resolve(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        mode = "ab" if append else "wb"
        with destination.open(mode) as file:
            file.write(contents)

    def write_binary_file_tool(self, pathStr: str, contents: bytes, append: bool) -> None:
        self.write_binary_file(pathStr, contents, append)

    def delete_file(self, path: str) -> None:
        self._resolve(path).unlink()

    def copy_file(self, source_path: str, dest_path: str, overwrite: bool) -> None:
        source = self._resolve(source_path)
        destination = self._resolve(dest_path)
        if destination.exists() and not overwrite:
            raise FileExistsError(f"{dest_path} は既に存在します。上書き：{overwrite}")
        shutil.copyfile(source, destination)

    def copy_file_tool(self, sourcePath: str, destPath: str, overwrite: bool) -> None:
        self.copy_file(sourcePath, destPath, overwrite)

    def move_file(self, source_path: str, dest_path: str, overwrite: bool) -> None:
        source = self._resolve(source_path)
        destination = self._resolve(dest_path)
        if destination.exists() and not overwrite:
            raise FileExistsError(f"{dest_path} は既に存在します。上書き：{overwrite}")
        if destination.exists():
            destination.unlink()
        shutil.move(str(source), str(destination))

    def move_file_tool(self, sourcePath: str, destPath: str, overwrite: bool) -> None:
        self.move_file(sourcePath, destPath, overwrite)

    def _listed_files(self) -> list[str]:
        git_files = self._git_ls_files()
        if git_files is not None:
            return git_files

        # Fallback for non-git directories: list every regular file under the working directory.
        files = [
            self._normalize_relative(path.relative_to(self.working_directory))
            for path in self.working_directory.rglob("*")
            if path.is_file()
        ]
        return sorted(files)

    def _git_ls_files(self) -> list[str] | None:
        completed = subprocess.run(
            [
                "git",
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--full-name",
            ],
            cwd=self.working_directory,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if completed.returncode != 0:
            return None
        return sorted(path for path in completed.stdout.decode("utf-8").split("\0") if path)

    def _resolve(self, path: str) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            return candidate
        return self.working_directory / candidate

    def _normalize_relative(self, path: Path) -> str:
        return path.as_posix().strip("/")


def _decode_pdf_literal(value: str) -> str:
    replacements = {
        r"\(": "(",
        r"\)": ")",
        r"\\": "\\",
        r"\n": "\n",
        r"\r": "\r",
        r"\t": "\t",
        r"\b": "\b",
        r"\f": "\f",
    }
    for source, replacement in replacements.items():
        value = value.replace(source, replacement)
    return value
