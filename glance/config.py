"""Configuration manager for Glance AI Cursor Companion.

Handles loading and persisting settings from ~/.glance/settings.json and .env.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Optional, Dict, Any
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load any .env in current workspace
load_dotenv()

CONFIG_DIR = Path.home() / ".glance"
CONFIG_FILE = CONFIG_DIR / "settings.json"

ProviderType = Literal["gemini", "openai", "anthropic", "groq", "ollama", "local_openai"]
SensitivityType = Literal["auto_redact", "block_and_alert", "strict_blacklist", "disabled"]
ExplanationMode = Literal["eli5", "deep_dive", "code", "translate", "summarize"]


class GlanceSettings(BaseModel):
    # Active LLM Provider
    active_provider: ProviderType = Field(default="gemini")
    
    # Model selections per provider
    gemini_model: str = Field(default="gemini-2.0-flash")
    openai_model: str = Field(default="gpt-4o-mini")
    anthropic_model: str = Field(default="claude-3-5-sonnet-20241022")
    groq_model: str = Field(default="llama-3.3-70b-versatile")
    ollama_model: str = Field(default="llama3.2")
    local_openai_model: str = Field(default="local-model")
    
    # API Keys (defaults loaded from env if set)
    gemini_api_key: str = Field(default="")
    openai_api_key: str = Field(default="")
    anthropic_api_key: str = Field(default="")
    groq_api_key: str = Field(default="")
    tavily_api_key: str = Field(default="")
    
    # Local Endpoints
    ollama_base_url: str = Field(default="http://localhost:11434")
    local_openai_url: str = Field(default="http://localhost:1234/v1")
    
    # App Behavior & Hotkeys
    hotkey: str = Field(default="<alt>+g")
    guardrail_sensitivity: SensitivityType = Field(default="auto_redact")
    default_mode: ExplanationMode = Field(default="deep_dive")
    
    # Text-To-Speech
    tts_enabled: bool = Field(default=True)
    tts_rate: int = Field(default=175)
    tts_volume: float = Field(default=1.0)
    
    # UI Customizations
    theme_mode: str = Field(default="dark")
    auto_dismiss_seconds: int = Field(default=0)  # 0 means stay open until closed
    restore_clipboard: bool = Field(default=True)


class SettingsManager:
    """Manages application settings persistence and updates."""

    _instance: Optional[SettingsManager] = None

    def __new__(cls) -> SettingsManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.settings = self._load()

    def _load(self) -> GlanceSettings:
        data: Dict[str, Any] = {}
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                print(f"[Glance] Failed to read settings from {CONFIG_FILE}: {e}")

        # Fallback to environment variables if keys not in json
        if not data.get("gemini_api_key"):
            data["gemini_api_key"] = os.getenv("GEMINI_API_KEY", "")
        if not data.get("openai_api_key"):
            data["openai_api_key"] = os.getenv("OPENAI_API_KEY", "")
        if not data.get("anthropic_api_key"):
            data["anthropic_api_key"] = os.getenv("ANTHROPIC_API_KEY", "")
        if not data.get("groq_api_key"):
            data["groq_api_key"] = os.getenv("GROQ_API_KEY", "")
        if not data.get("tavily_api_key"):
            data["tavily_api_key"] = os.getenv("TAVILY_API_KEY", "")
        if not data.get("active_provider") and os.getenv("GLANCE_ACTIVE_PROVIDER"):
            data["active_provider"] = os.getenv("GLANCE_ACTIVE_PROVIDER")
        if not data.get("hotkey") and os.getenv("GLANCE_HOTKEY"):
            data["hotkey"] = os.getenv("GLANCE_HOTKEY")

        try:
            return GlanceSettings(**data)
        except Exception as e:
            print(f"[Glance] Invalid settings schema, falling back to defaults: {e}")
            return GlanceSettings()

    def save(self) -> None:
        """Saves current settings to disk."""
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                f.write(self.settings.model_dump_json(indent=2))
        except Exception as e:
            print(f"[Glance] Failed to write settings to {CONFIG_FILE}: {e}")

    def update(self, **kwargs: Any) -> GlanceSettings:
        """Updates attributes and persists changes."""
        updated = self.settings.model_copy(update=kwargs)
        self.settings = updated
        self.save()
        return self.settings

    def get_api_key(self, provider: Optional[ProviderType] = None) -> str:
        """Retrieves the API key for the specified or active provider."""
        p = provider or self.settings.active_provider
        if p == "gemini":
            return self.settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        elif p == "openai":
            return self.settings.openai_api_key or os.getenv("OPENAI_API_KEY", "")
        elif p == "anthropic":
            return self.settings.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY", "")
        elif p == "groq":
            return self.settings.groq_api_key or os.getenv("GROQ_API_KEY", "")
        return ""

    def get_tavily_key(self) -> str:
        """Retrieves Tavily Search API key."""
        return self.settings.tavily_api_key or os.getenv("TAVILY_API_KEY", "")


def get_settings() -> GlanceSettings:
    """Convenience getter for active settings."""
    return SettingsManager().settings


def get_settings_manager() -> SettingsManager:
    """Convenience getter for settings manager."""
    return SettingsManager()
