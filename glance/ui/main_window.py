"""Main Desktop Management Window for Glance."""

from __future__ import annotations

import datetime
from typing import Optional, List, Dict, Any
from PySide6.QtCore import Qt, Signal, Slot, QThread
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QLineEdit,
    QComboBox,
    QCheckBox,
    QSlider,
    QScrollArea,
    QFrame,
    QMessageBox,
    QSplitter,
    QTextBrowser,
    QApplication,
)

from glance.config import get_settings, get_settings_manager, ProviderType, SensitivityType
from glance.agent.providers import LLMFactory
from glance.db.database import get_database
from glance.ui.theme import GlanceTheme, MAIN_STYLESHEET, render_markdown_to_html


class ConnectionTestWorker(QThread):
    """Async worker to test LLM connectivity without freezing the UI."""

    result_signal = Signal(bool, str)

    def __init__(self, provider: str, api_key: str, model: str, base_url: str):
        super().__init__()
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    def run(self) -> None:
        success, msg = LLMFactory.test_connection(
            provider=self.provider,  # type: ignore
            api_key=self.api_key,
            model=self.model,
            base_url=self.base_url,
        )
        self.result_signal.emit(success, msg)


class GlanceMainWindow(QMainWindow):
    """Main dashboard window with History, Settings, and Help."""

    capture_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Glance — Context-Aware AI Assistant")
        self.resize(960, 680)
        self.setStyleSheet(MAIN_STYLESHEET)
        self._test_worker: Optional[ConnectionTestWorker] = None
        self._init_ui()
        self.refresh_history()

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(14)

        # --- Top Dashboard Banner ---
        top_bar = QHBoxLayout()
        
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_app_name = QLabel("✦ Glance AI Dashboard")
        lbl_app_name.setStyleSheet("color: #1c1917; font-family: 'Georgia', serif; font-size: 24px; font-weight: bold; text-transform: uppercase; border-bottom: 2px solid #c2410c; padding-bottom: 4px;")
        title_box.addWidget(lbl_app_name)

        settings = get_settings()
        lbl_subtitle = QLabel(f"AI assistant • Global Hotkey: {settings.hotkey.upper()}")
        lbl_subtitle.setStyleSheet("color: #44403c; font-size: 12px; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase; letter-spacing: 1px;")
        title_box.addWidget(lbl_subtitle)
        top_bar.addLayout(title_box)

        top_bar.addStretch()

        # Status Indicator Pill
        self.status_pill = QLabel("🟢 Background Listener Active")
        self.status_pill.setStyleSheet("""
            background: #ffffff;
            color: #15803d;
            font-family: 'Helvetica Neue', sans-serif;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
            padding: 6px 14px;
            border-radius: 0px;
            border: 1px solid #1c1917;
        """)
        top_bar.addWidget(self.status_pill)

        # Quick Trigger Capture Button
        btn_trigger = QPushButton("📸 Snip / Capture Now")
        btn_trigger.setCursor(Qt.PointingHandCursor)
        btn_trigger.clicked.connect(self.capture_requested.emit)
        top_bar.addWidget(btn_trigger)

        main_layout.addLayout(top_bar)

        # --- Main Tab Widget ---
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_history_tab(), "📚 Research History")
        self.tabs.addTab(self._build_settings_tab(), "⚙️ Settings & Models")
        self.tabs.addTab(self._build_help_tab(), "💡 Quick Guide")
        main_layout.addWidget(self.tabs)

    # -------------------------------------------------------------
    # 1. HISTORY TAB
    # -------------------------------------------------------------
    def _build_history_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Search Bar Row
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

        # Splitter: List on Left, Detail Viewer on Right
        splitter = QSplitter(Qt.Horizontal)

        # Session List Scroll Area
        self.session_scroll = QScrollArea()
        self.session_scroll.setWidgetResizable(True)
        self.session_scroll.setMinimumWidth(320)
        self.session_list_container = QWidget()
        self.session_list_layout = QVBoxLayout(self.session_list_container)
        self.session_list_layout.setContentsMargins(0, 0, 8, 0)
        self.session_list_layout.setSpacing(8)
        self.session_list_layout.addStretch()
        self.session_scroll.setWidget(self.session_list_container)
        splitter.addWidget(self.session_scroll)

        # Detail Viewer Pane
        self.detail_card = QWidget()
        self.detail_card.setStyleSheet("background: #ffffff; border-radius: 0px; border: 1px solid #1c1917;")
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setContentsMargins(16, 16, 16, 16)

        self.lbl_detail_title = QLabel("Select a session on the left to view details")
        self.lbl_detail_title.setStyleSheet("color: #1c1917; font-weight: bold; font-family: 'Helvetica Neue', sans-serif; font-size: 13px; text-transform: uppercase; border-bottom: 1px solid #1c1917; padding-bottom: 8px;")
        detail_layout.addWidget(self.lbl_detail_title)

        self.detail_browser = QTextBrowser()
        self.detail_browser.setOpenExternalLinks(True)
        self.detail_browser.setStyleSheet("background: transparent; border: none;")
        detail_layout.addWidget(self.detail_browser)

        splitter.addWidget(self.detail_card)
        splitter.setSizes([340, 560])

        layout.addWidget(splitter)
        return tab

    def refresh_history(self) -> None:
        """Reloads sessions from SQLite."""
        query = self.history_search.text().strip() if hasattr(self, "history_search") else ""
        db = get_database()
        sessions = db.get_sessions(query=query, limit=50)

        # Clear existing list items
        while self.session_list_layout.count() > 1:
            item = self.session_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not sessions:
            lbl_empty = QLabel("No research sessions recorded yet.\nPress Alt+G and highlight text to start!")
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
                background: #ffffff;
                border: 1px solid #1c1917;
                border-radius: 0px;
                padding: 10px;
            }
            QFrame:hover {
                background: #f4f1ea;
                border: 1px solid #c2410c;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Top row: Window Title & Category Badge
        top_row = QHBoxLayout()
        w_title = sess.get("window_title", "Desktop") or "Desktop"
        lbl_w = QLabel(w_title[:24] + "..." if len(w_title) > 24 else w_title)
        lbl_w.setStyleSheet("color: #1c1917; font-weight: bold; font-family: 'Georgia', serif; font-size: 14px;")
        top_row.addWidget(lbl_w)
        top_row.addStretch()

        cat = sess.get("classification", "prose") or "prose"
        lbl_cat = QLabel(cat.upper())
        lbl_cat.setStyleSheet("background: #1c1917; color: #ffffff; font-family: 'Helvetica Neue', sans-serif; font-size: 9px; font-weight: bold; text-transform: uppercase; padding: 2px 6px; border-radius: 0px;")
        top_row.addWidget(lbl_cat)
        layout.addLayout(top_row)

        # Selected text snippet preview
        snippet = sess.get("selected_text", "")
        lbl_snip = QLabel(snippet[:60] + "..." if len(snippet) > 60 else snippet)
        lbl_snip.setStyleSheet("color: #44403c; font-family: 'Georgia', serif; font-size: 12px; font-style: italic;")
        layout.addWidget(lbl_snip)

        # Timestamp
        dt = datetime.datetime.fromtimestamp(sess.get("created_at", 0)).strftime("%b %d, %H:%M")
        lbl_time = QLabel(dt)
        lbl_time.setStyleSheet("color: #78716c; font-family: 'Helvetica Neue', sans-serif; font-size: 10px; text-transform: uppercase;")
        layout.addWidget(lbl_time)

        # Mouse click loads detail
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

    # -------------------------------------------------------------
    # 2. SETTINGS TAB
    # -------------------------------------------------------------
    def _build_settings_tab(self) -> QWidget:
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        settings = get_settings()

        # Section 1: Active LLM Provider Selection
        sec1 = self._create_section_box("🤖 LLM Engine Selection")
        s1_layout = QVBoxLayout(sec1)

        row_p = QHBoxLayout()
        row_p.addWidget(QLabel("Active Provider:"))
        self.combo_provider = QComboBox()
        self.combo_provider.addItems([
            "Google Gemini (Cloud)",
            "OpenAI (Cloud)",
            "Anthropic Claude (Cloud)",
            "Groq LPU (Ultra-Fast Cloud)",
            "Ollama (Local LLM)",
            "LM Studio / Local OpenAI",
        ])
        provider_map = {
            "gemini": 0, "openai": 1, "anthropic": 2, "groq": 3, "ollama": 4, "local_openai": 5
        }
        self.combo_provider.setCurrentIndex(provider_map.get(settings.active_provider, 0))
        self.combo_provider.currentIndexChanged.connect(self._on_provider_combo_changed)
        row_p.addWidget(self.combo_provider)
        s1_layout.addLayout(row_p)
        layout.addWidget(sec1)

        # Section 2: Provider Credentials & Endpoints
        self.sec2 = self._create_section_box("🔑 API Keys & Local Endpoints")
        s2_layout = QVBoxLayout(self.sec2)

        # Gemini
        self.input_gemini_key = self._create_input_row(s2_layout, "Gemini API Key:", settings.gemini_api_key, is_password=True)
        self.input_gemini_model = self._create_input_row(s2_layout, "Gemini Model:", settings.gemini_model)

        # OpenAI
        self.input_openai_key = self._create_input_row(s2_layout, "OpenAI API Key:", settings.openai_api_key, is_password=True)
        self.input_openai_model = self._create_input_row(s2_layout, "OpenAI Model:", settings.openai_model)

        # Anthropic
        self.input_anthropic_key = self._create_input_row(s2_layout, "Anthropic API Key:", settings.anthropic_api_key, is_password=True)
        self.input_anthropic_model = self._create_input_row(s2_layout, "Anthropic Model:", settings.anthropic_model)

        # Groq
        self.input_groq_key = self._create_input_row(s2_layout, "Groq API Key:", settings.groq_api_key, is_password=True)
        self.input_groq_model = self._create_input_row(s2_layout, "Groq Model:", settings.groq_model)

        # Tavily Search
        self.input_tavily_key = self._create_input_row(s2_layout, "Tavily Search API Key:", settings.tavily_api_key, is_password=True)

        # Ollama Local
        self.input_ollama_url = self._create_input_row(s2_layout, "Ollama Base URL:", settings.ollama_base_url)
        self.input_ollama_model = self._create_input_row(s2_layout, "Ollama Model:", settings.ollama_model)

        # Local OpenAI / LM Studio
        self.input_local_openai_url = self._create_input_row(s2_layout, "LM Studio / Local URL:", settings.local_openai_url)
        self.input_local_openai_model = self._create_input_row(s2_layout, "Local Model Name:", settings.local_openai_model)

        # Test Connection Button & Status Banner
        test_row = QHBoxLayout()
        self.btn_test = QPushButton("⚡ Test Connection Now")
        self.btn_test.setObjectName("secondaryBtn")
        self.btn_test.clicked.connect(self._run_connection_test)
        test_row.addWidget(self.btn_test)

        self.lbl_test_result = QLabel("")
        self.lbl_test_result.setStyleSheet("font-family: 'Helvetica Neue', sans-serif; font-size: 11px; font-weight: bold; text-transform: uppercase;")
        test_row.addWidget(self.lbl_test_result)
        test_row.addStretch()
        s2_layout.addLayout(test_row)

        layout.addWidget(self.sec2)

        # Section 3: App Controls & Privacy Guardrails
        sec3 = self._create_section_box("🛡️ Hotkey & Privacy Guardrails")
        s3_layout = QVBoxLayout(sec3)

        self.input_hotkey = self._create_input_row(s3_layout, "Global Hotkey:", settings.hotkey)

        row_sens = QHBoxLayout()
        row_sens.addWidget(QLabel("Privacy Sensitivity:"))
        self.combo_sensitivity = QComboBox()
        self.combo_sensitivity.addItems([
            "Auto-Redact (Auto mask PII & API keys)",
            "Block & Alert (Notify if sensitive)",
            "Strict Blacklist (Block credential apps)",
            "Disabled (No filtering)",
        ])
        sens_map = {
            "auto_redact": 0, "block_and_alert": 1, "strict_blacklist": 2, "disabled": 3
        }
        self.combo_sensitivity.setCurrentIndex(sens_map.get(settings.guardrail_sensitivity, 0))
        row_sens.addWidget(self.combo_sensitivity)
        s3_layout.addLayout(row_sens)

        self.chk_tts = QCheckBox("Enable Text-To-Speech (TTS) Voice Narration")
        self.chk_tts.setChecked(settings.tts_enabled)
        s3_layout.addWidget(self.chk_tts)

        layout.addWidget(sec3)

        # Save Button
        btn_save = QPushButton("💾 Save All Settings")
        btn_save.setFixedHeight(40)
        btn_save.clicked.connect(self._save_settings)
        layout.addWidget(btn_save)

        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.addWidget(scroll)
        return tab

    def _create_section_box(self, title: str) -> QFrame:
        box = QFrame()
        box.setStyleSheet("""
            QFrame {
                background: #ffffff;
                border: 1px solid #1c1917;
                border-radius: 0px;
                padding: 16px;
            }
        """)
        return box

    def _create_input_row(
        self, layout: QVBoxLayout, label: str, value: str, is_password: bool = False
    ) -> QLineEdit:
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setFixedWidth(160)
        row.addWidget(lbl)

        line_edit = QLineEdit(value)
        if is_password:
            line_edit.setEchoMode(QLineEdit.Password)
        row.addWidget(line_edit)
        layout.addLayout(row)
        return line_edit

    def _on_provider_combo_changed(self, index: int) -> None:
        self.lbl_test_result.setText("")

    def _run_connection_test(self) -> None:
        idx = self.combo_provider.currentIndex()
        providers = ["gemini", "openai", "anthropic", "groq", "ollama", "local_openai"]
        chosen = providers[idx]

        self.btn_test.setEnabled(False)
        self.lbl_test_result.setText("⏳ Testing connection...")
        self.lbl_test_result.setStyleSheet("color: #c2410c; font-family: 'Helvetica Neue', sans-serif; font-size: 11px; font-weight: bold; text-transform: uppercase;")

        api_key = ""
        model = ""
        base_url = ""

        if chosen == "gemini":
            api_key = self.input_gemini_key.text().strip()
            model = self.input_gemini_model.text().strip()
        elif chosen == "openai":
            api_key = self.input_openai_key.text().strip()
            model = self.input_openai_model.text().strip()
        elif chosen == "anthropic":
            api_key = self.input_anthropic_key.text().strip()
            model = self.input_anthropic_model.text().strip()
        elif chosen == "groq":
            api_key = self.input_groq_key.text().strip()
            model = self.input_groq_model.text().strip()
        elif chosen == "ollama":
            base_url = self.input_ollama_url.text().strip()
            model = self.input_ollama_model.text().strip()
        elif chosen == "local_openai":
            base_url = self.input_local_openai_url.text().strip()
            model = self.input_local_openai_model.text().strip()

        self._test_worker = ConnectionTestWorker(chosen, api_key, model, base_url)
        self._test_worker.result_signal.connect(self._on_test_result)
        self._test_worker.start()

    @Slot(bool, str)
    def _on_test_result(self, success: bool, message: str) -> None:
        self.btn_test.setEnabled(True)
        if success:
            self.lbl_test_result.setText(f"✅ {message}")
            self.lbl_test_result.setStyleSheet("color: #15803d; font-family: 'Helvetica Neue', sans-serif; font-size: 11px; font-weight: bold; text-transform: uppercase;")
        else:
            self.lbl_test_result.setText(f"❌ {message}")
            self.lbl_test_result.setStyleSheet("color: #b91c1c; font-family: 'Helvetica Neue', sans-serif; font-size: 11px; font-weight: bold; text-transform: uppercase;")

    def _save_settings(self) -> None:
        mgr = get_settings_manager()
        providers = ["gemini", "openai", "anthropic", "groq", "ollama", "local_openai"]
        sensitivities = ["auto_redact", "block_and_alert", "strict_blacklist", "disabled"]

        mgr.update(
            active_provider=providers[self.combo_provider.currentIndex()],
            gemini_api_key=self.input_gemini_key.text().strip(),
            gemini_model=self.input_gemini_model.text().strip(),
            openai_api_key=self.input_openai_key.text().strip(),
            openai_model=self.input_openai_model.text().strip(),
            anthropic_api_key=self.input_anthropic_key.text().strip(),
            anthropic_model=self.input_anthropic_model.text().strip(),
            groq_api_key=self.input_groq_key.text().strip(),
            groq_model=self.input_groq_model.text().strip(),
            tavily_api_key=self.input_tavily_key.text().strip(),
            ollama_base_url=self.input_ollama_url.text().strip(),
            ollama_model=self.input_ollama_model.text().strip(),
            local_openai_url=self.input_local_openai_url.text().strip(),
            local_openai_model=self.input_local_openai_model.text().strip(),
            hotkey=self.input_hotkey.text().strip(),
            guardrail_sensitivity=sensitivities[self.combo_sensitivity.currentIndex()],
            tts_enabled=self.chk_tts.isChecked(),
        )
        QMessageBox.information(self, "Settings Saved", "Your settings have been saved successfully!")

    # -------------------------------------------------------------
    # 3. HELP TAB
    # -------------------------------------------------------------
    def _build_help_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 20, 20, 20)

        guide_html = """
        <div style="color: #1c1917; font-family: 'Georgia', serif; line-height: 1.7; font-size: 14px;">
            <h2 style="color: #1c1917; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase; border-bottom: 2px solid #c2410c; padding-bottom: 4px;">✦ How to use Glance AI</h2>
            
            <h3 style="color: #c2410c; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase;">1. Activation</h3>
            <p>Press <code>Alt+G</code> anywhere on Windows (in a PDF viewer, IDE, browser, Word document, etc.).</p>
            <p>Glance will open a spotlight overlay ready to explain highlighted text.</p>
            
            <h3 style="color: #c2410c; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase;">2. Highlight & Explain</h3>
            <p>Simply click and drag to highlight any phrase, code snippet, formula, or paragraph.</p>
            <p>Glance will instantly capture the highlighted text along with the surrounding page context and open the explanation overlay.</p>
            
            <h3 style="color: #c2410c; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase;">3. Explanation Modes</h3>
            <ul>
                <li><strong>🧒 ELI5</strong>: Intuitive real-world analogies without heavy jargon.</li>
                <li><strong>🔬 Deep Dive</strong>: Technical rigor, architectural trade-offs, and theory.</li>
                <li><strong>💻 Code Logic</strong>: Execution step-by-step, potential bugs, time complexity.</li>
                <li><strong>🌐 Translate</strong>: Cross-language translation with linguistic nuances.</li>
                <li><strong>📝 Summary</strong>: Dense bulleted takeaways.</li>
            </ul>

            <h3 style="color: #c2410c; font-family: 'Helvetica Neue', sans-serif; text-transform: uppercase;">4. Interactive Follow-ups & TTS</h3>
            <p>Type any follow-up question in the chat input bar to dig deeper, or click the 🔊 button to hear the explanation read aloud.</p>
        </div>
        """
        browser = QTextBrowser()
        browser.setHtml(guide_html)
        browser.setStyleSheet("background: #ffffff; border-radius: 0px; border: 1px solid #1c1917; padding: 20px;")
        layout.addWidget(browser)
        return tab
