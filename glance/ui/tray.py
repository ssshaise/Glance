"""System Tray Icon and Context Menu for Glance."""

from __future__ import annotations

from typing import Optional, Callable
from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import (
    QSystemTrayIcon,
    QMenu,
    QApplication,
)
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QAction

from glance.config import get_settings


def create_default_tray_icon() -> QIcon:
    """Generates a high-res glowing purple ✦ tray icon pixmap."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    # Background glowing circle
    painter.setBrush(QColor(124, 58, 237))  # Electric violet
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(4, 4, 56, 56)

    # Inner dark contrast circle
    painter.setBrush(QColor(15, 17, 24))
    painter.drawEllipse(8, 8, 48, 48)

    # Sparkle ✦ text
    painter.setPen(QColor(167, 139, 250))  # Light violet
    font = QFont("Segoe UI", 26, QFont.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "✦")

    painter.end()
    return QIcon(pixmap)


class GlanceTrayIcon(QSystemTrayIcon):
    """Manages the Windows System Tray lifecycle, menu, and state toggle."""

    toggle_companion_signal = Signal()
    open_settings_signal = Signal()
    open_history_signal = Signal()
    manual_capture_signal = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.setIcon(create_default_tray_icon())
        self.setToolTip("✦ Glance — Context-Aware AI Spotlight")
        self._init_menu()
        self.activated.connect(self._on_tray_activated)

    def _init_menu(self) -> None:
        self.menu = QMenu()
        self.menu.setStyleSheet("""
            QMenu {
                background-color: #161822;
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 6px;
            }
            QMenu::item {
                padding: 8px 24px;
                border-radius: 4px;
                font-size: 12px;
                font-family: 'Segoe UI', sans-serif;
            }
            QMenu::item:selected {
                background-color: #7c3aed;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background: rgba(255, 255, 255, 0.08);
                margin: 4px 8px;
            }
        """)

        # Toggle Action
        settings = get_settings()
        hotkey_str = settings.hotkey.upper()
        self.action_toggle = QAction(f"✦ Active Listening ({hotkey_str})", self)
        self.action_toggle.setCheckable(True)
        self.action_toggle.setChecked(False)
        self.action_toggle.triggered.connect(self.toggle_companion_signal.emit)
        self.menu.addAction(self.action_toggle)

        self.menu.addSeparator()

        # Settings
        action_settings = QAction("⚙️ Settings...", self)
        action_settings.triggered.connect(self.open_settings_signal.emit)
        self.menu.addAction(action_settings)

        # History
        action_history = QAction("📚 Research History...", self)
        action_history.triggered.connect(self.open_history_signal.emit)
        self.menu.addAction(action_history)

        # Manual Capture
        action_capture = QAction("📸 Snip / Capture Selection", self)
        action_capture.triggered.connect(self.manual_capture_signal.emit)
        self.menu.addAction(action_capture)

        self.menu.addSeparator()

        # Exit
        action_exit = QAction("❌ Exit Glance", self)
        action_exit.triggered.connect(QApplication.quit)
        self.menu.addAction(action_exit)

        self.setContextMenu(self.menu)

    def set_companion_active_state(self, active: bool) -> None:
        """Updates the checkmark state in the tray menu."""
        self.action_toggle.setChecked(active)
        if active:
            self.setToolTip("✦ Glance — Active (Highlight text or press Alt+G)")
        else:
            self.setToolTip("✦ Glance — Ready (Press Alt+G)")

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            self.toggle_companion_signal.emit()

    def notify(self, title: str, message: str) -> None:
        """Displays a native Windows balloon notification."""
        self.showMessage(title, message, QSystemTrayIcon.Information, 3000)
