from __future__ import annotations

from dataclasses import dataclass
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
    return """spring:
  ai:
    openai:
      base-url: ${REI_OPENAI_BASE_URL:http://127.0.0.1:11434}
      api-key: ${REI_OPENAI_API_KEY:dummy-key}
      chat:
        options:
          model: ${REI_OPENAI_CHAT_MODEL:qwen3.5:122b}
      embedding:
        options:
          model: ${REI_OPENAI_EMBEDDING_MODEL:qwen3-embedding:8b}

rei:
  web-search:
    enabled: true
    providers:
      - name: duckduckgo
        base-url: ${REI_WEB_SEARCH_DUCKDUCKGO_BASE_URL:https://html.duckduckgo.com/html/}
      - name: brave
        base-url: ${REI_WEB_SEARCH_BRAVE_BASE_URL:https://api.search.brave.com/res/v1/web/search}
        api-key: ${REI_WEB_SEARCH_BRAVE_API_KEY:}
  interest:
    enabled: true
    notification-enabled: false
    notification-cron: ${REI_INTEREST_NOTIFICATION_CRON:0 0 12 * * *}
  feed:
    briefing-max-items: ${REI_FEED_BRIEFING_MAX_ITEMS:3}
    cron: ${REI_FEED_CRON:0 0 4 * * *}
  bluesky:
    enabled: false
    handle: ${REI_BLUESKY_HANDLE:}
    app-password: ${REI_BLUESKY_APP_PASSWORD:}
    max-post-length: ${REI_BLUESKY_MAX_POST_LENGTH:300}
    reply:
      enabled: false
      dry-run: true
      check-interval-seconds: ${REI_BLUESKY_REPLY_CHECK_INTERVAL_SECONDS:300}
      fetch-limit: ${REI_BLUESKY_REPLY_FETCH_LIMIT:30}
      exclude-replies: true
      exclude-reposts: true
      max-post-age-minutes: ${REI_BLUESKY_REPLY_MAX_POST_AGE_MINUTES:120}
      users:
        - handle: "alice.bsky.social"
          probability: 0.25
          max-replies-per-day: 3
  google:
    application-name: Rei
    credentials-path: ${REI_GOOGLE_CREDENTIALS_PATH:${user.dir}/.rei/google-calendar-credentials.json}
    tokens-directory: ${REI_GOOGLE_TOKENS_DIR:${user.dir}/.rei/google-calendar-tokens}
    calendar:
      enabled: false
      default-calendar-id: ${REI_GOOGLE_CALENDAR_DEFAULT_CALENDAR_ID:primary}
      time-zone: ${REI_GOOGLE_CALENDAR_TIME_ZONE:}
    task:
      enabled: true
"""
