import psutil
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTextEdit, QListWidget, QTabWidget, QTableWidget, QTableWidgetItem,
    QComboBox, QInputDialog, QMessageBox
)
from os_engine.algorithms import OSSimulationEngine, SimProcess, VirtualFileSystem
from core.event_manager import event_bus


class BizBaaTracker(QWidget):
    """Virtual File Manager inspired by Explorer, Finder & Haiku Tracker."""
    def __init__(self, vfs: VirtualFileSystem, username: str):
        super().__init__()
        self.vfs = vfs
        self.username = username
        self.cwd = "/home/Documents"

        layout = QVBoxLayout(self)
        nav = QHBoxLayout()
        self.path_bar = QLineEdit(self.cwd)
        self.path_bar.setReadOnly(True)
        btn_up = QPushButton("↑ Up")
        btn_new_file = QPushButton("+ File")
        btn_new_dir = QPushButton("+ Folder")
        btn_del = QPushButton("Delete")

        btn_up.clicked.connect(self.go_up)
        btn_new_file.clicked.connect(self.create_file)
        btn_new_dir.clicked.connect(self.create_folder)
        btn_del.clicked.connect(self.delete_selected)

        for w in [btn_up, self.path_bar, btn_new_file, btn_new_dir, btn_del]:
            nav.addWidget(w)
        layout.addLayout(nav)

        split = QHBoxLayout()
        self.file_list = QListWidget()
        self.preview = QTextEdit()
        self.preview.setPlaceholderText("Select a file to preview contents...")
        self.file_list.itemClicked.connect(self.on_select)
        self.file_list.itemDoubleClicked.connect(self.on_open)
        split.addWidget(self.file_list, 2)
        split.addWidget(self.preview, 3)
        layout.addLayout(split)
        self.refresh()

    def refresh(self):
        self.path_bar.setText(self.cwd)
        self.file_list.clear()
        self.entries = self.vfs.list_dir(self.cwd)
        for item in self.entries:
            icon = "📁" if item["is_dir"] else "📄"
            self.file_list.addItem(f"{icon} {item['name']}   [{item['permissions']}]")

    def go_up(self):
        if self.cwd != "/":
            parts = self.cwd.rstrip("/").split("/")[:-1]
            self.cwd = "/".join(parts) or "/"
            self.refresh()

    def on_select(self):
        idx = self.file_list.currentRow()
        if 0 <= idx < len(self.entries):
            entry = self.entries[idx]
            self.preview.setPlainText(
                f"[Directory: {entry['path']}]" if entry["is_dir"] else entry["content"]
            )

    def on_open(self):
        idx = self.file_list.currentRow()
        if 0 <= idx < len(self.entries) and self.entries[idx]["is_dir"]:
            self.cwd = self.entries[idx]["path"]
            self.refresh()

    def create_file(self):
        name, ok = QInputDialog.getText(self, "New File", "Filename:")
        if ok and name:
            content, _ = QInputDialog.getMultiLineText(self, "File Content", "Content:")
            path = f"{self.cwd.rstrip('/')}/{name}"
            self.vfs.create_node(path, False, self.username, content)
            event_bus.dynamic_activity.emit("💾", f"Created {name}")
            self.refresh()

    def create_folder(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if ok and name:
            path = f"{self.cwd.rstrip('/')}/{name}"
            self.vfs.create_node(path, True, self.username)
            self.refresh()

    def delete_selected(self):
        idx = self.file_list.currentRow()
        if 0 <= idx < len(self.entries):
            self.vfs.delete_node(self.entries[idx]["path"])
            self.preview.clear()
            self.refresh()


class BizBaaTerminal(QWidget):
    """Allowlisted command-line terminal operating on BizBaa VFS & telemetry."""
    def __init__(self, vfs: VirtualFileSystem, username: str):
        super().__init__()
        self.vfs = vfs
        self.username = username
        self.cwd = "/home/Documents"

        layout = QVBoxLayout(self)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet("font-family: 'Consolas', monospace; background: #090D16; color: #38BDF8;")
        self.output.append("BizBaa OS Terminal v2.0 — Type 'help' for allowlisted commands.\n")

        self.input_line = QLineEdit()
        self.input_line.setPlaceholderText(f"{username}@bizbaa:{self.cwd}$ ")
        self.input_line.returnPressed.connect(self.run_command)

        layout.addWidget(self.output)
        layout.addWidget(self.input_line)

    def run_command(self):
        raw = self.input_line.text().strip()
        self.input_line.clear()
        if not raw:
            return
        self.output.append(f"{self.username}@bizbaa:{self.cwd}$ {raw}")
        parts = raw.split()
        cmd, args = parts[0], parts[1:]

        if cmd == "help":
            self.output.append("Allowed: help, clear, ls, cd, pwd, mkdir, touch, system-info, memory-info, disk-info")
        elif cmd == "clear":
            self.output.clear()
        elif cmd == "pwd":
            self.output.append(self.cwd)
        elif cmd == "ls":
            items = self.vfs.list_dir(self.cwd)
            self.output.append("  ".join(i["name"] + ("/" if i["is_dir"] else "") for i in items) or "(empty)")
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
                    self.output.append("Directory not found.")
        elif cmd == "mkdir" and args:
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{args[0]}", True, self.username)
            self.output.append(f"Directory '{args[0]}' created.")
        elif cmd == "touch" and args:
            self.vfs.create_node(f"{self.cwd.rstrip('/')}/{args[0]}", False, self.username, "")
            self.output.append(f"File '{args[0]}' created.")
        elif cmd == "system-info":
            self.output.append(f"BizBaa OS v2.0 | Host CPU Cores: {psutil.cpu_count()} | CPU: {psutil.cpu_percent()}%")
        elif cmd == "memory-info":
            mem = psutil.virtual_memory()
            self.output.append(f"RAM Used: {mem.used // (1024**2)} MB / {mem.total // (1024**2)} MB ({mem.percent}%)")
        elif cmd == "disk-info":
            disk = psutil.disk_usage("/")
            self.output.append(f"Disk Used: {disk.used // (1024**3)} GB / {disk.total // (1024**3)} GB ({disk.percent}%)")
        else:
            self.output.append(f"Blocked or unknown command: '{cmd}'. Arbitrary host execution is restricted.")


class BizBaaTaskManager(QWidget):
    """Displays real host processes separately from simulated BizBaa OS processes."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        self.stats_lbl = QLabel()
        self.stats_lbl.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(self.stats_lbl)

        tabs = QTabWidget()
        self.host_table = QTableWidget(0, 4)
        self.host_table.setHorizontalHeaderLabels(["PID", "Host Process", "CPU %", "Memory %"])
        tabs.addTab(self.host_table, "Host System Processes (psutil)")

        self.sim_table = QTableWidget(4, 4)
        self.sim_table.setHorizontalHeaderLabels(["Sim PID", "BizBaa Service", "State", "Priority"])
        sim_procs = [
            ("101", "bizbaa-shell", "Running", "High"),
            ("102", "dynamic-bar-daemon", "Running", "Normal"),
            ("103", "vfs-indexer", "Waiting", "Low"),
            ("104", "focus-profile-svc", "Ready", "Normal"),
        ]
        for r, row in enumerate(sim_procs):
            for c, val in enumerate(row):
                self.sim_table.setItem(r, c, QTableWidgetItem(val))
        tabs.addTab(self.sim_table, "Simulated BizBaa Processes")

        layout.addWidget(tabs)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(2000)
        self.update_stats()

    def update_stats(self):
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        self.stats_lbl.setText(f"Host Telemetry — CPU: {cpu}%  |  RAM: {ram}%")

        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                procs.append(p.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        procs.sort(key=lambda x: x.get("memory_percent") or 0, reverse=True)
        top = procs[:12]
        self.host_table.setRowCount(len(top))
        for r, p in enumerate(top):
            self.host_table.setItem(r, 0, QTableWidgetItem(str(p["pid"])))
            self.host_table.setItem(r, 1, QTableWidgetItem(str(p["name"])))
            self.host_table.setItem(r, 2, QTableWidgetItem(f"{p.get('cpu_percent', 0):.1f}"))
            self.host_table.setItem(r, 3, QTableWidgetItem(f"{p.get('memory_percent', 0):.2f}"))


class BizBaaOSLab(QWidget):
    """Interactive OS Algorithm Simulator (CPU, Memory, Banker's Deadlock, Disk)."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # Tab 1: CPU Scheduling
        cpu_tab = QWidget()
        cl = QVBoxLayout(cpu_tab)
        self.algo_box = QComboBox()
        self.algo_box.addItems(["FCFS", "SJF", "RR"])
        run_cpu = QPushButton("Simulate Sample Workload (P1..P4)")
        self.cpu_out = QTextEdit()
        self.cpu_out.setReadOnly(True)
        run_cpu.clicked.connect(self.run_cpu_sim)
        cl.addWidget(QLabel("Select CPU Scheduling Algorithm:"))
        cl.addWidget(self.algo_box)
        cl.addWidget(run_cpu)
        cl.addWidget(self.cpu_out)
        tabs.addTab(cpu_tab, "CPU Scheduling")

        # Tab 2: Memory & Deadlock
        mem_tab = QWidget()
        ml = QVBoxLayout(mem_tab)
        run_mem = QPushButton("Run Best-Fit Memory & Banker's Deadlock Check")
        self.mem_out = QTextEdit()
        self.mem_out.setReadOnly(True)
        run_mem.clicked.connect(self.run_mem_deadlock)
        ml.addWidget(run_mem)
        ml.addWidget(self.mem_out)
        tabs.addTab(mem_tab, "Memory & Deadlock")

        layout.addWidget(tabs)

    def run_cpu_sim(self):
        sample = [
            SimProcess(1, "P1", 0, 6),
            SimProcess(2, "P2", 1, 3),
            SimProcess(3, "P3", 2, 8),
            SimProcess(4, "P4", 3, 2),
        ]
        res = OSSimulationEngine.schedule_cpu(sample, self.algo_box.currentText(), quantum=2)
        gantt_str = " -> ".join(f"[{name}: {s}-{e}]" for name, s, e in res["gantt"])
        self.cpu_out.setPlainText(
            f"Algorithm: {self.algo_box.currentText()}\n"
            f"Gantt Chart:\n{gantt_str}\n\n"
            f"Average Waiting Time: {res['avg_wt']} ms\n"
            f"Average Turnaround Time: {res['avg_tat']} ms"
        )

    def run_mem_deadlock(self):
        alloc = OSSimulationEngine.allocate_memory([100, 500, 200, 300, 600], [212, 417, 112, 426], "Best Fit")
        safe, seq = OSSimulationEngine.bankers_safety(
            available=[3, 3, 2],
            max_need=[[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
            allocated=[[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
        )
        lines = ["=== Best-Fit Memory Allocation ==="]
        for a in alloc:
            lines.append(f"{a['process']} ({a['size']}KB) -> Block {a['block']} (Remaining: {a['rem']}KB)")
        lines.append("\n=== Banker's Deadlock Detection ===")
        lines.append(f"System Safe State: {safe} | Safe Sequence: {['P'+str(i) for i in seq]}")
        self.mem_out.setPlainText("\n".join(lines))