"""Stage 1: local task router. Handles deterministic requests with zero model calls."""
from __future__ import annotations

import re
from dataclasses import dataclass

LOC_NAMES = r"desktop|downloads?|documents?|pictures?|photos|music|videos?|home"
_LOC_MAP = {"desktop": "Desktop", "download": "Downloads", "downloads": "Downloads", "document": "Documents",
            "documents": "Documents", "picture": "Pictures", "pictures": "Pictures", "photos": "Pictures",
            "music": "Music", "video": "Videos", "videos": "Videos", "home": "~"}
LOC = r"(?:\s+(?:on|in|inside|under|from|within|at)\s+(?:my\s+|the\s+)?(?P<loc>" + LOC_NAMES + r")(?:\s+(?:folder|directory))?)?"
Q = "\"'“”"
END = r"\s*[.!]?$"
FILE_EXT = r"(?P<ext>pdf|docx?|txt|md|png|jpe?g|gif|mp3|mp4|zip|xlsx?|pptx?|py|csv)"
DOC_PATH = r"[\"']?(?P<p>(?:[a-zA-Z]:)?[^\"'\n]*[\\/~][^\"'\n]*\.(?:txt|md|pdf|docx|log|csv|json|py))[\"']?"
TIME_WORDS = r"(?:tomorrow|today|tonight|in\s+\d+\s*\w+|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|\d{4}-\d{2}-\d{2}|\d{1,2}(?::\d{2})?\s*(?:am|pm)|next\s+\w+|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"

