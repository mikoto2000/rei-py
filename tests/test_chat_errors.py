import unittest

from rei.chat_errors import build_chat_error_message


class ChatErrorsTest(unittest.TestCase):
    def test_builds_message_from_root_cause(self):
        root = RuntimeError("404 page not found")
        wrapped = RuntimeError("wrapper")
        wrapped.__cause__ = root

        self.assertEqual(
            "回答の取得に失敗しました: 404 page not found",
            build_chat_error_message(wrapped),
        )

    def test_uses_fallback_when_message_is_blank(self):
        self.assertEqual("回答の取得に失敗しました", build_chat_error_message(RuntimeError()))


if __name__ == "__main__":
    unittest.main()
