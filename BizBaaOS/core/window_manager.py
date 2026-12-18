from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget


class BizWindow(QFrame):
    closed = Signal(str)
    focused = Signal(object)

    def __init__(self, app_id: str, title: str, content_widget: QWidget, workspace_idx: int, parent=None):
        super().__init__(parent)
        self.app_id = app_id
        self.title_text = title
        self.workspace_idx = workspace_idx
        self._drag_pos: QPoint | None = None
        self._normal_geo = None
        self.setObjectName("AppWindow")
        self.resize(680, 440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.setSpacing(0)

        # Title Bar
        self.title_bar = QFrame()
        self.title_bar.setObjectName("WindowTitleBar")
        tb_layout = QHBoxLayout(self.title_bar)
        tb_layout.setContentsMargins(10, 4, 8, 4)

        self.title_lbl = QLabel(f"  {title}")
        self.title_lbl.setStyleSheet("font-weight: bold;")
        tb_layout.addWidget(self.title_lbl)
        tb_layout.addStretch()

        # Snap & Window Controls
        for label, tip, slot in [
            ("◧", "Snap Left", lambda: self.snap("left")),
            ("◨", "Snap Right", lambda: self.snap("right")),
            ("—", "Minimize", self.hide),
            ("□", "Maximize/Restore", self.toggle_maximize),
            ("✕", "Close", self.close_window),
        ]:
            btn = QPushButton(label)
            btn.setToolTip(tip)
            btn.setFixedSize(26, 24)
            if label == "✕":
                btn.setStyleSheet("background-color: rgba(239, 68, 68, 0.75); border-radius: 6px;")
            btn.clicked.connect(slot)
            tb_layout.addWidget(btn)

        layout.addWidget(self.title_bar)
        layout.addWidget(content_widget, 1)

    def snap(self, mode: str):
        if not self.parent():
            return
        pw = self.parent().width()
        ph = self.parent().height() - 125
        top_offset = 54
        if mode == "left":
            self.setGeometry(12, top_offset, pw // 2 - 18, ph)
        elif mode == "right":
            self.setGeometry(pw // 2 + 6, top_offset, pw // 2 - 18, ph)

    def toggle_maximize(self):
        if not self.parent():
            return
        if self._normal_geo:
            self.setGeometry(self._normal_geo)
            self._normal_geo = None
        else:
            self._normal_geo = self.geometry()
            self.setGeometry(12, 54, self.parent().width() - 24, self.parent().height() - 125)

    def close_window(self):
        self.hide()
        self.closed.emit(self.app_id)
        self.deleteLater()

    def mousePressEvent(self, event):
        self.raise_()
        self.focused.emit(self)
        if event.button() == Qt.LeftButton and self.title_bar.underMouse():
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None