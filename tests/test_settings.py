import tempfile
import unittest
from pathlib import Path

from rei.settings import Settings, SettingsError, load_application_config, load_system_prompt


class SettingsTest(unittest.TestCase):
    def test_defaults_match_rei_openai_compatible_settings(self):
        settings = Settings.from_env({})

        self.assertEqual("http://localhost:11434/v1", settings.openai_base_url)
        self.assertEqual("dummy-key", settings.openai_api_key)
        self.assertTrue(settings.chat_model)
        self.assertEqual("qwen3-embedding:8b", settings.embedding_model)
        self.assertEqual(0.3, settings.temperature)
        self.assertEqual(100, settings.chat_memory_max_messages)
        self.assertEqual("always", settings.chat_memory_initialize_schema)
        self.assertTrue(settings.memory_enabled)
        self.assertEqual("Rei", settings.google_application_name)
        self.assertEqual(Path.cwd() / ".rei" / "google-calendar-credentials.json", settings.google_credentials_path)
        self.assertEqual(Path.cwd() / ".rei" / "google-calendar-tokens", settings.google_tokens_directory)
        self.assertFalse(settings.google_calendar_enabled)
        self.assertEqual("primary", settings.google_calendar_default_calendar_id)
        self.assertEqual("", settings.google_calendar_time_zone)
        self.assertTrue(settings.google_task_enabled)
        self.assertEqual("0.1.9", settings.sqlite_vec_version)
        self.assertTrue(settings.sqlite_vec_auto_download)
        self.assertEqual(Path.cwd() / ".rei" / "extensions" / "sqlite-vec", settings.sqlite_vec_cache_dir)
        self.assertIsNone(settings.sqlite_vec_extension_path)
        self.assertEqual("https://github.com/asg017/sqlite-vec/releases/download", settings.sqlite_vec_release_base_url)
        self.assertFalse(settings.sound_notification_enabled)
        self.assertEqual([], settings.sound_notification_command)
        self.assertEqual(300, settings.sound_notification_timeout_seconds)
        self.assertFalse(settings.bluesky_enabled)
        self.assertEqual("", settings.bluesky_handle)
        self.assertEqual("", settings.bluesky_app_password)
        self.assertEqual(300, settings.bluesky_max_post_length)
        self.assertFalse(settings.interest_enabled)
        self.assertEqual(7, settings.interest_lookback_days)
        self.assertEqual(200, settings.interest_message_limit)
        self.assertEqual(0.6, settings.interest_min_score)
        self.assertEqual(3, settings.interest_max_topics)
        self.assertEqual(24, settings.interest_recent_hours)
        self.assertEqual(3, settings.interest_vector_top_k)
        self.assertEqual(5, settings.interest_web_top_k)
        self.assertEqual(24, settings.interest_topic_update_interval_hours)
        self.assertEqual(7, settings.interest_past_query_lookback_days)
        self.assertFalse(settings.mcp_enabled)
        self.assertEqual("file:.rei/mcp-servers.json", settings.mcp_stdio_servers_config)
        self.assertTrue(settings.feed_job_enabled)
        self.assertEqual("0 0 4 * * *", settings.feed_cron)
        self.assertTrue(settings.reminder_job_enabled)
        self.assertEqual("* * * * *", settings.reminder_cron)
        self.assertEqual("0 0 7 * * *", settings.interest_cron)
        self.assertFalse(settings.bluesky_reply_enabled)
        self.assertEqual(300, settings.bluesky_reply_check_interval_seconds)

    def test_env_overrides_defaults(self):
        settings = Settings.from_env(
            {
                "REI_OPENAI_BASE_URL": "https://example.test/v1",
                "REI_OPENAI_API_KEY": "secret",
                "REI_OPENAI_CHAT_MODEL": "gpt-test",
                "REI_OPENAI_EMBEDDING_MODEL": "embedding-test",
                "REI_CHAT_TEMPERATURE": "0.7",
                "REI_CHAT_MEMORY_MAX_MESSAGES": "12",
                "REI_CHAT_MEMORY_INITIALIZE_SCHEMA": "never",
                "REI_MEMORY_ENABLED": "false",
                "REI_GOOGLE_APPLICATION_NAME": "Custom Rei",
                "REI_GOOGLE_CREDENTIALS_PATH": "/tmp/credentials.json",
                "REI_GOOGLE_TOKENS_DIR": "/tmp/tokens",
                "REI_GOOGLE_CALENDAR_ENABLED": "true",
                "REI_GOOGLE_CALENDAR_DEFAULT_CALENDAR_ID": "work",
                "REI_GOOGLE_CALENDAR_TIME_ZONE": "Asia/Tokyo",
                "REI_GOOGLE_TASK_ENABLED": "false",
                "REI_SQLITE_VEC_VERSION": "0.2.0",
                "REI_SQLITE_VEC_AUTO_DOWNLOAD": "false",
                "REI_SQLITE_VEC_CACHE_DIR": "/tmp/sqlite-vec-cache",
                "REI_SQLITE_VEC_EXTENSION_PATH": "/tmp/vec0.so",
                "REI_SQLITE_VEC_RELEASE_BASE_URL": "https://example.test/releases",
                "REI_SOUND_NOTIFICATION_ENABLED": "true",
                "REI_SOUND_NOTIFICATION_COMMAND": "say {{MESSAGE}}",
                "REI_SOUND_NOTIFICATION_TIMEOUT_SECONDS": "15",
                "REI_BLUESKY_ENABLED": "true",
                "REI_BLUESKY_HANDLE": "rei.bsky.social",
                "REI_BLUESKY_APP_PASSWORD": "app-password",
                "REI_BLUESKY_MAX_POST_LENGTH": "200",
                "REI_INTEREST_ENABLED": "true",
                "REI_INTEREST_LOOKBACK_DAYS": "14",
                "REI_INTEREST_MESSAGE_LIMIT": "50",
                "REI_INTEREST_MIN_SCORE": "0.8",
                "REI_INTEREST_MAX_TOPICS": "4",
                "REI_INTEREST_RECENT_HOURS": "12",
                "REI_INTEREST_VECTOR_TOP_K": "6",
                "REI_INTEREST_WEB_TOP_K": "7",
                "REI_INTEREST_TOPIC_UPDATE_INTERVAL_HOURS": "48",
                "REI_INTEREST_PAST_QUERY_LOOKBACK_DAYS": "21",
                "REI_MCP_ENABLED": "true",
                "REI_MCP_STDIO_SERVERS_CONFIG": "file:/tmp/mcp-servers.json",
                "REI_FEED_JOB_ENABLED": "false",
                "REI_FEED_CRON": "0 30 4 * * *",
                "REI_REMINDER_JOB_ENABLED": "false",
                "REI_REMINDER_CRON": "*/5 * * * *",
                "REI_INTEREST_CRON": "0 30 7 * * *",
                "REI_BLUESKY_REPLY_ENABLED": "true",
                "REI_BLUESKY_REPLY_CHECK_INTERVAL_SECONDS": "600",
            }
        )

        self.assertEqual("https://example.test/v1", settings.openai_base_url)
        self.assertEqual("secret", settings.openai_api_key)
        self.assertEqual("gpt-test", settings.chat_model)
        self.assertEqual("embedding-test", settings.embedding_model)
        self.assertEqual(0.7, settings.temperature)
        self.assertEqual(12, settings.chat_memory_max_messages)
        self.assertEqual("never", settings.chat_memory_initialize_schema)
        self.assertFalse(settings.memory_enabled)
        self.assertEqual("Custom Rei", settings.google_application_name)
        self.assertEqual(Path("/tmp/credentials.json"), settings.google_credentials_path)
        self.assertEqual(Path("/tmp/tokens"), settings.google_tokens_directory)
        self.assertTrue(settings.google_calendar_enabled)
        self.assertEqual("work", settings.google_calendar_default_calendar_id)
        self.assertEqual("Asia/Tokyo", settings.google_calendar_time_zone)
        self.assertFalse(settings.google_task_enabled)
        self.assertEqual("0.2.0", settings.sqlite_vec_version)
        self.assertFalse(settings.sqlite_vec_auto_download)
        self.assertEqual(Path("/tmp/sqlite-vec-cache"), settings.sqlite_vec_cache_dir)
        self.assertEqual(Path("/tmp/vec0.so"), settings.sqlite_vec_extension_path)
        self.assertEqual("https://example.test/releases", settings.sqlite_vec_release_base_url)
        self.assertTrue(settings.sound_notification_enabled)
        self.assertEqual(["say", "{{MESSAGE}}"], settings.sound_notification_command)
        self.assertEqual(15, settings.sound_notification_timeout_seconds)
        self.assertTrue(settings.bluesky_enabled)
        self.assertEqual("rei.bsky.social", settings.bluesky_handle)
        self.assertEqual("app-password", settings.bluesky_app_password)
        self.assertEqual(200, settings.bluesky_max_post_length)
        self.assertTrue(settings.interest_enabled)
        self.assertEqual(14, settings.interest_lookback_days)
        self.assertEqual(50, settings.interest_message_limit)
        self.assertEqual(0.8, settings.interest_min_score)
        self.assertEqual(4, settings.interest_max_topics)
        self.assertEqual(12, settings.interest_recent_hours)
        self.assertEqual(6, settings.interest_vector_top_k)
        self.assertEqual(7, settings.interest_web_top_k)
        self.assertEqual(48, settings.interest_topic_update_interval_hours)
        self.assertEqual(21, settings.interest_past_query_lookback_days)
        self.assertTrue(settings.mcp_enabled)
        self.assertEqual("file:/tmp/mcp-servers.json", settings.mcp_stdio_servers_config)
        self.assertFalse(settings.feed_job_enabled)
        self.assertEqual("0 30 4 * * *", settings.feed_cron)
        self.assertFalse(settings.reminder_job_enabled)
        self.assertEqual("*/5 * * * *", settings.reminder_cron)
        self.assertEqual("0 30 7 * * *", settings.interest_cron)
        self.assertTrue(settings.bluesky_reply_enabled)
        self.assertEqual(600, settings.bluesky_reply_check_interval_seconds)

    def test_google_paths_default_under_working_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings = Settings.load(env={}, cwd=Path(tmpdir))

        self.assertEqual(Path(tmpdir) / ".rei" / "google-calendar-credentials.json", settings.google_credentials_path)
        self.assertEqual(Path(tmpdir) / ".rei" / "google-calendar-tokens", settings.google_tokens_directory)
        self.assertEqual(Path(tmpdir) / ".rei" / "extensions" / "sqlite-vec", settings.sqlite_vec_cache_dir)

    def test_env_base_url_without_path_is_normalized_for_openai_sdk(self):
        settings = Settings.from_env({"REI_OPENAI_BASE_URL": "http://localhost:11434"})

        self.assertEqual("http://localhost:11434/v1", settings.openai_base_url)

    def test_env_base_url_with_path_is_preserved(self):
        settings = Settings.from_env({"REI_OPENAI_BASE_URL": "http://localhost:11434/openai/v1"})

        self.assertEqual("http://localhost:11434/openai/v1", settings.openai_base_url)

    def test_invalid_temperature_reports_settings_error(self):
        with self.assertRaisesRegex(SettingsError, "REI_CHAT_TEMPERATURE"):
            Settings.from_env({"REI_CHAT_TEMPERATURE": "hot"})

    def test_invalid_chat_memory_limit_reports_settings_error(self):
        with self.assertRaisesRegex(SettingsError, "REI_CHAT_MEMORY_MAX_MESSAGES"):
            Settings.from_env({"REI_CHAT_MEMORY_MAX_MESSAGES": "many"})

    def test_blank_chat_model_reports_settings_error(self):
        with self.assertRaisesRegex(SettingsError, "REI_OPENAI_CHAT_MODEL"):
            Settings.from_env({"REI_OPENAI_CHAT_MODEL": ""})

    def test_load_application_config_reads_packaged_default(self):
        config = load_application_config()

        self.assertEqual("http://localhost:11434", config["spring"]["ai"]["openai"]["base-url"])
        self.assertTrue(config["spring"]["ai"]["openai"]["chat"]["options"]["model"])
        self.assertEqual(100, config["rei"]["core"]["chat-memory-max-messages"])

    def test_load_merges_external_application_yaml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            rei_dir = Path(tmpdir) / ".rei"
            rei_dir.mkdir()
            (rei_dir / "application.yaml").write_text(
                "\n".join(
                    [
                        "spring:",
                        "  ai:",
                        "    chat:",
                        "      memory:",
                        "        repository:",
                        "          jdbc:",
                        "            initialize-schema: never",
                        "    openai:",
                        "      base-url: http://configured.example/v1",
                        "      chat:",
                        "        options:",
                        "          model: configured-model",
                        "      embedding:",
                        "        options:",
                        "          model: configured-embedding",
                        "rei:",
                        "  memory:",
                        "    enabled: false",
                        "  core:",
                        "    chat-memory-max-messages: 42",
                    ]
                ),
                encoding="utf-8",
            )

            settings = Settings.load(env={}, cwd=Path(tmpdir))

        self.assertEqual("http://configured.example/v1", settings.openai_base_url)
        self.assertEqual("configured-model", settings.chat_model)
        self.assertEqual("configured-embedding", settings.embedding_model)
        self.assertEqual(42, settings.chat_memory_max_messages)
        self.assertEqual("never", settings.chat_memory_initialize_schema)
        self.assertFalse(settings.memory_enabled)

    def test_environment_variables_override_application_yaml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            rei_dir = Path(tmpdir) / ".rei"
            rei_dir.mkdir()
            (rei_dir / "application.yaml").write_text(
                "\n".join(
                    [
                        "spring:",
                        "  ai:",
                        "    openai:",
                        "      base-url: http://configured.example/v1",
                        "      api-key: configured-key",
                    ]
                ),
                encoding="utf-8",
            )

            settings = Settings.load(
                env={
                    "REI_OPENAI_BASE_URL": "http://env.example/v1",
                    "REI_OPENAI_API_KEY": "env-key",
                },
                cwd=Path(tmpdir),
            )

        self.assertEqual("http://env.example/v1", settings.openai_base_url)
        self.assertEqual("env-key", settings.openai_api_key)

    def test_load_system_prompt_uses_application_yaml_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            prompt_path = Path(tmpdir) / "prompt.md"
            prompt_path.write_text("yaml prompt", encoding="utf-8")

            self.assertEqual(
                "yaml prompt",
                load_system_prompt({}, {"rei": {"core": {"system-prompt": str(prompt_path)}}}),
            )

    def test_load_system_prompt_uses_env_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            prompt_path = Path(tmpdir) / "prompt.md"
            prompt_path.write_text("custom prompt", encoding="utf-8")

            self.assertEqual(
                "custom prompt",
                load_system_prompt({"REI_AI_SYSTEM_PROMPT": str(prompt_path)}),
            )

    def test_load_system_prompt_uses_packaged_default(self):
        prompt = load_system_prompt({})

        self.assertIn("れい システムプロンプト", prompt)
        self.assertIn("日本語で回答します", prompt)


if __name__ == "__main__":
    unittest.main()
