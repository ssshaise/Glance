"""Visual Screen Pointing Beacon for Glance (Inspired by HeyClicky).

Renders a glowing, animated beacon and callout pill pointing directly at
specific UI elements, buttons, and sections on the user's screen.
"""

from __future__ import annotations

import ctypes
from typing import Optional
from PySide6.QtCore import Qt, QTimer, QPoint, QRectF
from PySide6.QtWidgets import QWidget, QApplication, QLabel, QVBoxLayout
from PySide6.QtGui import QPainter, QColor, QBrush, QPen, QRadialGradient, QFont


class ScreenPointerOverlay(QWidget):
    """Frameless click-through beacon that points to specific screen coordinates."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.NoFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self._pulse_radius = 24.0
        self._pulse_growing = True
        self._target_x = 0
        self._target_y = 0
        self._label = ""

        # Sizing around beacon point
        self.setFixedSize(220, 110)

        # Pulse animation timer (30 FPS)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)
        self._anim_timer.timeout.connect(self._step_animation)

        # Auto-dismiss timer (default 8 seconds)
        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.setInterval(8000)
        self._dismiss_timer.timeout.connect(self.hide_pointer)

    def point_at(self, screen_x: int, screen_y: int, label: str = "") -> None:
        """Positions the beacon at the given physical screen coordinates and displays it."""
        self._target_x = screen_x
        self._target_y = screen_y
        self._label = label.strip()

        # Center the widget so beacon origin (40, 55) lands exactly on (screen_x, screen_y)
        widget_x = screen_x - 40
        widget_y = screen_y - 55

        # Screen boundary clamping
        screen_obj = QApplication.screenAt(QPoint(screen_x, screen_y)) or QApplication.primaryScreen()
        if screen_obj:
            geom = screen_obj.geometry()
            widget_x = max(geom.left(), min(widget_x, geom.right() - self.width()))
            widget_y = max(geom.top(), min(widget_y, geom.bottom() - self.height()))

        self.move(widget_x, widget_y)
        self.show()
        self.raise_()

        # Ensure Windows click-through style
        try:
            hwnd = int(self.winId())
            extended_style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
            ctypes.windll.user32.SetWindowLongW(
                hwnd, -20, extended_style | 0x20 | 0x80000
            )  # WS_EX_TRANSPARENT | WS_EX_LAYERED
        except Exception:
            pass

        self._anim_timer.start()
        self._dismiss_timer.start()
        self.update()

    def hide_pointer(self) -> None:
        """Hides and stops animations."""
        self._anim_timer.stop()
        self._dismiss_timer.stop()
        self.hide()

    def _step_animation(self) -> None:
        """Updates pulsing ring radius."""
        if self._pulse_growing:
            self._pulse_radius += 0.8
            if self._pulse_radius >= 32.0:
                self._pulse_growing = False
        else:
            self._pulse_radius -= 0.8
            if self._pulse_radius <= 20.0:
                self._pulse_growing = True
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Center of the beacon inside the 220x110 widget
        cx = 40.0
        cy = 55.0

        # 1. Outer pulsing radial glow
        gradient = QRadialGradient(cx, cy, self._pulse_radius)
        gradient.setColorAt(0.0, QColor(168, 85, 247, 180))  # Purple/violet glow
        gradient.setColorAt(0.6, QColor(59, 130, 246, 120))  # Electric blue
        gradient.setColorAt(1.0, QColor(59, 130, 246, 0))
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx - self._pulse_radius, cy - self._pulse_radius, self._pulse_radius * 2, self._pulse_radius * 2))

        # 2. Outer ring
        ring_pen = QPen(QColor(168, 85, 247, 240), 2.5)
        painter.setPen(ring_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(cx - 14, cy - 14, 28, 28))

        # 3. Inner solid bright dot
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 250))
        painter.drawEllipse(QRectF(cx - 5, cy - 5, 10, 10))

        # 4. Connecting line and pill label if label exists
        if self._label:
            # Line connecting beacon to label
            line_pen = QPen(QColor(168, 85, 247, 200), 1.5, Qt.DashLine)
            painter.setPen(line_pen)
            painter.drawLine(int(cx + 12), int(cy - 12), int(cx + 30), int(cy - 24))

            # Label Pill Box
            pill_rect = QRectF(cx + 30, cy - 38, 140, 28)
            painter.setPen(QPen(QColor(168, 85, 247, 220), 1.2))
            painter.setBrush(QColor(15, 18, 25, 230))
            painter.drawRoundedRect(pill_rect, 14, 14)

            # Label Text
            painter.setPen(QColor(248, 250, 252))
            font = QFont("Segoe UI", 9, QFont.Bold)
            painter.setFont(font)
            display_text = self._label if len(self._label) <= 18 else self._label[:16] + ".."
            painter.drawText(pill_rect, Qt.AlignCenter, f"✦ {display_text}")

        painter.end()
