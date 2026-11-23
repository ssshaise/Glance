"""Obsidian-styled Mode Selector component with bottom border active states."""

from __future__ import annotations

from typing import Dict
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QLabel


class ModeSelector(QWidget):
    """Horizontal text buttons for switching explanation modes, plus local badge."""

    mode_changed = Signal(str)

    MODES = [
        ("eli5", "😀 ELI5"),
        ("deep_dive", "📺 Technical"),
        ("translate", "A Translate"),
        ("summarize", "📄 Summarize"),
    ]

    def __init__(self, current_mode: str = "deep_dive", parent: QWidget | None = None):
        super().__init__(parent)
        self._current_mode = current_mode
        self._buttons: Dict[str, QPushButton] = {}
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        for mode_key, label in self.MODES:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(30)
            btn.clicked.connect(lambda checked=False, m=mode_key: self.set_mode(m))
            self._buttons[mode_key] = btn
            layout.addWidget(btn)

        layout.addStretch()
        
        # Local Only Badge
        self.lbl_local = QLabel("🖧 LOCAL\nONLY")
        self.lbl_local.setStyleSheet("""
            QLabel {
                background: rgba(16, 185, 129, 0.1);
                color: #10b981;
                border: 1px solid rgba(16, 185, 129, 0.3);
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 8px;
                font-weight: bold;
                text-align: center;
            }
        """)
        self.lbl_local.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_local)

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
                        background: transparent;
                        color: #f8fafc;
                        font-weight: 700;
                        font-size: 11px;
                        border-radius: 0px;
                        border-bottom: 2px solid #7c3aed;
                        padding: 0px 8px;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: transparent;
                        color: #94a3b8;
                        font-weight: 500;
                        font-size: 11px;
                        border-radius: 0px;
                        border-bottom: 2px solid transparent;
                        padding: 0px 8px;
                    }
                    QPushButton:hover {
                        color: #e2e8f0;
                        border-bottom: 2px solid rgba(255, 255, 255, 0.1);
                    }
                """)
