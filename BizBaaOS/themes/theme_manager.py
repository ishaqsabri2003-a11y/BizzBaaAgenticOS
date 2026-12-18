class ThemeManager:
    DARK_QSS = """
    QWidget {
        font-family: 'Segoe UI', 'Inter', sans-serif;
        color: #F8FAFC;
        font-size: 13px;
    }
    #DesktopCanvas {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #0F172A, stop:0.5 #1E1B4B, stop:1 #090D16);
    }
    #TopBar, #DynamicBar, #FloatingDock, #ControlCenter, #NotificationShade {
        background-color: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 14px;
    }
    #AppWindow {
        background-color: rgba(15, 23, 42, 0.92);
        border: 1px solid rgba(148, 163, 184, 0.28);
        border-radius: 12px;
    }
    #WindowTitleBar {
        background-color: rgba(30, 41, 59, 0.85);
        border-top-left-radius: 12px;
        border-top-right-radius: 12px;
        padding: 4px 10px;
    }
    QPushButton {
        background-color: rgba(51, 65, 85, 0.7);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 8px;
        padding: 6px 12px;
    }
    QPushButton:hover {
        background-color: rgba(59, 130, 246, 0.65);
    }
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {
        background-color: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 8px;
        padding: 5px;
    }
    """

    LIGHT_QSS = """
    QWidget {
        font-family: 'Segoe UI', 'Inter', sans-serif;
        color: #0F172A;
        font-size: 13px;
    }
    #DesktopCanvas {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #DBEAFE, stop:0.5 #E0E7FF, stop:1 #F1F5F9);
    }
    #TopBar, #DynamicBar, #FloatingDock, #ControlCenter, #NotificationShade {
        background-color: rgba(255, 255, 255, 0.80);
        border: 1px solid rgba(15, 23, 42, 0.12);
        border-radius: 14px;
    }
    #AppWindow {
        background-color: rgba(255, 255, 255, 0.94);
        border: 1px solid rgba(15, 23, 42, 0.18);
        border-radius: 12px;
    }
    #WindowTitleBar {
        background-color: rgba(241, 245, 249, 0.95);
        border-top-left-radius: 12px;
        border-top-right-radius: 12px;
        padding: 4px 10px;
    }
    QPushButton {
        background-color: rgba(226, 232, 240, 0.85);
        border: 1px solid rgba(15, 23, 42, 0.1);
        border-radius: 8px;
        padding: 6px 12px;
    }
    QPushButton:hover {
        background-color: rgba(59, 130, 246, 0.25);
    }
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {
        background-color: rgba(255, 255, 255, 0.9);
        border: 1px solid rgba(15, 23, 42, 0.2);
        border-radius: 8px;
        padding: 5px;
    }
    """

    def __init__(self):
        self.current = "dark"

    def toggle(self) -> str:
        self.current = "light" if self.current == "dark" else "dark"
        return self.get_stylesheet()

    def get_stylesheet(self) -> str:
        return self.DARK_QSS if self.current == "dark" else self.LIGHT_QSS