"""Bridges the agent (worker thread) and the GUI confirmation dialog. Denies by default."""
from __future__ import annotations

from typing import Callable


class ApprovalManager:
    def __init__(self):
        self._handler: Callable[[str], bool] | None = None

    def set_handler(self, handler: Callable[[str], bool] | None) -> None:
        self._handler = handler

    def request(self, message: str) -> bool:
        if self._handler is None:
            return False
        try:
            return bool(self._handler(message))
        except Exception:
            return False
