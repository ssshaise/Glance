"""Chat message bubble widgets for multi-turn dialogue."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTextBrowser,
    QPushButton,
    QApplication,
)
from glance.ui.theme import render_markdown_to_html
from glance.core.tts import get_tts


class ChatBubble(QWidget):
    """A message bubble inside the overlay conversation stream."""

    def __init__(self, sender: str, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.sender = sender
        self.raw_text = text
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        if self.sender == "user":
            # Right aligned user bubble
            row_layout = QHBoxLayout()
            row_layout.addStretch()

            user_card = QWidget()
            user_card.setStyleSheet("""
                QWidget {
                    background-color: #242738;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 12px;
                    border-bottom-right-radius: 2px;
                }
            """)
            card_layout = QVBoxLayout(user_card)
            card_layout.setContentsMargins(12, 8, 12, 8)

            lbl = QLabel(self.raw_text)
            lbl.setStyleSheet("color: #f8fafc; font-size: 12px; font-weight: 500;")
            lbl.setWordWrap(True)
            lbl.setMaximumWidth(380)
            card_layout.addWidget(lbl)

            row_layout.addWidget(user_card)
            main_layout.addLayout(row_layout)

        else:
            # Assistant response bubble
            self.card = QWidget()
            self.card.setStyleSheet("""
                QWidget {
                    background-color: #161822;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 12px;
                }
            """)
            card_layout = QVBoxLayout(self.card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(6)

            # Header row with title & action buttons
            top_row = QHBoxLayout()
            badge = QLabel("✦ GLANCE")
            badge.setStyleSheet("color: #a78bfa; font-weight: 700; font-size: 10px; letter-spacing: 0.5px;")
            top_row.addWidget(badge)
            top_row.addStretch()

            # Copy button
            self.btn_copy = QPushButton("📋")
            self.btn_copy.setToolTip("Copy response")
            self.btn_copy.setFixedSize(22, 22)
            self.btn_copy.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 11px; } QPushButton:hover { background: rgba(255,255,255,0.1); border-radius: 4px; }")
            self.btn_copy.clicked.connect(self._copy_text)
            top_row.addWidget(self.btn_copy)

            # TTS Read Aloud button
            self.btn_tts = QPushButton("🔊")
            self.btn_tts.setToolTip("Read aloud")
            self.btn_tts.setFixedSize(22, 22)
            self.btn_tts.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 11px; } QPushButton:hover { background: rgba(255,255,255,0.1); border-radius: 4px; }")
            self.btn_tts.clicked.connect(self._speak_text)
            top_row.addWidget(self.btn_tts)

            card_layout.addLayout(top_row)

            # Content Browser
            self.browser = QTextBrowser()
            self.browser.setOpenExternalLinks(True)
            self.browser.setStyleSheet("background: transparent; border: none; padding: 0px;")
            self.browser.setHtml(render_markdown_to_html(self.raw_text))
            card_layout.addWidget(self.browser)

            main_layout.addWidget(self.card)

    def set_content(self, text: str) -> None:
        """Updates text dynamically during streaming."""
        self.raw_text = text
        if hasattr(self, "browser"):
            self.browser.setHtml(render_markdown_to_html(text))

    def _copy_text(self) -> None:
        clipboard = QApplication.clipboard()
        clipboard.setText(self.raw_text)
        self.btn_copy.setText("✓")

    def _speak_text(self) -> None:
        tts = get_tts()
        if tts.is_speaking:
            tts.stop()
            self.btn_tts.setText("🔊")
        else:
            tts.speak(self.raw_text)
            self.btn_tts.setText("⏹️")
