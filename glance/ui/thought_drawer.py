"""Collapsible Thought Process and Research Plan Drawer."""

from __future__ import annotations

from typing import List
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
)


class ThoughtDrawer(QWidget):
    """Collapsible panel showing agent reasoning, category, OCR context, and search queries."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._is_expanded = False
        self._init_ui()

    def _init_ui(self) -> None:
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(4)

        # Header Toggle Button
        self.toggle_btn = QPushButton("🧠 Thought Process & Plan  ▼")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setFixedHeight(26)
        self.toggle_btn.setStyleSheet("""
            QPushButton {
                background: #141620;
                color: #a78bfa;
                font-weight: 600;
                font-size: 11px;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                text-align: left;
                padding-left: 10px;
            }
            QPushButton:hover {
                background: #1a1c28;
                border: 1px solid rgba(255, 255, 255, 0.15);
            }
        """)
        self.toggle_btn.clicked.connect(self.toggle)
        self.layout.addWidget(self.toggle_btn)

        # Content Container (hidden by default)
        self.content_box = QFrame()
        self.content_box.setStyleSheet("""
            QFrame {
                background: #0f1118;
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 8px;
                padding: 6px;
            }
        """)
        self.content_layout = QVBoxLayout(self.content_box)
        self.content_layout.setContentsMargins(8, 8, 8, 8)
        self.content_layout.setSpacing(6)

        # Category & Status Row
        badge_row = QHBoxLayout()
        self.lbl_category = QLabel("Category: Analyzing...")
        self.lbl_category.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: 600;")
        badge_row.addWidget(self.lbl_category)
        badge_row.addStretch()
        self.content_layout.addLayout(badge_row)

        # Plan Text
        self.lbl_plan = QLabel("Plan: Formulating steps...")
        self.lbl_plan.setStyleSheet("color: #cbd5e1; font-size: 11px; line-height: 1.4;")
        self.lbl_plan.setWordWrap(True)
        self.content_layout.addWidget(self.lbl_plan)

        # Search Queries
        self.lbl_search = QLabel("")
        self.lbl_search.setStyleSheet("color: #f59e0b; font-size: 11px;")
        self.lbl_search.setWordWrap(True)
        self.lbl_search.hide()
        self.content_layout.addWidget(self.lbl_search)

        # Extracted Context
        self.lbl_ocr = QLabel("")
        self.lbl_ocr.setStyleSheet("color: #64748b; font-size: 10px; font-family: monospace;")
        self.lbl_ocr.setWordWrap(True)
        self.lbl_ocr.hide()
        self.content_layout.addWidget(self.lbl_ocr)

        self.content_box.hide()
        self.layout.addWidget(self.content_box)

    def toggle(self) -> None:
        self._is_expanded = not self._is_expanded
        if self._is_expanded:
            self.content_box.show()
            self.toggle_btn.setText("🧠 Thought Process & Plan  ▲")
        else:
            self.content_box.hide()
            self.toggle_btn.setText("🧠 Thought Process & Plan  ▼")

    def update_details(
        self,
        plan: str,
        category: str = "",
        search_queries: List[str] | None = None,
        page_context: str = "",
    ) -> None:
        if category:
            self.lbl_category.setText(f"🏷️ Category: {category.upper()}")
        if plan:
            self.lbl_plan.setText(f"📋 **Execution Plan**:\n{plan}")
        
        if search_queries:
            queries_str = ", ".join(f'"{q}"' for q in search_queries)
            self.lbl_search.setText(f"🌐 **Web Search Queries**: {queries_str}")
            self.lbl_search.show()
        else:
            self.lbl_search.hide()

        if page_context:
            snippet = page_context[:160].replace("\n", " ") + "..."
            self.lbl_ocr.setText(f"📄 **Page Context**: {snippet}")
            self.lbl_ocr.show()
        else:
            self.lbl_ocr.hide()
