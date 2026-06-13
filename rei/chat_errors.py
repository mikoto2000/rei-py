from __future__ import annotations


def build_chat_error_message(error: BaseException) -> str:
    root = _root_cause(error)
    message = str(root).strip()
    if not message:
        return "回答の取得に失敗しました"
    return f"回答の取得に失敗しました: {message}"


def _root_cause(error: BaseException) -> BaseException:
    current = error
    while current.__cause__ is not None:
        current = current.__cause__
    return current
