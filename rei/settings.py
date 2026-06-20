from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit, urlunsplit

import yaml


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    openai_base_url: str
    openai_api_key: str
    chat_model: str
    temperature: float
    chat_memory_max_messages: int
    chat_memory_initialize_schema: str
    memory_enabled: bool
    google_application_name: str = "Rei"
    google_credentials_path: Path = Path(".rei/google-calendar-credentials.json")
    google_tokens_directory: Path = Path(".rei/google-calendar-tokens")
    google_calendar_enabled: bool = False
    google_calendar_default_calendar_id: str = "primary"
    google_calendar_time_zone: str = ""
    google_task_enabled: bool = True
    embedding_model: str = "qwen3-embedding:8b"
    sqlite_vec_version: str = "0.1.9"
    sqlite_vec_auto_download: bool = True
    sqlite_vec_cache_dir: Path = Path(".rei/extensions/sqlite-vec")
    sqlite_vec_extension_path: Path | None = None
    sqlite_vec_release_base_url: str = "https://github.com/asg017/sqlite-vec/releases/download"
    sound_notification_enabled: bool = False
    sound_notification_command: list[str] = field(default_factory=list)
    sound_notification_timeout_seconds: int = 300
    bluesky_enabled: bool = False
    bluesky_handle: str = ""
    bluesky_app_password: str = ""
    bluesky_max_post_length: int = 300
    interest_enabled: bool = False
    interest_lookback_days: int = 7
    interest_message_limit: int = 200
    interest_min_score: float = 0.6
    interest_max_topics: int = 3
    interest_recent_hours: int = 24
    interest_vector_top_k: int = 3
    interest_web_top_k: int = 5
    interest_topic_update_interval_hours: int = 24
    interest_past_query_lookback_days: int = 7
    mcp_enabled: bool = False
    mcp_stdio_servers_config: str = "file:.rei/mcp-servers.json"
    feed_job_enabled: bool = True
    feed_cron: str = "0 0 4 * * *"
    reminder_job_enabled: bool = True
    reminder_cron: str = "* * * * *"
    interest_cron: str = "0 0 7 * * *"
    bluesky_reply_enabled: bool = False
    bluesky_reply_check_interval_seconds: int = 300

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        return cls.load(env=env)

    @classmethod
    def load(
        cls,
        env: Mapping[str, str] | None = None,
        cwd: Path | str | None = None,
    ) -> "Settings":
        source = os.environ if env is None else env
        working_directory = Path.cwd() if cwd is None else Path(cwd)
        config = load_application_config(cwd=cwd)
        return cls(
            openai_base_url=_normalize_openai_base_url(
                _required_string(
                    "REI_OPENAI_BASE_URL",
                    _env_or_config(source, "REI_OPENAI_BASE_URL", config, "spring.ai.openai.base-url"),
                )
            ),
            openai_api_key=_required_string(
                "REI_OPENAI_API_KEY",
                _env_or_config(source, "REI_OPENAI_API_KEY", config, "spring.ai.openai.api-key"),
            ),
            chat_model=_required_string(
                "REI_OPENAI_CHAT_MODEL",
                _env_or_config(source, "REI_OPENAI_CHAT_MODEL", config, "spring.ai.openai.chat.options.model"),
            ),
            embedding_model=_required_string(
                "REI_OPENAI_EMBEDDING_MODEL",
                _env_or_config(source, "REI_OPENAI_EMBEDDING_MODEL", config, "spring.ai.openai.embedding.options.model"),
            ),
            temperature=_float_setting(
                "REI_CHAT_TEMPERATURE",
                _env_or_config(
                    source,
                    "REI_CHAT_TEMPERATURE",
                    config,
                    "spring.ai.openai.chat.options.temperature",
                ),
            ),
            chat_memory_max_messages=_int_setting(
                "REI_CHAT_MEMORY_MAX_MESSAGES",
                _env_or_config(
                    source,
                    "REI_CHAT_MEMORY_MAX_MESSAGES",
                    config,
                    "rei.core.chat-memory-max-messages",
                ),
            ),
            chat_memory_initialize_schema=_required_string(
                "REI_CHAT_MEMORY_INITIALIZE_SCHEMA",
                _env_or_config(
                    source,
                    "REI_CHAT_MEMORY_INITIALIZE_SCHEMA",
                    config,
                    "spring.ai.chat.memory.repository.jdbc.initialize-schema",
                ),
            ),
            memory_enabled=_bool_setting(
                "REI_MEMORY_ENABLED",
                _env_or_config(source, "REI_MEMORY_ENABLED", config, "rei.memory.enabled"),
            ),
            google_application_name=_required_string(
                "REI_GOOGLE_APPLICATION_NAME",
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_APPLICATION_NAME",
                    config,
                    "rei.google.application-name",
                    "Rei",
                ),
            ),
            google_credentials_path=Path(
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_CREDENTIALS_PATH",
                    config,
                    "rei.google.credentials-path",
                    str(working_directory / ".rei" / "google-calendar-credentials.json"),
                )
            ),
            google_tokens_directory=Path(
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_TOKENS_DIR",
                    config,
                    "rei.google.tokens-directory",
                    str(working_directory / ".rei" / "google-calendar-tokens"),
                )
            ),
            google_calendar_enabled=_bool_setting(
                "REI_GOOGLE_CALENDAR_ENABLED",
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_CALENDAR_ENABLED",
                    config,
                    "rei.google.calendar.enabled",
                    "false",
                ),
            ),
            google_calendar_default_calendar_id=_required_string(
                "REI_GOOGLE_CALENDAR_DEFAULT_CALENDAR_ID",
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_CALENDAR_DEFAULT_CALENDAR_ID",
                    config,
                    "rei.google.calendar.default-calendar-id",
                    "primary",
                ),
            ),
            google_calendar_time_zone=_env_or_config_or_default(
                source,
                "REI_GOOGLE_CALENDAR_TIME_ZONE",
                config,
                "rei.google.calendar.time-zone",
                "",
            ),
            google_task_enabled=_bool_setting(
                "REI_GOOGLE_TASK_ENABLED",
                _env_or_config_or_default(
                    source,
                    "REI_GOOGLE_TASK_ENABLED",
                    config,
                    "rei.google.task.enabled",
                    "true",
                ),
            ),
            sqlite_vec_version=_required_string(
                "REI_SQLITE_VEC_VERSION",
                _env_or_config_or_default(
                    source,
                    "REI_SQLITE_VEC_VERSION",
                    config,
                    "rei.sqlite-vec.version",
                    "0.1.9",
                ),
            ),
            sqlite_vec_auto_download=_bool_setting(
                "REI_SQLITE_VEC_AUTO_DOWNLOAD",
                _env_or_config_or_default(
                    source,
                    "REI_SQLITE_VEC_AUTO_DOWNLOAD",
                    config,
                    "rei.sqlite-vec.auto-download",
                    "true",
                ),
            ),
            sqlite_vec_cache_dir=Path(
                _env_or_config_or_default(
                    source,
                    "REI_SQLITE_VEC_CACHE_DIR",
                    config,
                    "rei.sqlite-vec.cache-dir",
                    str(working_directory / ".rei" / "extensions" / "sqlite-vec"),
                )
            ),
            sqlite_vec_extension_path=_optional_path(
                _env_or_config_or_default(
                    source,
                    "REI_SQLITE_VEC_EXTENSION_PATH",
                    config,
                    "rei.sqlite-vec.extension-path",
                    "",
                )
            ),
            sqlite_vec_release_base_url=_required_string(
                "REI_SQLITE_VEC_RELEASE_BASE_URL",
                _env_or_config_or_default(
                    source,
                    "REI_SQLITE_VEC_RELEASE_BASE_URL",
                    config,
                    "rei.sqlite-vec.release-base-url",
                    "https://github.com/asg017/sqlite-vec/releases/download",
                ),
            ),
            sound_notification_enabled=_bool_setting(
                "REI_SOUND_NOTIFICATION_ENABLED",
                _env_or_config_or_default(
                    source,
                    "REI_SOUND_NOTIFICATION_ENABLED",
                    config,
                    "rei.sound-notification.enabled",
                    "false",
                ),
            ),
            sound_notification_command=_command_setting(
                source,
                "REI_SOUND_NOTIFICATION_COMMAND",
                config,
                "rei.sound-notification.command",
            ),
            sound_notification_timeout_seconds=_int_setting(
                "REI_SOUND_NOTIFICATION_TIMEOUT_SECONDS",
                _env_or_config_or_default(
                    source,
                    "REI_SOUND_NOTIFICATION_TIMEOUT_SECONDS",
                    config,
                    "rei.sound-notification.timeout-seconds",
                    "300",
                ),
            ),
            bluesky_enabled=_bool_setting(
                "REI_BLUESKY_ENABLED",
                _env_or_config_or_default(source, "REI_BLUESKY_ENABLED", config, "rei.bluesky.enabled", "false"),
            ),
            bluesky_handle=_env_or_config_or_default(
                source,
                "REI_BLUESKY_HANDLE",
                config,
                "rei.bluesky.handle",
                "",
            ),
            bluesky_app_password=_env_or_config_or_default(
                source,
                "REI_BLUESKY_APP_PASSWORD",
                config,
                "rei.bluesky.app-password",
                "",
            ),
            bluesky_max_post_length=_int_setting(
                "REI_BLUESKY_MAX_POST_LENGTH",
                _env_or_config_or_default(
                    source,
                    "REI_BLUESKY_MAX_POST_LENGTH",
                    config,
                    "rei.bluesky.max-post-length",
                    "300",
                ),
            ),
            interest_enabled=_bool_setting(
                "REI_INTEREST_ENABLED",
                _env_or_config_or_default(source, "REI_INTEREST_ENABLED", config, "rei.interest.enabled", "false"),
            ),
            interest_lookback_days=_int_setting(
                "REI_INTEREST_LOOKBACK_DAYS",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_LOOKBACK_DAYS",
                    config,
                    "rei.interest.lookback-days",
                    "7",
                ),
            ),
            interest_message_limit=_int_setting(
                "REI_INTEREST_MESSAGE_LIMIT",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_MESSAGE_LIMIT",
                    config,
                    "rei.interest.message-limit",
                    "200",
                ),
            ),
            interest_min_score=_float_setting(
                "REI_INTEREST_MIN_SCORE",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_MIN_SCORE",
                    config,
                    "rei.interest.min-score",
                    "0.6",
                ),
            ),
            interest_max_topics=_int_setting(
                "REI_INTEREST_MAX_TOPICS",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_MAX_TOPICS",
                    config,
                    "rei.interest.max-topics",
                    "3",
                ),
            ),
            interest_recent_hours=_int_setting(
                "REI_INTEREST_RECENT_HOURS",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_RECENT_HOURS",
                    config,
                    "rei.interest.recent-hours",
                    "24",
                ),
            ),
            interest_vector_top_k=_int_setting(
                "REI_INTEREST_VECTOR_TOP_K",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_VECTOR_TOP_K",
                    config,
                    "rei.interest.vector-top-k",
                    "3",
                ),
            ),
            interest_web_top_k=_int_setting(
                "REI_INTEREST_WEB_TOP_K",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_WEB_TOP_K",
                    config,
                    "rei.interest.web-top-k",
                    "5",
                ),
            ),
            interest_topic_update_interval_hours=_int_setting(
                "REI_INTEREST_TOPIC_UPDATE_INTERVAL_HOURS",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_TOPIC_UPDATE_INTERVAL_HOURS",
                    config,
                    "rei.interest.topic-update-interval-hours",
                    "24",
                ),
            ),
            interest_past_query_lookback_days=_int_setting(
                "REI_INTEREST_PAST_QUERY_LOOKBACK_DAYS",
                _env_or_config_or_default(
                    source,
                    "REI_INTEREST_PAST_QUERY_LOOKBACK_DAYS",
                    config,
                    "rei.interest.past-query-lookback-days",
                    "7",
                ),
            ),
            mcp_enabled=_bool_setting(
                "REI_MCP_ENABLED",
                _env_or_config_or_default(source, "REI_MCP_ENABLED", config, "spring.ai.mcp.client.enabled", "false"),
            ),
            mcp_stdio_servers_config=_env_or_config_or_default(
                source,
                "REI_MCP_STDIO_SERVERS_CONFIG",
                config,
                "spring.ai.mcp.client.stdio.servers-configuration",
                "file:.rei/mcp-servers.json",
            ),
            feed_job_enabled=_bool_setting(
                "REI_FEED_JOB_ENABLED",
                _env_or_config_or_default(source, "REI_FEED_JOB_ENABLED", config, "rei.feed.job-enabled", "true"),
            ),
            feed_cron=_env_or_config_or_default(
                source,
                "REI_FEED_CRON",
                config,
                "rei.feed.cron",
                "0 0 4 * * *",
            ),
            reminder_job_enabled=_bool_setting(
                "REI_REMINDER_JOB_ENABLED",
                _env_or_config_or_default(
                    source,
                    "REI_REMINDER_JOB_ENABLED",
                    config,
                    "rei.reminder.job-enabled",
                    "true",
                ),
            ),
            reminder_cron=_env_or_config_or_default(
                source,
                "REI_REMINDER_CRON",
                config,
                "rei.reminder.cron",
                "* * * * *",
            ),
            interest_cron=_env_or_config_or_default(
                source,
                "REI_INTEREST_CRON",
                config,
                "rei.interest.cron",
                "0 0 7 * * *",
            ),
            bluesky_reply_enabled=_bool_setting(
                "REI_BLUESKY_REPLY_ENABLED",
                _env_or_config_or_default(
                    source,
                    "REI_BLUESKY_REPLY_ENABLED",
                    config,
                    "rei.bluesky.reply.enabled",
                    "false",
                ),
            ),
            bluesky_reply_check_interval_seconds=_int_setting(
                "REI_BLUESKY_REPLY_CHECK_INTERVAL_SECONDS",
                _env_or_config_or_default(
                    source,
                    "REI_BLUESKY_REPLY_CHECK_INTERVAL_SECONDS",
                    config,
                    "rei.bluesky.reply.check-interval-seconds",
                    "300",
                ),
            ),
        )


