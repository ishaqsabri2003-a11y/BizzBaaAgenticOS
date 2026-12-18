"""
Mini OS Desktop Simulator
-------------------------
Semester project: a tiny desktop environment built with Tkinter.

Features
  * Desktop with icons, draggable/minimizable windows, taskbar, start menu, clock
  * Calculator
  * Notepad (new / open / save)
  * File Explorer (sandboxed to ~/MiniOS_Drive)
  * Task Manager (lists running apps as processes, End Task, optional real stats via psutil)

Run:  python mini_os.py
Optional:  pip install psutil   (shows real CPU / RAM usage in Task Manager)
"""

import os
import re
import time
import random
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

try:
    import psutil
except ImportError:
    psutil = None

ROOT_DIR = os.path.join(os.path.expanduser("~"), "MiniOS_Drive")
BG = "#1e3a5f"
TASKBAR_BG = "#111827"
TITLE_BG = "#374151"
TITLE_ACTIVE = "#2563eb"


# --------------------------------------------------------------------------
# Window manager: a draggable window that lives inside the desktop frame
# --------------------------------------------------------------------------
class Window(tk.Frame):
    def __init__(self, system, title, width, height, pid):
        super().__init__(system.desktop, bd=2, relief="raised", bg="#2b2b2b")
        self.system = system
        self.title_text = title
        self.pid = pid
        self.minimized = False
        self._drag = (0, 0)

        offset = 30 * (len(system.windows) % 8)
        self.place(x=120 + offset, y=40 + offset, width=width, height=height)

        self.titlebar = tk.Frame(self, bg=TITLE_BG, height=26)
        self.titlebar.pack(fill="x")
        self.title_label = tk.Label(self.titlebar, text=title, bg=TITLE_BG,
                                    fg="white", font=("Segoe UI", 10, "bold"))
        self.title_label.pack(side="left", padx=8)

        tk.Button(self.titlebar, text="✕", bg="#b91c1c", fg="white", bd=0, width=3,
                  command=self.close).pack(side="right")
        tk.Button(self.titlebar, text="—", bg=TITLE_BG, fg="white", bd=0, width=3,
                  command=self.minimize).pack(side="right")

        for w in (self.titlebar, self.title_label):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)

        self.body = tk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.bind("<ButtonPress-1>", lambda e: self.focus_window(), add="+")
        self.body.bind("<ButtonPress-1>", lambda e: self.focus_window(), add="+")

    def _start_drag(self, event):
        self.focus_window()
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _do_drag(self, event):
        x = event.x_root - self._drag[0]
        y = max(0, event.y_root - self._drag[1])
        self.place(x=x, y=y)

    def focus_window(self):
        self.lift()
        self.system.set_active(self)

    def minimize(self):
        self.minimized = True
        self.place_forget()
        self.system.set_active(None)

    def restore(self):
        self.minimized = False
        self.place(x=self.winfo_x() or 120, y=self.winfo_y() or 40)
        self.focus_window()

    def close(self):
        self.system.end_process(self.pid)


# --------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------
class Calculator:
    ALLOWED = re.compile(r"^[0-9+\-*/.()% ]+$")

    def __init__(self, win, system, **kw):
        self.expr = tk.StringVar()
        entry = tk.Entry(win.body, textvariable=self.expr, font=("Consolas", 18),
                         justify="right", bd=4)
        entry.pack(fill="x", padx=6, pady=6)
        grid = tk.Frame(win.body)
        grid.pack(fill="both", expand=True, padx=6, pady=6)
        keys = [["7", "8", "9", "/"], ["4", "5", "6", "*"],
                ["1", "2", "3", "-"], ["0", ".", "=", "+"],
                ["(", ")", "%", "C"]]
        for r, row in enumerate(keys):
            grid.rowconfigure(r, weight=1)
            for c, k in enumerate(row):
                grid.columnconfigure(c, weight=1)
                tk.Button(grid, text=k, font=("Segoe UI", 14),
                          command=lambda k=k: self.press(k)).grid(
                    row=r, column=c, sticky="nsew", padx=2, pady=2)

    def press(self, key):
        if key == "C":
            self.expr.set("")
        elif key == "=":
            text = self.expr.get()
            if not self.ALLOWED.match(text):
                self.expr.set("Error")
                return
            try:
                result = eval(text.replace("%", "/100"), {"__builtins__": {}}, {})
                self.expr.set(str(round(result, 10)))
            except Exception:
                self.expr.set("Error")
        else:
            if self.expr.get() == "Error":
                self.expr.set("")
            self.expr.set(self.expr.get() + key)


