r"""Configuration manager for Glance AI Cursor Companion.

Handles loading settings from %LOCALAPPDATA%\Glance\settings.json and .env.
Supports in-memory secrets injection from Electron's safeStorage (DPAPI).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Optional, Dict, Any, List
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load any .env in current workspace
load_dotenv()

# Data directory defaults to %LOCALAPPDATA%\Glance or GLANCE_DATA_DIR environment variable
_local_appdata = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
_default_glance_dir = Path(_local_appdata) / "Glance"
CONFIG_DIR = Path(os.environ.get("GLANCE_DATA_DIR", str(_default_glance_dir)))
CONFIG_FILE = CONFIG_DIR / "settings.json"

ProviderType = Literal["gemini", "openai", "anthropic", "groq", "ollama", "local_openai"]
SensitivityType = Literal["auto_redact", "block_and_alert", "strict_blacklist", "disabled"]
ExplanationMode = Literal["eli5", "deep_dive", "code", "translate", "summarize"]


class GlanceSettings(BaseModel):
    # Active LLM Provider
    active_provider: ProviderType = Field(default="gemini")
    
    # Model selections per provider
    gemini_model: str = Field(default="gemini-3.8-flash")
    openai_model: str = Field(default="gpt-4o-mini")
    anthropic_model: str = Field(default="claude-3-5-sonnet-20241022")
    groq_model: str = Field(default="openai/gpt-oss-120b")
    ollama_model: str = Field(default="llama3.2")
    local_openai_model: str = Field(default="local-model")
    
    # API Keys (in-memory or env)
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
    tts_engine: str = Field(default="piper")
    tts_voice: str = Field(default="en_US-lessac-medium")
    tts_speed: float = Field(default=1.0)
    tts_auto_read: bool = Field(default=False)
    tts_rate: int = Field(default=175)
    tts_volume: float = Field(default=1.0)
    
    # UI Customizations
    theme_mode: str = Field(default="dark")
    auto_dismiss_seconds: int = Field(default=0)  # 0 means stay open until closed
    restore_clipboard: bool = Field(default=True)

    # Supabase Cloud Auth & BYOK Onboarding (public client URL & publishable key)
    supabase_url: str = Field(default="https://zesskhjnwiwieivbafdm.supabase.co")
    supabase_anon_key: str = Field(default="sb_publishable_gFWv4ral9g3Kyfi59FjLPw_eZH_Xsin")
    supabase_access_token: str = Field(default="")
    supabase_refresh_token: str = Field(default="")
    supabase_user_json: str = Field(default="")
    onboarding_completed: bool = Field(default=False)
    onboarded_users: List[str] = Field(default_factory=list)


class SettingsManager:
    """Manages application settings persistence and in-memory secrets injection."""

    _instance: Optional[SettingsManager] = None

    def __new__(cls) -> SettingsManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self._in_memory_secrets: Dict[str, str] = {}
        self.settings = self._load()

    def _load(self) -> GlanceSettings:
        data: Dict[str, Any] = {}
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                print(f"[Glance] Failed to read settings from {CONFIG_FILE}: {e}")

        # In packaged/Electron sidecar runtime, Electron safeStorage (DPAPI) is the sole source of API keys
        if os.getenv("GLANCE_IPC_TOKEN"):
            for legacy_key in (
                "gemini_api_key",
                "openai_api_key",
                "anthropic_api_key",
                "groq_api_key",
                "tavily_api_key",
            ):
                data[legacy_key] = ""
        else:
            # Fallback to environment variables if keys not in json (CLI / standalone dev)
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
        for field_name, env_names in (
            ("supabase_url", ("SUPABASE_URL", "VITE_SUPABASE_URL", "GLANCE_SUPABASE_URL")),
            ("supabase_anon_key", ("SUPABASE_ANON_KEY", "VITE_SUPABASE_ANON_KEY", "GLANCE_SUPABASE_ANON_KEY")),
        ):
            if not str(data.get(field_name) or "").strip():
                env_val = next((os.getenv(name, "").strip() for name in env_names if os.getenv(name, "").strip()), "")
                if env_val:
                    data[field_name] = env_val
                else:
                    data.pop(field_name, None)

        try:
            return GlanceSettings(**data)
        except Exception as e:
            print(f"[Glance] Invalid settings schema, falling back to defaults: {e}")
            return GlanceSettings()

    def get_active_user_id(self) -> str:
        """Extracts the active Supabase user UUID if signed in."""
        raw = self.settings.supabase_user_json
        if not raw:
            return ""
        try:
            parsed = json.loads(raw)
            return str(parsed.get("id") or "") if isinstance(parsed, dict) else ""
        except Exception:
            return ""

    def mark_user_onboarded(self, user_id: Optional[str] = None) -> None:
        """Marks onboarding complete for the specified (or active) user."""
        uid = user_id if user_id is not None else self.get_active_user_id()
        users = list(self.settings.onboarded_users or [])
        if uid and uid not in users:
            users.append(uid)
            self.update(onboarded_users=users, onboarding_completed=True)
        elif not uid:
            self.update(onboarding_completed=True)

    def inject_secrets(self, secrets: Dict[str, str]) -> None:
        """Injects decrypted secrets from Electron safeStorage into in-memory store."""
        for k, v in secrets.items():
            val = v if isinstance(v, str) else ""
            k_lower = k.lower()
            if k == "GEMINI_API_KEY" or k_lower == "gemini_api_key":
                self.settings.gemini_api_key = val
            elif k == "OPENAI_API_KEY" or k_lower == "openai_api_key":
                self.settings.openai_api_key = val
            elif k == "ANTHROPIC_API_KEY" or k_lower == "anthropic_api_key":
                self.settings.anthropic_api_key = val
            elif k == "GROQ_API_KEY" or k_lower == "groq_api_key":
                self.settings.groq_api_key = val
            elif k == "TAVILY_API_KEY" or k_lower == "tavily_api_key":
                self.settings.tavily_api_key = val
            elif k == "SUPABASE_URL" or k_lower == "supabase_url":
                if val:
                    self.settings.supabase_url = val
            elif k == "SUPABASE_ANON_KEY" or k_lower == "supabase_anon_key":
                if val:
                    self.settings.supabase_anon_key = val
            elif k == "SUPABASE_ACCESS_TOKEN" or k_lower == "supabase_access_token":
                self.settings.supabase_access_token = val
            elif k == "SUPABASE_REFRESH_TOKEN" or k_lower == "supabase_refresh_token":
                self.settings.supabase_refresh_token = val
            elif k == "SUPABASE_USER_JSON" or k_lower == "supabase_user_json":
                self.settings.supabase_user_json = val

            if val:
                self._in_memory_secrets[k] = val
            else:
                self._in_memory_secrets.pop(k, None)

    def clear_auth_session(self) -> None:
        """Clears in-memory Supabase auth tokens and scoped AI secrets on logout."""
        self.settings.supabase_access_token = ""
        self.settings.supabase_refresh_token = ""
        self.settings.supabase_user_json = ""
        self.settings.gemini_api_key = ""
        self.settings.openai_api_key = ""
        self.settings.anthropic_api_key = ""
        self.settings.groq_api_key = ""
        self.settings.tavily_api_key = ""
        for k in (
            "SUPABASE_ACCESS_TOKEN",
            "SUPABASE_REFRESH_TOKEN",
            "SUPABASE_USER_JSON",
            "GEMINI_API_KEY",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "GROQ_API_KEY",
            "TAVILY_API_KEY",
        ):
            self._in_memory_secrets.pop(k, None)

    def save(self) -> None:
        """Saves non-sensitive settings to disk (secrets omitted if zero-plaintext enabled)."""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            # Create a sanitized copy for disk storage
            data = self.settings.model_dump()
            # Never persist auth session tokens in plaintext settings.json
            data["supabase_access_token"] = ""
            data["supabase_refresh_token"] = ""
            data["supabase_user_json"] = ""
            # If Electron DPAPI is managing secrets, don't write them to plaintext settings.json
            if self._in_memory_secrets or os.getenv("GLANCE_IPC_TOKEN"):
                data["gemini_api_key"] = ""
                data["openai_api_key"] = ""
                data["anthropic_api_key"] = ""
                data["groq_api_key"] = ""
                data["tavily_api_key"] = ""

            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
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
        scoped = bool(self.get_active_user_id())
        if p == "gemini":
            return self.settings.gemini_api_key or ("" if scoped else os.getenv("GEMINI_API_KEY", ""))
        elif p == "openai":
            return self.settings.openai_api_key or ("" if scoped else os.getenv("OPENAI_API_KEY", ""))
        elif p == "anthropic":
            return self.settings.anthropic_api_key or ("" if scoped else os.getenv("ANTHROPIC_API_KEY", ""))
        elif p == "groq":
            return self.settings.groq_api_key or ("" if scoped else os.getenv("GROQ_API_KEY", ""))
        return ""

    def get_tavily_key(self) -> str:
        """Retrieves Tavily Search API key."""
        scoped = bool(self.get_active_user_id())
        return self.settings.tavily_api_key or ("" if scoped else os.getenv("TAVILY_API_KEY", ""))


def get_settings() -> GlanceSettings:
    """Convenience getter for active settings."""
    return SettingsManager().settings


def get_settings_manager() -> SettingsManager:
    """Convenience getter for settings manager."""
    return SettingsManager()
