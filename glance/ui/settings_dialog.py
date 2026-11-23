"""Settings and Model Configuration Dialog for Glance (macOS Minimal Dark Theme)."""

from __future__ import annotations

from typing import Optional, Dict, List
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


MODEL_PRESETS: Dict[str, List[str]] = {
    "gemini": ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
    "openai": ["gpt-4o-mini", "gpt-4o", "o3-mini"],
    "anthropic": ["claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022"],
    "ollama": ["llama3.2", "qwen2.5-coder", "mistral", "phi3"],
    "local_openai": ["local-model", "qwen2.5-coder", "llama-3.2"],
}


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
    """Minimal, sophisticated macOS-style settings dialog."""

    settings_updated = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Glance — Settings")
        self.resize(520, 580)
        self.setMinimumSize(480, 520)
        self._test_worker: Optional[ConnectionTestWorker] = None
        self._apply_styles()
        self._init_ui()

    def _apply_styles(self) -> None:
        self.setStyleSheet("""
            QDialog {
                background-color: #18181b;
                color: #e4e4e7;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            }
            QLabel {
                color: #d4d4d8;
                font-size: 12px;
            }
            QLineEdit, QComboBox {
                background-color: #27272a;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 6px 10px;
                color: #f4f4f5;
                font-size: 12px;
                selection-background-color: #3b82f6;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #3b82f6;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox QAbstractItemView {
                background-color: #27272a;
                border: 1px solid rgba(255, 255, 255, 0.1);
                color: #f4f4f5;
                selection-background-color: #3b82f6;
                padding: 4px;
            }
            QCheckBox {
                color: #d4d4d8;
                font-size: 12px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                background-color: #27272a;
            }
            QCheckBox::indicator:checked {
                background-color: #3b82f6;
                border: 1px solid #3b82f6;
            }
            QPushButton {
                background-color: #27272a;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                color: #f4f4f5;
                font-size: 12px;
                font-weight: 500;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background-color: #3f3f46;
            }
            QPushButton#primaryBtn {
                background-color: #2563eb;
                border: 1px solid #3b82f6;
                color: #ffffff;
                font-weight: 600;
            }
            QPushButton#primaryBtn:hover {
                background-color: #1d4ed8;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
        """)

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # 1. Active Provider
        sec1 = self._create_card("LLM Provider")
        s1_layout = QVBoxLayout(sec1)
        s1_layout.setSpacing(8)

        row_p = QHBoxLayout()
        lbl_p = QLabel("Active Provider:")
        lbl_p.setFixedWidth(130)
        row_p.addWidget(lbl_p)

        self.combo_provider = QComboBox()
        self.combo_provider.addItems([
            "Google Gemini",
            "Groq (Fast Cloud)",
            "OpenAI",
            "Anthropic Claude",
            "Ollama (Local)",
            "Local OpenAI / LM Studio",
        ])
        self.combo_provider.currentIndexChanged.connect(self._on_provider_changed)
        row_p.addWidget(self.combo_provider)
        s1_layout.addLayout(row_p)
        layout.addWidget(sec1)

        # 2. Provider Credentials & Model
        self.sec2 = self._create_card("Model Configuration")
        self.s2_layout = QVBoxLayout(self.sec2)
        self.s2_layout.setSpacing(10)

        # Gemini
        self.input_gemini_key = self._create_input_row(self.s2_layout, "Gemini API Key:", is_password=True)
        self.combo_gemini_model = self._create_combo_row(self.s2_layout, "Gemini Model:", MODEL_PRESETS["gemini"])

        # Groq
        self.input_groq_key = self._create_input_row(self.s2_layout, "Groq API Key:", is_password=True)
        self.combo_groq_model = self._create_combo_row(self.s2_layout, "Groq Model:", MODEL_PRESETS["groq"])

        # OpenAI
        self.input_openai_key = self._create_input_row(self.s2_layout, "OpenAI API Key:", is_password=True)
        self.combo_openai_model = self._create_combo_row(self.s2_layout, "OpenAI Model:", MODEL_PRESETS["openai"])

        # Anthropic
        self.input_anthropic_key = self._create_input_row(self.s2_layout, "Claude API Key:", is_password=True)
        self.combo_anthropic_model = self._create_combo_row(self.s2_layout, "Claude Model:", MODEL_PRESETS["anthropic"])

        # Ollama
        self.input_ollama_url = self._create_input_row(self.s2_layout, "Ollama Base URL:")
        self.combo_ollama_model = self._create_combo_row(self.s2_layout, "Ollama Model:", MODEL_PRESETS["ollama"])

        # Local OpenAI
        self.input_local_url = self._create_input_row(self.s2_layout, "Local Base URL:")
        self.combo_local_model = self._create_combo_row(self.s2_layout, "Local Model:", MODEL_PRESETS["local_openai"])

        # Test Connection Button
        test_row = QHBoxLayout()
        self.btn_test = QPushButton("Test Connection")
        self.btn_test.clicked.connect(self._run_connection_test)
        test_row.addWidget(self.btn_test)

        self.lbl_test_result = QLabel("")
        self.lbl_test_result.setStyleSheet("font-size: 11px; font-weight: 500;")
        test_row.addWidget(self.lbl_test_result)
        test_row.addStretch()
        self.s2_layout.addLayout(test_row)

        layout.addWidget(self.sec2)

        # 3. Preferences & Hotkey
        sec3 = self._create_card("Preferences")
        s3_layout = QVBoxLayout(sec3)
        s3_layout.setSpacing(10)

        self.input_hotkey = self._create_input_row(s3_layout, "Global Hotkey:")
        self.chk_tts = QCheckBox("Enable Voice Narration (TTS)")
        s3_layout.addWidget(self.chk_tts)

        layout.addWidget(sec3)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton("Save Settings")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._save_settings)
        btn_row.addWidget(btn_save)

        scroll.setWidget(container)
        main_layout.addWidget(scroll)
        main_layout.addLayout(btn_row)

        self._load_current_settings()

    def showEvent(self, event) -> None:
        """Reloads settings fresh every time the dialog is shown."""
        super().showEvent(event)
        self._load_current_settings()

    def _create_card(self, title: str) -> QFrame:
        box = QFrame()
        box.setStyleSheet("""
            QFrame {
                background-color: #202023;
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 12px;
                padding: 12px;
            }
        """)
        return box

    def _create_input_row(self, layout: QVBoxLayout, label: str, is_password: bool = False) -> QLineEdit:
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setFixedWidth(130)
        row.addWidget(lbl)

        line_edit = QLineEdit()
        if is_password:
            line_edit.setEchoMode(QLineEdit.Password)
        row.addWidget(line_edit)
        layout.addLayout(row)
        return line_edit

    def _create_combo_row(self, layout: QVBoxLayout, label: str, presets: List[str]) -> QComboBox:
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setFixedWidth(130)
        row.addWidget(lbl)

        combo = QComboBox()
        combo.setEditable(True)
        combo.addItems(presets)
        row.addWidget(combo)
        layout.addLayout(row)
        return combo

    def _load_current_settings(self) -> None:
        settings = get_settings()
        provider_map = {
            "gemini": 0, "groq": 1, "openai": 2, "anthropic": 3, "ollama": 4, "local_openai": 5
        }
        self.combo_provider.setCurrentIndex(provider_map.get(settings.active_provider, 0))

        self.input_gemini_key.setText(settings.gemini_api_key)
        self.combo_gemini_model.setEditText(settings.gemini_model or "gemini-2.0-flash")

        self.input_groq_key.setText(settings.groq_api_key)
        self.combo_groq_model.setEditText(settings.groq_model or "llama-3.3-70b-versatile")

        self.input_openai_key.setText(settings.openai_api_key)
        self.combo_openai_model.setEditText(settings.openai_model or "gpt-4o-mini")

        self.input_anthropic_key.setText(settings.anthropic_api_key)
        self.combo_anthropic_model.setEditText(settings.anthropic_model or "claude-3-5-sonnet-20241022")

        self.input_ollama_url.setText(settings.ollama_base_url or "http://localhost:11434")
        self.combo_ollama_model.setEditText(settings.ollama_model or "llama3.2")

        self.input_local_url.setText(settings.local_openai_url or "http://localhost:1234/v1")
        self.combo_local_model.setEditText(settings.local_openai_model or "local-model")

        self.input_hotkey.setText(settings.hotkey or "<alt>+g")
        self.chk_tts.setChecked(settings.tts_enabled)
        self.lbl_test_result.setText("")
        self._on_provider_changed(self.combo_provider.currentIndex())

    def _on_provider_changed(self, index: int) -> None:
        self.lbl_test_result.setText("")
        # Highlight active provider rows or keep clean

    def _run_connection_test(self) -> None:
        providers = ["gemini", "groq", "openai", "anthropic", "ollama", "local_openai"]
        chosen = providers[self.combo_provider.currentIndex()]

        self.btn_test.setEnabled(False)
        self.lbl_test_result.setText("Testing connection...")
        self.lbl_test_result.setStyleSheet("color: #38bdf8;")

        api_key = ""
        model = ""
        base_url = ""

        if chosen == "gemini":
            api_key = self.input_gemini_key.text().strip()
            model = self.combo_gemini_model.currentText().strip()
        elif chosen == "groq":
            api_key = self.input_groq_key.text().strip()
            model = self.combo_groq_model.currentText().strip()
        elif chosen == "openai":
            api_key = self.input_openai_key.text().strip()
            model = self.combo_openai_model.currentText().strip()
        elif chosen == "anthropic":
            api_key = self.input_anthropic_key.text().strip()
            model = self.combo_anthropic_model.currentText().strip()
        elif chosen == "ollama":
            base_url = self.input_ollama_url.text().strip()
            model = self.combo_ollama_model.currentText().strip()
        elif chosen == "local_openai":
            base_url = self.input_local_url.text().strip()
            model = self.combo_local_model.currentText().strip()

        self._test_worker = ConnectionTestWorker(chosen, api_key, model, base_url)
        self._test_worker.result_signal.connect(self._on_test_result)
        self._test_worker.start()

    @Slot(bool, str)
    def _on_test_result(self, success: bool, message: str) -> None:
        self.btn_test.setEnabled(True)
        if success:
            self.lbl_test_result.setText(f"Connected: {message}")
            self.lbl_test_result.setStyleSheet("color: #4ade80;")
        else:
            self.lbl_test_result.setText(f"Error: {message}")
            self.lbl_test_result.setStyleSheet("color: #f87171;")

    def _save_settings(self) -> None:
        mgr = get_settings_manager()
        providers = ["gemini", "groq", "openai", "anthropic", "ollama", "local_openai"]

        mgr.update(
            active_provider=providers[self.combo_provider.currentIndex()],
            gemini_api_key=self.input_gemini_key.text().strip(),
            gemini_model=self.combo_gemini_model.currentText().strip(),
            groq_api_key=self.input_groq_key.text().strip(),
            groq_model=self.combo_groq_model.currentText().strip(),
            openai_api_key=self.input_openai_key.text().strip(),
            openai_model=self.combo_openai_model.currentText().strip(),
            anthropic_api_key=self.input_anthropic_key.text().strip(),
            anthropic_model=self.combo_anthropic_model.currentText().strip(),
            ollama_base_url=self.input_ollama_url.text().strip(),
            ollama_model=self.combo_ollama_model.currentText().strip(),
            local_openai_url=self.input_local_url.text().strip(),
            local_openai_model=self.combo_local_model.currentText().strip(),
            hotkey=self.input_hotkey.text().strip() or "<alt>+g",
            tts_enabled=self.chk_tts.isChecked(),
        )
        self.settings_updated.emit()
        self.accept()
