"""Glance - Context-Aware Desktop AI Assistant - System Tray Launcher & Controller."""

from __future__ import annotations

import sys
import threading
import traceback
import uvicorn
from PySide6.QtCore import Qt, QObject, Signal, Slot
from PySide6.QtWidgets import QApplication

# Setup robust exception hooks to prevent silent process termination on Windows
def _global_excepthook(exctype, value, tb):
    print(f"\n[Glance Fatal Error] Uncaught Exception: {exctype.__name__}: {value}", file=sys.stderr)
    traceback.print_tb(tb)
sys.excepthook = _global_excepthook

def _threading_excepthook(args):
    print(f"\n[Glance Thread Error] in {args.thread.name}: {args.exc_type.__name__}: {args.exc_value}", file=sys.stderr)
    if args.exc_traceback:
        traceback.print_tb(args.exc_traceback)
threading.excepthook = _threading_excepthook

from glance.config import get_settings
from glance.core.capture import GlobalCaptureListener, CapturePayload, WindowHelper
from glance.core.tts import get_tts
from glance.ui.settings_dialog import SettingsDialog
from glance.ui.history_dialog import HistoryDialog
from glance.ui.tray import GlanceTrayIcon
from glance.ui.web_overlay import WebOverlay
import glance.api


def run_api():
    uvicorn.run(glance.api.app, host="127.0.0.1", port=8000, log_level="error")


class GlanceAppController(QObject):
    """Orchestrates System Tray, Overlay, and Global Listeners."""

    hotkey_triggered_signal = Signal()
    preselected_hotkey_signal = Signal(object)
    selection_captured_signal = Signal(object)
    move_window_signal = Signal(int, int)
    minimize_signal = Signal()

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        
        # Start API server
        self.api_thread = threading.Thread(target=run_api, daemon=True)
        self.api_thread.start()
        
        # UI Components
        self.overlay = WebOverlay()
        self.tray = GlanceTrayIcon()
        self.settings_dialog = SettingsDialog()
        self.history_dialog = HistoryDialog()

        # Connect internal Qt thread-safe signals
        self.hotkey_triggered_signal.connect(self._on_hotkey_triggered)
        self.preselected_hotkey_signal.connect(self._on_preselected_hotkey)
        self.selection_captured_signal.connect(self._on_selection_captured)
        self.move_window_signal.connect(self._on_move_window)
        self.minimize_signal.connect(self._on_minimize)
        
        # Connect API callbacks
        glance.api.on_open_settings = self._invoke_open_settings
        glance.api.on_close = self._invoke_close
        glance.api.on_minimize = lambda: self.minimize_signal.emit()
        glance.api.on_move_window = lambda dx, dy: self.move_window_signal.emit(dx, dy)
        glance.api.on_resize_window = lambda dw, dh: self.overlay.resize_by(dw, dh)

        # Tray signals
        self.tray.toggle_companion_signal.connect(self._toggle_companion)
        self.tray.open_settings_signal.connect(self._open_settings)
        self.tray.open_history_signal.connect(self._open_history)
        self.tray.manual_capture_signal.connect(self._on_manual_capture)

        # Settings update signal
        self.settings_dialog.settings_updated.connect(self._on_settings_updated)

        # Start Global Capture & Hotkey Listener
        self.listener = GlobalCaptureListener(
            on_hotkey_triggered=lambda: self.hotkey_triggered_signal.emit(),
            on_selection_captured=lambda payload: self.selection_captured_signal.emit(payload),
            on_preselected_hotkey=lambda payload: self.preselected_hotkey_signal.emit(payload),
            is_overlay_open_fn=lambda: self.overlay.isVisible(),
        )
        self.listener.start()

    def start(self) -> None:
        """Starts the application in System Tray mode."""
        self.tray.show()
        settings = get_settings()
        hotkey_upper = settings.hotkey.upper()
        self.tray.notify(
            "✦ Glance Active",
            f"Press {hotkey_upper} to open Glance overlay.\nRight-click tray icon for Settings & History.",
        )

    @Slot()
    def _toggle_companion(self) -> None:
        """Toggles active capture listener."""
        is_active = not self.listener.is_buddy_active
        self.listener.set_buddy_active(is_active)
        self.tray.set_companion_active_state(is_active)

    @Slot()
    def _on_hotkey_triggered(self) -> None:
        """Called when Alt+G is pressed with no pre-highlighted text."""
        if self.overlay.isVisible():
            # If window is already open, pressing Alt+G again does nothing
            return
        payload = self.listener.manual_capture()
        payload.selected_text = ""
        self.listener.set_buddy_active(True)
        self._show_overlay_and_broadcast(payload, waiting_for_selection=True)

    @Slot(object)
    def _on_preselected_hotkey(self, payload: CapturePayload) -> None:
        """Called when Alt+G is pressed with text ALREADY highlighted."""
        if self.overlay.isVisible():
            # If window is already open, pressing Alt+G again does nothing
            return
        self.listener.set_buddy_active(True)
        self._show_overlay_and_broadcast(payload, waiting_for_selection=False)

    @Slot(object)
    def _on_selection_captured(self, payload: CapturePayload) -> None:
        """Called automatically when user highlights text while companion is active."""
        if self.overlay.isVisible():
            glance.api.trigger_capture_broadcast(payload, waiting_for_selection=False)
        else:
            self._show_overlay_and_broadcast(payload, waiting_for_selection=False)

    @Slot()
    def _on_manual_capture(self) -> None:
        """Performs immediate capture from tray menu."""
        payload = self.listener.manual_capture()
        self._show_overlay_and_broadcast(payload, waiting_for_selection=not bool(payload.selected_text))
        
    def _show_overlay_and_broadcast(self, payload: CapturePayload, waiting_for_selection: bool = False):
        # Position and show the web overlay
        self.overlay.display_capture(payload)
        # Broadcast to web UI
        glance.api.trigger_capture_broadcast(payload, waiting_for_selection=waiting_for_selection)

    @Slot(int, int)
    def _on_move_window(self, dx: int, dy: int):
        self.overlay.move_by(dx, dy)

    @Slot()
    def _on_minimize(self):
        self.overlay.showMinimized()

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

    def _invoke_open_settings(self):
        from PySide6.QtCore import QMetaObject, Qt
        QMetaObject.invokeMethod(self, "_open_settings", Qt.QueuedConnection)

    def _invoke_close(self):
        from PySide6.QtCore import QMetaObject, Qt
        QMetaObject.invokeMethod(self.overlay, "hide", Qt.QueuedConnection)

    @Slot()
    def _on_settings_updated(self) -> None:
        """Restarts hotkey hook if hotkey was changed."""
        self.listener.stop()
        self.listener.start()
        settings = get_settings()
        self.tray.action_toggle.setText(f"✦ Active Listening ({settings.hotkey.upper()})")

    def cleanup(self) -> None:
        """Clean shutdown."""
        self.listener.stop()
        get_tts().stop()


def main():
    # Initialize Windows Per-Monitor v2 DPI Awareness before QApplication creation
    WindowHelper.init_dpi_awareness()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Glance")
    app.setApplicationDisplayName("Glance AI")

    controller = GlanceAppController(app)
    controller.start()

    app.aboutToQuit.connect(controller.cleanup)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
