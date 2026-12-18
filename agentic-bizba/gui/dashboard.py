"""Main window. The agent runs in a worker thread; all UI updates flow through a queue."""
from __future__ import annotations

import queue
import threading
from datetime import datetime
from pathlib import Path

import customtkinter as ctk
import psutil

from gui.activity_panel import ActivityPanel
from gui.chat_view import ChatView
from gui.confirmation_dialog import ConfirmationDialog
from gui.settings_view import SettingsView
from gui.sidebar import Sidebar

WELCOME = ("Welcome to BizBaa OS. Tell me what you'd like done - for example:\n"
           "• “Create a folder called Projects on my Desktop”\n• “Find all PDF files in my Downloads folder”\n"
           "• “How much storage space is available?”\n• “Remind me to stretch in 1 hour”")


class Dashboard(ctk.CTk):
    def __init__(self, services):
        super().__init__()
        self.sv, self.settings = services, services.settings
        ctk.set_appearance_mode(self.settings.theme)
        ctk.set_default_color_theme("blue")
        self.title("BizBaa OS")
        self.geometry("1300x800")
        self.minsize(980, 620)
        self.events: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.busy = False
        self.conversation_id: int | None = None
        self.settings_view: SettingsView | None = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sidebar = Sidebar(self, self.new_chat, self.load_conversation, self.delete_conversation,
                               self.show_task_history, self.set_input, self.show_settings)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.main = ctk.CTkFrame(self, fg_color="transparent")
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)
        self.activity = ActivityPanel(self)
        self.activity.grid(row=0, column=2, sticky="nsew")

        header = ctk.CTkFrame(self.main, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 0))
        ctk.CTkLabel(header, text="What should I get done for you?", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left")
        ctk.CTkButton(header, text="Settings", width=80, fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"), command=self.show_settings).pack(side="right", padx=(6, 0))
        ctk.CTkButton(header, text="Clear", width=70, fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"), command=self.clear_conversation).pack(side="right")

        self.chat = ChatView(self.main)
        self.chat.grid(row=1, column=0, sticky="nsew", padx=10, pady=8)

        self.input_frame = ctk.CTkFrame(self.main, fg_color="transparent")
        self.input_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.input_frame.grid_columnconfigure(0, weight=1)
        self.input = ctk.CTkTextbox(self.input_frame, height=64, wrap="word", border_width=1)
        self.input.grid(row=0, column=0, sticky="ew")
        self.input.bind("<Return>", self._on_enter)
        btns = ctk.CTkFrame(self.input_frame, fg_color="transparent")
        btns.grid(row=0, column=1, padx=(8, 0))
        self.send_btn = ctk.CTkButton(btns, text="Send", width=84, command=self.send)
        self.send_btn.pack(pady=(0, 4))
        self.stop_btn = ctk.CTkButton(btns, text="■ Stop", width=84, fg_color="#a33", hover_color="#822", state="disabled", command=self.stop)
        self.stop_btn.pack()

        self.sv.agent.set_emitter(lambda kind, **kw: self.events.put((kind, kw)))
        self.sv.approvals.set_handler(self._request_approval)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._start_conversation()
        self.refresh_sidebar()
        self.activity.set_recent(self.sv.store.recent_tasks())
        self.after(80, self._poll)
        self.after(500, self._tick_system)
        self.after(5000, self._check_reminders)
        self.input.focus_set()

    # ---- conversations ---------------------------------------------------
    def _start_conversation(self):
        if self.settings.startup == "resume_last" and (last := self.sv.store.latest_conversation()):
            self.load_conversation(last)
        else:
            self.new_chat()

    def _welcome(self):
        text = WELCOME
        if not self.sv.llm.available:
            text += "\n\nNo Groq API key yet - open Settings to add one. Local commands work without it."
        self.chat.add_message("assistant", text)

    def new_chat(self):
        if self.busy:
            return
        self.close_settings()
        self.conversation_id = None
        self.chat.clear()
        self._welcome()
        self.refresh_sidebar()

    def load_conversation(self, cid: int):
        if self.busy:
            return
        self.close_settings()
        self.conversation_id = cid
        self.chat.clear()
        msgs = self.sv.store.messages(cid)
        if not msgs:
            self._welcome()
        for m in msgs:
            self.chat.add_message(m["role"], m["content"])
        self.refresh_sidebar()

    def delete_conversation(self, cid: int):
        if self.busy:
            return
        self.sv.store.delete_conversation(cid)
        if cid == self.conversation_id:
            self.new_chat()
        else:
            self.refresh_sidebar()

    def clear_conversation(self):
        if self.busy or self.conversation_id is None:
            return
        self.sv.store.clear_conversation(self.conversation_id)
        self.chat.clear()
        self._welcome()
        self.refresh_sidebar()

    def refresh_sidebar(self):
        self.sidebar.refresh(self.sv.store.list_conversations(), self.conversation_id)

    def show_task_history(self):
        top = ctk.CTkToplevel(self)
        top.title("Task History")
        top.geometry("720x460")
        top.transient(self)
        box = ctk.CTkTextbox(top, wrap="word")
        box.pack(fill="both", expand=True, padx=12, pady=12)
        tasks = self.sv.db.query("SELECT created_at,status,route,request FROM tasks ORDER BY id DESC LIMIT 100")
        box.insert("1.0", "\n".join(f"{t['created_at'][:16]}  [{t['status']}/{t['route'] or '-'}]  {t['request']}" for t in tasks) or "No tasks yet.")
        box.configure(state="disabled")

    # ---- input / sending --------------------------------------------------
    def set_input(self, text: str):
        self.close_settings()
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.input.focus_set()

    def _on_enter(self, event):
        if event.state & 0x1:  # Shift+Enter inserts a newline
            return None
        self.send()
        return "break"

    def send(self):
        text = self.input.get("1.0", "end").strip()
        if not text or self.busy:
            return
        self.close_settings()
        if self.conversation_id is None:
            self.conversation_id = self.sv.store.new_conversation()
        self.input.delete("1.0", "end")
        self.chat.add_message("user", text)
        self.activity.clear_steps()
        self._set_busy(True)
        self.stop_event.clear()
        threading.Thread(target=self._worker, args=(text, self.conversation_id), daemon=True).start()

    def _worker(self, text: str, cid: int):
        try:
            self.sv.agent.handle(text, cid, self.stop_event)
        except Exception as e:  # handle() already catches most things
            self.events.put(("error", {"text": str(e)}))
        finally:
            self.events.put(("done", {}))

    def stop(self):
        self.stop_event.set()
        self.activity.add_step("Stopping…", "waiting")

    def _set_busy(self, busy: bool):
        self.busy = busy
        self.activity.set_busy(busy)
        self.send_btn.configure(state="disabled" if busy else "normal")
        self.stop_btn.configure(state="normal" if busy else "disabled")

    def _request_approval(self, message: str) -> bool:
        """Called from the worker thread; blocks until the user answers on the UI thread."""
        holder = {"event": threading.Event(), "result": False}
        self.events.put(("confirm", {"message": message, "holder": holder}))
        while not holder["event"].wait(0.2):
            if self.stop_event.is_set():
                return False
        return holder["result"]

    # ---- event pump ---------------------------------------------------------
    def _poll(self):
        try:
            while True:
                kind, kw = self.events.get_nowait()
                if kind == "step":
                    self.activity.add_step(kw["text"], kw.get("state", "running"))
                elif kind == "tool_start":
                    self.chat.add_status("▸ " + kw["text"])
                elif kind == "tool_end":
                    self.chat.add_status(("✓ " if kw["ok"] else "✗ ") + kw["text"], "ok" if kw["ok"] else "error")
                elif kind == "assistant":
                    self.chat.add_message("assistant", kw["text"])
                elif kind == "error":
                    self.chat.add_error(kw["text"])
                elif kind == "confirm":
                    kw["holder"]["result"] = ConfirmationDialog.ask(self, kw["message"])
                    kw["holder"]["event"].set()
                elif kind == "done":
                    self._set_busy(False)
                    self.refresh_sidebar()
                    self.activity.set_recent(self.sv.store.recent_tasks())
        except queue.Empty:
            pass
        self.after(80, self._poll)

    # ---- periodic jobs --------------------------------------------------------
    def _tick_system(self):
        try:
            disk = psutil.disk_usage(str(Path.home()))
            free = f"{disk.free / 1024 ** 3:.0f} GB"
            ai = f"Groq ({self.settings.groq_model})" if self.sv.llm.available else "local only (no API key)"
            self.activity.set_system(psutil.cpu_percent(None), psutil.virtual_memory().percent, free, ai)
        except Exception:
            pass
        self.after(3000, self._tick_system)

    def _check_reminders(self):
        try:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            for r in self.sv.db.query("SELECT id,text FROM reminders WHERE done=0 AND notified=0 AND due_at<=?", (now,)):
                self.sv.db.execute("UPDATE reminders SET notified=1 WHERE id=?", (r["id"],))
                self.chat.add_message("assistant", f"⏰ Reminder: {r['text']}")
                self.bell()
        except Exception:
            pass
        self.after(15000, self._check_reminders)

    # ---- settings ---------------------------------------------------------------
    def show_settings(self):
        if self.settings_view is not None:
            return
        self.chat.grid_remove()
        self.input_frame.grid_remove()
        self.settings_view = SettingsView(self.main, self.settings, self.sv.registry, self.sv.memory, self._save_settings, self.close_settings)
        self.settings_view.grid(row=1, column=0, rowspan=2, sticky="nsew", padx=10, pady=8)

    def close_settings(self):
        if self.settings_view is None:
            return
        self.settings_view.destroy()
        self.settings_view = None
        self.chat.grid()
        self.input_frame.grid()

    def _save_settings(self, new_key: str):
        self.settings.save()
        if new_key:
            self.settings.set_api_key(new_key)
        self.sv.llm.refresh()
        ctk.set_appearance_mode(self.settings.theme)

    def _on_close(self):
        self.stop_event.set()
        try:
            self.sv.db.close()
        except Exception:
            pass
        self.destroy()