def load_application_config(cwd: Path | str | None = None) -> dict[str, Any]:
    config = _read_packaged_yaml("application.yaml")
    working_directory = Path.cwd() if cwd is None else Path(cwd)
    external_path = working_directory / ".rei" / "application.yaml"
    if external_path.exists():
        config = _deep_merge(config, _read_yaml_file(external_path))
    return config


def load_system_prompt(
    env: Mapping[str, str] | None = None,
    config: Mapping[str, Any] | None = None,
) -> str:
    source = os.environ if env is None else env
    configured = source.get("REI_AI_SYSTEM_PROMPT")
    if configured:
        return _read_prompt_location(configured)

    configured = _get_nested(config or load_application_config(), "rei.core.system-prompt")
    if configured:
        return _read_prompt_location(str(configured))

    return resources.files("rei").joinpath("system_prompt.md").read_text(encoding="utf-8")


def _read_prompt_location(location: str) -> str:
    if location.startswith("classpath:/"):
        resource_name = location.removeprefix("classpath:/")
        return resources.files("rei").joinpath(resource_name).read_text(encoding="utf-8")
    return Path(location).read_text(encoding="utf-8")


def _read_packaged_yaml(name: str) -> dict[str, Any]:
    text = resources.files("rei").joinpath(name).read_text(encoding="utf-8")
    loaded = yaml.safe_load(text)
    return loaded if isinstance(loaded, dict) else {}


