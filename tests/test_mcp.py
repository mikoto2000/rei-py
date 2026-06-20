from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from rei.mcp import (
    McpServerDefinition,
    McpStdioServerManager,
    McpToolAdapter,
    McpToolExecutionError,
    format_mcp_tool_execution_error,
    load_mcp_stdio_servers,
)


class FakeProcess:
    def __init__(self):
        self.terminated = False
        self.killed = False
        self.wait_calls = []

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        return 0

    def kill(self):
        self.killed = True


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


class McpStdioServerManagerTest(unittest.TestCase):
    def test_start_all_launches_servers_with_args_and_env(self):
        calls = []
        process = FakeProcess()

        def popen(args, **kwargs):
            calls.append((args, kwargs))
            return process

        manager = McpStdioServerManager(
            [
                McpServerDefinition("filesystem", "npx", ["-y", "server"], {"DEBUG": "1"}),
            ],
            popen_factory=popen,
            base_env={"PATH": "/bin", "DEBUG": "0"},
        )

        running = manager.start_all()

        self.assertEqual(["npx", "-y", "server"], calls[0][0])
        self.assertEqual({"PATH": "/bin", "DEBUG": "1"}, calls[0][1]["env"])
        self.assertEqual("filesystem", running[0].definition.name)
        self.assertIs(process, running[0].process)

    def test_close_terminates_started_processes(self):
        process = FakeProcess()
        manager = McpStdioServerManager(
            [McpServerDefinition("echo", "python", ["server.py"])],
            popen_factory=lambda args, **kwargs: process,
            base_env={},
        )
        manager.start_all()

        manager.close()

        self.assertTrue(process.terminated)
        self.assertEqual([5], process.wait_calls)
        self.assertFalse(process.killed)

    def test_close_kills_process_when_terminate_times_out(self):
        class TimeoutProcess(FakeProcess):
            def wait(self, timeout=None):
                self.wait_calls.append(timeout)
                raise TimeoutError()

        process = TimeoutProcess()
        manager = McpStdioServerManager(
            [McpServerDefinition("echo", "python", ["server.py"])],
            popen_factory=lambda args, **kwargs: process,
            base_env={},
        )
        manager.start_all()

        manager.close()

        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)


class McpToolAdapterTest(unittest.TestCase):
    def test_run_delegates_to_call_tool(self):
        calls = []
        adapter = McpToolAdapter(
            server_name="filesystem",
            tool_name="read_file",
            description="Read file",
            call_tool=lambda name, arguments: calls.append((name, arguments)) or "content",
        )

        self.assertEqual("content", adapter.run({"path": "README.md"}))
        self.assertEqual([("read_file", {"path": "README.md"})], calls)

    def test_run_wraps_execution_error_with_server_and_tool_name(self):
        adapter = McpToolAdapter(
            server_name="filesystem",
            tool_name="read_file",
            description="Read file",
            call_tool=lambda name, arguments: (_ for _ in ()).throw(RuntimeError("permission denied")),
        )

        with self.assertRaisesRegex(McpToolExecutionError, "filesystem/read_file: permission denied"):
            adapter.run({"path": "secret.txt"})

    def test_format_mcp_tool_execution_error(self):
        self.assertEqual(
            "MCP tool execution failed: filesystem/read_file: permission denied",
            format_mcp_tool_execution_error("filesystem", "read_file", RuntimeError("permission denied")),
        )


if __name__ == "__main__":
    unittest.main()
