"""Settings: API key, model, limits, folders, confirmations, theme, tool permissions and memory."""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from config.settings import GROQ_MODELS


def _int(text: str, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(text)))
    except ValueError:
        return default


class SettingsView(ctk.CTkScrollableFrame):
    def __init__(self, master, settings, registry, memory, on_save, on_close):
        super().__init__(master, fg_color="transparent")
        self.s, self.registry, self.memory, self.on_save, self.on_close = settings, registry, memory, on_save, on_close
        self.grid_columnconfigure(0, weight=1)
        self._row = 0
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=self._next(), column=0, sticky="ew", pady=(8, 0))
        ctk.CTkLabel(top, text="Settings", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=8)
        ctk.CTkButton(top, text="Save", width=90, command=self._save).pack(side="right", padx=4)
        ctk.CTkButton(top, text="Back", width=90, fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"), command=on_close).pack(side="right", padx=4)

        f = self._section("Groq AI")
        self.key_entry = ctk.CTkEntry(f, show="•", placeholder_text="Paste a new key (leave blank to keep the current one)")
        self.key_entry.pack(fill="x", padx=12, pady=(10, 2))
        self.key_status = ctk.CTkLabel(f, text="", text_color=("gray40", "gray60"), font=ctk.CTkFont(size=12))
        self.key_status.pack(anchor="w", padx=14)
        self.model = ctk.CTkComboBox(f, values=GROQ_MODELS)
        self.model.set(settings.groq_model)
        self._labeled(f, "Model", self.model)
        self.max_tokens = self._entry(f, "Max output tokens", settings.max_output_tokens)
        self.max_history = self._entry(f, "Messages of history sent to the model", settings.max_history)
        self.max_iter = self._entry(f, "Max agent steps per request", settings.max_iterations)
        self.skip_followup = ctk.CTkSwitch(f, text="Skip the extra model call after simple actions (saves tokens)")
        self.skip_followup.pack(anchor="w", padx=12, pady=(6, 10))
        self.skip_followup.select() if settings.skip_followup_call else self.skip_followup.deselect()

        f = self._section("Allowed folders (one per line)")
        self.dirs = ctk.CTkTextbox(f, height=110)
        self.dirs.pack(fill="x", padx=12, pady=(10, 4))
        self.dirs.insert("1.0", "\n".join(settings.allowed_dirs))
        ctk.CTkButton(f, text="Add folder…", width=120, command=self._add_dir).pack(anchor="w", padx=12, pady=(0, 10))

        f = self._section("Confirmations")
        self.confirm_overwrite = self._switch(f, "Ask before overwriting or editing files", settings.confirm_overwrite)
        self.confirm_bulk = self._switch(f, "Ask before moving folders or organizing many files", settings.confirm_bulk_moves)
        ctk.CTkLabel(f, text="Deleting files and opening links always require approval.", text_color=("gray40", "gray60"),
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14, pady=(0, 10))

        f = self._section("Appearance & startup")
        self.theme = ctk.CTkOptionMenu(f, values=["dark", "light", "system"])
        self.theme.set(settings.theme)
        self._labeled(f, "Theme", self.theme)
        self.startup = ctk.CTkOptionMenu(f, values=["new_chat", "resume_last"])
        self.startup.set(settings.startup)
        self._labeled(f, "On startup", self.startup)

        f = self._section("Tool permissions")
        self.tool_vars: dict[str, ctk.CTkSwitch] = {}
        for cat, tools in sorted(registry.categories().items()):
            ctk.CTkLabel(f, text=cat.title(), font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
            for t in tools:
                sw = ctk.CTkSwitch(f, text=t.name)
                sw.pack(anchor="w", padx=24, pady=1)
                sw.select() if settings.is_tool_enabled(t.name) else sw.deselect()
                self.tool_vars[t.name] = sw
        ctk.CTkLabel(f, text="Web tools are off by default.", text_color=("gray40", "gray60"), font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14, pady=(6, 10))

        self.mem_frame = self._section("Saved memories")
        self._refresh_memories()
        self.refresh_key_status()

    # layout helpers
    def _next(self) -> int:
        self._row += 1
        return self._row

    def _section(self, title: str) -> ctk.CTkFrame:
        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=15, weight="bold")).grid(row=self._next(), column=0, sticky="w", padx=8, pady=(16, 4))
        f = ctk.CTkFrame(self)
        f.grid(row=self._next(), column=0, sticky="ew", padx=4)
        return f

    def _labeled(self, parent, label, widget):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(row, text=label, width=260, anchor="w").pack(side="left")
        widget.pack(in_=row, side="left", fill="x", expand=True)

    def _entry(self, parent, label, value):
        e = ctk.CTkEntry(parent)
        e.insert(0, str(value))
        self._labeled(parent, label, e)
        return e

    def _switch(self, parent, text, value):
        sw = ctk.CTkSwitch(parent, text=text)
        sw.pack(anchor="w", padx=12, pady=6)
        sw.select() if value else sw.deselect()
        return sw

    def refresh_key_status(self):
        self.key_status.configure(text="✓ An API key is configured." if self.s.api_key else "No API key yet - AI features are off, local commands still work.")

    def _add_dir(self):
        d = filedialog.askdirectory(parent=self.winfo_toplevel())
        if d:
            current = self.dirs.get("1.0", "end").rstrip("\n")
            self.dirs.delete("1.0", "end")
            self.dirs.insert("1.0", (current + "\n" if current else "") + d)

    # memory editor
    def _refresh_memories(self):
        for w in self.mem_frame.winfo_children():
            w.destroy()
        mems = self.memory.list()
        if not mems:
            ctk.CTkLabel(self.mem_frame, text="Nothing saved yet. Try: “Remember that I prefer short answers.”", text_color=("gray40", "gray60")).pack(anchor="w", padx=12, pady=10)
        for m in mems:
            row = ctk.CTkFrame(self.mem_frame, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=3)
            entry = ctk.CTkEntry(row)
            entry.insert(0, m["value"])
            entry.pack(side="left", fill="x", expand=True, padx=(4, 6))
            ctk.CTkButton(row, text="Save", width=60, command=lambda i=m["id"], e=entry: self._update_mem(i, e)).pack(side="left", padx=2)
            ctk.CTkButton(row, text="Delete", width=64, fg_color="#a33", hover_color="#822", command=lambda i=m["id"]: self._delete_mem(i)).pack(side="left", padx=2)

    def _update_mem(self, mid, entry):
        try:
            self.memory.update(mid, entry.get())
        except ValueError as e:
            entry.delete(0, "end")
            entry.insert(0, str(e))

    def _delete_mem(self, mid):
        self.memory.delete(mid)
        self._refresh_memories()

    def _save(self):
        s = self.s
        s.groq_model = self.model.get().strip() or s.groq_model
        s.max_output_tokens = _int(self.max_tokens.get(), s.max_output_tokens, 64, 4096)
        s.max_history = _int(self.max_history.get(), s.max_history, 0, 30)
        s.max_iterations = _int(self.max_iter.get(), s.max_iterations, 1, 10)
        s.skip_followup_call = bool(self.skip_followup.get())
        s.allowed_dirs = [l.strip() for l in self.dirs.get("1.0", "end").splitlines() if l.strip()]
        s.confirm_overwrite, s.confirm_bulk_moves = bool(self.confirm_overwrite.get()), bool(self.confirm_bulk.get())
        s.theme, s.startup = self.theme.get(), self.startup.get()
        s.tool_permissions = {n: bool(sw.get()) for n, sw in self.tool_vars.items()}
        new_key = self.key_entry.get().strip()
        self.key_entry.delete(0, "end")
        self.on_save(new_key)
        self.refresh_key_status()
