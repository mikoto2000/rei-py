from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from rei.mcp import McpServerDefinition, load_mcp_stdio_servers


class McpConfigTest(unittest.TestCase):
    def test_loads_claude_desktop_compatible_mcp_servers_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / ".rei" / "mcp-servers.json"
            config_path.parent.mkdir()
            config_path.write_text(
                """
                {
                  "mcpServers": {
                    "filesystem": {
                      "command": "npx",
                      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspaces/rei"],
                      "env": {"DEBUG": "1"}
                    }
                  }
                }
                """,
                encoding="utf-8",
            )

            servers = load_mcp_stdio_servers(f"file:{config_path}", cwd=Path(tmpdir))

        self.assertEqual(
            [
                McpServerDefinition(
                    name="filesystem",
                    command="npx",
                    args=["-y", "@modelcontextprotocol/server-filesystem", "/workspaces/rei"],
                    env={"DEBUG": "1"},
                )
            ],
            servers,
        )

    def test_loads_relative_file_uri_against_cwd(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / ".rei" / "mcp-servers.json"
            config_path.parent.mkdir()
            config_path.write_text(
                '{"mcpServers":{"echo":{"command":"python","args":["server.py"]}}}',
                encoding="utf-8",
            )

            servers = load_mcp_stdio_servers("file:.rei/mcp-servers.json", cwd=Path(tmpdir))

        self.assertEqual("echo", servers[0].name)
        self.assertEqual("python", servers[0].command)
        self.assertEqual(["server.py"], servers[0].args)

    def test_missing_config_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            servers = load_mcp_stdio_servers("file:.rei/mcp-servers.json", cwd=Path(tmpdir))

        self.assertEqual([], servers)


if __name__ == "__main__":
    unittest.main()
