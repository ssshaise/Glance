import socket
from PySide6.QtCore import Qt, QPoint, QUrl
from PySide6.QtWidgets import QWidget, QVBoxLayout, QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

def get_overlay_url() -> str:
    """Uses Vite dev server if active, otherwise falls back to FastAPI production server."""
    try:
        with socket.create_connection(("127.0.0.1", 5173), timeout=0.08):
            return "http://localhost:5173"
    except Exception:
        pass
    return "http://127.0.0.1:8000"


class WebOverlay(QWidget):
    def __init__(self, url=None, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.setMinimumSize(380, 420)
        self.setMaximumSize(1600, 1200)
        self.resize(460, 600)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        target_url = url or get_overlay_url()
        self.browser = QWebEngineView()
        self.browser.page().setBackgroundColor(Qt.transparent)
        self.browser.setUrl(QUrl(target_url))
        
        self.layout.addWidget(self.browser)
        self._drag_pos = QPoint()

    def display_capture(self, payload):
        """Called by controller to show the window."""
        self._position_near(payload.cursor_x, payload.cursor_y)
        self.show()
        self.raise_()
        self.activateWindow()

    def move_by(self, dx: int, dy: int) -> None:
        """Smoothly shifts window position by (dx, dy)."""
        self.move(self.x() + dx, self.y() + dy)

    def resize_by(self, dw: int, dh: int) -> None:
        """Smoothly resizes window by (dw, dh)."""
        new_w = max(380, min(1600, self.width() + dw))
        new_h = max(420, min(1200, self.height() + dh))
        self.resize(new_w, new_h)

    def _position_near(self, cx: int, cy: int) -> None:
        screen_obj = QApplication.screenAt(QPoint(cx, cy)) or QApplication.primaryScreen()
        if not screen_obj:
            return
        # availableGeometry respects Windows taskbar and system docks
        screen = screen_obj.availableGeometry()
        target_x = cx + 20
        target_y = cy + 20

        if target_x + self.width() > screen.right() - 16:
            target_x = max(screen.left() + 16, cx - self.width() - 20)
        if target_y + self.height() > screen.bottom() - 16:
            target_y = max(screen.top() + 16, screen.bottom() - self.height() - 16)
        if target_x < screen.left() + 16:
            target_x = screen.left() + 16
        if target_y < screen.top() + 16:
            target_y = screen.top() + 16

        self.move(target_x, target_y)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        super().keyPressEvent(event)
