import io
import tempfile
import unittest
from importlib import resources
from pathlib import Path

from rei.commands import CommandRegistry
from rei.config_command import ExternalConfigFileService, register_config_commands
from rei.paths import ReiPaths
from rei.settings import Settings


class ConfigCommandTest(unittest.TestCase):
    def test_config_path_prints_external_config_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = CommandRegistry()
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))
            register_config_commands(registry, service)
            stdout = io.StringIO()

            exit_code = registry.dispatch("/config path", stdout=stdout, stderr=io.StringIO())

            self.assertEqual(0, exit_code)
            self.assertEqual(f"{Path(tmpdir) / '.rei' / 'application.yaml'}\n", stdout.getvalue())

    def test_config_init_creates_template_without_overwriting_existing_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))
            config_path = service.config_file_path()

            created = service.initialize_config_file(force=False)
            config_path.write_text("custom", encoding="utf-8")
            second = service.initialize_config_file(force=False)

            self.assertEqual(config_path, created)
            self.assertEqual(config_path, second)
            self.assertEqual("custom", config_path.read_text(encoding="utf-8"))

    def test_config_init_writes_packaged_application_yaml_template(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))

            config_path = service.initialize_config_file(force=False)

            self.assertEqual(
                resources.files("rei").joinpath("application.yaml").read_text(encoding="utf-8"),
                config_path.read_text(encoding="utf-8"),
            )

    def test_config_init_force_overwrites_existing_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))
            config_path = service.config_file_path()
            service.initialize_config_file(force=False)
            config_path.write_text("custom", encoding="utf-8")

            service.initialize_config_file(force=True)

            self.assertIn("spring:", config_path.read_text(encoding="utf-8"))

    def test_config_init_command_supports_force_option(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = CommandRegistry()
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))
            register_config_commands(registry, service)
            stdout = io.StringIO()

            exit_code = registry.dispatch("/config init --force", stdout=stdout, stderr=io.StringIO())

            self.assertEqual(0, exit_code)
            self.assertIn("設定テンプレートを作成しました:", stdout.getvalue())

    def test_settings_load_reflects_config_init_file_after_restart(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = ExternalConfigFileService(ReiPaths(Path(tmpdir)))
            config_path = service.initialize_config_file(force=False)
            config_path.write_text(
                "\n".join(
                    [
                        "spring:",
                        "  ai:",
                        "    openai:",
                        "      chat:",
                        "        options:",
                        "          model: configured-after-init",
                    ]
                ),
                encoding="utf-8",
            )

            settings = Settings.load(env={}, cwd=Path(tmpdir))

        self.assertEqual("configured-after-init", settings.chat_model)


if __name__ == "__main__":
    unittest.main()
