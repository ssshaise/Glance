"""Unit tests for Multi-Provider LLM configurations."""

import pytest
from glance.agent.providers import LLMFactory
from glance.config import GlanceSettings


def test_ollama_provider_instantiation():
    settings = GlanceSettings(
        active_provider="ollama",
        ollama_base_url="http://localhost:11434",
        ollama_model="llama3.2"
    )
    llm = LLMFactory.create_llm(settings_override=settings)
    assert llm is not None
    assert getattr(llm, "model", "") == "llama3.2"


def test_local_openai_provider_instantiation():
    settings = GlanceSettings(
        active_provider="local_openai",
        local_openai_url="http://localhost:1234/v1",
        local_openai_model="qwen-2.5-coder"
    )
    llm = LLMFactory.create_llm(settings_override=settings)
    assert llm is not None
    assert getattr(llm, "model_name", "") == "qwen-2.5-coder"


def test_groq_provider_instantiation():
    settings = GlanceSettings(
        active_provider="groq",
        groq_api_key="gsk_testdummykey12345",
        groq_model="llama-3.3-70b-versatile"
    )
    llm = LLMFactory.create_llm(settings_override=settings)
    assert llm is not None
    assert getattr(llm, "model_name", "") == "llama-3.3-70b-versatile"


def test_missing_api_key_raises_helpful_error():
    settings = GlanceSettings(
        active_provider="gemini",
        gemini_api_key=""
    )
    with pytest.raises(ValueError, match="Google Gemini API Key is missing"):
        LLMFactory.create_llm(settings_override=settings)


def test_groq_missing_api_key_raises_helpful_error():
    settings = GlanceSettings(
        active_provider="groq",
        groq_api_key=""
    )
    with pytest.raises(ValueError, match="Groq API Key is missing"):
        LLMFactory.create_llm(settings_override=settings)


def test_test_connection_invalid_key():
    success, msg = LLMFactory.test_connection(
        provider="openai",
        api_key="sk-invalidkeyforunittesting12345",
        model="gpt-4o-mini"
    )
    assert success is False
    assert "Failed" in msg or "Authentication" in msg