class Notepad:
    def __init__(self, win, system, path=None, **kw):
        self.win = win
        self.path = None
        menu = tk.Menu(win.body)
        # menubar inside a frame-based window: use a simple button toolbar
        bar = tk.Frame(win.body, bg="#e5e7eb")
        bar.pack(fill="x")
        for label, cmd in (("New", self.new), ("Open", self.open),
                           ("Save", self.save), ("Save As", self.save_as)):
            tk.Button(bar, text=label, bd=0, bg="#e5e7eb", command=cmd).pack(side="left", padx=2)
        self.text = tk.Text(win.body, wrap="word", undo=True, font=("Consolas", 11))
        scroll = tk.Scrollbar(win.body, command=self.text.yview)
        self.text.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)
        self.status = tk.Label(win.body, text="Untitled", anchor="w", bg="#e5e7eb")
        self.status.pack(fill="x", side="bottom")
        self.text.bind("<KeyRelease>", self.update_status)
        if path:
            self.load(path)

    def update_status(self, _=None):
        line, col = self.text.index("insert").split(".")
        name = os.path.basename(self.path) if self.path else "Untitled"
        self.status.config(text=f"{name}   Ln {line}, Col {int(col) + 1}")

    def load(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.text.delete("1.0", "end")
                self.text.insert("1.0", f.read())
            self.path = path
            self.win.title_label.config(text=f"Notepad - {os.path.basename(path)}")
            self.update_status()
        except Exception as e:
            messagebox.showerror("Notepad", f"Cannot open file:\n{e}")

    def new(self):
        self.text.delete("1.0", "end")
        self.path = None
        self.win.title_label.config(text="Notepad")
        self.update_status()

    def open(self):
        p = filedialog.askopenfilename(initialdir=ROOT_DIR)
        if p:
            self.load(p)

    def save(self):
        if not self.path:
            return self.save_as()
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(self.text.get("1.0", "end-1c"))
        self.update_status()

    def save_as(self):
        p = filedialog.asksaveasfilename(initialdir=ROOT_DIR, defaultextension=".txt")
        if p:
            self.path = p
            self.save()
            self.win.title_label.config(text=f"Notepad - {os.path.basename(p)}")


class FileExplorer:
    def __init__(self, win, system, **kw):
        self.system = system
        self.cwd = ROOT_DIR
        top = tk.Frame(win.body)
        top.pack(fill="x")
        tk.Button(top, text="⬆ Up", command=self.go_up).pack(side="left")
        tk.Button(top, text="New Folder", command=self.new_folder).pack(side="left")
        tk.Button(top, text="New File", command=self.new_file).pack(side="left")
        tk.Button(top, text="Rename", command=self.rename).pack(side="left")
        tk.Button(top, text="Delete", command=self.delete).pack(side="left")
        self.path_label = tk.Label(win.body, anchor="w", bg="#f3f4f6")
        self.path_label.pack(fill="x")

        cols = ("size", "modified")
        self.tree = ttk.Treeview(win.body, columns=cols, selectmode="browse")
        self.tree.heading("#0", text="Name")
        self.tree.heading("size", text="Size")
        self.tree.heading("modified", text="Modified")
        self.tree.column("size", width=80, anchor="e")
        self.tree.column("modified", width=140)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self.open_item)
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        rel = os.path.relpath(self.cwd, ROOT_DIR)
        self.path_label.config(text="  C:\\" + ("" if rel == "." else rel.replace(os.sep, "\\")))
        entries = sorted(os.listdir(self.cwd),
                         key=lambda n: (not os.path.isdir(os.path.join(self.cwd, n)), n.lower()))
        for name in entries:
            full = os.path.join(self.cwd, name)
            isdir = os.path.isdir(full)
            size = "" if isdir else f"{os.path.getsize(full)} B"
            mod = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(full)))
            self.tree.insert("", "end", iid=name, text=("📁 " if isdir else "📄 ") + name,
                             values=(size, mod))

    def selected(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def open_item(self, _=None):
        name = self.selected()
        if not name:
            return
        full = os.path.join(self.cwd, name)
        if os.path.isdir(full):
            self.cwd = full
            self.refresh()
        else:
            self.system.launch("Notepad", path=full)

    def go_up(self):
        if os.path.abspath(self.cwd) != os.path.abspath(ROOT_DIR):
            self.cwd = os.path.dirname(self.cwd)
            self.refresh()

    def new_folder(self):
        n = simpledialog.askstring("New Folder", "Folder name:")
        if n:
            os.makedirs(os.path.join(self.cwd, n), exist_ok=True)
            self.refresh()

    def new_file(self):
        n = simpledialog.askstring("New File", "File name:")
        if n:
            open(os.path.join(self.cwd, n), "a").close()
            self.refresh()

    def rename(self):
        name = self.selected()
        if name:
            n = simpledialog.askstring("Rename", "New name:", initialvalue=name)
            if n:
                os.rename(os.path.join(self.cwd, name), os.path.join(self.cwd, n))
                self.refresh()

    def delete(self):
        name = self.selected()
        if not name:
            return
        full = os.path.join(self.cwd, name)
        if messagebox.askyesno("Delete", f"Delete '{name}'?"):
            if os.path.isdir(full):
                if os.listdir(full):
                    messagebox.showwarning("Delete", "Folder is not empty.")
                    return
                os.rmdir(full)
            else:
                os.remove(full)
            self.refresh()


class TaskManager:
    def __init__(self, win, system, **kw):
        self.system = system
        self.body = win.body
        self.info = tk.Label(win.body, anchor="w", font=("Segoe UI", 10), bg="#f3f4f6")
        self.info.pack(fill="x")
        cols = ("pid", "cpu", "mem", "uptime")
        self.tree = ttk.Treeview(win.body, columns=cols, selectmode="browse")
        self.tree.heading("#0", text="Name")
        for c, t, w in (("pid", "PID", 60), ("cpu", "CPU %", 70),
                        ("mem", "Memory (MB)", 100), ("uptime", "Uptime", 80)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="both", expand=True)
        tk.Button(win.body, text="End Task", bg="#b91c1c", fg="white",
                  command=self.end_task).pack(pady=4)
        self.refresh()

    def end_task(self):
        sel = self.tree.selection()
        if sel:
            self.system.end_process(int(sel[0]))

    def refresh(self):
        try:
            if not self.body.winfo_exists():
                return
        except tk.TclError:
            return
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for pid, p in self.system.processes.items():
            p["cpu"] = max(0, min(60, p["cpu"] + random.randint(-2, 3)))
            up = int(time.time() - p["start"])
            self.tree.insert("", "end", iid=str(pid), text=p["name"],
                             values=(pid, p["cpu"], p["mem"], f"{up // 60:02d}:{up % 60:02d}"))
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])
        if psutil:
            self.info.config(text=f"  System CPU: {psutil.cpu_percent()}%   "
                                  f"RAM: {psutil.virtual_memory().percent}%   "
                                  f"(per-app values are simulated)")
        else:
            self.info.config(text="  Per-app values are simulated  (pip install psutil for real system stats)")
        self.body.after(1000, self.refresh)


