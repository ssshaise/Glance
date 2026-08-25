"""Floating Cursor Buddy Mascot that continuously hovers next to the mouse cursor."""

from __future__ import annotations

import ctypes
from typing import Optional
from PySide6.QtCore import Qt, QTimer, QPoint, Signal
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QLabel,
    QGraphicsDropShadowEffect,
    QApplication,
)
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QRadialGradient

from glance.core.capture import WindowHelper


class CursorBuddy(QWidget):
    """Sleek glowing companion mascot that continuously tracks and hovers near the mouse cursor."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.NoFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        # Transparent for mouse events so text highlighting is never blocked
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.setFixedSize(94, 34)
        self._is_active = False
        self._target_offset_x = 18
        self._target_offset_y = 18

        # 33 FPS Tracking Timer for fluid cursor following
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._track_cursor)

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self.pill = QWidget()
        self.pill.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1a152e, stop:1 #0e1017);
                border: 1.5px solid #8b5cf6;
                border-radius: 13px;
            }
        """)
        pill_layout = QHBoxLayout(self.pill)
        pill_layout.setContentsMargins(8, 2, 8, 2)
        pill_layout.setSpacing(6)

        # Mascot glowing icon & label
        self.lbl_icon = QLabel("✦")
        self.lbl_icon.setStyleSheet("color: #a78bfa; font-size: 13px; font-weight: 800;")
        pill_layout.addWidget(self.lbl_icon)

        self.lbl_text = QLabel("Glance")
        self.lbl_text.setStyleSheet("color: #f8fafc; font-size: 11px; font-weight: 700; letter-spacing: 0.5px;")
        pill_layout.addWidget(self.lbl_text)

        # Drop shadow glow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(139, 92, 246, 140))
        shadow.setOffset(0, 2)
        self.pill.setGraphicsEffect(shadow)

        layout.addWidget(self.pill)

    def awaken(self) -> None:
        """Starts cursor tracking and shows the mascot."""
        self._is_active = True
        self._track_cursor()
        self.show()
        self.raise_()
        self._timer.start()

        # Ensure Windows click-through style
        try:
            hwnd = int(self.winId())
            extended_style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, extended_style | 0x20 | 0x80000)  # WS_EX_TRANSPARENT | WS_EX_LAYERED
        except Exception:
            pass

    def sleep(self) -> None:
        """Stops tracking and hides the mascot."""
        self._is_active = False
        self._timer.stop()
        self.hide()

    def toggle(self) -> bool:
        """Toggles between awakened and sleeping states."""
        if self._is_active:
            self.sleep()
            return False
        else:
            self.awaken()
            return True

    def is_awakened(self) -> bool:
        return self._is_active

    def set_thinking(self, thinking: bool) -> None:
        if thinking:
            self.lbl_text.setText("Thinking...")
            self.pill.setStyleSheet("""
                QWidget {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1a2238, stop:1 #0b111e);
                    border: 1.5px solid #06b6d4;
                    border-radius: 13px;
                }
            """)
        else:
            self.lbl_text.setText("Glance")
            self.pill.setStyleSheet("""
                QWidget {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1a152e, stop:1 #0e1017);
                    border: 1.5px solid #8b5cf6;
                    border-radius: 13px;
                }
            """)

    def _track_cursor(self) -> None:
        if not self._is_active:
            return

        cx, cy = WindowHelper.get_cursor_position()
        target_x = cx + self._target_offset_x
        target_y = cy + self._target_offset_y

        # Screen boundary clamping
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.geometry()
            if target_x + self.width() > geom.right() - 5:
                target_x = cx - self.width() - 8
            if target_y + self.height() > geom.bottom() - 5:
                target_y = cy - self.height() - 8

        self.move(target_x, target_y)
