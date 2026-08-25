"""Unit tests for Privacy and Security Guardrails."""

import pytest
from glance.core.guardrails import PrivacyGuardrails


def test_redact_api_keys():
    text = "Here is my secret sk-proj-1234567890abcdef1234567890 and Google AIzaSyD1234567890abcdefghijklmnopqrstuv"
    res = PrivacyGuardrails.sanitize(text, window_title="Notes", sensitivity="auto_redact")
    assert res.is_safe is True
    assert res.is_blocked is False
    assert "[REDACTED_OPENAI_KEY]" in res.sanitized_text
    assert "[REDACTED_GOOGLE_AI_KEY]" in res.sanitized_text
    assert "sk-proj-" not in res.sanitized_text
    assert "AIzaSyD" not in res.sanitized_text


def test_redact_credit_card():
    text = "Payment details: 4111 2222 3333 4444"
    res = PrivacyGuardrails.sanitize(text, window_title="Doc", sensitivity="auto_redact")
    assert res.is_safe is True
    assert "[REDACTED_CREDIT_CARD]" in res.sanitized_text
    assert "4111 2222" not in res.sanitized_text


def test_block_and_alert_on_sensitive():
    text = "Secret key sk-1234567890abcdef1234567890"
    res = PrivacyGuardrails.sanitize(text, window_title="Doc", sensitivity="block_and_alert")
    assert res.is_blocked is True
    assert res.is_safe is False
    assert "Security alert" in (res.reason or "")


def test_blacklisted_window():
    text = "Normal text here"
    res = PrivacyGuardrails.sanitize(text, window_title="1Password - Vault", sensitivity="strict_blacklist")
    assert res.is_blocked is True
    assert "matches security blacklist" in (res.reason or "")


def test_clean_text_passes_unchanged():
    text = "def calculate_fibonacci(n):\n    return n if n <= 1 else calculate_fibonacci(n-1) + calculate_fibonacci(n-2)"
    res = PrivacyGuardrails.sanitize(text, window_title="VS Code - script.py", sensitivity="auto_redact")
    assert res.is_safe is True
    assert res.is_blocked is False
    assert res.sanitized_text == text
