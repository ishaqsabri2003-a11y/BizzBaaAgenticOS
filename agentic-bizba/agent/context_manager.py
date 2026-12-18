"""Builds a small, bounded message list so we never resend the whole conversation."""
from __future__ import annotations

import json

from ai.token_manager import estimate_tokens

MAX_HISTORY_CHARS = 700  # long past outputs (file lists etc.) are clipped


class ContextManager:
    def __init__(self, settings):
        self.settings = settings

    def build(self, system: str, history: list[dict], user_text: str, tools: list[dict] | None = None) -> list[dict]:
        fixed = estimate_tokens(system) + estimate_tokens(user_text) + (estimate_tokens(json.dumps(tools)) if tools else 0)
        hist = [{"role": h["role"], "content": h["content"][:MAX_HISTORY_CHARS]}
                for h in history[-self.settings.max_history:] if h["role"] in ("user", "assistant")]
        while hist and fixed + sum(estimate_tokens(h["content"]) for h in hist) > self.settings.max_input_tokens:
            hist.pop(0)
        return [{"role": "system", "content": system}, *hist, {"role": "user", "content": user_text}]
