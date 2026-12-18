import pytest

from agent.router import LocalRouter
from tools.productivity_tools import parse_when
from tools.system_tools import safe_eval
from tests.conftest import run
from datetime import datetime


def test_create_folder_and_file(env):
    r = run(env, "create_folder", path="Desktop/Projects")
    assert r["ok"] and (env.root / "Projects").is_dir()
    r = run(env, "create_file", path="Desktop/Projects/a.txt", content="hello")
    assert r["ok"] and (env.root / "Projects/a.txt").read_text() == "hello"
    assert not run(env, "create_file", path="Desktop/Projects/a.txt", content="x")["ok"]  # no silent overwrite


def test_overwrite_confirmation(env):
    (env.root / "a.txt").write_text("old")
    env.approvals.set_handler(lambda m: False)
    assert run(env, "create_file", path="Desktop/a.txt", content="new", overwrite=True).get("declined")
    assert (env.root / "a.txt").read_text() == "old"


def test_move_copy_rename_search(env):
    (env.root / "a.pdf").write_text("x")
    (env.root / "dst").mkdir()
    assert run(env, "copy_file", source="Desktop/a.pdf", destination="Desktop/dst")["ok"]
    assert run(env, "rename_file", path="Desktop/a.pdf", new_name="b.pdf")["ok"]
    assert not run(env, "rename_file", path="Desktop/b.pdf", new_name="../x.pdf")["ok"]
    assert run(env, "move_file", source="Desktop/b.pdf", destination="Desktop/dst/moved.pdf")["ok"]
    r = run(env, "search_files", extension="pdf", path="Desktop")
    assert r["count"] == 2


def test_duplicates_and_organize(env):
    for n in ("a.txt", "b.txt"):
        (env.root / n).write_text("same content")
    (env.root / "c.png").write_bytes(b"png")
    (env.root / "Screenshot 1.png").write_bytes(b"s")
    assert run(env, "find_duplicate_files", path="Desktop")["count"] == 1
    assert "Preview" in run(env, "organize_files", path="Desktop")["message"]
    assert (env.root / "a.txt").exists()  # preview doesn't move
    assert run(env, "organize_files", path="Desktop", execute=True)["ok"]
    assert (env.root / "Documents" / "a.txt").exists() and (env.root / "Screenshots" / "Screenshot 1.png").exists()


def test_read_write_and_binary(env):
    run(env, "write_file", path="Desktop/n.txt", content="line")
    assert run(env, "read_file", path="Desktop/n.txt")["message"] == "line"
    (env.root / "bin.dat").write_bytes(b"\x00\x01\x02")
    assert not run(env, "read_file", path="Desktop/bin.dat")["ok"]


def test_calculator_is_safe():
    assert safe_eval("50*20") == 1000
    for bad in ("__import__('os').system('x')", "2**99999", "open('f')", "a+1"):
        with pytest.raises(ValueError):
            safe_eval(bad)


def test_parse_when():
    now = datetime(2026, 12, 19, 10, 0)
    assert parse_when("tomorrow at 9am", now) == datetime(2026, 12, 20, 9, 0)
    assert parse_when("in 2 hours", now) == datetime(2026, 12, 19, 12, 0)
    assert parse_when("2026-12-25 18:00", now) == datetime(2026, 12, 25, 18, 0)
    with pytest.raises(ValueError):
        parse_when("whenever", now)


def test_productivity(env):
    assert run(env, "save_reminder", text="call mum", when="in 1 hour")["ok"]
    assert "call mum" in run(env, "list_reminders")["message"]
    run(env, "create_todo", title="buy milk")
    assert run(env, "complete_todo", todo="milk")["ok"]
    run(env, "create_note", title="Idea", content="build agent")
    assert "build agent" in run(env, "search_notes", query="agent")["message"]
    assert not run(env, "save_memory", text="my password is hunter2")["ok"]  # secrets are refused
    assert run(env, "save_memory", text="I prefer short answers")["ok"]


def test_documents(env):
    r = run(env, "create_text_document", path="Desktop/notes", content="Alpha beta.\n\nSecond para.", title="Project Notes")
    assert r["ok"] and (env.root / "notes.txt").read_text().startswith("Project Notes")
    assert "LLM SUMMARY" in run(env, "summarize_document", path="Desktop/notes.txt")["message"]
    assert run(env, "edit_text_document", path="Desktop/notes.txt", find="Alpha", replace="Omega")["ok"]
    assert (env.root / "notes.txt.bak").exists()
    assert "words" in run(env, "extract_document_information", path="Desktop/notes.txt")["message"]
    assert run(env, "create_text_document", path="Desktop/d.docx", content="Hello", title="T")["ok"]
    assert "Hello" in run(env, "read_text_document", path="Desktop/d.docx")["message"]


@pytest.mark.parametrize("text,tool", [
    ("Create a folder called My Projects on my Desktop.", "create_folder"),
    ("Calculate 50 multiplied by 20", "calculate"),
    ("what is 12 + 7", "calculate"),
    ("Find all PDF files in my Downloads folder", "search_files"),
    ("Find duplicate files", "find_duplicate_files"),
    ("Tell me how much storage space is available.", "get_disk_usage"),
    ("Open my code editor", "open_application"),
    ("Organize my Downloads folder", "organize_files"),
    ("remind me to call Sam tomorrow at 9am", "save_reminder"),
    ("what time is it", "get_current_time"),
    ("show cpu usage", "get_cpu_usage"),
])
def test_router_local(text, tool):
    r = LocalRouter().route(text)
    assert r and r.calls[0][0] == tool, text


@pytest.mark.parametrize("text", [
    "Summarize this document.", "Create a professional text file containing my project notes.",
    "Organize my screenshots into folders.", "Search the web for Python tutorials.", "Create a reminder for tomorrow.",
])
def test_router_defers_to_ai(text):
    assert LocalRouter().route(text) is None


def test_router_details():
    r = LocalRouter().route("Create a folder called My Projects on my Desktop.")
    assert r.calls[0][1] == {"path": "Desktop/My Projects"}
    r = LocalRouter().route("remind me to call Sam tomorrow at 9am")
    assert r.calls[0][1] == {"text": "call Sam", "when": "tomorrow at 9am"}
