import sys
from PySide6.QtWidgets import QApplication
from database.database import DatabaseManager
from security.authentication import AuthService
from os_engine.algorithms import VirtualFileSystem
from themes.theme_manager import ThemeManager
from core.event_manager import event_bus
from shell.desktop import BizBaaShell


def main():
    app = QApplication(sys.argv)

    db = DatabaseManager("bizbaa_os.db")
    auth = AuthService(db)
    vfs = VirtualFileSystem(db)
    theme_mgr = ThemeManager()

    app.setStyleSheet(theme_mgr.get_stylesheet())
    event_bus.theme_changed.connect(app.setStyleSheet)

    shell = BizBaaShell(auth, vfs, db, theme_mgr)
    shell.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()