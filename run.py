"""Glance AI Cursor Companion - System Tray Launcher & Controller."""

from __future__ import annotations

import sys
from PySide6.QtCore import Qt, QObject, Signal, Slot
from PySide6.QtWidgets import QApplication

from glance.config import get_settings
from glance.core.capture import GlobalCaptureListener, CapturePayload, WindowHelper
from glance.core.tts import get_tts
from glance.ui.buddy import CursorBuddy
from glance.ui.overlay import ExplanationOverlay
from glance.ui.settings_dialog import SettingsDialog
from glance.ui.history_dialog import HistoryDialog
from glance.ui.tray import GlanceTrayIcon


class GlanceAppController(QObject):
    """Orchestrates System Tray, Cursor Buddy, Overlay, and Global Listeners."""

    hotkey_triggered_signal = Signal()
    preselected_hotkey_signal = Signal(object)
    selection_captured_signal = Signal(object)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        
        # UI Components
        self.buddy = CursorBuddy()
        self.overlay = ExplanationOverlay()
        self.tray = GlanceTrayIcon()
        self.settings_dialog = SettingsDialog()
        self.history_dialog = HistoryDialog()

        # Connect internal Qt thread-safe signals
        self.hotkey_triggered_signal.connect(self._on_hotkey_triggered)
        self.preselected_hotkey_signal.connect(self._on_preselected_hotkey)
        self.selection_captured_signal.connect(self._on_selection_captured)

        # Tray signals
        self.tray.toggle_companion_signal.connect(self._toggle_companion)
        self.tray.open_settings_signal.connect(self._open_settings)
        self.tray.open_history_signal.connect(self._open_history)
        self.tray.manual_capture_signal.connect(self._on_manual_capture)

        # Overlay signals
        self.overlay.open_settings_requested.connect(self._open_settings)
        self.overlay.agent_started_signal.connect(lambda: self.buddy.set_thinking(True))
        self.overlay.agent_finished_signal.connect(lambda: self.buddy.set_thinking(False))

        # Settings update signal
        self.settings_dialog.settings_updated.connect(self._on_settings_updated)

        # Start Global Capture & Hotkey Listener
        self.listener = GlobalCaptureListener(
            on_hotkey_triggered=lambda: self.hotkey_triggered_signal.emit(),
            on_selection_captured=lambda payload: self.selection_captured_signal.emit(payload),
            on_preselected_hotkey=lambda payload: self.preselected_hotkey_signal.emit(payload),
        )
        self.listener.start()

    def start(self) -> None:
        """Starts the application in System Tray mode."""
        self.tray.show()
        settings = get_settings()
        hotkey_upper = settings.hotkey.upper()
        self.tray.notify(
            "✦ Glance AI Companion Active",
            f"Press {hotkey_upper} to summon your cursor mascot.\nRight-click tray icon for Settings & History.",
        )

    @Slot()
    def _toggle_companion(self) -> None:
        """Toggles buddy hovering state."""
        is_awake = self.buddy.toggle()
        self.listener.set_buddy_active(is_awake)
        self.tray.set_companion_active_state(is_awake)

    @Slot()
    def _on_hotkey_triggered(self) -> None:
        """Called when Alt+G is pressed with no pre-highlighted text."""
        self._toggle_companion()

    @Slot(object)
    def _on_preselected_hotkey(self, payload: CapturePayload) -> None:
        """Called when Alt+G is pressed with text ALREADY highlighted."""
        # Awaken buddy to follow cursor
        if not self.buddy.is_awakened():
            self.buddy.awaken()
            self.listener.set_buddy_active(True)
            self.tray.set_companion_active_state(True)
        # Immediately display explanation overlay
        self.overlay.display_capture(payload)

    @Slot(object)
    def _on_selection_captured(self, payload: CapturePayload) -> None:
        """Called automatically when user highlights text while mascot is active."""
        # Immediately show overlay without asking for permission!
        self.overlay.display_capture(payload)

    @Slot()
    def _on_manual_capture(self) -> None:
        """Performs immediate capture from tray menu."""
        if not self.buddy.is_awakened():
            self.buddy.awaken()
            self.listener.set_buddy_active(True)
            self.tray.set_companion_active_state(True)
        payload = self.listener.manual_capture()
        self.overlay.display_capture(payload)

    @Slot()
    def _open_settings(self) -> None:
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    @Slot()
    def _open_history(self) -> None:
        self.history_dialog.refresh_history()
        self.history_dialog.show()
        self.history_dialog.raise_()
        self.history_dialog.activateWindow()

    @Slot()
    def _on_settings_updated(self) -> None:
        """Restarts hotkey hook if hotkey was changed."""
        self.listener.stop()
        self.listener.start()
        settings = get_settings()
        self.tray.action_toggle.setText(f"✦ Companion Active ({settings.hotkey.upper()})")

    def cleanup(self) -> None:
        """Clean shutdown."""
        self.listener.stop()
        get_tts().stop()


def main():
    app = QApplication(sys.argv)
    # Don't quit when popup windows close — stay in system tray!
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Glance")
    app.setApplicationDisplayName("Glance AI Cursor Companion")

    controller = GlanceAppController(app)
    controller.start()

    app.aboutToQuit.connect(controller.cleanup)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
