import tempfile
import unittest
from pathlib import Path

from rei.inline_attachments import InlineAttachmentResolver


class InlineAttachmentResolverTest(unittest.TestCase):
    def test_resolve_keeps_file_token_and_adds_text_attachment(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "memo.txt"
            file_path.write_text("hello file", encoding="utf-8")
            resolver = InlineAttachmentResolver()

            resolved = resolver.resolve(f"please read `@file:{file_path}`")

            self.assertIn("please read `@file:", resolved.prompt)
            self.assertEqual("text/plain", resolved.attachments[0].mime_type)
            self.assertEqual("hello file", resolved.attachments[0].data.decode("utf-8"))
            self.assertEqual([], resolved.warnings)

    def test_missing_file_adds_warning(self):
        resolver = InlineAttachmentResolver()

        resolved = resolver.resolve("please read `@file:/missing/nope.txt`")

        self.assertEqual([], resolved.attachments)
        self.assertEqual(["[warn] 添付ファイルが存在しません: /missing/nope.txt"], resolved.warnings)

    def test_escaped_tokens_are_unescaped_and_not_attached(self):
        resolver = InlineAttachmentResolver()

        resolved = resolver.resolve("\\`@file:path/to/file.txt` and \\`@clipboard`")

        self.assertEqual("`@file:path/to/file.txt` and `@clipboard`", resolved.prompt)
        self.assertEqual([], resolved.attachments)
        self.assertEqual([], resolved.warnings)

    def test_to_prompt_text_appends_text_attachments_for_current_langchain_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "memo.txt"
            file_path.write_text("hello file", encoding="utf-8")
            resolver = InlineAttachmentResolver()

            resolved = resolver.resolve(f"please read `@file:{file_path}`")

            self.assertIn("添付ファイル:", resolved.to_prompt_text())
            self.assertIn("hello file", resolved.to_prompt_text())


if __name__ == "__main__":
    unittest.main()
