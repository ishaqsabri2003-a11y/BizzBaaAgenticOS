import psutil
from PySide6.QtCore import Qt, QTimer, QDateTime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QFrame, QStackedWidget, QMessageBox, QComboBox
)
from core.event_manager import event_bus
from core.window_manager import BizWindow
from apps.built_in_apps import BizBaaTracker, BizBaaTerminal, BizBaaTaskManager, BizBaaOSLab
from themes.theme_manager import ThemeManager
from security.authentication import AuthService
from os_engine.algorithms import VirtualFileSystem


class LoginScreen(QFrame):
    def __init__(self, auth: AuthService, on_success):
        super().__init__()
        self.auth = auth
        self.on_success = on_success
        self.setObjectName("DesktopCanvas")

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("ControlCenter")
        card.setFixedWidth(360)
        cl = QVBoxLayout(card)
        cl.setSpacing(12)

        title = QLabel("BizBaa OS")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold;")
        subtitle = QLabel("Eight Inspirations. One Experience.")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #94A3B8;")

        self.user_in = QLineEdit("admin")
        self.user_in.setPlaceholderText("Username")
        self.pass_in = QLineEdit("admin")
        self.pass_in.setEchoMode(QLineEdit.Password)
        self.pass_in.setPlaceholderText("Password")

        btn_login = QPushButton("Sign In")
        btn_login.setStyleSheet("background-color: #2563EB; font-weight: bold; padding: 8px;")
        btn_reg = QPushButton("Register New User")

        btn_login.clicked.connect(self.handle_login)
        btn_reg.clicked.connect(self.handle_register)

        for w in [title, subtitle, self.user_in, self.pass_in, btn_login, btn_reg]:
            cl.addWidget(w)
        root.addWidget(card)

    def handle_login(self):
        ok, msg = self.auth.login(self.user_in.text(), self.pass_in.text())
        if ok:
            self.on_success()
        else:
            QMessageBox.warning(self, "Authentication Failed", msg)

    def handle_register(self):
        ok, msg = self.auth.register(self.user_in.text(), self.pass_in.text())
        QMessageBox.information(self, "Registration", msg)


