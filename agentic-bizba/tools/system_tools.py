"""System information, calculator and application launching (allowlist only)."""
from __future__ import annotations

import ast
import operator as op
import platform
import shutil
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path

import psutil

from agent.tool_registry import P
from tools import fail, human_size, ok

_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.FloorDiv: op.floordiv,
        ast.Mod: op.mod, ast.Pow: op.pow, ast.USub: op.neg, ast.UAdd: op.pos}


def safe_eval(expr: str):
    """Evaluate plain arithmetic only. No names, calls or attributes."""
    if len(expr) > 200:
        raise ValueError("Expression too long.")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left, right = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponent too large.")
            return _OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("Only basic arithmetic is supported.")

    try:
        return ev(ast.parse(expr.strip(), mode="eval"))
    except SyntaxError:
        raise ValueError("That isn't a valid arithmetic expression.")


# name -> {platform: argv}. Only these can be launched (plus user-configured custom_apps).
_APPS = {
    "calculator": {"Windows": ["calc.exe"], "Darwin": ["open", "-a", "Calculator"], "Linux": ["gnome-calculator"]},
    "notepad": {"Windows": ["notepad.exe"], "Darwin": ["open", "-a", "TextEdit"], "Linux": ["gedit"]},
    "files": {"Windows": ["explorer.exe"], "Darwin": ["open", "-a", "Finder"], "Linux": ["xdg-open", str(Path.home())]},
    "terminal": {"Windows": ["wt.exe"], "Darwin": ["open", "-a", "Terminal"], "Linux": ["x-terminal-emulator"]},
    "vscode": {"Windows": ["code"], "Darwin": ["open", "-a", "Visual Studio Code"], "Linux": ["code"]},
    "paint": {"Windows": ["mspaint.exe"], "Darwin": ["open", "-a", "Preview"], "Linux": ["gimp"]},
    "chrome": {"Windows": ["chrome"], "Darwin": ["open", "-a", "Google Chrome"], "Linux": ["google-chrome"]},
    "firefox": {"Windows": ["firefox"], "Darwin": ["open", "-a", "Firefox"], "Linux": ["firefox"]},
    "edge": {"Windows": ["msedge"], "Darwin": ["open", "-a", "Microsoft Edge"], "Linux": ["microsoft-edge"]},
    "browser": None,  # default browser via webbrowser module
}
_ALIASES = {"calc": "calculator", "text editor": "notepad", "editor": "vscode", "code editor": "vscode", "code": "vscode",
            "vs code": "vscode", "visual studio code": "vscode", "explorer": "files", "file explorer": "files",
            "finder": "files", "file manager": "files", "cmd": "terminal", "command prompt": "terminal",
            "google chrome": "chrome", "web browser": "browser", "internet": "browser", "microsoft edge": "edge"}


def register_system_tools(reg, v, settings):
    @reg.tool("get_system_info", "OS, CPU count, RAM and uptime summary.", {}, "system", final=True)
    def get_system_info():
        vm = psutil.virtual_memory()
        boot = datetime.fromtimestamp(psutil.boot_time())
        return ok(f"System: {platform.system()} {platform.release()} ({platform.machine()})\n"
                  f"Computer: {platform.node()}\nCPU: {psutil.cpu_count(logical=True)} logical cores\n"
                  f"Memory: {human_size(vm.total)} total\nPython: {platform.python_version()}\nUp since: {boot:%Y-%m-%d %H:%M}")

    @reg.tool("get_cpu_usage", "Current CPU usage.", {}, "system", final=True)
    def get_cpu_usage():
        return ok(f"CPU usage is {psutil.cpu_percent(interval=0.5):.0f}% across {psutil.cpu_count()} cores.")

    @reg.tool("get_memory_usage", "Current RAM usage.", {}, "system", final=True)
    def get_memory_usage():
        vm = psutil.virtual_memory()
        return ok(f"Memory: {human_size(vm.used)} used of {human_size(vm.total)} ({vm.percent:.0f}%), {human_size(vm.available)} available.")

    @reg.tool("get_disk_usage", "Disk space total/used/free.", {"path": P("string", "Folder on the disk; empty = home drive", False, "")}, "system", final=True)
    def get_disk_usage(path=""):
        target = v.resolve(path) if path else Path.home()
        u = psutil.disk_usage(str(target))
        lines = [f"Disk containing {target}: {human_size(u.free)} free of {human_size(u.total)} ({u.percent:.0f}% used)."]
        try:
            for part in psutil.disk_partitions(all=False)[:4]:
                try:
                    pu = psutil.disk_usage(part.mountpoint)
                    lines.append(f"• {part.mountpoint}: {human_size(pu.free)} free of {human_size(pu.total)}")
                except OSError:
                    continue
        except Exception:
            pass
        return ok("\n".join(lines))

    @reg.tool("get_battery_status", "Battery level and charging state.", {}, "system", final=True)
    def get_battery_status():
        b = getattr(psutil, "sensors_battery", lambda: None)()
        if b is None:
            return ok("No battery detected (this looks like a desktop PC).")
        extra = "" if b.power_plugged else (f", about {int(b.secsleft // 60)} min left" if b.secsleft and b.secsleft > 0 else "")
        return ok(f"Battery at {b.percent:.0f}% ({'charging' if b.power_plugged else 'on battery'}{extra}).")

    @reg.tool("get_running_processes", "Top processes by memory.", {"limit": P("integer", "How many", False, 10)}, "system", final=True)
    def get_running_processes(limit=10):
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                procs.append((p.info["memory_info"].rss, p.info["pid"], p.info["name"] or "?"))
            except (psutil.Error, AttributeError):
                continue
        procs.sort(reverse=True)
        lines = [f"• {name} (PID {pid}) {human_size(rss)}" for rss, pid, name in procs[:max(1, min(limit, 30))]]
        return ok(f"Top {len(lines)} processes by memory:\n" + "\n".join(lines))

    @reg.tool("get_current_time", "Current local date and time.", {}, "system", final=True)
    def get_current_time():
        return ok(f"It's {datetime.now():%A, %d %B %Y, %H:%M}.")

    @reg.tool("calculate", "Evaluate an arithmetic expression locally.", {"expression": P(desc="e.g. 50*20+3")}, "system", final=True)
    def calculate(expression):
        r = safe_eval(expression)
        if isinstance(r, float):
            r = int(r) if r.is_integer() else round(r, 10)
        return ok(f"{expression.strip()} = {r}", value=r)

    @reg.tool("open_application", "Launch an allowlisted application (calculator, notepad, files, terminal, vscode, browser, chrome, firefox, edge, paint).",
              {"name": P(desc="Application name")}, "system", final=True)
    def open_application(name):
        key = name.strip().lower()
        key = _ALIASES.get(key, key)
        if key in settings.custom_apps:
            argv = [settings.custom_apps[key]]
        elif key in _APPS:
            if _APPS[key] is None:
                webbrowser.open("https://duckduckgo.com")
                return ok("Opened your default web browser.")
            argv = _APPS[key].get(platform.system())
            if not argv:
                return fail(f"'{name}' isn't available on {platform.system()}.")
        else:
            known = ", ".join(sorted(set(_APPS) | set(settings.custom_apps)))
            return fail(f"I can only open approved apps: {known}. Add others under custom_apps in settings.json.")
        exe = shutil.which(argv[0]) or (argv[0] if Path(argv[0]).exists() else None)
        if not exe:
            return fail(f"'{name}' doesn't seem to be installed ({argv[0]} not found).")
        subprocess.Popen([exe, *argv[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return ok(f"Opened {name}.")
