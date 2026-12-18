"""Scrollable chat with message bubbles, tool status lines and errors."""
from __future__ import annotations

import customtkinter as ctk

STATUS_COLORS = {"info": ("gray40", "gray60"), "ok": ("#1a7f37", "#56d364"), "error": ("#c62828", "#ff6b6b")}


class ChatView(ctk.CTkScrollableFrame):
    def __init__(self, master, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self.grid_columnconfigure(0, weight=1)
        self._labels: list[ctk.CTkLabel] = []
        self._row, self._wrap = 0, 560
        self._parent_canvas.bind("<Configure>", self._on_resize, add="+")

    def _on_resize(self, event):
        self._wrap = max(260, event.width - 150)
        for lbl in self._labels:
            lbl.configure(wraplength=self._wrap)

    def _place(self, widget, **grid):
        widget.grid(row=self._row, column=0, sticky="ew", **grid)
        self._row += 1

    def _scroll_bottom(self):
        self.update_idletasks()
        self._parent_canvas.yview_moveto(1.0)

    def _copy(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)

    def add_message(self, role: str, text: str):
        user = role == "user"
        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.grid_columnconfigure(0, weight=1)
        bubble = ctk.CTkFrame(outer, corner_radius=14, fg_color=("#2b6cb0", "#1f6aa5") if user else ("gray88", "gray20"))
        bubble.grid(row=0, column=0, sticky="e" if user else "w", padx=(60, 8) if user else (8, 60))
        ctk.CTkLabel(bubble, text="You" if user else "BizBaa OS", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=("gray90", "gray80") if user else ("gray35", "gray65")).pack(anchor="w", padx=12, pady=(8, 0))
        lbl = ctk.CTkLabel(bubble, text=text, justify="left", anchor="w", wraplength=self._wrap, font=ctk.CTkFont(size=14),
                           text_color="white" if user else ("gray10", "gray92"))
        lbl.pack(anchor="w", padx=12, pady=(2, 10))
        for w in (bubble, lbl):
            w.bind("<Button-3>", lambda _e, t=text: self._copy(t))  # right-click copies
            w.bind("<Button-2>", lambda _e, t=text: self._copy(t))  # macOS right-click
        self._labels.append(lbl)
        self._place(outer, pady=4)
        self._scroll_bottom()

    def add_status(self, text: str, kind: str = "info"):
        lbl = ctk.CTkLabel(self, text=text, justify="left", anchor="w", wraplength=self._wrap,
                           font=ctk.CTkFont(size=12), text_color=STATUS_COLORS.get(kind, STATUS_COLORS["info"]))
        self._labels.append(lbl)
        self._place(lbl, padx=24, pady=1)
        self._scroll_bottom()

    def add_error(self, text: str):
        self.add_status("✗ " + text, "error")

    def clear(self):
        for w in self.winfo_children():
            w.destroy()
        self._labels.clear()
        self._row = 0
