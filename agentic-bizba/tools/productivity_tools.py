"""Notes, reminders, to-dos, task history and memory. Backed by SQLite."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from agent.tool_registry import P
from tools import fail, ok

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
FMT = "%Y-%m-%d %H:%M"


def parse_when(text: str, now: datetime | None = None) -> datetime:
    """Understands: ISO dates, 'in 2 hours', 'tomorrow at 9am', 'today 17:30', 'friday 3pm', 'at 6pm'."""
    now = (now or datetime.now()).replace(second=0, microsecond=0)
    s = text.strip().lower().rstrip(".")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(hour=9)
    except ValueError:
        pass
    m = re.fullmatch(r"in\s+(\d+)\s*(minutes?|mins?|hours?|hrs?|days?|weeks?)", s)
    if m:
        n, unit = int(m.group(1)), m.group(2)[0]
        return now + {"m": timedelta(minutes=n), "h": timedelta(hours=n), "d": timedelta(days=n), "w": timedelta(weeks=n)}[unit]

    day = None
    if "tomorrow" in s:
        day = now + timedelta(days=1)
    elif "today" in s or "tonight" in s:
        day = now
    else:
        for i, w in enumerate(_WEEKDAYS):
            if w in s:
                day = now + timedelta(days=(i - now.weekday()) % 7 or 7)
                break

    hour = minute = None
    if (t := re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", s)):
        hour, minute = int(t.group(1)), int(t.group(2) or 0)
        if t.group(3) == "pm" and hour < 12:
            hour += 12
        if t.group(3) == "am" and hour == 12:
            hour = 0
    elif (t := re.search(r"\b(\d{1,2}):(\d{2})\b", s)):
        hour, minute = int(t.group(1)), int(t.group(2))
    elif (t := re.search(r"\bat\s+(\d{1,2})\b", s)):
        hour, minute = int(t.group(1)), 0
    elif "tonight" in s or "evening" in s:
        hour, minute = 19, 0
    elif "afternoon" in s:
        hour, minute = 15, 0
    elif "morning" in s:
        hour, minute = 9, 0

    if day is None and hour is None:
        raise ValueError("I couldn't understand that time. Try 'tomorrow at 9am', 'in 2 hours' or '2026-12-25 18:00'.")
    if hour is None:
        hour, minute = 9, 0
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("That time isn't valid.")
    if day is None:
        day = now
        if day.replace(hour=hour, minute=minute) <= now:
            day += timedelta(days=1)
    return day.replace(hour=hour, minute=minute)


def register_productivity_tools(reg, db, memory):
    @reg.tool("create_note", "Save a note.", {"title": P(desc="Short title"), "content": P(desc="Note text")}, "productivity", final=True)
    def create_note(title, content):
        db.execute("INSERT INTO notes(title,content) VALUES(?,?)", (title.strip()[:100], content))
        return ok(f"Saved note '{title.strip()[:100]}'.")

    @reg.tool("search_notes", "Search saved notes.", {"query": P("string", "Text to find", False, "")}, "productivity")
    def search_notes(query=""):
        like = f"%{query.strip()}%"
        rows = db.query("SELECT title,content,created_at FROM notes WHERE title LIKE ? OR content LIKE ? ORDER BY id DESC LIMIT 10", (like, like))
        if not rows:
            return ok("No matching notes.")
        return ok("\n\n".join(f"{r['title']} ({r['created_at'][:10]})\n{r['content'][:300]}" for r in rows))

    @reg.tool("save_reminder", "Create a reminder. 'when' like 'tomorrow at 9am', 'in 2 hours', '2026-12-25 18:00'.",
              {"text": P(desc="What to be reminded of"), "when": P(desc="When")}, "productivity", final=True)
    def save_reminder(text, when):
        due = parse_when(when)
        db.execute("INSERT INTO reminders(text,due_at) VALUES(?,?)", (text.strip(), due.strftime(FMT)))
        return ok(f"Reminder set for {due:%A %d %B, %H:%M}: {text.strip()}")

    @reg.tool("list_reminders", "List pending reminders.", {}, "productivity", final=True)
    def list_reminders():
        rows = db.query("SELECT id,text,due_at FROM reminders WHERE done=0 ORDER BY due_at")
        return ok("Pending reminders:\n" + "\n".join(f"• [{r['id']}] {r['due_at']} - {r['text']}" for r in rows)) if rows else ok("You have no pending reminders.")

    @reg.tool("create_todo", "Add a to-do item.", {"title": P(desc="Task")}, "productivity", final=True)
    def create_todo(title):
        tid = db.execute("INSERT INTO todos(title) VALUES(?)", (title.strip(),))
        return ok(f"Added to-do #{tid}: {title.strip()}")

    @reg.tool("list_todos", "List open to-do items.", {}, "productivity", final=True)
    def list_todos():
        rows = db.query("SELECT id,title FROM todos WHERE done=0 ORDER BY id")
        return ok("Open to-dos:\n" + "\n".join(f"• [{r['id']}] {r['title']}" for r in rows)) if rows else ok("Your to-do list is empty.")

    @reg.tool("complete_todo", "Mark a to-do done by id or title text.", {"todo": P(desc="Id or part of the title")}, "productivity", final=True)
    def complete_todo(todo):
        q = todo.strip().lstrip("#")
        rows = db.query("SELECT id,title FROM todos WHERE done=0 AND id=?", (int(q),)) if q.isdigit() else \
            db.query("SELECT id,title FROM todos WHERE done=0 AND title LIKE ?", (f"%{q}%",))
        if not rows:
            return fail(f"No open to-do matches '{todo}'.")
        if len(rows) > 1:
            exact = [r for r in rows if r["title"].lower() == q.lower()]
            if len(exact) != 1:
                return fail("More than one to-do matches:\n" + "\n".join(f"• [{r['id']}] {r['title']}" for r in rows) + "\nUse the id.")
            rows = exact
        db.execute("UPDATE todos SET done=1, completed_at=datetime('now','localtime') WHERE id=?", (rows[0]["id"],))
        return ok(f"Completed: {rows[0]['title']}")

    @reg.tool("search_task_history", "Search past tasks BizBaa OS performed.",
              {"query": P("string", "Text to find", False, ""), "limit": P("integer", "Max", False, 10)}, "productivity", final=True)
    def search_task_history(query="", limit=10):
        rows = db.query("SELECT id,request,status,route,created_at FROM tasks WHERE request LIKE ? OR summary LIKE ? ORDER BY id DESC LIMIT ?",
                        (f"%{query.strip()}%", f"%{query.strip()}%", max(1, min(limit, 30))))
        if not rows:
            return ok("No matching tasks in history.")
        return ok("\n".join(f"• {r['created_at'][:16]} [{r['status']}/{r['route']}] {r['request']}" for r in rows))

    @reg.tool("save_memory", "Remember a user preference or fact for future chats (never secrets).", {"text": P(desc="What to remember")}, "productivity", final=True)
    def save_memory(text):
        try:
            memory.add(text, text, "preference" if re.search(r"\b(prefer|always|never|like)\b", text, re.I) else "general")
        except ValueError as e:
            return fail(str(e))
        return ok(f"Okay, I'll remember: {text.strip()}")
