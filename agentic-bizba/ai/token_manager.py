"""Rough token accounting to keep Groq usage low."""
from __future__ import annotations


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class TokenManager:
    def __init__(self):
        self.requests = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def record(self, usage) -> None:
        self.requests += 1
        if usage is not None:
            self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
            self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0

    def summary(self) -> str:
        return f"{self.requests} AI request(s), {self.prompt_tokens + self.completion_tokens} tokens this session"
