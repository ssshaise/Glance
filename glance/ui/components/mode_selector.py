"""Pill-based Mode Selector component."""

from __future__ import annotations

from typing import Dict
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton


class ModeSelector(QWidget):
    """Pill button group for switching explanation modes."""

    mode_changed = Signal(str)

    MODES = [
        ("eli5", "🧒 ELI5"),
        ("deep_dive", "🔬 Deep Dive"),
        ("code", "💻 Code Logic"),
        ("translate", "🌐 Translate"),
        ("summarize", "📝 Summary"),
    ]

    def __init__(self, current_mode: str = "deep_dive", parent: QWidget | None = None):
        super().__init__(parent)
        self._current_mode = current_mode
        self._buttons: Dict[str, QPushButton] = {}
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        for mode_key, label in self.MODES:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda checked=False, m=mode_key: self.set_mode(m))
            self._buttons[mode_key] = btn
            layout.addWidget(btn)

        layout.addStretch()
        self._update_styles()

    def set_mode(self, mode: str) -> None:
        if mode in self._buttons and mode != self._current_mode:
            self._current_mode = mode
            self._update_styles()
            self.mode_changed.emit(mode)

    def get_mode(self) -> str:
        return self._current_mode

    def _update_styles(self) -> None:
        for mode_key, btn in self._buttons.items():
            if mode_key == self._current_mode:
                btn.setStyleSheet("""
                    QPushButton {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7c3aed, stop:1 #6366f1);
                        color: #ffffff;
                        font-weight: 700;
                        font-size: 11px;
                        border-radius: 14px;
                        padding: 2px 12px;
                        border: 1px solid rgba(255, 255, 255, 0.2);
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: #161822;
                        color: #94a3b8;
                        font-weight: 500;
                        font-size: 11px;
                        border-radius: 14px;
                        padding: 2px 10px;
                        border: 1px solid rgba(255, 255, 255, 0.08);
                    }
                    QPushButton:hover {
                        background: #1e2130;
                        color: #f8fafc;
                        border: 1px solid rgba(255, 255, 255, 0.15);
                    }
                """)
