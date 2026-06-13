from __future__ import annotations

import os
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    openai_base_url: str
    openai_api_key: str
    chat_model: str
    temperature: float
    chat_memory_max_messages: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env
        return cls(
            openai_base_url=source.get("REI_OPENAI_BASE_URL", "http://localhost:11434"),
            openai_api_key=source.get("REI_OPENAI_API_KEY", "dummy-key"),
            chat_model=source.get("REI_OPENAI_CHAT_MODEL", "qwen3.5:122b"),
            temperature=float(source.get("REI_CHAT_TEMPERATURE", "0.3")),
            chat_memory_max_messages=int(source.get("REI_CHAT_MEMORY_MAX_MESSAGES", "100")),
        )


def load_system_prompt(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    configured = source.get("REI_AI_SYSTEM_PROMPT")
    if configured:
        return Path(configured).read_text(encoding="utf-8")

    return resources.files("rei_py").joinpath("system_prompt.md").read_text(encoding="utf-8")
