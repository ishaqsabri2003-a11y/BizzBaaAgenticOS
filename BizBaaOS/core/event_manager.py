from PySide6.QtCore import QObject, Signal


class EventBus(QObject):
    notification_pushed = Signal(str, str)       # title, message
    dynamic_activity = Signal(str, str)          # icon/tag, status text
    workspace_changed = Signal(int)              # workspace index
    app_launched = Signal(str)                   # app_id
    app_closed = Signal(str)                     # app_id
    theme_changed = Signal(str)                  # stylesheet
    focus_mode_changed = Signal(str)             # profile name


event_bus = EventBus()