R = lambda p: re.compile(p, re.I)
CREATE_FOLDER = R(r"^(?:please\s+)?(?:create|make|add|new)\s+(?:a\s+|the\s+)?(?:new\s+)?(?:folder|directory)(?:\s+(?:called|named|with the name))?\s+[" + Q + r"]?(?P<name>[^" + Q + r"]+?)[" + Q + r"]?" + LOC + END)
LIST = R(r"^(?:please\s+)?(?:list|show|what(?:'s| is))\s+(?:me\s+)?(?:all\s+)?(?:the\s+)?(?:files|contents|everything)?\s*(?:in|on|of|from)\s+(?:my\s+|the\s+)?(?P<loc>" + LOC_NAMES + r")(?:\s+(?:folder|directory))?\s*[.!?]?$")
FIND_EXT = R(r"^(?:please\s+)?(?:find|search|show|list|locate)(?:\s+for)?\s+(?:me\s+)?(?:all\s+)?(?:the\s+)?(?:my\s+)?" + FILE_EXT + r"\s+files?" + LOC + r"\s*[.!?]?$")
FIND_NAME = R(r"^(?:please\s+)?(?:find|search for|locate)\s+(?:a\s+|the\s+)?files?\s+(?:named|called|containing)\s+[" + Q + r"]?(?P<q>[^" + Q + r"]+?)[" + Q + r"]?" + LOC + r"\s*[.!?]?$")
DUPES = R(r"\bduplicate\s+files?\b" + r"|\bfind\s+duplicates\b")
ORGANIZE = R(r"^(?:please\s+)?organi[sz]e\s+(?:my\s+|the\s+)?(?P<loc>" + LOC_NAMES + r")(?:\s+(?:folder|directory))?" + END)
TIME = R(r"^(?:what(?:'s| is)?\s+)?(?:the\s+)?(?:current\s+)?(?:time|date|day)(?:\s+(?:is it|now|today|right now))?\??$|^what\s+(?:time|day)\s+is\s+it(?:\s+now)?\??$|^what(?:'s| is)\s+today'?s?\s+date\??$")
DISK = R(r"\b(?:storage|disk|drive)\b.*\b(?:space|available|free|left|usage|used|remaining)\b|\b(?:free|available|remaining)\s+(?:storage|disk|space)\b|\bhow much\s+(?:storage|disk|space)\b|\bdisk usage\b")
CPU = R(r"\bcpu\b")
MEM = R(r"\b(?:ram|memory)\b.*\b(?:usage|used|free|available|left)\b|\bhow much\s+(?:ram|memory)\b|\b(?:ram|memory)\s+usage\b")
BATT = R(r"\bbattery\b")
SYSINFO = R(r"\bsystem\s+(?:info|information|specs?|details)\b|\b(?:computer|pc|laptop)\s+specs?\b")
PROCS = R(r"\bprocesses\b|\bwhat(?:'s| is)\s+running\b|\btask manager\b")
HEAVY_VERBS = R(r"\b(find|delete|remove|organi[sz]e|create|move|copy|search|clean|rename|summari[sz]e|write)\b")
OPEN_APP = R(r"^(?:please\s+)?(?:open|launch|start|run)\s+(?:my\s+|the\s+)?(?P<app>[a-z0-9 +-]+?)(?:\s+app(?:lication)?)?" + END)
REMIND = R(r"^(?:please\s+)?(?:remind me|set (?:a )?reminder|create (?:a )?reminder|add (?:a )?reminder)\s*(?:to|about|that)?\s*(?P<rest>.+)$")
REMIND_LIST = R(r"^(?:please\s+)?(?:list|show|what are)\s+(?:me\s+)?(?:all\s+)?(?:my\s+)?reminders" + r"\??[.!]?$")
TODO_ADD = R(r"^(?:please\s+)?(?:add|create)\s+(?:a\s+|an\s+)?(?:to-?do|task)\s*(?:to|:|called|named)?\s*(?P<t>.+?)" + END)
TODO_LIST = R(r"^(?:please\s+)?(?:list|show)\s+(?:me\s+)?(?:all\s+)?(?:my\s+)?(?:to-?dos?|tasks)\s*[.!?]?$")
TODO_DONE = R(r"^(?:please\s+)?(?:complete|finish|done with|mark)\s+(?:the\s+)?(?:to-?do|task)\s+(?P<t>.+?)(?:\s+as\s+(?:done|complete[d]?))?" + END)
NOTE_SEARCH = R(r"^(?:please\s+)?(?:search|find)\s+(?:my\s+)?notes?\s*(?:for|about)?\s*(?P<q>.*?)" + END)
REMEMBER = R(r"^(?:please\s+)?remember\s+(?:that\s+)?(?P<t>.+?)" + END)
HISTORY = R(r"^(?:please\s+)?(?:show|search|list)\s+(?:my\s+)?(?:task\s+)?history(?:\s+(?:for|about)\s+(?P<q>.+?))?" + END)
SUMMARIZE = R(r"^(?:please\s+)?summari[sz]e\s+(?:the\s+)?(?:file\s+|document\s+)?" + DOC_PATH + END)
READ = R(r"^(?:please\s+)?(?:read|show|print)\s+(?:me\s+)?(?:the\s+)?(?:file\s+|document\s+)?" + DOC_PATH + END)

_WORD_OPS = [(r"\bmultiplied by\b|\btimes\b", "*"), (r"\bdivided by\b|\bover\b", "/"), (r"\bplus\b", "+"), (r"\bminus\b", "-"),
             (r"\bto the power of\b", "**"), (r"\bmodulo\b|\bmod\b", "%"), (r"(?<=\d)\s*[x×]\s*(?=\d)", "*"), ("÷", "/"), (r"\^", "**")]


@dataclass
class Route:
    calls: list[tuple[str, dict]]
    reason: str = ""


def _loc(m, default: str | None = None) -> str | None:
    g = (m.groupdict().get("loc") or "").lower()
    return _LOC_MAP.get(g, default if not g else None) if g else default


def _math(text: str) -> str | None:
    t = text.strip().rstrip("?.! ").lower()
    had_kw = bool(re.match(r"^(?:please\s+)?(?:calculate|compute|solve|evaluate|what(?:'s| is)|how much is|whats)\b", t))
    t = re.sub(r"^(?:please\s+)?(?:calculate|compute|solve|evaluate|what(?:'s| is)|how much is|whats)\s*", "", t)
    for pat, rep in _WORD_OPS:
        t = re.sub(pat, rep, t)
    t = t.replace(",", "")
    if re.fullmatch(r"[\d\s.+\-*/%()]+", t) and re.search(r"\d", t) and re.search(r"[+\-*/%]", t.lstrip("-")):
        if had_kw or re.search(r"\d\s*[+\-*/%]\s*\d", t):
            return t.strip()
    return None


