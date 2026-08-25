"""Settings and Model Configuration Dialog for Glance."""

from __future__ import annotations

from typing import Optional
from PySide6.QtCore import Qt, Signal, Slot, QThread
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QCheckBox,
    QScrollArea,
    QFrame,
    QMessageBox,
)

from glance.config import get_settings, get_settings_manager
from glance.agent.providers import LLMFactory
from glance.ui.theme import MAIN_STYLESHEET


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


class SettingsDialog(QDialog):
    """Sleek standalone settings window for Glance configuration."""

    settings_updated = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Glance — Settings & Models")
        self.resize(620, 680)
        self.setStyleSheet(MAIN_STYLESHEET)
        self._test_worker: Optional[ConnectionTestWorker] = None
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(14)

        settings = get_settings()

        # --- Section 1: Active LLM Provider Selection ---
        sec1 = self._create_section_box("🤖 LLM Engine Selection")
        s1_layout = QVBoxLayout(sec1)

        row_p = QHBoxLayout()
        row_p.addWidget(QLabel("Active Provider:"))
        self.combo_provider = QComboBox()
        self.combo_provider.addItems([
            "Google Gemini (Cloud)",
            "Groq LPU (Ultra-Fast Cloud)",
            "OpenAI (Cloud)",
            "Anthropic Claude (Cloud)",
            "Ollama (Local LLM)",
            "LM Studio / Local OpenAI",
        ])
        provider_map = {
            "gemini": 0, "groq": 1, "openai": 2, "anthropic": 3, "ollama": 4, "local_openai": 5
        }
        self.combo_provider.setCurrentIndex(provider_map.get(settings.active_provider, 0))
        self.combo_provider.currentIndexChanged.connect(self._on_provider_combo_changed)
        row_p.addWidget(self.combo_provider)
        s1_layout.addLayout(row_p)
        layout.addWidget(sec1)

        # --- Section 2: Provider Credentials & Endpoints ---
        self.sec2 = self._create_section_box("🔑 API Keys & Local Endpoints")
        s2_layout = QVBoxLayout(self.sec2)

        # Groq
        self.input_groq_key = self._create_input_row(s2_layout, "Groq API Key:", settings.groq_api_key, is_password=True)
        self.input_groq_model = self._create_input_row(s2_layout, "Groq Model:", settings.groq_model)

        # Gemini
        self.input_gemini_key = self._create_input_row(s2_layout, "Gemini API Key:", settings.gemini_api_key, is_password=True)
        self.input_gemini_model = self._create_input_row(s2_layout, "Gemini Model:", settings.gemini_model)

        # OpenAI
        self.input_openai_key = self._create_input_row(s2_layout, "OpenAI API Key:", settings.openai_api_key, is_password=True)
        self.input_openai_model = self._create_input_row(s2_layout, "OpenAI Model:", settings.openai_model)

        # Anthropic
        self.input_anthropic_key = self._create_input_row(s2_layout, "Anthropic API Key:", settings.anthropic_api_key, is_password=True)
        self.input_anthropic_model = self._create_input_row(s2_layout, "Anthropic Model:", settings.anthropic_model)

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
        self.lbl_test_result.setStyleSheet("font-size: 11px; font-weight: 600;")
        test_row.addWidget(self.lbl_test_result)
        test_row.addStretch()
        s2_layout.addLayout(test_row)

        layout.addWidget(self.sec2)

        # --- Section 3: App Controls & Privacy Guardrails ---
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
        main_layout.addWidget(scroll)

    def _create_section_box(self, title: str) -> QFrame:
        box = QFrame()
        box.setStyleSheet("""
            QFrame {
                background: #161822;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 12px;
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
        providers = ["gemini", "groq", "openai", "anthropic", "ollama", "local_openai"]
        chosen = providers[idx]

        self.btn_test.setEnabled(False)
        self.lbl_test_result.setText("⏳ Testing connection...")
        self.lbl_test_result.setStyleSheet("color: #38bdf8; font-size: 11px;")

        api_key = ""
        model = ""
        base_url = ""

        if chosen == "gemini":
            api_key = self.input_gemini_key.text().strip()
            model = self.input_gemini_model.text().strip()
        elif chosen == "groq":
            api_key = self.input_groq_key.text().strip()
            model = self.input_groq_model.text().strip()
        elif chosen == "openai":
            api_key = self.input_openai_key.text().strip()
            model = self.input_openai_model.text().strip()
        elif chosen == "anthropic":
            api_key = self.input_anthropic_key.text().strip()
            model = self.input_anthropic_model.text().strip()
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
            self.lbl_test_result.setStyleSheet("color: #10b981; font-size: 11px; font-weight: 600;")
        else:
            self.lbl_test_result.setText(f"❌ {message}")
            self.lbl_test_result.setStyleSheet("color: #ef4444; font-size: 11px; font-weight: 600;")

    def _save_settings(self) -> None:
        mgr = get_settings_manager()
        providers = ["gemini", "groq", "openai", "anthropic", "ollama", "local_openai"]
        sensitivities = ["auto_redact", "block_and_alert", "strict_blacklist", "disabled"]

        mgr.update(
            active_provider=providers[self.combo_provider.currentIndex()],
            gemini_api_key=self.input_gemini_key.text().strip(),
            gemini_model=self.input_gemini_model.text().strip(),
            groq_api_key=self.input_groq_key.text().strip(),
            groq_model=self.input_groq_model.text().strip(),
            openai_api_key=self.input_openai_key.text().strip(),
            openai_model=self.input_openai_model.text().strip(),
            anthropic_api_key=self.input_anthropic_key.text().strip(),
            anthropic_model=self.input_anthropic_model.text().strip(),
            tavily_api_key=self.input_tavily_key.text().strip(),
            ollama_base_url=self.input_ollama_url.text().strip(),
            ollama_model=self.input_ollama_model.text().strip(),
            local_openai_url=self.input_local_openai_url.text().strip(),
            local_openai_model=self.input_local_openai_model.text().strip(),
            hotkey=self.input_hotkey.text().strip(),
            guardrail_sensitivity=sensitivities[self.combo_sensitivity.currentIndex()],
            tts_enabled=self.chk_tts.isChecked(),
        )
        self.settings_updated.emit()
        QMessageBox.information(self, "Settings Saved", "Your settings have been saved successfully!")
        self.accept()
