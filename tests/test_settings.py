import tempfile
import unittest
from pathlib import Path

from rei_py.settings import Settings, load_system_prompt


class SettingsTest(unittest.TestCase):
    def test_defaults_match_rei_openai_compatible_settings(self):
        settings = Settings.from_env({})

        self.assertEqual("http://localhost:11434", settings.openai_base_url)
        self.assertEqual("dummy-key", settings.openai_api_key)
        self.assertEqual("qwen3.5:122b", settings.chat_model)
        self.assertEqual(0.3, settings.temperature)
        self.assertEqual(100, settings.chat_memory_max_messages)

    def test_env_overrides_defaults(self):
        settings = Settings.from_env(
            {
                "REI_OPENAI_BASE_URL": "https://example.test/v1",
                "REI_OPENAI_API_KEY": "secret",
                "REI_OPENAI_CHAT_MODEL": "gpt-test",
                "REI_CHAT_TEMPERATURE": "0.7",
                "REI_CHAT_MEMORY_MAX_MESSAGES": "12",
            }
        )

        self.assertEqual("https://example.test/v1", settings.openai_base_url)
        self.assertEqual("secret", settings.openai_api_key)
        self.assertEqual("gpt-test", settings.chat_model)
        self.assertEqual(0.7, settings.temperature)
        self.assertEqual(12, settings.chat_memory_max_messages)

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
