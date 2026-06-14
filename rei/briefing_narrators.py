from __future__ import annotations

from enum import Enum
from typing import Any

from rei.briefing_models import BriefingContext, BriefingNarration


class TemplateBriefingNarrator:
    @staticmethod
    def fallback(response: str | None) -> BriefingNarration:
        return BriefingNarration(
            overview=(response or "").strip(),
            caution_points=[],
            next_actions=[],
        )


class AiBriefingNarrator:
    def __init__(self, generator: Any):
        self.generator = generator

    def narrate(self, context: BriefingContext) -> BriefingNarration:
        response = self.generator.generate(_build_prompt(context))
        return _parse_response(response)


class _Section(Enum):
    NONE = "NONE"
    OVERVIEW = "OVERVIEW"
    CAUTIONS = "CAUTIONS"
    NEXT_ACTIONS = "NEXT_ACTIONS"


def _build_prompt(context: BriefingContext) -> str:
    return "\n".join(
        [
            "あなたは AI 秘書です。与えられた情報から、今日の業務開始時に読む日次ブリーフィングを日本語で作成してください。",
            "次の形式を厳守してください。",
            "OVERVIEW: 1段落",
            "CAUTIONS:",
            "- 箇条書き",
            "NEXT_ACTIONS:",
            "- 箇条書き",
            "",
            f"対象日: {context.date}",
            "",
            "予定:",
            _format_events(context.events),
            "",
            "未完了タスク:",
            _format_tasks(context.open_tasks),
            "",
            "期限切れタスク:",
            _format_tasks(context.overdue_tasks),
            "",
            "リマインダー:",
            _format_reminders(context.reminders),
            "",
            "関連文書:",
            _format_documents(context.related_documents),
        ]
    )


def _format_events(events) -> str:
    if not events:
        return "- なし"
    return "\n".join(f"- {event.start} | {event.summary} | {event.location}" for event in events)


def _format_tasks(tasks) -> str:
    if not tasks:
        return "- なし"
    return "\n".join(f"- {task.id} | {task.due_date or ''} | {task.title}" for task in tasks)


def _format_documents(related_documents: list[str]) -> str:
    if not related_documents:
        return "- なし"
    return "\n".join(f"- {document}" for document in related_documents)


def _format_reminders(reminders) -> str:
    if not reminders:
        return "- なし"
    return "\n".join(f"- {reminder.id} | {reminder.remind_at} | {reminder.message}" for reminder in reminders)


def _parse_response(response: str | None) -> BriefingNarration:
    source = response or ""
    overview = ""
    caution_points: list[str] = []
    next_actions: list[str] = []
    section = _Section.NONE

    for raw_line in source.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("OVERVIEW:"):
            overview = line.removeprefix("OVERVIEW:").strip()
            section = _Section.OVERVIEW
            continue
        if line == "CAUTIONS:":
            section = _Section.CAUTIONS
            continue
        if line == "NEXT_ACTIONS:":
            section = _Section.NEXT_ACTIONS
            continue
        if line.startswith("- "):
            if section == _Section.CAUTIONS:
                caution_points.append(line.removeprefix("- ").strip())
            elif section == _Section.NEXT_ACTIONS:
                next_actions.append(line.removeprefix("- ").strip())
            continue
        if section == _Section.OVERVIEW:
            overview = line if not overview else f"{overview} {line}"

    if not overview:
        return TemplateBriefingNarrator.fallback(source)
    return BriefingNarration(overview, caution_points, next_actions)
