"""Privacy and Security Guardrails for Glance.

Filters PII, API keys, passwords, and blacklisted credential/banking windows
prior to sending any context or text to LLMs.
"""

from __future__ import annotations

import re
from PIL import Image, ImageDraw
from typing import List, Tuple, Dict, Any, Optional
from dataclasses import dataclass, field

PII_PIXEL_PATTERNS = [
    re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'), # Email
    re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),                              # SSN
    re.compile(r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14})\b'),    # Credit Cards
    re.compile(r'sk-[a-zA-Z0-9_\-]{20,}'),                            # API Secrets
    re.compile(r'AIza[0-9A-Za-z\-_]{35}'),                             # Google API Key
]

def redact_sensitive_pixels(image: Image.Image) -> Tuple[Image.Image, int]:
    """Applies black privacy redaction overlays on regions containing sensitive PII strings."""
    if not image:
        return image, 0
    redacted_image = image.copy()
    draw = ImageDraw.Draw(redacted_image)
    redaction_count = 0

    try:
        import pytesseract
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        n_boxes = len(data.get("text", []))
        for i in range(n_boxes):
            word = data["text"][i].strip()
            if not word:
                continue
            for pattern in PII_PIXEL_PATTERNS:
                if pattern.search(word):
                    x = data["left"][i]
                    y = data["top"][i]
                    w = data["width"][i]
                    h = data["height"][i]
                    draw.rectangle([max(0, x - 4), max(0, y - 4), x + w + 4, y + h + 4], fill="black")
                    redaction_count += 1
                    break
    except Exception:
        pass

    return redacted_image, redaction_count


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
