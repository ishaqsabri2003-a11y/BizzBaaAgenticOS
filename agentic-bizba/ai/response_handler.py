"""Helpers for parsing model output and shrinking tool results before they go back to the model."""
from __future__ import annotations

import json


class AIError(Exception):
    """A user-presentable problem talking to the AI model."""


def parse_arguments(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if not raw or not str(raw).strip():
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def compact_result(result: dict, limit: int = 1500) -> str:
    text = str(result.get("message") or result.get("error") or "")
    if not result.get("ok", True):
        text = "ERROR: " + text
    return text if len(text) <= limit else text[:limit] + "…[truncated]"


def first_line(text: str, width: int = 90) -> str:
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return line if len(line) <= width else line[: width - 1] + "…"
