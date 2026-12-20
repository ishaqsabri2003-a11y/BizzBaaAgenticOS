import psutil
from PySide6.QtCore import Qt, QTimer, QDateTime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QFrame, QStackedWidget, QMessageBox, QComboBox, QListWidget
)
from core.event_manager import event_bus
from core.window_manager import BizWindow
from apps.built_in_apps import BizBaaTracker, BizBaaTerminal, BizBaaTaskManager, BizBaaOSLab, BizBaaUtilities
from themes.theme_manager import ThemeManager
from security.authentication import AuthService
from os_engine.algorithms import VirtualFileSystem
from database.database import DatabaseManager


class LoginScreen(QFrame):
    def __init__(self, auth: AuthService, on_success):
        super().__init__()
        self.auth, self.on_success = auth, on_success
        self.setObjectName("DesktopCanvas")

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignCenter)

        box = QFrame()
        box.setObjectName("Panel")
        box.setFixedWidth(340)
        lay = QVBoxLayout(box)
        lay.setSpacing(10)

        title = QLabel("BizBaa OS")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")

        sub = QLabel("Eight Inspirations. One Experience.")
        sub.setAlignment(Qt.AlignCenter)

        self.user_in = QLineEdit("admin")
        self.pass_in = QLineEdit("admin")
        self.pass_in.setEchoMode(QLineEdit.Password)

        btn_in = QPushButton("Sign In")
        btn_reg = QPushButton("Register")
        btn_in.clicked.connect(self.login)
        btn_reg.clicked.connect(self.register)

        for w in (title, sub, self.user_in, self.pass_in, btn_in, btn_reg):
            lay.addWidget(w)
        root.addWidget(box)

    def login(self):
        ok, msg = self.auth.login(self.user_in.text(), self.pass_in.text())
        if ok:
            self.on_success()
        else:
            QMessageBox.warning(self, "Login Failed", msg)

    def register(self):
        _, msg = self.auth.register(self.user_in.text(), self.pass_in.text())
        QMessageBox.information(self, "Register", msg)