class DesktopEnvironment(QFrame):
    def __init__(self, auth: AuthService, vfs: VirtualFileSystem, theme_mgr: ThemeManager):
        super().__init__()
        self.auth = auth
        self.vfs = vfs
        self.theme_mgr = theme_mgr
        self.windows: list[BizWindow] = []
        self.active_workspace = 0
        self.setObjectName("DesktopCanvas")

        # 1. Top Status Bar
        self.top_bar = QFrame(self)
        self.top_bar.setObjectName("TopBar")
        tb = QHBoxLayout(self.top_bar)
        tb.setContentsMargins(14, 4, 14, 4)

        tb.addWidget(QLabel("◈ BizBaa OS"))
        self.ws_combo = QComboBox()
        self.ws_combo.addItems(["Workspace 1: Work", "Workspace 2: Dev", "Workspace 3: Study"])
        self.ws_combo.currentIndexChanged.connect(self.switch_workspace)
        tb.addWidget(self.ws_combo)

        self.focus_combo = QComboBox()
        self.focus_combo.addItems(["Focus: Standard", "Focus: Work Mode", "Focus: Study Mode", "Do Not Disturb"])
        self.focus_combo.currentTextChanged.connect(
            lambda m: event_bus.dynamic_activity.emit("🌙", m)
        )
        tb.addWidget(self.focus_combo)

        # Universal Command Palette Search
        self.cmd_search = QLineEdit()
        self.cmd_search.setPlaceholderText("⌘ BizBaa Command (tracker, terminal, tasks, oslab)...")
        self.cmd_search.setFixedWidth(300)
        self.cmd_search.returnPressed.connect(self.execute_command_palette)
        tb.addWidget(self.cmd_search)

        tb.addStretch()
        self.clock_lbl = QLabel()
        btn_theme = QPushButton("◐ Theme")
        btn_theme.clicked.connect(self.toggle_theme)
        tb.addWidget(btn_theme)
        tb.addWidget(self.clock_lbl)

        # 2. Dynamic Bar (iOS/Android inspired live pill)
        self.dynamic_bar = QFrame(self)
        self.dynamic_bar.setObjectName("DynamicBar")
        db_lay = QHBoxLayout(self.dynamic_bar)
        db_lay.setContentsMargins(14, 2, 14, 2)
        self.dynamic_lbl = QLabel("● System Ready — All 5 Layers Active")
        self.dynamic_lbl.setAlignment(Qt.AlignCenter)
        db_lay.addWidget(self.dynamic_lbl)

        # 3. Desktop System Monitor Widget
        self.widget_card = QFrame(self)
        self.widget_card.setObjectName("ControlCenter")
        self.widget_card.setGeometry(24, 70, 230, 125)
        wl = QVBoxLayout(self.widget_card)
        wl.addWidget(QLabel("<b>System Telemetry Widget</b>"))
        self.widget_cpu = QLabel("CPU: --%")
        self.widget_ram = QLabel("RAM: --%")
        wl.addWidget(self.widget_cpu)
        wl.addWidget(self.widget_ram)

        # 4. Floating Application Dock
        self.dock = QFrame(self)
        self.dock.setObjectName("FloatingDock")
        dk = QHBoxLayout(self.dock)
        dk.setContentsMargins(16, 6, 16, 6)
        dk.setSpacing(12)

        apps = [
            ("📁 Tracker", "tracker"),
            ("⌨️ Terminal", "terminal"),
            ("📊 Task Mgr", "tasks"),
            ("🧠 OS Lab", "oslab"),
        ]
        for label, app_id in apps:
            btn = QPushButton(label)
            btn.setStyleSheet("font-weight: bold; padding: 8px 14px;")
            btn.clicked.connect(lambda _, aid=app_id: self.launch_app(aid))
            dk.addWidget(btn)

        # Signals & Timers
        event_bus.dynamic_activity.connect(
            lambda icon, msg: self.dynamic_lbl.setText(f"{icon}  {msg}")
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._tick()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        self.top_bar.setGeometry(10, 8, w - 20, 40)
        self.dynamic_bar.setGeometry(w // 2 - 170, 54, 340, 30)
        self.dock.setGeometry(w // 2 - 240, h - 62, 480, 50)

    def _tick(self):
        now = QDateTime.currentDateTime().toString("ddd MMM d  hh:mm:ss AP")
        self.clock_lbl.setText(now)
        self.widget_cpu.setText(f"Host CPU Load: {psutil.cpu_percent()}%")
        self.widget_ram.setText(f"Host Memory: {psutil.virtual_memory().percent}%")

    def toggle_theme(self):
        qss = self.theme_mgr.toggle()
        event_bus.theme_changed.emit(qss)

    def execute_command_palette(self):
        q = self.cmd_search.text().strip().lower()
        self.cmd_search.clear()
        if "track" in q or "file" in q:
            self.launch_app("tracker")
        elif "term" in q or "cli" in q:
            self.launch_app("terminal")
        elif "task" in q or "cpu" in q:
            self.launch_app("tasks")
        elif "lab" in q or "os" in q or "sched" in q:
            self.launch_app("oslab")
        else:
            event_bus.dynamic_activity.emit("🔍", f"No command matched '{q}'")

    def switch_workspace(self, idx: int):
        self.active_workspace = idx
        from shiboken6 import isValid
        self.windows = [w for w in self.windows if isValid(w)]
        for win in self.windows:
            win.setVisible(win.workspace_idx == idx)
        event_bus.dynamic_activity.emit("🖥️", f"Switched to Workspace {idx + 1}")

    def launch_app(self, app_id: str):
        user = self.auth.current_user["username"]
        mapping = {
            "tracker": ("BizBaa Tracker", lambda: BizBaaTracker(self.vfs, user)),
            "terminal": ("BizBaa Terminal", lambda: BizBaaTerminal(self.vfs, user)),
            "tasks": ("BizBaa Task Manager", lambda: BizBaaTaskManager()),
            "oslab": ("BizBaa OS Simulation Lab", lambda: BizBaaOSLab()),
        }
        if app_id not in mapping:
            return
        title, factory = mapping[app_id]
        win = BizWindow(app_id, title, factory(), self.active_workspace, parent=self)
        offset = (len(self.windows) % 5) * 28
        win.move(280 + offset, 95 + offset)
        win.closed.connect(lambda _, w=win: self._cleanup_windows(w))
        win.show()
        win.raise_()
        self.windows.append(win)
        event_bus.dynamic_activity.emit("🚀", f"Launched {title}")

    def _cleanup_windows(self, closed_win: BizWindow | None = None):
        from shiboken6 import isValid
        if closed_win and closed_win in self.windows:
            self.windows.remove(closed_win)
        self.windows = [w for w in self.windows if isValid(w)]


class BizBaaShell(QStackedWidget):
    def __init__(self, auth: AuthService, vfs: VirtualFileSystem, theme_mgr: ThemeManager):
        super().__init__()
        self.setWindowTitle("BizBaa OS v2.0 — Eight Inspirations. One Experience.")
        self.resize(1280, 800)

        self.login_view = LoginScreen(auth, self._enter_desktop)
        self.desktop_view = DesktopEnvironment(auth, vfs, theme_mgr)

        self.addWidget(self.login_view)
        self.addWidget(self.desktop_view)

    def _enter_desktop(self):
        self.setCurrentWidget(self.desktop_view)
        event_bus.dynamic_activity.emit("👋", f"Logged in as {self.desktop_view.auth.current_user['username']}")