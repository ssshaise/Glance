"""Standalone Research History Dialog for Glance."""

from __future__ import annotations

import datetime
from typing import Optional, Dict, Any
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QScrollArea,
    QFrame,
    QSplitter,
    QTextBrowser,
)

from glance.db.database import get_database
from glance.ui.theme import MAIN_STYLESHEET, render_markdown_to_html


class HistoryDialog(QDialog):
    """Standalone dialog for viewing research history and past captured sessions."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Glance — Research History")
        self.resize(880, 600)
        self.setStyleSheet(MAIN_STYLESHEET)
        self._init_ui()
        self.refresh_history()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Top search row
        search_row = QHBoxLayout()
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("🔍 Search past explanations, snippets, or documents...")
        self.history_search.textChanged.connect(self.refresh_history)
        search_row.addWidget(self.history_search)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setObjectName("secondaryBtn")
        btn_refresh.clicked.connect(self.refresh_history)
        search_row.addWidget(btn_refresh)
        layout.addLayout(search_row)

        # Splitter: Left session cards, Right details
        splitter = QSplitter(Qt.Horizontal)

        self.session_scroll = QScrollArea()
        self.session_scroll.setWidgetResizable(True)
        self.session_scroll.setMinimumWidth(300)
        self.session_list_container = QWidget()
        self.session_list_layout = QVBoxLayout(self.session_list_container)
        self.session_list_layout.setContentsMargins(0, 0, 8, 0)
        self.session_list_layout.setSpacing(8)
        self.session_list_layout.addStretch()
        self.session_scroll.setWidget(self.session_list_container)
        splitter.addWidget(self.session_scroll)

        self.detail_card = QWidget()
        self.detail_card.setStyleSheet("background: #12141c; border-radius: 10px; border: 1px solid rgba(255,255,255,0.06);")
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setContentsMargins(16, 16, 16, 16)

        self.lbl_detail_title = QLabel("Select a session on the left to view details")
        self.lbl_detail_title.setStyleSheet("color: #a78bfa; font-weight: 700; font-size: 14px;")
        detail_layout.addWidget(self.lbl_detail_title)

        self.detail_browser = QTextBrowser()
        self.detail_browser.setOpenExternalLinks(True)
        self.detail_browser.setStyleSheet("background: transparent; border: none;")
        detail_layout.addWidget(self.detail_browser)

        splitter.addWidget(self.detail_card)
        splitter.setSizes([320, 560])
        layout.addWidget(splitter)

    def refresh_history(self) -> None:
        query = self.history_search.text().strip() if hasattr(self, "history_search") else ""
        db = get_database()
        sessions = db.get_sessions(query=query, limit=50)

        while self.session_list_layout.count() > 1:
            item = self.session_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not sessions:
            lbl_empty = QLabel("No research sessions recorded yet.\nHighlight text while Glance is active to start!")
            lbl_empty.setStyleSheet("color: #64748b; font-style: italic; padding: 20px;")
            lbl_empty.setAlignment(Qt.AlignCenter)
            self.session_list_layout.insertWidget(0, lbl_empty)
            return

        for sess in sessions:
            card = self._create_session_card(sess)
            self.session_list_layout.insertWidget(self.session_list_layout.count() - 1, card)

    def _create_session_card(self, sess: Dict[str, Any]) -> QWidget:
        card = QFrame()
        card.setCursor(Qt.PointingHandCursor)
        card.setStyleSheet("""
            QFrame {
                background: #1a1c28;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 10px;
            }
            QFrame:hover {
                background: #242738;
                border: 1px solid #7c3aed;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        w_title = sess.get("window_title", "Desktop") or "Desktop"
        lbl_w = QLabel(w_title[:22] + "..." if len(w_title) > 22 else w_title)
        lbl_w.setStyleSheet("color: #cbd5e1; font-weight: 600; font-size: 11px;")
        top_row.addWidget(lbl_w)
        top_row.addStretch()

        cat = sess.get("classification", "prose") or "prose"
        lbl_cat = QLabel(cat.upper())
        lbl_cat.setStyleSheet("background: #1e2130; color: #38bdf8; font-size: 9px; font-weight: 700; padding: 2px 6px; border-radius: 4px;")
        top_row.addWidget(lbl_cat)
        layout.addLayout(top_row)

        snippet = sess.get("selected_text", "")
        lbl_snip = QLabel(snippet[:60] + "..." if len(snippet) > 60 else snippet)
        lbl_snip.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(lbl_snip)

        dt = datetime.datetime.fromtimestamp(sess.get("created_at", 0)).strftime("%b %d, %H:%M")
        lbl_time = QLabel(dt)
        lbl_time.setStyleSheet("color: #64748b; font-size: 10px;")
        layout.addWidget(lbl_time)

        card.mousePressEvent = lambda e, s=sess: self._display_session_detail(s)
        return card

    def _display_session_detail(self, sess: Dict[str, Any]) -> None:
        title = sess.get("window_title", "Desktop")
        self.lbl_detail_title.setText(f"📄 {title} — [{sess.get('classification', 'prose').upper()}]")
        
        md_content = f"""
### Highlighted Snippet:
```
{sess.get('selected_text', '')}
```

### Explanation ({sess.get('mode', 'deep_dive').upper()} Mode):
{sess.get('full_explanation', '')}
        """
        self.detail_browser.setHtml(render_markdown_to_html(md_content))