class DesktopEnvironment(QFrame):
    def __init__(self, auth: AuthService, vfs: VirtualFileSystem, db: DatabaseManager, theme_mgr: ThemeManager, on_logout):
        super().__init__()
        self.auth, self.vfs, self.db, self.theme_mgr = auth, vfs, db, theme_mgr
        self.windows: list[BizWindow] = []
        self.active_ws = 0
        self.setObjectName("DesktopCanvas")

        # 1. Top Status Bar
        self.top_bar = QFrame(self)
        self.top_bar.setObjectName("Panel")
        tb = QHBoxLayout(self.top_bar)
        tb.setContentsMargins(10, 4, 10, 4)

        tb.addWidget(QLabel("BizBaa OS"))

        self.ws_box = QComboBox()
        self.ws_box.addItems(["Workspace 1", "Workspace 2", "Workspace 3"])
        self.ws_box.currentIndexChanged.connect(self.switch_ws)
        tb.addWidget(self.ws_box)

        self.focus_box = QComboBox()
        self.focus_box.addItems(["Standard", "Work Mode", "Study Mode", "Do Not Disturb"])
        self.focus_box.currentTextChanged.connect(lambda m: event_bus.dynamic_activity.emit("Focus", m))
        tb.addWidget(self.focus_box)

        self.cmd_box = QLineEdit()
        self.cmd_box.setPlaceholderText("Search apps (tracker, terminal, tasks, oslab, tools)...")
        self.cmd_box.setFixedWidth(280)
        self.cmd_box.returnPressed.connect(self.run_search)
        tb.addWidget(self.cmd_box)

        tb.addStretch()

        btn_notif = QPushButton("Alerts")
        btn_notif.clicked.connect(self.toggle_notifications)
        tb.addWidget(btn_notif)

        btn_theme = QPushButton("Theme")
        btn_theme.clicked.connect(lambda: event_bus.theme_changed.emit(self.theme_mgr.toggle()))
        tb.addWidget(btn_theme)

        self.clock_lbl = QLabel()
        tb.addWidget(self.clock_lbl)

        btn_out = QPushButton("Logout")
        btn_out.clicked.connect(on_logout)
        tb.addWidget(btn_out)

        # 2. Dynamic Bar
        self.dyn_bar = QFrame(self)
        self.dyn_bar.setObjectName("Panel")
        dl = QHBoxLayout(self.dyn_bar)
        dl.setContentsMargins(10, 2, 10, 2)
        self.dyn_lbl = QLabel("Ready")
        self.dyn_lbl.setAlignment(Qt.AlignCenter)
        dl.addWidget(self.dyn_lbl)

        # 3. Desktop System Widget
        self.widget_box = QFrame(self)
        self.widget_box.setObjectName("Panel")
        self.widget_box.setGeometry(16, 65, 210, 100)
        wl = QVBoxLayout(self.widget_box)
        wl.addWidget(QLabel("System Monitor"))
        self.cpu_lbl = QLabel("CPU: 0%")
        self.ram_lbl = QLabel("RAM: 0%")
        wl.addWidget(self.cpu_lbl)
        wl.addWidget(self.ram_lbl)

        # 4. Notification Shade (Hidden by default)
        self.notif_panel = QFrame(self)
        self.notif_panel.setObjectName("Panel")
        self.notif_panel.hide()
        nl = QVBoxLayout(self.notif_panel)
        nl.addWidget(QLabel("Notifications"))
        self.notif_list = QListWidget()
        nl.addWidget(self.notif_list)

        # 5. Floating Dock
        self.dock = QFrame(self)
        self.dock.setObjectName("Panel")
        dk = QHBoxLayout(self.dock)
        dk.setContentsMargins(12, 4, 12, 4)

        for label, app_id in [
            ("Tracker", "tracker"),
            ("Terminal", "terminal"),
            ("Task Mgr", "tasks"),
            ("OS Lab", "oslab"),
            ("Tools & Hub", "tools"),
        ]:
            b = QPushButton(label)
            b.clicked.connect(lambda _, aid=app_id: self.launch_app(aid))
            dk.addWidget(b)

        # Connect Events
        event_bus.dynamic_activity.connect(lambda tag, msg: self.dyn_lbl.setText(f"[{tag}] {msg}"))
        event_bus.notification_pushed.connect(lambda t, m: self.notif_list.addItem(f"{t}: {m}"))

        timer = QTimer(self)
        timer.timeout.connect(self.tick)
        timer.start(1000)
        self.tick()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        self.top_bar.setGeometry(10, 8, w - 20, 40)
        self.dyn_bar.setGeometry(w // 2 - 150, 54, 300, 28)
        self.notif_panel.setGeometry(w - 290, 54, 280, 240)
        self.dock.setGeometry(w // 2 - 260, h - 56, 520, 46)

    def tick(self):
        self.clock_lbl.setText(QDateTime.currentDateTime().toString("hh:mm:ss AP"))
        self.cpu_lbl.setText(f"CPU Usage: {psutil.cpu_percent()}%")
        self.ram_lbl.setText(f"RAM Usage: {psutil.virtual_memory().percent}%")

    def toggle_notifications(self):
        self.notif_panel.setVisible(not self.notif_panel.isVisible())
        self.notif_panel.raise_()

    def run_search(self):
        q = self.cmd_box.text().strip().lower()
        self.cmd_box.clear()
        for key in ("tracker", "terminal", "tasks", "oslab", "tools"):
            if key in q:
                self.launch_app(key)
                return
        event_bus.dynamic_activity.emit("Search", f"No match for '{q}'")

    def switch_ws(self, idx: int):
        self.active_ws = idx
        for win in self.windows:
            win.setVisible(win.workspace_idx == idx)
        event_bus.dynamic_activity.emit("Workspace", f"Switched to Workspace {idx + 1}")

    def launch_app(self, app_id: str):
        user = self.auth.current_user["username"]
        apps = {
            "tracker": ("BizBaa Tracker", lambda: BizBaaTracker(self.vfs, user)),
            "terminal": ("BizBaa Terminal", lambda: BizBaaTerminal(self.vfs, user)),
            "tasks": ("BizBaa Task Manager", lambda: BizBaaTaskManager()),
            "oslab": ("BizBaa OS Lab", lambda: BizBaaOSLab()),
            "tools": ("BizBaa Tools & Hub", lambda: BizBaaUtilities(self.db)),
        }
        if app_id not in apps:
            return
        title, factory = apps[app_id]
        win = BizWindow(app_id, title, factory(), self.active_ws, parent=self)
        offset = (len(self.windows) % 5) * 25
        win.move(250 + offset, 90 + offset)
        win.closed.connect(self.remove_window)
        win.show()
        win.raise_()
        self.windows.append(win)
        event_bus.dynamic_activity.emit("App", f"Opened {title}")

    def remove_window(self, win: BizWindow):
        if win in self.windows:
            self.windows.remove(win)


class BizBaaShell(QStackedWidget):
    def __init__(self, auth: AuthService, vfs: VirtualFileSystem, db: DatabaseManager, theme_mgr: ThemeManager):
        super().__init__()
        self.setWindowTitle("BizBaa OS v2.0")
        self.resize(1200, 760)
        self.login_screen = LoginScreen(auth, lambda: self.setCurrentWidget(self.desktop))
        self.desktop = DesktopEnvironment(auth, vfs, db, theme_mgr, lambda: self.setCurrentWidget(self.login_screen))
        self.addWidget(self.login_screen)
        self.addWidget(self.desktop)