def _read_yaml_file(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    return loaded if isinstance(loaded, dict) else {}


def _deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _env_or_config(
    env: Mapping[str, str],
    env_name: str,
    config: Mapping[str, Any],
    config_path: str,
) -> str:
    if env_name in env:
        return env[env_name]
    value = _get_nested(config, config_path)
    return "" if value is None else str(value)


def _env_or_config_or_default(
    env: Mapping[str, str],
    env_name: str,
    config: Mapping[str, Any],
    config_path: str,
    default: str,
) -> str:
    if env_name in env:
        return env[env_name]
    value = _get_nested(config, config_path)
    return default if value is None else str(value)


def _get_nested(config: Mapping[str, Any], dotted_path: str) -> Any:
    current: Any = config
    for part in dotted_path.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return None
        current = current[part]
    return current


def _normalize_openai_base_url(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    parsed = urlsplit(stripped)
    if parsed.scheme and parsed.netloc and parsed.path in ("", "/"):
        return urlunsplit((parsed.scheme, parsed.netloc, "/v1", parsed.query, parsed.fragment))
    return stripped


def _required_string(name: str, value: str) -> str:
    if value is None or not str(value).strip():
        raise SettingsError(f"{name} must not be blank")
    return str(value)


def _optional_path(value: str | None) -> Path | None:
    if value is None or not str(value).strip():
        return None
    return Path(str(value))


def _command_setting(env: Mapping[str, str], env_name: str, config: Mapping[str, Any], config_path: str) -> list[str]:
    if env_name in env:
        value = env[env_name]
        return [] if not value.strip() else shlex.split(value)
    value = _get_nested(config, config_path)
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    text = str(value)
    return [] if not text.strip() else shlex.split(text)


def _float_setting(name: str, value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as error:
        raise SettingsError(f"{name} must be a number: {value}") from error


def _int_setting(name: str, value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise SettingsError(f"{name} must be an integer: {value}") from error


def _bool_setting(name: str, value: str) -> bool:
    normalized = str(value).strip().lower()
    if normalized in ("true", "1", "yes", "on"):
        return True
    if normalized in ("false", "0", "no", "off"):
        return False
    raise SettingsError(f"{name} must be a boolean: {value}")
