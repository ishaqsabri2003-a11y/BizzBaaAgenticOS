"""Compact descriptions of planned/ongoing actions for the activity panel."""
from __future__ import annotations

from dataclasses import dataclass, field


def describe_call(name: str, args: dict, width: int = 70) -> str:
    parts = []
    for k, v in args.items():
        s = str(v).replace("\n", " ")
        parts.append(f"{k}={s[:30] + '…' if len(s) > 30 else s}")
    text = f"{name}({', '.join(parts)})"
    return text if len(text) <= width else text[: width - 1] + "…"


@dataclass
class PlanStep:
    tool: str
    summary: str
    status: str = "pending"  # pending | running | done | failed


@dataclass
class Plan:
    steps: list[PlanStep] = field(default_factory=list)

    @classmethod
    def from_calls(cls, calls: list[tuple[str, dict]]) -> "Plan":
        return cls([PlanStep(n, describe_call(n, a)) for n, a in calls])

    def describe(self) -> str:
        return " → ".join(s.tool for s in self.steps)

    def mark(self, index: int, status: str) -> None:
        if 0 <= index < len(self.steps):
            self.steps[index].status = status
