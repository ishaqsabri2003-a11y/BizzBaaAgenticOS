class ThemeManager:
    DARK_QSS = """
    QWidget {
        background-color: #12161F;
        color: #E2E8F0;
        font-family: 'Segoe UI', sans-serif;
        font-size: 13px;
    }
    #DesktopCanvas { background-color: #0D1117; }
    #Panel { background-color: #161B22; border: 1px solid #30363D; border-radius: 8px; }
    #AppWindow { background-color: #161B22; border: 1px solid #3B82F6; border-radius: 8px; }
    #TitleBar { background-color: #21262D; border-top-left-radius: 8px; border-top-right-radius: 8px; }
    QPushButton {
        background-color: #21262D;
        border: 1px solid #30363D;
        border-radius: 6px;
        padding: 5px 10px;
    }
    QPushButton:hover { background-color: #2563EB; color: white; }
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {
        background-color: #0D1117;
        border: 1px solid #30363D;
        border-radius: 6px;
        padding: 4px;
    }
    """

    LIGHT_QSS = """
    QWidget {
        background-color: #F8FAFC;
        color: #0F172A;
        font-family: 'Segoe UI', sans-serif;
        font-size: 13px;
    }
    #DesktopCanvas { background-color: #E2E8F0; }
    #Panel { background-color: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; }
    #AppWindow { background-color: #FFFFFF; border: 1px solid #2563EB; border-radius: 8px; }
    #TitleBar { background-color: #F1F5F9; border-top-left-radius: 8px; border-top-right-radius: 8px; }
    QPushButton {
        background-color: #F1F5F9;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 5px 10px;
    }
    QPushButton:hover { background-color: #2563EB; color: white; }
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 4px;
    }
    """

    def __init__(self):
        self.mode = "dark"

    def toggle(self) -> str:
        self.mode = "light" if self.mode == "dark" else "dark"
        return self.get_stylesheet()

    def get_stylesheet(self) -> str:
        return self.DARK_QSS if self.mode == "dark" else self.LIGHT_QSS