"""Conversations, messages, task history and tool execution log."""
from __future__ import annotations

import json


class ConversationStore:
    def __init__(self, db):
        self.db = db

    # conversations
    def new_conversation(self, title: str = "New chat") -> int:
        return self.db.execute("INSERT INTO conversations(title) VALUES(?)", (title,))

    def list_conversations(self, limit: int = 30) -> list[dict]:
        return self.db.query("SELECT id,title,updated_at FROM conversations ORDER BY updated_at DESC, id DESC LIMIT ?", (limit,))

    def latest_conversation(self) -> int | None:
        r = self.db.one("SELECT id FROM conversations ORDER BY updated_at DESC, id DESC LIMIT 1")
        return r["id"] if r else None

    def delete_conversation(self, cid: int) -> None:
        self.db.execute("DELETE FROM conversations WHERE id=?", (cid,))

    def clear_conversation(self, cid: int) -> None:
        self.db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        self.db.execute("UPDATE conversations SET title='New chat' WHERE id=?", (cid,))

    def auto_title(self, cid: int, text: str) -> None:
        row = self.db.one("SELECT title FROM conversations WHERE id=?", (cid,))
        if row and row["title"] == "New chat":
            self.db.execute("UPDATE conversations SET title=? WHERE id=?", (text.strip().replace("\n", " ")[:40], cid))

    # messages
    def add_message(self, cid: int, role: str, content: str) -> None:
        self.db.execute("INSERT INTO messages(conversation_id,role,content) VALUES(?,?,?)", (cid, role, content))
        self.db.execute("UPDATE conversations SET updated_at=datetime('now','localtime') WHERE id=?", (cid,))

    def messages(self, cid: int) -> list[dict]:
        return self.db.query("SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id", (cid,))

    def recent_messages(self, cid: int, n: int) -> list[dict]:
        if n <= 0:
            return []
        return self.db.query("SELECT role,content FROM (SELECT id,role,content FROM messages WHERE conversation_id=? "
                             "ORDER BY id DESC LIMIT ?) ORDER BY id", (cid, n))

    # tasks
    def start_task(self, cid: int | None, request: str) -> int:
        return self.db.execute("INSERT INTO tasks(conversation_id,request) VALUES(?,?)", (cid, request[:500]))

    def finish_task(self, task_id: int, status: str, route: str, summary: str) -> None:
        self.db.execute("UPDATE tasks SET status=?, route=?, summary=?, finished_at=datetime('now','localtime') WHERE id=?",
                        (status, route, summary[:300], task_id))

    def recent_tasks(self, limit: int = 8) -> list[dict]:
        return self.db.query("SELECT id,request,status,route,created_at FROM tasks ORDER BY id DESC LIMIT ?", (limit,))

    def search_tasks(self, query: str, limit: int = 10) -> list[dict]:
        like = f"%{query.strip()}%"
        return self.db.query("SELECT id,request,status,route,summary,created_at FROM tasks "
                             "WHERE request LIKE ? OR summary LIKE ? ORDER BY id DESC LIMIT ?", (like, like, limit))

    def log_tool(self, task_id: int | None, name: str, args: dict, result: dict) -> None:
        safe_args = {k: (v[:200] + "…" if isinstance(v, str) and len(v) > 200 else v) for k, v in args.items()}
        self.db.execute("INSERT INTO tool_executions(task_id,tool_name,arguments,result,success) VALUES(?,?,?,?,?)",
                        (task_id, name, json.dumps(safe_args, default=str), str(result.get("message", ""))[:500], int(bool(result.get("ok")))))
