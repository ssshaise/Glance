"""Chat message bubble widgets customized for Obsidian Agent aesthetic."""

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

    def __init__(self, sender: str, text: str, mode: str = "deep_dive", parent: QWidget | None = None):
        super().__init__(parent)
        self.sender = sender
        self.raw_text = text
        self.mode = mode
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 4, 0, 4)
        main_layout.setSpacing(4)

        if self.sender == "user":
            # "TARGET CONTEXT" card
            self.card = QWidget()
            self.card.setStyleSheet("""
                QWidget {
                    background-color: transparent;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                }
            """)
            card_layout = QVBoxLayout(self.card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(6)

            top_row = QHBoxLayout()
            badge = QLabel("TARGET CONTEXT")
            badge.setStyleSheet("color: #94a3b8; font-weight: 700; font-size: 11px; letter-spacing: 0.5px; border: none;")
            top_row.addWidget(badge)
            top_row.addStretch()
            
            self.btn_copy = QPushButton("📄")
            self.btn_copy.setToolTip("Copy selection")
            self.btn_copy.setFixedSize(22, 22)
            self.btn_copy.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 11px; color: #94a3b8; } QPushButton:hover { background: rgba(255,255,255,0.1); border-radius: 4px; color: #f8fafc; }")
            self.btn_copy.clicked.connect(self._copy_text)
            top_row.addWidget(self.btn_copy)
            card_layout.addLayout(top_row)
            
            # Content
            self.browser = QTextBrowser()
            self.browser.setOpenExternalLinks(True)
            self.browser.setStyleSheet("background: transparent; border: none; padding: 0px;")
            
            # Use the theme's markdown renderer so it wraps it nicely in the code block
            clean_text = self.raw_text.replace('**Selection**:\n', '')
            formatted = f"```javascript\n{clean_text}\n```"
            self.browser.setHtml(render_markdown_to_html(formatted))
            card_layout.addWidget(self.browser)
            
            main_layout.addWidget(self.card)

        else:
            # Assistant response bubble
            self.card = QWidget()
            self.card.setStyleSheet("background: transparent; border: none;")
            card_layout = QVBoxLayout(self.card)
            card_layout.setContentsMargins(12, 12, 12, 12)
            card_layout.setSpacing(6)

            # Header row with title
            top_row = QHBoxLayout()
            
            # Dynamic header based on mode
            title = "✨ Technical Analysis"
            if self.mode == "eli5":
                title = "✨ Simple Explanation"
            elif self.mode == "translate":
                title = "✨ Translation"
            elif self.mode == "summarize":
                title = "✨ Summary"
                
            badge = QLabel(title)
            badge.setStyleSheet("color: #f8fafc; font-weight: 700; font-size: 14px; border: none;")
            top_row.addWidget(badge)
            top_row.addStretch()

            # TTS Read Aloud button (keeping it discreet on the right)
            self.btn_tts = QPushButton("🔊")
            self.btn_tts.setToolTip("Read aloud")
            self.btn_tts.setFixedSize(22, 22)
            self.btn_tts.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 11px; color: #94a3b8; } QPushButton:hover { background: rgba(255,255,255,0.1); border-radius: 4px; color: #f8fafc; }")
            self.btn_tts.clicked.connect(self._speak_text)
            top_row.addWidget(self.btn_tts)

            card_layout.addLayout(top_row)

            # Content Browser
            self.browser = QTextBrowser()
            self.browser.setOpenExternalLinks(True)
            self.browser.setStyleSheet("background: transparent; border: none; padding: 0px;")
            self.browser.setHtml(render_markdown_to_html(self.raw_text))
            card_layout.addWidget(self.browser)
            
            # Follow-up Actions Row (mocked buttons)
            if self.mode == "deep_dive":
                actions_row = QHBoxLayout()
                actions_row.setSpacing(8)
                actions_row.setContentsMargins(0, 8, 0, 0)
                
                btn1 = QPushButton("Explain the spread operator")
                btn1.setStyleSheet("QPushButton { background: transparent; border: 1px solid rgba(255, 255, 255, 0.1); color: #cbd5e1; font-weight: 500; font-size: 11px; border-radius: 4px; padding: 4px 10px; } QPushButton:hover { background: rgba(255,255,255,0.05); }")
                
                btn2 = QPushButton("Optimize for deep objects")
                btn2.setStyleSheet("QPushButton { background: transparent; border: 1px solid rgba(255, 255, 255, 0.1); color: #cbd5e1; font-weight: 500; font-size: 11px; border-radius: 4px; padding: 4px 10px; } QPushButton:hover { background: rgba(255,255,255,0.05); }")
                
                actions_row.addWidget(btn1)
                actions_row.addWidget(btn2)
                actions_row.addStretch()
                card_layout.addLayout(actions_row)

            main_layout.addWidget(self.card)

    def set_content(self, text: str) -> None:
        """Updates text dynamically during streaming."""
        self.raw_text = text
        if hasattr(self, "browser"):
            self.browser.setHtml(render_markdown_to_html(text))

    def _copy_text(self) -> None:
        clipboard = QApplication.clipboard()
        # Clean up Markdown ticks before copying
        clean_text = self.raw_text.replace('**Selection**:\n', '').strip()
        clipboard.setText(clean_text)
        self.btn_copy.setText("✓")

    def _speak_text(self) -> None:
        tts = get_tts()
        if tts.is_speaking:
            tts.stop()
            self.btn_tts.setText("🔊")
        else:
            tts.speak(self.raw_text)
            self.btn_tts.setText("⏹️")
