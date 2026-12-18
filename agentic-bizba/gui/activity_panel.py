"""Right-hand panel: agent activity, recent tasks and system status."""
from __future__ import annotations

import customtkinter as ctk

ICONS = {"running": "◐", "done": "✓", "error": "✗", "waiting": "?"}
COLORS = {"running": ("#b26a00", "#ffb74d"), "done": ("#1a7f37", "#56d364"), "error": ("#c62828", "#ff6b6b"), "waiting": ("#1f6aa5", "#6cb6ff")}
MAX_STEPS = 10


class ActivityPanel(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, width=290, corner_radius=0)
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self._steps: list[tuple[ctk.CTkLabel, str, str]] = []

        ctk.CTkLabel(self, text="Agent Activity", font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, padx=16, pady=(16, 4), sticky="w")
        self.indicator = ctk.CTkLabel(self, text="Idle", font=ctk.CTkFont(size=12), text_color=("gray40", "gray60"))
        self.indicator.grid(row=1, column=0, padx=16, sticky="w")
        self.bar = ctk.CTkProgressBar(self, mode="indeterminate", height=6)
        self.bar.grid(row=2, column=0, padx=16, pady=(4, 8), sticky="ew")
        self.bar.set(0)
        self.steps_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.steps_frame.grid(row=3, column=0, padx=12, sticky="ew")

        ctk.CTkLabel(self, text="Recent Tasks", font=ctk.CTkFont(size=15, weight="bold")).grid(row=4, column=0, padx=16, pady=(18, 4), sticky="w")
        self.tasks_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.tasks_frame.grid(row=5, column=0, padx=12, sticky="ew")

        ctk.CTkLabel(self, text="System Status", font=ctk.CTkFont(size=15, weight="bold")).grid(row=6, column=0, padx=16, pady=(18, 4), sticky="w")
        self.sys_labels = {}
        for i, key in enumerate(("CPU", "Memory", "Disk", "AI")):
            lbl = ctk.CTkLabel(self, text=f"{key}: …", anchor="w", font=ctk.CTkFont(size=12), justify="left", wraplength=260)
            lbl.grid(row=7 + i, column=0, padx=16, pady=1, sticky="w")
            self.sys_labels[key] = lbl

    def set_busy(self, busy: bool):
        self.indicator.configure(text="Working…" if busy else "Idle")
        if busy:
            self.bar.start()
        else:
            self.bar.stop()
            self.bar.set(0)

    def clear_steps(self):
        for lbl, _, _ in self._steps:
            lbl.destroy()
        self._steps.clear()

    def _style(self, lbl, text, state):
        lbl.configure(text=f"{ICONS.get(state, '•')} {text}", text_color=COLORS.get(state, COLORS["done"]))

    def add_step(self, text: str, state: str = "running"):
        if self._steps and self._steps[-1][2] in ("running", "waiting"):
            lbl, t, _ = self._steps[-1]
            self._style(lbl, t, "done")
            self._steps[-1] = (lbl, t, "done")
        lbl = ctk.CTkLabel(self.steps_frame, text="", anchor="w", justify="left", wraplength=250, font=ctk.CTkFont(size=12))
        lbl.pack(anchor="w", fill="x", padx=4, pady=1)
        self._style(lbl, text, state)
        self._steps.append((lbl, text, state))
        if len(self._steps) > MAX_STEPS:
            self._steps.pop(0)[0].destroy()

    def set_recent(self, tasks: list[dict]):
        for w in self.tasks_frame.winfo_children():
            w.destroy()
        if not tasks:
            ctk.CTkLabel(self.tasks_frame, text="No tasks yet", text_color=("gray40", "gray60"), font=ctk.CTkFont(size=12)).pack(anchor="w", padx=4)
        for t in tasks[:6]:
            icon = {"completed": "✓", "failed": "✗", "error": "✗", "cancelled": "–", "stopped": "■"}.get(t["status"], "•")
            req = t["request"] if len(t["request"]) <= 32 else t["request"][:31] + "…"
            ctk.CTkLabel(self.tasks_frame, text=f"{icon} {req}", anchor="w", font=ctk.CTkFont(size=12)).pack(anchor="w", fill="x", padx=4, pady=1)

    def set_system(self, cpu: float, mem: float, disk_free: str, ai: str):
        self.sys_labels["CPU"].configure(text=f"CPU: {cpu:.0f}%")
        self.sys_labels["Memory"].configure(text=f"Memory: {mem:.0f}% used")
        self.sys_labels["Disk"].configure(text=f"Disk: {disk_free} free")
        self.sys_labels["AI"].configure(text=f"AI: {ai}")
