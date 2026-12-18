"""Decides whether a tool may run and whether it needs user approval."""
from __future__ import annotations

ALWAYS_CONFIRM = {"delete", "external"}  # cannot be switched off in settings


class PermissionManager:
    def __init__(self, settings):
        self.settings = settings

    def is_enabled(self, tool_name: str) -> bool:
        return self.settings.is_tool_enabled(tool_name)

    def needs_confirmation(self, kind: str) -> bool:
        if kind in ALWAYS_CONFIRM:
            return True
        if kind == "overwrite":
            return self.settings.confirm_overwrite
        if kind == "bulk":
            return self.settings.confirm_bulk_moves
        return True  # unknown kinds are treated as sensitive
