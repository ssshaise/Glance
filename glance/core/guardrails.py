"""Privacy and Security Guardrails for Glance.

Filters PII, API keys, passwords, and blacklisted credential/banking windows
prior to sending any context or text to LLMs.
"""

from __future__ import annotations

import re
from typing import List, Tuple, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class GuardrailResult:
    is_safe: bool = True
    is_blocked: bool = False
    sanitized_text: str = ""
    original_text: str = ""
    redactions: List[str] = field(default_factory=list)
    reason: Optional[str] = None
    window_title: str = ""


class PrivacyGuardrails:
    """Pre-LLM privacy and data sanitization filter."""

    # Sensitive window titles and processes to blacklist
    BLACKLISTED_WINDOWS = [
        "1password",
        "bitwarden",
        "keepass",
        "lastpass",
        "dashlane",
        "windows security",
        "credential manager",
        "authenticator",
        "online banking",
        "bank of america",
        "chase online",
        "wells fargo",
        "paypal checkout",
        "stripe payments",
    ]

    # Regex patterns for sensitive information
    PATTERNS: Dict[str, re.Pattern] = {
        "CREDIT_CARD": re.compile(
            r"\b(?:\d{4}[ -]?){3}\d{4}\b|\b(?:\d{4}[ -]?){2}\d{7}\b"
        ),
        "SSN": re.compile(
            r"\b\d{3}-\d{2}-\d{4}\b"
        ),
        "OPENAI_KEY": re.compile(
            r"\bsk-[a-zA-Z0-9_-]{20,}\b|\bsk-proj-[a-zA-Z0-9_-]{20,}\b"
        ),
        "GOOGLE_AI_KEY": re.compile(
            r"\bAIza[0-9A-Za-z-_]{35}\b"
        ),
        "GITHUB_TOKEN": re.compile(
            r"\b(?:ghp|gho|ghu|ghs|ghr)_[a-zA-Z0-9]{36,}\b"
        ),
        "AWS_KEY": re.compile(
            r"\bAKIA[0-9A-Z]{16}\b"
        ),
        "JWT_TOKEN": re.compile(
            r"\beyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\b"
        ),
        "PRIVATE_KEY": re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----",
            re.IGNORECASE,
        ),
        "PASSWORD_ASSIGNMENT": re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|api_key|token)\s*[:=]\s*['\"]?([^\s'\"]{6,})['\"]?"
        ),
    }

    @classmethod
    def is_window_blacklisted(cls, window_title: str) -> bool:
        """Checks if the window title indicates sensitive content."""
        if not window_title:
            return False
        title_lower = window_title.lower()
        return any(term in title_lower for term in cls.BLACKLISTED_WINDOWS)

    @classmethod
    def sanitize(
        cls,
        text: str,
        window_title: str = "",
        sensitivity: str = "auto_redact"
    ) -> GuardrailResult:
        """Evaluates and sanitizes text and context according to sensitivity policy."""
        if sensitivity == "disabled":
            return GuardrailResult(
                is_safe=True,
                is_blocked=False,
                sanitized_text=text,
                original_text=text,
                window_title=window_title,
            )

        # 1. Check window title
        is_sensitive_window = cls.is_window_blacklisted(window_title)
        if is_sensitive_window:
            if sensitivity in ("strict_blacklist", "block_and_alert"):
                return GuardrailResult(
                    is_safe=False,
                    is_blocked=True,
                    sanitized_text="",
                    original_text=text,
                    reason=f"Capture blocked: Active window '{window_title}' matches security blacklist.",
                    window_title=window_title,
                )

        # 2. Check and redact patterns
        redacted_text = text
        redactions_found = []

        for name, pattern in cls.PATTERNS.items():
            matches = list(pattern.finditer(redacted_text))
            if matches:
                redactions_found.append(f"{name} ({len(matches)} occurrences)")
                if sensitivity == "block_and_alert":
                    return GuardrailResult(
                        is_safe=False,
                        is_blocked=True,
                        sanitized_text="",
                        original_text=text,
                        reason=f"Security alert: Sensitive data ({name}) detected in selection.",
                        window_title=window_title,
                    )
                else:
                    # auto_redact or strict_blacklist
                    redacted_text = pattern.sub(f"[REDACTED_{name}]", redacted_text)

        return GuardrailResult(
            is_safe=True,
            is_blocked=False,
            sanitized_text=redacted_text,
            original_text=text,
            redactions=redactions_found,
            window_title=window_title,
        )