class LocalRouter:
    def route(self, text: str) -> Route | None:
        t = text.strip()
        if not t:
            return None
        words = len(t.split())

        if (m := CREATE_FOLDER.match(t)):
            name = m.group("name").strip().strip("/\\")
            if name:
                loc = _loc(m, "Desktop")
                return Route([("create_folder", {"path": f"{loc}/{name}"})], "create folder")
        if (expr := _math(t)):
            return Route([("calculate", {"expression": expr})], "calculator")
        if TIME.match(t):
            return Route([("get_current_time", {})], "time")
        if (m := SUMMARIZE.match(t)):
            return Route([("summarize_document", {"path": m.group("p").strip()})], "summarize file")
        if (m := READ.match(t)):
            return Route([("read_text_document", {"path": m.group("p").strip()})], "read file")
        if (m := LIST.match(t)):
            return Route([("list_files", {"path": _loc(m)})], "list files")
        if (m := FIND_EXT.match(t)):
            return Route([("search_files", {"extension": m.group("ext"), "path": _loc(m, "") or ""})], "find by extension")
        if (m := FIND_NAME.match(t)):
            return Route([("search_files", {"name": m.group("q").strip(), "path": _loc(m, "") or ""})], "find by name")
        if DUPES.search(t) and words <= 10:
            m = re.search(r"(?:in|on|from)\s+(?:my\s+|the\s+)?(" + LOC_NAMES + ")", t, re.I)
            return Route([("find_duplicate_files", {"path": _LOC_MAP.get(m.group(1).lower(), "") if m else ""})], "duplicates")
        if (m := ORGANIZE.match(t)):
            return Route([("organize_files", {"path": _loc(m), "execute": True})], "organize folder")
        if REMIND_LIST.match(t):
            return Route([("list_reminders", {})], "list reminders")
        if (m := REMIND.match(t)):
            rest = m.group("rest").strip().rstrip(".")
            tm = re.search(r"\b" + TIME_WORDS, rest, re.I)
            if tm:
                text_part = re.sub(r"^(?:for|to|on|about|that)\b\s*|\s*\b(?:on|for|at|to)$", "", rest[:tm.start()].strip(), flags=re.I).strip()
                if text_part:
                    return Route([("save_reminder", {"text": text_part, "when": rest[tm.start():].strip()})], "reminder")
        if TODO_LIST.match(t):
            return Route([("list_todos", {})], "list todos")
        if (m := TODO_DONE.match(t)):
            return Route([("complete_todo", {"todo": m.group("t")})], "complete todo")
        if (m := TODO_ADD.match(t)):
            return Route([("create_todo", {"title": m.group("t")})], "add todo")
        if (m := NOTE_SEARCH.match(t)):
            return Route([("search_notes", {"query": m.group("q") or ""})], "search notes")
        if (m := HISTORY.match(t)):
            return Route([("search_task_history", {"query": m.group("q") or ""})], "task history")
        if (m := REMEMBER.match(t)):
            return Route([("save_memory", {"text": m.group("t")})], "remember")
        if words <= 12 and not HEAVY_VERBS.search(t):
            if DISK.search(t):
                return Route([("get_disk_usage", {})], "disk usage")
            if MEM.search(t):
                return Route([("get_memory_usage", {})], "memory usage")
            if CPU.search(t):
                return Route([("get_cpu_usage", {})], "cpu usage")
            if BATT.search(t):
                return Route([("get_battery_status", {})], "battery")
            if SYSINFO.search(t):
                return Route([("get_system_info", {})], "system info")
            if PROCS.search(t):
                return Route([("get_running_processes", {})], "processes")
        if (m := OPEN_APP.match(t)):
            app = m.group("app").strip()
            if not re.search(r"\b(?:folder|file|directory|document|http|www)\b", app, re.I):
                return Route([("open_application", {"name": app})], "open app")
        return None
