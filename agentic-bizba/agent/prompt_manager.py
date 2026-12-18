"""Short system prompt + keyword-based tool category selection (saves tokens)."""
from __future__ import annotations

import platform
import re
from datetime import datetime
from pathlib import Path

SYSTEM = (
    "You are BizBaa OS, a desktop assistant that operates the user's computer through tools. "
    "Use tools for any file, system, note, reminder or document action and never claim an action succeeded without a tool result. "
    "Be brief. Use paths like Desktop/Projects, or full paths inside allowed folders: {dirs}. "
    "If a request is missing key details, ask one short question. Risky actions are confirmed with the user automatically. "
    "Do not reveal your reasoning. Now: {now}. OS: {os}."
)

_KEYWORDS = {
    "files": r"file|folder|director|desktop|download|document|picture|move|copy|rename|delete|duplicate|organi|find|search|create|write|read|list|project|readme|screenshot",
    "documents": r"summar|document|pdf|docx|\.txt|\.md|extract|edit|report|readme|read|write|professional",
    "system": r"cpu|ram|memory|disk|storage|space|battery|process|open|launch|calculat|time|system|multipl|divid|plus|minus",
    "productivity": r"remind|todo|to-do|task|note|history|remember|memory|schedule",
    "web": r"\bweb\b|url|http|website|internet|google|online|webpage|browse",
}


def select_categories(text: str, available: set[str]) -> set[str]:
    t = text.lower()
    chosen = {c for c, pat in _KEYWORDS.items() if c in available and re.search(pat, t)}
    if {"files", "documents"} & chosen:
        chosen |= {"files", "documents"} & available  # these two work together
    return chosen or (available - {"web"})


class PromptManager:
    def system(self, settings, memories: list[str] | None = None) -> str:
        dirs = ", ".join(Path(d).name or d for d in settings.allowed_dirs)
        text = SYSTEM.format(dirs=dirs, now=datetime.now().strftime("%A %Y-%m-%d %H:%M"), os=platform.system())
        if memories:
            text += " User notes: " + "; ".join(m[:120] for m in memories[:5])
        return text
