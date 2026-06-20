from __future__ import annotations

import tomllib
import unittest
from importlib import import_module
from pathlib import Path


class PackagingTest(unittest.TestCase):
    def test_project_dependencies_include_direct_runtime_imports(self):
        project = _load_pyproject()["project"]

        self.assertIn("openai>=1,<2", project["dependencies"])
        self.assertIn("PyYAML>=6,<7", project["dependencies"])

    def test_optional_dependency_groups_are_declared(self):
        optional_dependencies = _load_pyproject()["project"]["optional-dependencies"]

        self.assertIn("mcp", optional_dependencies)
        self.assertIn("google", optional_dependencies)

    def test_rei_console_script_points_to_cli_main(self):
        script_target = _load_pyproject()["project"]["scripts"]["rei"]
        module_name, function_name = script_target.split(":")

        self.assertEqual("rei.cli", module_name)
        self.assertEqual("main", function_name)
        self.assertTrue(callable(getattr(import_module(module_name), function_name)))


def _load_pyproject():
    return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
