from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget


class BizWindow(QFrame):
    closed = Signal(object)

    def __init__(self, app_id: str, title: str, content: QWidget, workspace_idx: int, parent=None):
        super().__init__(parent)
        self.app_id = app_id
        self.title_text = title
        self.workspace_idx = workspace_idx
        self._drag_pos: QPoint | None = None
        self._saved_geo = None

        self.setObjectName("AppWindow")
        self.resize(640, 420)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 6)
        root.setSpacing(4)

        # Clean, simple Title Bar
        self.title_bar = QFrame()
        self.title_bar.setObjectName("TitleBar")
        bar = QHBoxLayout(self.title_bar)
        bar.setContentsMargins(10, 4, 8, 4)

        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: bold; background: transparent;")
        bar.addWidget(lbl)
        bar.addStretch()

        controls = [
            ("Left", lambda: self.snap("left")),
            ("Right", lambda: self.snap("right")),
            ("Max", self.toggle_max),
            ("X", self.close_safely),
        ]
        for text, action in controls:
            btn = QPushButton(text)
            btn.setFixedHeight(24)
            if text == "X":
                btn.setStyleSheet("background-color: #DC2626; color: white; font-weight: bold;")
            btn.clicked.connect(action)
            bar.addWidget(btn)

        root.addWidget(self.title_bar)
        root.addWidget(content, 1)

    def snap(self, side: str):
        if not self.parent():
            return
        w, h = self.parent().width(), self.parent().height() - 120
        if side == "left":
            self.setGeometry(10, 56, w // 2 - 15, h)
        elif side == "right":
            self.setGeometry(w // 2 + 5, 56, w // 2 - 15, h)

    def toggle_max(self):
        if not self.parent():
            return
        if self._saved_geo:
            self.setGeometry(self._saved_geo)
            self._saved_geo = None
        else:
            self._saved_geo = self.geometry()
            self.setGeometry(10, 56, self.parent().width() - 20, self.parent().height() - 120)

    def close_safely(self):
        self.hide()
        self.closed.emit(self)

    def mousePressEvent(self, event):
        self.raise_()
        if event.button() == Qt.LeftButton and self.title_bar.underMouse():
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None