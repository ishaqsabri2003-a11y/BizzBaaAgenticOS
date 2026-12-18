"""Left sidebar: new chat, conversations, task history, assistants and settings."""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

FILE_PROMPTS = ["Create a folder called Projects on my Desktop", "Find all PDF files in my Downloads folder", "Find duplicate files",
                "Organize my Downloads folder", "List files in my Documents", "Create a professional text file containing my project notes"]
SYSTEM_PROMPTS = ["How much storage space is available?", "Show CPU usage", "Show memory usage", "What's the battery status?",
                  "Show running processes", "Open calculator", "Remind me to take a break in 1 hour"]


class Sidebar(ctk.CTkFrame):
    def __init__(self, master, on_new_chat, on_select, on_delete, on_task_history, on_quick, on_settings):
        super().__init__(master, width=240, corner_radius=0)
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._on_select, self._on_delete, self._on_quick = on_select, on_delete, on_quick
        ctk.CTkLabel(self, text="◆ BizBaa OS", font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, padx=16, pady=(18, 2), sticky="w")
        ctk.CTkLabel(self, text="Your Computer. Your Commands.\nYour AI Agent.", justify="left", font=ctk.CTkFont(size=11),
                     text_color=("gray40", "gray60")).grid(row=1, column=0, padx=16, pady=(0, 12), sticky="w")
        ctk.CTkButton(self, text="＋  New Chat", command=on_new_chat, height=36).grid(row=2, column=0, padx=12, pady=(0, 10), sticky="ew")
        self.list = ctk.CTkScrollableFrame(self, label_text="Recent Conversations", fg_color="transparent")
        self.list.grid(row=3, column=0, padx=6, sticky="nsew")
        self.list.grid_columnconfigure(0, weight=1)
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.grid(row=4, column=0, padx=12, pady=12, sticky="ew")
        nav.grid_columnconfigure(0, weight=1)
        self.file_btn = self._nav(nav, 1, "📁  File Assistant", lambda: self._menu(self.file_btn, FILE_PROMPTS))
        self.sys_btn = self._nav(nav, 2, "🖥  System Assistant", lambda: self._menu(self.sys_btn, SYSTEM_PROMPTS))
        self._nav(nav, 0, "🕘  Task History", on_task_history)
        self._nav(nav, 3, "⚙  Settings", on_settings)

    def _nav(self, parent, row, text, cmd):
        b = ctk.CTkButton(parent, text=text, anchor="w", command=cmd, fg_color="transparent", text_color=("gray10", "gray90"),
                          hover_color=("gray80", "gray28"), height=32)
        b.grid(row=row, column=0, sticky="ew", pady=1)
        return b

    def _menu(self, button, prompts):
        menu = tk.Menu(self, tearoff=0)
        for p in prompts:
            menu.add_command(label=p, command=lambda t=p: self._on_quick(t))
        try:
            menu.tk_popup(button.winfo_rootx() + button.winfo_width(), button.winfo_rooty())
        finally:
            menu.grab_release()

    def refresh(self, conversations: list[dict], active_id: int | None):
        for w in self.list.winfo_children():
            w.destroy()
        for i, c in enumerate(conversations):
            row = ctk.CTkFrame(self.list, fg_color="transparent")
            row.grid(row=i, column=0, sticky="ew")
            row.grid_columnconfigure(0, weight=1)
            active = c["id"] == active_id
            title = c["title"] if len(c["title"]) <= 24 else c["title"][:23] + "…"
            ctk.CTkButton(row, text=title, anchor="w", height=30, command=lambda cid=c["id"]: self._on_select(cid),
                          fg_color=("gray78", "gray30") if active else "transparent", text_color=("gray10", "gray90"),
                          hover_color=("gray80", "gray28")).grid(row=0, column=0, sticky="ew")
            ctk.CTkButton(row, text="✕", width=26, height=30, fg_color="transparent", text_color=("gray40", "gray60"),
                          hover_color=("gray75", "gray35"), command=lambda cid=c["id"]: self._on_delete(cid)).grid(row=0, column=1)
