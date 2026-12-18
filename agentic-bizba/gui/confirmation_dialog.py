"""Modal approval dialog for sensitive actions."""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk


class ConfirmationDialog(ctk.CTkToplevel):
    def __init__(self, master, message: str, title: str = "Approval needed"):
        super().__init__(master)
        self.title(title)
        self.geometry("480x300")
        self.resizable(False, False)
        self.result = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(self, text="⚠  BizBaa OS needs your approval", font=ctk.CTkFont(size=16, weight="bold")).grid(
            row=0, column=0, padx=20, pady=(18, 6), sticky="w")
        box = ctk.CTkTextbox(self, wrap="word", height=150)
        box.grid(row=1, column=0, padx=20, pady=6, sticky="nsew")
        box.insert("1.0", message)
        box.configure(state="disabled")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=2, column=0, padx=20, pady=(6, 16), sticky="e")
        ctk.CTkButton(row, text="Cancel", width=100, fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"),
                      command=self._cancel).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Approve", width=100, command=self._approve).pack(side="left", padx=6)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _e: self._cancel())
        self.transient(master)
        self.after(120, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def _approve(self):
        self.result = True
        self.destroy()

    def _cancel(self):
        self.result = False
        self.destroy()

    @classmethod
    def ask(cls, master, message: str) -> bool:
        dlg = cls(master, message)
        master.wait_window(dlg)
        return dlg.result
