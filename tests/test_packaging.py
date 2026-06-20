from __future__ import annotations

import tomllib
import unittest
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


def _load_pyproject():
    return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
