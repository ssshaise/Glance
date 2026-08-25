"""Frameless Always-on-Top Explanation & Chat Overlay Window."""

from __future__ import annotations

import uuid
from typing import Optional, List
from PySide6.QtCore import Qt, QPoint, QThread, Signal, Slot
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
from PySide6.QtGui import QColor, QScreen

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
    """Modern glassmorphic frameless overlay window positioned near cursor."""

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
        self.setFixedHeight(620)
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # Card container with glassmorphic border & shadow
        self.card = QWidget()
        self.card.setStyleSheet("""
            QWidget#overlayCard {
                background-color: #12141d;
                border: 1px solid rgba(124, 58, 237, 0.4);
                border-radius: 16px;
            }
        """)
        self.card.setObjectName("overlayCard")

        # Shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 8)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(10)

        # --- 1. Top Header Bar ---
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        # Logo & App Title
        lbl_logo = QLabel("✦ Glance")
        lbl_logo.setStyleSheet("color: #a78bfa; font-weight: 800; font-size: 14px; letter-spacing: 0.5px;")
        header_layout.addWidget(lbl_logo)

        # Active Window context pill
        self.lbl_window = QLabel("")
        self.lbl_window.setStyleSheet("""
            background: #1a1c28;
            color: #94a3b8;
            font-size: 11px;
            font-weight: 500;
            padding: 3px 8px;
            border-radius: 6px;
            border: 1px solid rgba(255,255,255,0.06);
        """)
        self.lbl_window.setMaximumWidth(200)
        header_layout.addWidget(self.lbl_window)

        header_layout.addStretch()

        # Privacy Badge
        self.lbl_privacy = QLabel("🛡️ Safe")
        self.lbl_privacy.setStyleSheet("color: #10b981; font-size: 10px; font-weight: 600;")
        header_layout.addWidget(self.lbl_privacy)

        # Settings Shortcut Button
        self.btn_settings = QPushButton("⚙️")
        self.btn_settings.setToolTip("Open Settings & Models")
        self.btn_settings.setFixedSize(26, 26)
        self.btn_settings.setStyleSheet("QPushButton { background: #1e2130; border: none; border-radius: 6px; } QPushButton:hover { background: #2a2e42; }")
        self.btn_settings.clicked.connect(self.open_settings_requested.emit)
        header_layout.addWidget(self.btn_settings)

        # TTS Button
        self.btn_tts_all = QPushButton("🔊")
        self.btn_tts_all.setToolTip("Read explanation aloud")
        self.btn_tts_all.setFixedSize(26, 26)
        self.btn_tts_all.setStyleSheet("QPushButton { background: #1e2130; border: none; border-radius: 6px; } QPushButton:hover { background: #7c3aed; }")
        self.btn_tts_all.clicked.connect(self._toggle_tts_all)
        header_layout.addWidget(self.btn_tts_all)

        # Pin Button
        self.btn_pin = QPushButton("📌")
        self.btn_pin.setToolTip("Pin window on top")
        self.btn_pin.setFixedSize(26, 26)
        self.btn_pin.setStyleSheet("QPushButton { background: #1e2130; border: none; border-radius: 6px; } QPushButton:hover { background: #2a2e42; }")
        self.btn_pin.clicked.connect(self._toggle_pin)
        header_layout.addWidget(self.btn_pin)

        # Close Button
        self.btn_close = QPushButton("✕")
        self.btn_close.setToolTip("Close")
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setStyleSheet("QPushButton { background: #1e2130; color: #ef4444; border: none; border-radius: 6px; font-weight: bold; } QPushButton:hover { background: #ef4444; color: #ffffff; }")
        self.btn_close.clicked.connect(self.hide_overlay)
        header_layout.addWidget(self.btn_close)

        card_layout.addLayout(header_layout)

        # --- 2. Mode Selector Bar ---
        self.mode_selector = ModeSelector(current_mode=get_settings().default_mode)
        self.mode_selector.mode_changed.connect(self._on_mode_switched)
        card_layout.addWidget(self.mode_selector)

        # --- 3. Thought Process Drawer ---
        self.thought_drawer = ThoughtDrawer()
        card_layout.addWidget(self.thought_drawer)

        # --- 4. Conversation Scroll Area ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background: transparent;")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(0, 0, 0, 0)
        self.chat_layout.setSpacing(10)
        self.chat_layout.addStretch()

        self.scroll_area.setWidget(self.chat_container)
        card_layout.addWidget(self.scroll_area)

        # Status Bar / Activity Indicator
        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 500;")
        card_layout.addWidget(self.lbl_status)

        # --- 5. Bottom Input Box ---
        input_row = QHBoxLayout()
        input_row.setSpacing(6)

        self.input_query = QLineEdit()
        self.input_query.setPlaceholderText("Ask a follow-up question...")
        self.input_query.setFixedHeight(36)
        self.input_query.returnPressed.connect(self._send_followup)
        input_row.addWidget(self.input_query)

        self.btn_send = QPushButton("Send")
        self.btn_send.setFixedHeight(36)
        self.btn_send.clicked.connect(self._send_followup)
        input_row.addWidget(self.btn_send)

        card_layout.addLayout(input_row)
        main_layout.addWidget(self.card)

    def display_capture(self, payload: CapturePayload) -> None:
        """Called when a new selection is captured from the OS."""
        # 1. Process capture with guardrails & OCR
        selected, page_context, b64_img, guardrail = ContextExtractor.process_capture(payload)

        # Update window title
        short_title = payload.window_title[:28] + "..." if len(payload.window_title) > 28 else payload.window_title
        self.lbl_window.setText(f"📄 {short_title}")

        # Update guardrail badge
        if guardrail.is_blocked:
            self.lbl_privacy.setText("🛡️ Blocked")
            self.lbl_privacy.setStyleSheet("color: #ef4444; font-size: 10px; font-weight: 600;")
            self._show_blocked_message(guardrail.reason or "Sensitive content blocked.")
            self._position_near(payload.cursor_x, payload.cursor_y)
            self.show()
            return
        elif guardrail.redactions:
            self.lbl_privacy.setText("🛡️ Redacted")
            self.lbl_privacy.setStyleSheet("color: #f59e0b; font-size: 10px; font-weight: 600;")
        else:
            self.lbl_privacy.setText("🛡️ Safe")
            self.lbl_privacy.setStyleSheet("color: #10b981; font-size: 10px; font-weight: 600;")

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

        # Add initial user snippet bubble
        user_bubble = ChatBubble(sender="user", text=f"**Selection**:\n{selected}")
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, user_bubble)

        # Add assistant placeholder bubble
        self._current_assistant_bubble = ChatBubble(sender="assistant", text="*Analyzing context and reasoning...*")
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._current_assistant_bubble)

        # Position and show
        self._position_near(payload.cursor_x, payload.cursor_y)
        self.show()
        self.raise_()
        self.activateWindow()

        # Launch Agent Worker
        self._launch_worker(self._current_state)

    def _show_blocked_message(self, reason: str) -> None:
        self._clear_chat()
        bubble = ChatBubble(sender="assistant", text=f"⚠️ **Privacy Shield Activated**\n\n{reason}")
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)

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
        self.lbl_status.setText(status)

    @Slot(str, list, str)
    def _on_plan(self, plan: str, queries: list, page_ctx: str) -> None:
        cat = self._current_state.classification if self._current_state else ""
        self.thought_drawer.update_details(
            plan=plan,
            category=cat,
            search_queries=queries,
            page_context=page_ctx,
        )

    @Slot(str)
    def _on_token(self, token_content: str) -> None:
        if self._current_assistant_bubble:
            self._current_assistant_bubble.set_content(token_content)
        self._scroll_to_bottom()

    @Slot(object)
    def _on_finished(self, final_state: GlanceState) -> None:
        self._current_state = final_state
        self.lbl_status.setText("✅ Complete")
        self.agent_finished_signal.emit()
        self._scroll_to_bottom()

    def _send_followup(self) -> None:
        text = self.input_query.text().strip()
        if not text or not self._current_state:
            return

        self.input_query.clear()

        # Add user query bubble
        user_bubble = ChatBubble(sender="user", text=text)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, user_bubble)

        # Add assistant response bubble
        self._current_assistant_bubble = ChatBubble(sender="assistant", text="*Thinking...*")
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
        
        self._current_assistant_bubble = ChatBubble(sender="assistant", text=f"*Switching to {new_mode.upper()} mode...*")
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._current_assistant_bubble)
        self._scroll_to_bottom()
        self._launch_worker(self._current_state)

    def _toggle_tts_all(self) -> None:
        tts = get_tts()
        if tts.is_speaking:
            tts.stop()
            self.btn_tts_all.setText("🔊")
        else:
            if self._current_state and self._current_state.explanation:
                tts.speak(self._current_state.explanation)
                self.btn_tts_all.setText("⏹️")

    def _toggle_pin(self) -> None:
        self._is_pinned = not self._is_pinned
        if self._is_pinned:
            self.btn_pin.setStyleSheet("QPushButton { background: #7c3aed; color: white; border-radius: 6px; }")
        else:
            self.btn_pin.setStyleSheet("QPushButton { background: #1e2130; border: none; border-radius: 6px; }")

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
