import math
import psutil
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTextEdit, QListWidget, QTabWidget, QTableWidget, QTableWidgetItem,
    QComboBox, QInputDialog
)
from os_engine.algorithms import OSSimulationEngine, SimProcess, VirtualFileSystem
from database.database import DatabaseManager
from core.event_manager import event_bus


class BizBaaTracker(QWidget):
    def __init__(self, vfs: VirtualFileSystem, username: str):
        super().__init__()
        self.vfs, self.username, self.cwd = vfs, username, "/home/Documents"
        lay = QVBoxLayout(self)

        top = QHBoxLayout()
        self.path_box = QLineEdit(self.cwd)
        self.path_box.setReadOnly(True)
        for lbl, fn in [("Up", self.up), ("+ File", self.new_file), ("+ Folder", self.new_dir), ("Delete", self.delete)]:
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            top.addWidget(b)
        top.addWidget(self.path_box)
        lay.addLayout(top)

        body = QHBoxLayout()
        self.list_w = QListWidget()
        self.preview = QTextEdit()
        self.preview.setPlaceholderText("Select a file to view...")
        self.list_w.itemClicked.connect(self.select_item)
        self.list_w.itemDoubleClicked.connect(self.open_item)
        body.addWidget(self.list_w, 2)
        body.addWidget(self.preview, 3)
        lay.addLayout(body)
        self.refresh()

    def refresh(self):
        self.path_box.setText(self.cwd)
        self.list_w.clear()
        self.items = self.vfs.list_dir(self.cwd)
        for it in self.items:
            tag = "[DIR]" if it["is_dir"] else "[FILE]"
            self.list_w.addItem(f"{tag} {it['name']} ({it['permissions']})")

    def up(self):
        if self.cwd != "/":
            self.cwd = "/".join(self.cwd.rstrip("/").split("/")[:-1]) or "/"
            self.refresh()

    def select_item(self):
        i = self.list_w.currentRow()
        if 0 <= i < len(self.items):
            self.preview.setPlainText(self.items[i]["content"] or "(Folder)")

    def open_item(self):
        i = self.list_w.currentRow()
        if 0 <= i < len(self.items) and self.items[i]["is_dir"]:
            self.cwd = self.items[i]["path"]
            self.refresh()

    def new_file(self):
        name, ok = QInputDialog.getText(self, "New File", "File name:")
        if ok and name:
            txt, _ = QInputDialog.getMultiLineText(self, "Content", "Text:")
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{name}", False, self.username, txt)
            event_bus.notification_pushed.emit("Tracker", f"Created file {name}")
            self.refresh()

    def new_dir(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if ok and name:
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{name}", True, self.username)
            self.refresh()

    def delete(self):
        i = self.list_w.currentRow()
        if 0 <= i < len(self.items):
            self.vfs.delete_node(self.items[i]["path"])
            self.preview.clear()
            self.refresh()


class BizBaaTerminal(QWidget):
    def __init__(self, vfs: VirtualFileSystem, username: str):
        super().__init__()
        self.vfs, self.username, self.cwd = vfs, username, "/home/Documents"
        lay = QVBoxLayout(self)
        self.out = QTextEdit("BizBaa Terminal — Type 'help' for allowlisted commands.\n")
        self.out.setReadOnly(True)
        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Enter command...")
        self.inp.returnPressed.connect(self.exec_cmd)
        lay.addWidget(self.out)
        lay.addWidget(self.inp)

    def exec_cmd(self):
        raw = self.inp.text().strip()
        self.inp.clear()
        if not raw:
            return
        self.out.append(f"{self.username}@bizbaa:{self.cwd}$ {raw}")
        parts = raw.split()
        cmd, args = parts[0], parts[1:]

        if cmd == "help":
            self.out.append("Commands: help, clear, ls, cd, pwd, mkdir, touch, system-info, memory-info, disk-info")
        elif cmd == "clear":
            self.out.clear()
        elif cmd == "pwd":
            self.out.append(self.cwd)
        elif cmd == "ls":
            self.out.append("  ".join(i["name"] for i in self.vfs.list_dir(self.cwd)) or "(empty)")
        elif cmd == "cd":
            if not args or args[0] == "/":
                self.cwd = "/"
            elif args[0] == "..":
                self.cwd = "/".join(self.cwd.rstrip("/").split("/")[:-1]) or "/"
            else:
                target = f"{self.cwd.rstrip('/')}/{args[0]}"
                if any(i["path"] == target and i["is_dir"] for i in self.vfs.list_dir(self.cwd)):
                    self.cwd = target
                else:
                    self.out.append("Directory not found.")
        elif cmd == "mkdir" and args:
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{args[0]}", True, self.username)
            self.out.append(f"Created folder {args[0]}")
        elif cmd == "touch" and args:
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{args[0]}", False, self.username, "")
            self.out.append(f"Created file {args[0]}")
        elif cmd == "system-info":
            self.out.append(f"BizBaa OS v2.0 | Cores: {psutil.cpu_count()} | CPU: {psutil.cpu_percent()}%")
        elif cmd == "memory-info":
            m = psutil.virtual_memory()
            self.out.append(f"RAM: {m.used // (1024**2)}MB / {m.total // (1024**2)}MB ({m.percent}%)")
        elif cmd == "disk-info":
            d = psutil.disk_usage("/")
            self.out.append(f"Disk: {d.used // (1024**3)}GB / {d.total // (1024**3)}GB ({d.percent}%)")
        else:
            self.out.append("Blocked or unknown command.")


class BizBaaTaskManager(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = QLabel()
        lay.addWidget(self.header)

        tabs = QTabWidget()
        self.host_tbl = QTableWidget(0, 3)
        self.host_tbl.setHorizontalHeaderLabels(["PID", "Host Process", "RAM %"])
        tabs.addTab(self.host_tbl, "Host Processes")

        self.sim_tbl = QTableWidget(3, 3)
        self.sim_tbl.setHorizontalHeaderLabels(["Sim PID", "BizBaa Daemon", "State"])
        for r, row in enumerate([("101", "bizbaa-shell", "Running"), ("102", "vfs-service", "Ready"), ("103", "focus-guard", "Waiting")]):
            for c, val in enumerate(row):
                self.sim_tbl.setItem(r, c, QTableWidgetItem(val))
        tabs.addTab(self.sim_tbl, "Simulated OS Processes")

        lay.addWidget(tabs)
        t = QTimer(self)
        t.timeout.connect(self.refresh)
        t.start(2000)
        self.refresh()

    def refresh(self):
        self.header.setText(f"Host CPU: {psutil.cpu_percent()}%   |   Host RAM: {psutil.virtual_memory().percent}%")
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_percent"]):
            try:
                procs.append(p.info)
            except Exception:
                pass
        procs.sort(key=lambda x: x.get("memory_percent") or 0, reverse=True)
        top = procs[:10]
        self.host_tbl.setRowCount(len(top))
        for r, p in enumerate(top):
            self.host_tbl.setItem(r, 0, QTableWidgetItem(str(p["pid"])))
            self.host_tbl.setItem(r, 1, QTableWidgetItem(str(p["name"])))
            self.host_tbl.setItem(r, 2, QTableWidgetItem(f"{p.get('memory_percent', 0):.2f}%"))


class BizBaaOSLab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        tabs = QTabWidget()

        # 1. CPU Scheduling
        t_cpu = QWidget()
        l1 = QVBoxLayout(t_cpu)
        self.cpu_algo = QComboBox()
        self.cpu_algo.addItems(["FCFS", "SJF", "SRTF", "Priority", "RR"])
        b1 = QPushButton("Run CPU Scheduler")
        self.cpu_out = QTextEdit()
        b1.clicked.connect(self.run_cpu)
        l1.addWidget(self.cpu_algo)
        l1.addWidget(b1)
        l1.addWidget(self.cpu_out)
        tabs.addTab(t_cpu, "CPU Scheduling")

        # 2. Memory & Paging
        t_mem = QWidget()
        l2 = QVBoxLayout(t_mem)
        self.mem_algo = QComboBox()
        self.mem_algo.addItems(["First Fit", "Best Fit", "Worst Fit"])
        b2 = QPushButton("Run Memory & Page Replacement (FIFO/LRU/Optimal)")
        self.mem_out = QTextEdit()
        b2.clicked.connect(self.run_mem)
        l2.addWidget(self.mem_algo)
        l2.addWidget(b2)
        l2.addWidget(self.mem_out)
        tabs.addTab(t_mem, "Memory & Paging")

        # 3. Deadlock & Disk
        t_dd = QWidget()
        l3 = QVBoxLayout(t_dd)
        self.disk_algo = QComboBox()
        self.disk_algo.addItems(["FCFS", "SSTF", "SCAN", "C-SCAN"])
        b3 = QPushButton("Run Banker's Deadlock & Disk Scheduler")
        self.dd_out = QTextEdit()
        b3.clicked.connect(self.run_dd)
        l3.addWidget(self.disk_algo)
        l3.addWidget(b3)
        l3.addWidget(self.dd_out)
        tabs.addTab(t_dd, "Deadlock & Disk")

        lay.addWidget(tabs)

    def run_cpu(self):
        procs = [SimProcess(1, "P1", 0, 6, 2), SimProcess(2, "P2", 1, 3, 1), SimProcess(3, "P3", 2, 8, 3)]
        res = OSSimulationEngine.schedule_cpu(procs, self.cpu_algo.currentText(), quantum=2)
        gantt = " -> ".join(f"{n}({s}-{e})" for n, s, e in res["gantt"])
        self.cpu_out.setPlainText(f"Gantt: {gantt}\nAvg Waiting Time: {res['avg_wt']}\nAvg Turnaround: {res['avg_tat']}")

    def run_mem(self):
        alloc = OSSimulationEngine.allocate_memory([100, 500, 200, 300, 600], [212, 417, 112], self.mem_algo.currentText())
        fifo = OSSimulationEngine.page_replacement([7, 0, 1, 2, 0, 3, 0, 4], 3, "FIFO")
        lru = OSSimulationEngine.page_replacement([7, 0, 1, 2, 0, 3, 0, 4], 3, "LRU")
        opt = OSSimulationEngine.page_replacement([7, 0, 1, 2, 0, 3, 0, 4], 3, "Optimal")
        self.mem_out.setPlainText(
            f"Allocation ({self.mem_algo.currentText()}): {alloc}\n\n"
            f"Page Faults (3 frames) -> FIFO: {fifo['faults']}, LRU: {lru['faults']}, Optimal: {opt['faults']}"
        )

    def run_dd(self):
        safe, seq = OSSimulationEngine.bankers_safety(
            [3, 3, 2], [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
            [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]]
        )
        disk = OSSimulationEngine.disk_schedule([98, 183, 37, 122, 14, 124, 65, 67], 53, self.disk_algo.currentText())
        self.dd_out.setPlainText(
            f"Banker's Safe State: {safe} | Sequence: {seq}\n\n"
            f"Disk ({self.disk_algo.currentText()}) Head Movement: {disk['total_movement']} cylinders\nPath: {disk['sequence']}"
        )


class BizBaaUtilities(QWidget):
    """Combines Text Editor, Calculator, BizBaa Hub Marketplace, and Security Audit Logs."""
    def __init__(self, db: DatabaseManager):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self)
        tabs = QTabWidget()

        # Text Editor
        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Write notes or code here...")
        tabs.addTab(self.editor, "Text Editor")

        # Calculator
        calc = QWidget()
        cl = QVBoxLayout(calc)
        self.calc_in = QLineEdit()
        self.calc_in.setPlaceholderText("Type math expression e.g. (12 * 5) + sqrt(16)")
        self.calc_out = QLabel("Result: ")
        b_calc = QPushButton("Calculate")
        b_calc.clicked.connect(self.do_calc)
        cl.addWidget(self.calc_in)
        cl.addWidget(b_calc)
        cl.addWidget(self.calc_out)
        cl.addStretch()
        tabs.addTab(calc, "Calculator")

        # BizBaa Hub (Simulated App Marketplace)
        hub = QWidget()
        hl = QVBoxLayout(hub)
        self.hub_list = QListWidget()
        self.hub_list.addItems(["BizBaa Studio (Not Installed)", "BizBaa Cloud Sync (Installed)", "BizBaa Media Player (Installed)"])
        b_inst = QPushButton("Install / Toggle Selected App")
        b_inst.clicked.connect(self.toggle_hub_app)
        hl.addWidget(self.hub_list)
        hl.addWidget(b_inst)
        tabs.addTab(hub, "BizBaa Hub")

        # Security Dashboard
        sec = QWidget()
        sl = QVBoxLayout(sec)
        self.sec_log = QTextEdit()
        self.sec_log.setReadOnly(True)
        b_ref = QPushButton("Refresh Security Logs")
        b_ref.clicked.connect(self.load_logs)
        sl.addWidget(b_ref)
        sl.addWidget(self.sec_log)
        tabs.addTab(sec, "Security Logs")

        lay.addWidget(tabs)
        self.load_logs()

    def do_calc(self):
        try:
            expr = self.calc_in.text().replace("sqrt", "math.sqrt")
            res = eval(expr, {"__builtins__": None, "math": math})
            self.calc_out.setText(f"Result: {res}")
        except Exception:
            self.calc_out.setText("Result: Invalid Expression")

    def toggle_hub_app(self):
        item = self.hub_list.currentItem()
        if item:
            txt = item.text()
            item.setText(txt.replace("(Not Installed)", "(Installed)") if "(Not Installed)" in txt else txt.replace("(Installed)", "(Not Installed)"))
            event_bus.dynamic_activity.emit("Hub", f"Updated {item.text()}")

    def load_logs(self):
        rows = self.db.fetch_all("SELECT timestamp, username, event_type, description FROM event_logs ORDER BY id DESC LIMIT 15")
        self.sec_log.setPlainText("\n".join(f"[{r['timestamp']}] {r['username']} - {r['event_type']}: {r['description']}" for r in rows))