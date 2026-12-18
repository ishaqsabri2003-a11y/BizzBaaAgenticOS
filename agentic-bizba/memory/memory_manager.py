"""Lightweight persistent memory. The user can inspect, edit and delete everything."""
from __future__ import annotations

import re

_SENSITIVE = re.compile(r"(password|passcode|\bpin\b|api[\s_-]?key|secret|token|\bssn\b|social security|credit card|card number|cvv|\b\d{12,19}\b)", re.I)
_WORD = re.compile(r"[a-z0-9]{3,}")


def looks_sensitive(text: str) -> bool:
    return bool(_SENSITIVE.search(text))


class MemoryManager:
    def __init__(self, db):
        self.db = db

    def list(self) -> list[dict]:
        return self.db.query("SELECT * FROM memories ORDER BY updated_at DESC, id DESC")

    def add(self, key: str, value: str, category: str = "general") -> int:
        if looks_sensitive(key) or looks_sensitive(value):
            raise ValueError("I don't store passwords, keys or card/ID numbers.")
        key = key.strip()[:60] or value.strip()[:60]
        existing = self.db.one("SELECT id FROM memories WHERE key=?", (key,))
        if existing:
            self.db.execute("UPDATE memories SET value=?, category=?, updated_at=datetime('now','localtime') WHERE id=?",
                            (value.strip(), category, existing["id"]))
            return existing["id"]
        return self.db.execute("INSERT INTO memories(key,value,category) VALUES(?,?,?)", (key, value.strip(), category))

    def update(self, memory_id: int, value: str) -> None:
        if looks_sensitive(value):
            raise ValueError("I don't store passwords, keys or card/ID numbers.")
        self.db.execute("UPDATE memories SET value=?, updated_at=datetime('now','localtime') WHERE id=?", (value.strip(), memory_id))

    def delete(self, memory_id: int) -> None:
        self.db.execute("DELETE FROM memories WHERE id=?", (memory_id,))

    def relevant(self, text: str, limit: int = 5) -> list[str]:
        """Cheap keyword overlap; preferences are always eligible. Keeps prompts small."""
        words = set(_WORD.findall(text.lower()))
        scored = []
        for m in self.list():
            overlap = len(words & set(_WORD.findall((m["key"] + " " + m["value"]).lower())))
            if overlap or m["category"] == "preference":
                scored.append((overlap, m["value"]))
        scored.sort(key=lambda x: -x[0])
        return [v for _, v in scored[:limit]]
