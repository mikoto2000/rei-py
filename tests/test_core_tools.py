import tempfile
import unittest
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from rei.core_tools import CoreTools


class CoreToolsTest(unittest.TestCase):
    def test_today_and_now_use_injected_clock(self):
        tools = CoreTools(
            clock=lambda: datetime(2026, 6, 14, 9, 30, tzinfo=timezone.utc)
        )

        self.assertEqual("2026-06-14", tools.today())
        self.assertEqual("2026-06-14T09:30:00+00:00", tools.now())

    def test_roll_dice_uses_injected_random_source(self):
        tools = CoreTools(random_source=lambda: 0.0)

        self.assertEqual(1, tools.roll_dice(6))

    def test_roll_dice_rejects_non_positive_sides(self):
        tools = CoreTools()

        with self.assertRaises(ValueError):
            tools.roll_dice(0)

    def test_find_list_grep_and_read_text_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "notes").mkdir()
            (root / "notes" / "target.txt").write_text("alpha\nbeta\n", encoding="utf-8")
            (root / "other.txt").write_text("gamma\n", encoding="utf-8")
            tools = CoreTools(working_directory=root)

            self.assertEqual(["notes/target.txt"], tools.find_file("target.txt"))
            self.assertEqual(["notes/target.txt"], tools.list_file("notes"))
            self.assertEqual(["notes/target.txt:2:beta"], tools.grep("beta", "notes"))
            self.assertEqual(["alpha", "beta"], tools.read_text_file("notes/target.txt"))

    def test_list_file_falls_back_to_filesystem_when_not_git_repository(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "docs").mkdir()
            (root / "docs" / "a.txt").write_text("a", encoding="utf-8")
            (root / "docs" / "b.txt").write_text("b", encoding="utf-8")
            tools = CoreTools(working_directory=root)

            self.assertEqual(["docs/a.txt", "docs/b.txt"], tools.list_file("docs"))

    def test_read_pdf_file_extracts_literal_text(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            pdf = root / "sample.pdf"
            pdf.write_bytes(
                b"%PDF-1.4\n"
                b"1 0 obj <<>> endobj\n"
                b"2 0 obj << /Length 43 >> stream\n"
                b"BT /F1 12 Tf 72 720 Td (PDF reading test) Tj ET\n"
                b"endstream endobj\n"
                b"%%EOF\n"
            )
            tools = CoreTools(working_directory=root)

            self.assertIn("PDF reading test", tools.read_pdf_file("sample.pdf"))

    def test_read_and_write_binary_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            tools = CoreTools(working_directory=root)

            tools.write_binary_file("data.bin", b"\x00\x01", append=False)
            tools.write_binary_file("data.bin", b"\x02", append=True)

            self.assertEqual(b"\x00\x01\x02", tools.read_binary_file("data.bin"))

    def test_write_copy_move_and_delete_text_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tools = CoreTools(working_directory=Path(tmpdir))

            tools.write_text_file("a.txt", "hello", append=False)
            tools.write_text_file("a.txt", "\nworld", append=True)
            tools.copy_file("a.txt", "b.txt", overwrite=False)
            tools.move_file("b.txt", "c.txt", overwrite=False)
            tools.delete_file("a.txt")

            self.assertFalse((Path(tmpdir) / "a.txt").exists())
            self.assertEqual("hello\nworld", (Path(tmpdir) / "c.txt").read_text(encoding="utf-8"))

    def test_copy_and_move_do_not_create_missing_parent_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "source.txt").write_text("source", encoding="utf-8")
            tools = CoreTools(working_directory=root)

            with self.assertRaises(FileNotFoundError):
                tools.copy_file("source.txt", "missing/copy.txt", overwrite=False)
            with self.assertRaises(FileNotFoundError):
                tools.move_file("source.txt", "missing/move.txt", overwrite=False)

    def test_copy_and_move_overwrite_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "source.txt").write_text("source", encoding="utf-8")
            (root / "dest.txt").write_text("dest", encoding="utf-8")
            tools = CoreTools(working_directory=root)

            tools.copy_file("source.txt", "dest.txt", overwrite=True)

            self.assertEqual("source", (root / "dest.txt").read_text(encoding="utf-8"))

            (root / "moved.txt").write_text("old", encoding="utf-8")
            tools.move_file("source.txt", "moved.txt", overwrite=True)

            self.assertFalse((root / "source.txt").exists())
            self.assertEqual("source", (root / "moved.txt").read_text(encoding="utf-8"))

    def test_execute_external_program_rejects_shell_like_command(self):
        tools = CoreTools()

        with self.assertRaises(ValueError):
            tools.execute_external_program("echo hello", [])

    def test_execute_external_program_reports_stdout_stderr_and_exit_code(self):
        tools = CoreTools()

        output = tools.execute_external_program(
            sys.executable,
            ["-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"],
        )

        self.assertIn("終了コード: 3", output)
        self.assertIn("out", output)
        self.assertIn("err", output)


if __name__ == "__main__":
    unittest.main()
