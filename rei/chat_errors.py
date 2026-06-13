from __future__ import annotations

from concurrent.futures import CancelledError


def build_chat_error_message(error: BaseException) -> str:
    root = _root_cause(error)
    message = str(root).strip()
    if not message:
        return "回答の取得に失敗しました"
    return f"回答の取得に失敗しました: {message}"


def is_chat_timeout(error: BaseException) -> bool:
    return any(isinstance(cause, TimeoutError) for cause in _cause_chain(error))


def is_chat_cancellation(error: BaseException) -> bool:
    return any(isinstance(cause, (KeyboardInterrupt, CancelledError)) for cause in _cause_chain(error))


def _root_cause(error: BaseException) -> BaseException:
    root = error
    for cause in _cause_chain(error):
        root = cause
    return root


def _cause_chain(error: BaseException):
    current = error
    yield current
    while current.__cause__ is not None:
        current = current.__cause__
        yield current
