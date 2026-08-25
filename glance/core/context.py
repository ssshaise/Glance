"""Hybrid context extraction engine for Glance.

Performs local OCR on screen captures using pytesseract (with robust fallback),
extracts surrounding document context, and bundles sanitized multimodal payloads.
"""

from __future__ import annotations

import os
from typing import Optional, Dict, Any, Tuple
from PIL import Image

import pytesseract
from glance.core.capture import CapturePayload
from glance.core.guardrails import PrivacyGuardrails, GuardrailResult
from glance.config import get_settings


class ContextExtractor:
    """Extracts text and visual context from screen captures and selections."""

    _tesseract_available: Optional[bool] = None

    @classmethod
    def is_tesseract_installed(cls) -> bool:
        """Checks if Tesseract binary is available on the system."""
        if cls._tesseract_available is not None:
            return cls._tesseract_available

        # Common Windows Tesseract install locations
        win_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
        ]
        for path in win_paths:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                cls._tesseract_available = True
                return True

        try:
            pytesseract.get_tesseract_version()
            cls._tesseract_available = True
            return True
        except Exception:
            cls._tesseract_available = False
            return False

    @classmethod
    def extract_ocr_text(cls, image: Optional[Image.Image]) -> str:
        """Extracts text from screenshot image using local Tesseract OCR."""
        if not image or not cls.is_tesseract_installed():
            return ""

        try:
            # Convert to grayscale for faster, cleaner OCR
            gray_img = image.convert("L")
            text = pytesseract.image_to_string(gray_img, lang="eng", config="--psm 6")
            return text.strip()
        except Exception as e:
            print(f"[Glance] OCR extraction error: {e}")
            return ""

    @classmethod
    def process_capture(cls, payload: CapturePayload) -> Tuple[str, str, str, GuardrailResult]:
        """Processes capture payload with guardrails and hybrid OCR context.
        
        Returns:
            (sanitized_selection, sanitized_page_context, screenshot_b64, guardrail_result)
        """
        settings = get_settings()
        sensitivity = settings.guardrail_sensitivity

        # 1. Guardrail check on selected text
        selected = payload.selected_text.strip()
        guardrail_result = PrivacyGuardrails.sanitize(
            text=selected,
            window_title=payload.window_title,
            sensitivity=sensitivity,
        )

        if guardrail_result.is_blocked:
            return "", "", "", guardrail_result

        sanitized_selection = guardrail_result.sanitized_text

        # 2. Extract OCR page context from screenshot
        raw_ocr_context = ""
        if payload.screenshot_image:
            raw_ocr_context = cls.extract_ocr_text(payload.screenshot_image)

        # 3. Guardrail check on OCR context
        ocr_guardrail = PrivacyGuardrails.sanitize(
            text=raw_ocr_context,
            window_title=payload.window_title,
            sensitivity=sensitivity,
        )
        sanitized_page_context = ocr_guardrail.sanitized_text if ocr_guardrail.is_safe else ""

        # Merge redaction logs
        if ocr_guardrail.redactions:
            guardrail_result.redactions.extend(ocr_guardrail.redactions)

        return (
            sanitized_selection,
            sanitized_page_context,
            payload.screenshot_b64,
            guardrail_result,
        )
