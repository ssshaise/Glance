"""Frameless Always-on-Top Explanation & Chat Overlay Window (Obsidian UI)."""

from __future__ import annotations

import uuid
from typing import Optional, List
from PySide6.QtCore import Qt, QPoint, QThread, Signal, Slot, QSize
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QGraphicsDropShadowEffect,
    QApplication,
)
from PySide6.QtGui import QColor, QScreen, QPixmap, QPainter

from glance.agent.state import GlanceState
from glance.agent.graph import AgentRunner
from glance.core.capture import CapturePayload
from glance.core.context import ContextExtractor
from glance.core.tts import get_tts
from glance.config import get_settings
from glance.ui.theme import GlanceTheme, MAIN_STYLESHEET
from glance.ui.components.mode_selector import ModeSelector
from glance.ui.components.chat_bubble import ChatBubble
from glance.ui.thought_drawer import ThoughtDrawer


def create_header_icon() -> QPixmap:
    """Creates the purple pill-in-circle icon for the header."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    
    # Outer circle
    painter.setBrush(QColor(124, 58, 237))  # #7c3aed
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(2, 2, 28, 28)
    
    # Inner pills
    painter.setBrush(QColor(255, 255, 255))
    painter.drawRoundedRect(10, 10, 4, 12, 2, 2)
    painter.drawRoundedRect(18, 10, 4, 12, 2, 2)
    
    painter.end()
    return pixmap


class AgentWorker(QThread):
    """Background worker executing LangGraph state graph asynchronously."""
    status_signal = Signal(str)
    plan_signal = Signal(str, list, str)
    token_signal = Signal(str)
    finished_signal = Signal(object)

    def __init__(self, state: GlanceState, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state

    def run(self) -> None:
        final_state = AgentRunner.run_stream(
            state=self.state,
            on_status=lambda s: self.status_signal.emit(s),
            on_plan=lambda p, q, c: self.plan_signal.emit(p, q, c),
            on_token=lambda t: self.token_signal.emit(t),
        )
        self.finished_signal.emit(final_state)


class ExplanationOverlay(QWidget):
    """Modern glassmorphic frameless overlay window matching Obsidian aesthetic."""

    open_settings_requested = Signal()
    agent_started_signal = Signal()
    agent_finished_signal = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(MAIN_STYLESHEET)

        self._drag_pos = QPoint()
        self._is_pinned = False
        self._current_state: Optional[GlanceState] = None
        self._worker: Optional[AgentWorker] = None
        self._current_assistant_bubble: Optional[ChatBubble] = None

        self.setFixedWidth(540)
        self.setFixedHeight(680)
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # Card container 
        self.card = QWidget()
        self.card.setStyleSheet("""
            QWidget#overlayCard {
                background-color: #0d0d12;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 12px;
            }
        """)
        self.card.setObjectName("overlayCard")

        # Shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(40)
        shadow.setColor(QColor(0, 0, 0, 220))
        shadow.setOffset(0, 10)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # --- 1. Top Header Bar ---
        header_widget = QWidget()
        header_widget.setStyleSheet("background-color: transparent;")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(20, 20, 20, 16)
        header_layout.setSpacing(12)

        # Logo
        lbl_logo = QLabel()
        lbl_logo.setPixmap(create_header_icon().scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        header_layout.addWidget(lbl_logo)

        # Title and Status VStack
        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        
        lbl_title = QLabel("Obsidian Agent")
        lbl_title.setStyleSheet("color: #f8fafc; font-weight: 800; font-size: 16px; letter-spacing: -0.5px; border: none;")
        title_layout.addWidget(lbl_title)
        
        self.lbl_status = QLabel("🟢 Capturing Context")
        self.lbl_status.setStyleSheet("color: #10b981; font-weight: 500; font-size: 12px; border: none;")
        title_layout.addWidget(self.lbl_status)
        
        header_layout.addLayout(title_layout)
        header_layout.addStretch()

        # Pin Button
        self.btn_pin = QPushButton("📌")
        self.btn_pin.setToolTip("Pin window on top")
        self.btn_pin.setFixedSize(26, 26)
        self.btn_pin.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; border: none; font-size: 14px; } QPushButton:hover { color: #f8fafc; }")
        self.btn_pin.clicked.connect(self._toggle_pin)
        header_layout.addWidget(self.btn_pin)

        # Close Button
        self.btn_close = QPushButton("✕")
        self.btn_close.setToolTip("Close")
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; border: none; font-size: 14px; font-weight: bold; } QPushButton:hover { color: #ef4444; }")
        self.btn_close.clicked.connect(self.hide_overlay)
        header_layout.addWidget(self.btn_close)

        card_layout.addWidget(header_widget)

        # Separator
        sep1 = QWidget()
        sep1.setFixedHeight(1)
        sep1.setStyleSheet("background-color: rgba(255, 255, 255, 0.05);")
        card_layout.addWidget(sep1)

        # --- 2. Conversation Scroll Area ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background: transparent;")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(16, 16, 16, 16)
        self.chat_layout.setSpacing(16)
        self.chat_layout.addStretch()

        self.scroll_area.setWidget(self.chat_container)
        card_layout.addWidget(self.scroll_area)

        # Separator
        sep2 = QWidget()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet("background-color: rgba(255, 255, 255, 0.05);")
        card_layout.addWidget(sep2)

        # --- 3. Bottom Controls Area ---
        bottom_widget = QWidget()
        bottom_widget.setStyleSheet("background-color: #111116; border-bottom-left-radius: 12px; border-bottom-right-radius: 12px;")
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(16, 12, 16, 16)
        bottom_layout.setSpacing(12)

        # Mode Selector Bar
        self.mode_selector = ModeSelector(current_mode=get_settings().default_mode)
        self.mode_selector.mode_changed.connect(self._on_mode_switched)
        bottom_layout.addWidget(self.mode_selector)

        # Input Box Row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_query = QLineEdit()
        self.input_query.setPlaceholderText("Ask follow-up...")
        self.input_query.setFixedHeight(44)
        self.input_query.setStyleSheet("""
            QLineEdit {
                background-color: #0a0a0f;
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                padding: 10px 14px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border: 1px solid rgba(124, 58, 237, 0.6);
            }
        """)
        self.input_query.returnPressed.connect(self._send_followup)
        input_row.addWidget(self.input_query)

        self.btn_send = QPushButton("↑")
        self.btn_send.setFixedSize(40, 40)
        self.btn_send.setStyleSheet("""
            QPushButton {
                background: #a78bfa;
                color: #ffffff;
                font-size: 20px;
                font-weight: bold;
                border-radius: 6px;
                padding-bottom: 2px;
            }
            QPushButton:hover {
                background: #8b5cf6;
            }
        """)
        self.btn_send.clicked.connect(self._send_followup)
        input_row.addWidget(self.btn_send)

        bottom_layout.addLayout(input_row)
        card_layout.addWidget(bottom_widget)
        
        main_layout.addWidget(self.card)

    def display_capture(self, payload: CapturePayload) -> None:
        """Called when a new selection is captured from the OS."""
        self.lbl_status.setText("🟢 Capturing Context")
        
        # 1. Process capture with guardrails & OCR
        selected, page_context, b64_img, guardrail = ContextExtractor.process_capture(payload)

        # Fallback if no text selected
        if not selected:
            selected = "(No text highlighted - analyzing entire active screen)"

        # Initialize State
        session_id = f"sess_{uuid.uuid4().hex[:10]}"
        mode = self.mode_selector.get_mode()

        self._current_state = GlanceState(
            session_id=session_id,
            selected_text=selected,
            window_title=payload.window_title,
            page_context=page_context,
            screenshot_b64=b64_img,
            mode=mode,
        )

        # Clear chat container
        self._clear_chat()

        # Add initial user snippet bubble (TARGET CONTEXT)
        user_bubble = ChatBubble(sender="user", text=selected, mode=mode)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, user_bubble)

        # Add assistant placeholder bubble (Technical Analysis)
        self._current_assistant_bubble = ChatBubble(sender="assistant", text="*Analyzing context and reasoning...*", mode=mode)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._current_assistant_bubble)

        # Position and show
        self._position_near(payload.cursor_x, payload.cursor_y)
        self.show()
        self.raise_()
        self.activateWindow()

        # Launch Agent Worker
        self._launch_worker(self._current_state)

    def _launch_worker(self, state: GlanceState) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.terminate()

        self.agent_started_signal.emit()
        self._worker = AgentWorker(state, self)
        self._worker.status_signal.connect(self._on_status)
        self._worker.plan_signal.connect(self._on_plan)
        self._worker.token_signal.connect(self._on_token)
        self._worker.finished_signal.connect(self._on_finished)
        self._worker.start()

    @Slot(str)
    def _on_status(self, status: str) -> None:
        # We don't display status in the UI natively anymore beyond the top title bar
        pass

    @Slot(str, list, str)
    def _on_plan(self, plan: str, queries: list, page_ctx: str) -> None:
        pass

    @Slot(str)
    def _on_token(self, token_content: str) -> None:
        if self._current_assistant_bubble:
            self._current_assistant_bubble.set_content(token_content)
        self._scroll_to_bottom()

    @Slot(object)
    def _on_finished(self, final_state: GlanceState) -> None:
        self._current_state = final_state
        self.lbl_status.setText("✅ Analysis Complete")
        self.agent_finished_signal.emit()
        self._scroll_to_bottom()

    def _send_followup(self) -> None:
        text = self.input_query.text().strip()
        if not text or not self._current_state:
            return

        self.input_query.clear()

        # Since it's a chat, the user message needs to just be text, not a Target Context block
        # For simplicity in this demo, we'll append text right to the conversation
        user_msg = QWidget()
        lbl = QLabel(f"**You:** {text}")
        lbl.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: 500;")
        lbl.setWordWrap(True)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, lbl)

        # Add assistant response bubble
        self._current_assistant_bubble = ChatBubble(sender="assistant", text="*Thinking...*", mode=self.mode_selector.get_mode())
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._current_assistant_bubble)
        self._scroll_to_bottom()

        # Update state with follow up
        self._current_state.user_query = text
        self._launch_worker(self._current_state)

    def _on_mode_switched(self, new_mode: str) -> None:
        if not self._current_state:
            return
        self._current_state.mode = new_mode
        self._current_state.user_query = f"Please re-explain in {new_mode.upper()} mode."
        
        self._current_assistant_bubble = ChatBubble(sender="assistant", text=f"*Switching to {new_mode.upper()} mode...*", mode=new_mode)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._current_assistant_bubble)
        self._scroll_to_bottom()
        self._launch_worker(self._current_state)

    def _toggle_pin(self) -> None:
        self._is_pinned = not self._is_pinned
        if self._is_pinned:
            self.btn_pin.setStyleSheet("QPushButton { background: transparent; color: #a78bfa; border: none; font-size: 14px; }")
        else:
            self.btn_pin.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; border: none; font-size: 14px; } QPushButton:hover { color: #f8fafc; }")

    def hide_overlay(self) -> None:
        get_tts().stop()
        self.hide()

    def _clear_chat(self) -> None:
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _scroll_to_bottom(self) -> None:
        QApplication.processEvents()
        sb = self.scroll_area.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _position_near(self, cx: int, cy: int) -> None:
        screen = QApplication.primaryScreen().geometry()
        target_x = cx + 24
        target_y = cy + 24

        # Screen boundary clamping
        if target_x + self.width() > screen.right() - 20:
            target_x = max(20, cx - self.width() - 20)
        if target_y + self.height() > screen.bottom() - 20:
            target_y = max(20, screen.bottom() - self.height() - 20)

        self.move(target_x, target_y)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() == Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
