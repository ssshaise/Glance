"""Multi-Provider LLM Factory and Connection Tester for Glance.

Supports Google Gemini, OpenAI, Anthropic, Groq, Ollama, and OpenAI-compatible local servers.
"""

from __future__ import annotations

import os
from typing import Optional, Tuple, Any
from langchain_core.language_models.chat_models import BaseChatModel
from config import get_settings, GlanceSettings, ProviderType


class LLMFactory:
    """Creates and configures LLM chat model instances dynamically."""

    @classmethod
    def create_llm(
        cls,
        provider: Optional[ProviderType] = None,
        streaming: bool = True,
        settings_override: Optional[GlanceSettings] = None,
    ) -> BaseChatModel:
        """Instantiates a BaseChatModel for the requested provider."""
        settings = settings_override or get_settings()
        p = provider or settings.active_provider

        if p == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI
            api_key = settings.gemini_api_key if settings_override else (settings.gemini_api_key or os.getenv("GEMINI_API_KEY", ""))
            if not api_key:
                raise ValueError("Google Gemini API Key is missing. Enter it in Settings or .env.")
            return ChatGoogleGenerativeAI(
                model=settings.gemini_model or "gemini-2.0-flash",
                google_api_key=api_key,
                temperature=0.3,
                streaming=streaming,
            )

        elif p == "openai":
            from langchain_openai import ChatOpenAI
            api_key = settings.openai_api_key if settings_override else (settings.openai_api_key or os.getenv("OPENAI_API_KEY", ""))
            if not api_key:
                raise ValueError("OpenAI API Key is missing. Enter it in Settings or .env.")
            return ChatOpenAI(
                model=settings.openai_model or "gpt-4o-mini",
                api_key=api_key,
                temperature=0.3,
                streaming=streaming,
            )

        elif p == "anthropic":
            from langchain_anthropic import ChatAnthropic
            api_key = settings.anthropic_api_key if settings_override else (settings.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY", ""))
            if not api_key:
                raise ValueError("Anthropic API Key is missing. Enter it in Settings or .env.")
            return ChatAnthropic(
                model=settings.anthropic_model or "claude-3-5-sonnet-20241022",
                api_key=api_key,
                temperature=0.3,
                streaming=streaming,
            )

        elif p == "groq":
            from langchain_groq import ChatGroq
            api_key = settings.groq_api_key if settings_override else (settings.groq_api_key or os.getenv("GROQ_API_KEY", ""))
            if not api_key:
                raise ValueError("Groq API Key is missing. Enter it in Settings or .env.")
            return ChatGroq(
                model_name=settings.groq_model or "llama-3.3-70b-versatile",
                groq_api_key=api_key,
                temperature=0.3,
                streaming=streaming,
            )

        elif p == "ollama":
            from langchain_ollama import ChatOllama
            return ChatOllama(
                model=settings.ollama_model or "llama3.2",
                base_url=settings.ollama_base_url or "http://localhost:11434",
                temperature=0.3,
                streaming=streaming,
            )

        elif p == "local_openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=settings.local_openai_model or "local-model",
                base_url=settings.local_openai_url or "http://localhost:1234/v1",
                api_key="local-not-needed",
                temperature=0.3,
                streaming=streaming,
            )

        else:
            raise ValueError(f"Unknown provider '{p}'.")

    @classmethod
    def test_connection(
        cls,
        provider: ProviderType,
        api_key: str = "",
        model: str = "",
        base_url: str = "",
    ) -> Tuple[bool, str]:
        """Tests live connectivity to the specified LLM service."""
        try:
            temp_settings = get_settings().model_copy(deep=True)
            temp_settings.active_provider = provider
            
            if provider == "gemini":
                temp_settings.gemini_api_key = api_key or temp_settings.gemini_api_key
                if model:
                    temp_settings.gemini_model = model
            elif provider == "openai":
                temp_settings.openai_api_key = api_key or temp_settings.openai_api_key
                if model:
                    temp_settings.openai_model = model
            elif provider == "anthropic":
                temp_settings.anthropic_api_key = api_key or temp_settings.anthropic_api_key
                if model:
                    temp_settings.anthropic_model = model
            elif provider == "groq":
                temp_settings.groq_api_key = api_key or temp_settings.groq_api_key
                if model:
                    temp_settings.groq_model = model
            elif provider == "ollama":
                temp_settings.ollama_base_url = base_url or temp_settings.ollama_base_url
                if model:
                    temp_settings.ollama_model = model
            elif provider == "local_openai":
                temp_settings.local_openai_url = base_url or temp_settings.local_openai_url
                if model:
                    temp_settings.local_openai_model = model

            llm = cls.create_llm(provider=provider, streaming=False, settings_override=temp_settings)
            
            # Send a fast test prompt
            response = llm.invoke("Respond with the single word 'OK'.")
            content = response.content if hasattr(response, "content") else str(response)
            return True, f"Connection Successful! Model response: {content.strip()[:60]}"

        except Exception as e:
            err_msg = str(e)
            err_lower = err_msg.lower()
            if "invalid_api_key" in err_lower or "api_key_invalid" in err_lower or "incorrect api key" in err_lower or "authentication" in err_lower or "401" in err_msg:
                return False, f"Authentication Failed: Invalid API key ({err_msg[:120]})."
            elif "connection refused" in err_lower or "failed to connect" in err_lower:
                return False, f"Connection Refused: Local server not reachable at {base_url or 'endpoint'}."
            elif "not found" in err_lower or "model_not_found" in err_lower or "does not exist" in err_lower or "404" in err_msg:
                return False, f"Model Not Found: Verify model '{model}' is valid on your account tier ({err_msg[:120]})."
            elif "rate limit" in err_lower or "quota" in err_lower or "429" in err_msg:
                return False, f"Rate Limit / Quota Exceeded: {err_msg[:120]}"
            return False, f"Connection Failed: {err_msg[:150]}"


def get_llm(streaming: bool = True) -> BaseChatModel:
    return LLMFactory.create_llm(streaming=streaming)