APPS = {
    "Calculator": (Calculator, 280, 380, "🧮"),
    "Notepad": (Notepad, 520, 400, "📝"),
    "File Explorer": (FileExplorer, 560, 400, "📁"),
    "Task Manager": (TaskManager, 480, 360, "📊"),
}


# --------------------------------------------------------------------------
# The "kernel" + desktop
# --------------------------------------------------------------------------
class MiniOS(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BizzBa OS")
        self.geometry("1000x650")
        self.minsize(800, 500)
        os.makedirs(ROOT_DIR, exist_ok=True)
        welcome = os.path.join(ROOT_DIR, "welcome.txt")
        if not os.path.exists(welcome):
            with open(welcome, "w") as f:
                f.write("Welcome to Mini OS!\nThis is your virtual drive.\n")

        self.processes = {}      # pid -> info dict
        self.windows = {}        # pid -> Window
        self.task_buttons = {}   # pid -> taskbar button
        self.next_pid = 100
        self.active = None

        self.desktop = tk.Frame(self, bg=BG)
        self.desktop.pack(fill="both", expand=True)
        self.taskbar = tk.Frame(self, bg=TASKBAR_BG, height=40)
        self.taskbar.pack(fill="x", side="bottom")

        self.build_icons()
        self.build_taskbar()
        self.update_clock()

    # --- UI pieces ---
    def build_icons(self):
        for i, (name, (_, _, _, icon)) in enumerate(APPS.items()):
            f = tk.Frame(self.desktop, bg=BG)
            f.place(x=20, y=20 + i * 90)
            l1 = tk.Label(f, text=icon, font=("Segoe UI Emoji", 28), bg=BG, fg="white")
            l2 = tk.Label(f, text=name, bg=BG, fg="white", font=("Segoe UI", 9))
            l1.pack()
            l2.pack()
            for w in (f, l1, l2):
                w.bind("<Double-1>", lambda e, n=name: self.launch(n))

    def build_taskbar(self):
        self.start_btn = tk.Button(self.taskbar, text="⊞ Start", bg="#2563eb", fg="white",
                                   bd=0, padx=12, font=("Segoe UI", 10, "bold"),
                                   command=self.toggle_start)
        self.start_btn.pack(side="left", padx=4, pady=4)
        self.task_area = tk.Frame(self.taskbar, bg=TASKBAR_BG)
        self.task_area.pack(side="left", fill="x", expand=True)
        self.clock = tk.Label(self.taskbar, bg=TASKBAR_BG, fg="white", font=("Segoe UI", 10))
        self.clock.pack(side="right", padx=10)

        self.start_menu = tk.Frame(self.desktop, bg="#1f2937", bd=2, relief="raised")
        for name, (_, _, _, icon) in APPS.items():
            tk.Button(self.start_menu, text=f"{icon}  {name}", anchor="w", bg="#1f2937",
                      fg="white", bd=0, padx=10, pady=6, width=18,
                      command=lambda n=name: (self.hide_start(), self.launch(n))).pack(fill="x")
        tk.Button(self.start_menu, text="⏻  Shut Down", anchor="w", bg="#7f1d1d", fg="white",
                  bd=0, padx=10, pady=6, command=self.shutdown).pack(fill="x")
        self.start_visible = False

    def toggle_start(self):
        if self.start_visible:
            self.hide_start()
        else:
            self.start_menu.place(x=0, rely=1.0, anchor="sw")
            self.start_menu.lift()
            self.start_visible = True

    def hide_start(self):
        self.start_menu.place_forget()
        self.start_visible = False

    def update_clock(self):
        self.clock.config(text=time.strftime("%I:%M:%S %p\n%d %b %Y"))
        self.after(1000, self.update_clock)

    def shutdown(self):
        if messagebox.askyesno("Shut Down", "Close Mini OS?"):
            self.destroy()

    # --- "kernel" functions ---
    def launch(self, name, **kw):
        cls, w, h, _ = APPS[name]
        pid = self.next_pid
        self.next_pid += 1
        win = Window(self, name, w, h, pid)
        self.processes[pid] = {"name": name, "start": time.time(),
                               "cpu": random.randint(0, 10), "mem": random.randint(20, 150)}
        self.windows[pid] = win
        btn = tk.Button(self.task_area, text=name, bg="#374151", fg="white", bd=0, padx=10,
                        command=lambda p=pid: self.taskbar_click(p))
        btn.pack(side="left", padx=2, pady=4)
        self.task_buttons[pid] = btn
        cls(win, self, **kw)
        win.focus_window()
        return pid

    def taskbar_click(self, pid):
        win = self.windows.get(pid)
        if not win:
            return
        if win.minimized:
            win.restore()
        elif self.active is win:
            win.minimize()
        else:
            win.focus_window()

    def set_active(self, win):
        self.active = win
        for pid, w in self.windows.items():
            self.windows[pid].titlebar.config(bg=TITLE_ACTIVE if w is win else TITLE_BG)
            w.title_label.config(bg=TITLE_ACTIVE if w is win else TITLE_BG)
            self.task_buttons[pid].config(bg="#2563eb" if w is win else "#374151")
        self.hide_start()

    def end_process(self, pid):
        win = self.windows.pop(pid, None)
        if win:
            win.destroy()
        btn = self.task_buttons.pop(pid, None)
        if btn:
            btn.destroy()
        self.processes.pop(pid, None)
        if self.active is win:
            self.active = None


if __name__ == "__main__":
    MiniOS().mainloop()