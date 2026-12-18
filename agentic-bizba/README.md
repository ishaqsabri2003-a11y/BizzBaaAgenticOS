# ◆ BizBaa OS

**Your Computer. Your Commands. Your AI Agent.**

A local-first, token-efficient AI desktop agent. Tell it what you want in plain language; it picks a tool, asks before anything risky, runs it, verifies the result and reports back.

Python 3.12+ · CustomTkinter · Groq · SQLite

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Add your Groq key in **Settings** (stored in the OS keyring when available) or copy `.env.example` to `.env` and set `GROQ_API_KEY`. Without a key, all local commands still work.

> Linux: CustomTkinter needs Tk (`sudo apt install python3-tk`).

## Try it

| Say | Handled by |
|---|---|
| "Create a folder called Projects on my Desktop" | local router (0 tokens) |
| "Calculate 50 multiplied by 20" | local router |
| "Find all PDF files in my Downloads folder" | local router |
| "How much storage space is available?" | local router |
| "Remind me to call Sam tomorrow at 9am" | local router |
| "Organize my Downloads folder" | local router + approval dialog |
| "Find my Python project, read its README and summarize it" | Groq agent, multi-step |
| "Create a professional text file containing my project notes" | Groq agent |

Right-click any message to copy it.

## How it works

```
User input → Local Task Router ─ simple ─→ Python tool ─┐
                    └─ complex ─→ Groq agent → tool calls ┤
                                  validate → permission/approval → execute → verify → reply
```

* **Two-stage design** – `agent/router.py` handles deterministic requests with regexes; Groq is used only for ambiguous, language-heavy or multi-step work.
* **Token savers** – short system prompt, compact tool schemas, only the tool *categories* relevant to the request are sent, bounded history (clipped per message and by a token budget), bounded agent loop, no extra model call after simple action tools, documents condensed before summarising (and summarised locally if Groq is unavailable).
* **Safety** – only registered tools can run; arguments are validated; every path is resolved and must sit inside an allowed folder (no `..`, symlink escapes blocked); no shell access; app launching is allowlisted; deletes go to a recoverable trash (`~/.bizbaaos/trash`); deleting, overwriting, editing, folder moves, bulk organizing and opening links need approval; the approval dialog denies by default. API keys never reach the log file.
* **Honest verification** – tools check their own result (file exists, size matches, source gone after a move) and failures are reported as failures.
* **Privacy** – the activity panel shows concise actions only, never model reasoning. Memory refuses passwords, keys and card/ID numbers, and you can view, edit and delete everything under Settings → Saved memories.

## Project layout

```
main.py  bootstrap.py  requirements.txt  .env.example
gui/        dashboard, chat_view, sidebar, activity_panel, settings_view, confirmation_dialog
agent/      agent, planner, router, tool_registry, context_manager, prompt_manager
ai/         groq_client, token_manager, response_handler
tools/      file_tools, system_tools, productivity_tools, document_tools, web_tools
security/   path_validator, permission_manager, approval_manager
memory/     memory_manager, conversation_store
database/   database.py, schema.sql
config/     settings.py
tests/      test_agent, test_tools, test_security
```

User data lives in `~/.bizbaaos/` (override with `BIZBAAOS_HOME`): `bizbaaos.db`, `settings.json`, `bizbaaos.log`, `trash/`.

## Adding a tool

```python
@reg.tool("word_count", "Count words in a text file.", {"path": P(desc="File path")}, "documents", final=True)
def word_count(path):
    p = v.resolve(path, must_exist=True)          # always validate paths
    return ok(f"{len(p.read_text().split())} words")
```

Use `confirm=lambda args: ("delete"|"overwrite"|"bulk"|"external", "message")` for anything sensitive. Set `final=True` only for action tools whose result can be shown directly.

## Settings notes

* Web tools (`web_search`, `open_url`, `extract_webpage_text`, `summarize_webpage`) are **off by default**; enable them under Tool permissions.
* To allow extra apps, add `"custom_apps": {"obsidian": "C:/Path/Obsidian.exe"}` to `settings.json`.
* Default Groq free-tier model: `openai/gpt-oss-20b`. The app migrates retired Llama model selections to this model; change it under Settings if you prefer another active model.

## Tests & packaging

```bash
pytest
pyinstaller --noconfirm --windowed --name BizBaaOS --collect-all customtkinter \
  --add-data "database/schema.sql;database" main.py     # use ':' instead of ';' on macOS/Linux
```

## Status

All MVP items are implemented: GUI, Groq integration, local router, file/system/productivity/document tools, structured tool calling, confirmations, conversation history, memory, task history, reminders and to-dos. The backend is covered by 41 pytest tests (run against a scripted fake LLM, no network). The GUI has not been exercised on a real display yet, so expect to polish layout details on first run.
