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
from glance.core.uia import UIAutomationHelper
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

    _winsdk_available: Optional[bool] = None

    @classmethod
    def is_windows_ocr_available(cls) -> bool:
        """Checks if Windows native OCR via winsdk is available."""
        if cls._winsdk_available is not None:
            return cls._winsdk_available
        try:
            import winsdk.windows.media.ocr
            cls._winsdk_available = True
            return True
        except Exception:
            cls._winsdk_available = False
            return False

    @classmethod
    def _extract_windows_ocr(cls, image: Image.Image) -> str:
        """Extracts text using hardware-accelerated Windows native Windows.Media.Ocr."""
        try:
            import asyncio
            import io
            import winsdk.windows.media.ocr as win_ocr
            import winsdk.windows.graphics.imaging as win_imaging
            import winsdk.windows.storage.streams as win_streams

            buf = io.BytesIO()
            if image.mode != "RGB":
                image = image.convert("RGB")
            image.save(buf, format="PNG")
            data = buf.getvalue()

            async def _run():
                ra_stream = win_streams.InMemoryRandomAccessStream()
                ra_writer = win_streams.DataWriter(ra_stream)
                ra_writer.write_bytes(bytearray(data))
                await ra_writer.store_async()
                await ra_writer.flush_async()
                ra_stream.seek(0)

                decoder = await win_imaging.BitmapDecoder.create_async(ra_stream)
                bitmap = await decoder.get_software_bitmap_async()

                engine = win_ocr.OcrEngine.try_create_from_user_profile_languages()
                if not engine:
                    return ""
                result = await engine.recognize_async(bitmap)
                lines = [line.text for line in result.lines]
                return "\n".join(lines).strip()

            try:
                loop = asyncio.new_event_loop()
                text = loop.run_until_complete(_run())
                loop.close()
                return text
            except Exception:
                return asyncio.run(_run())
        except Exception as e:
            print(f"[Glance] Windows native OCR error: {e}")
            return ""

    @classmethod
    def extract_ocr_text(cls, image: Optional[Image.Image]) -> str:
        """Extracts text from screenshot image using Windows Native OCR or local Tesseract."""
        if not image:
            return ""

        # 1. Prefer Windows Native OCR (built into Windows, instant, no external bin needed)
        if cls.is_windows_ocr_available():
            win_text = cls._extract_windows_ocr(image)
            if win_text:
                return win_text

        # 2. Fallback to pytesseract if installed
        if cls.is_tesseract_installed():
            try:
                gray_img = image.convert("L")
                text = pytesseract.image_to_string(gray_img, lang="eng", config="--psm 6")
                return text.strip()
            except Exception as e:
                print(f"[Glance] Tesseract OCR error: {e}")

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

        # 2. If no text was selected, check UIA and OCR (skip heavy UIA/OCR when text is already provided)
        sanitized_page_context = ""
        if not sanitized_selection:
            uia_info = {}
            try:
                uia_info = UIAutomationHelper.get_element_under_cursor()
                GENERIC_CONTAINERS = {"document", "window", "pane", "client", "custom", "group", "scrollviewer"}
                GENERIC_TITLES = {"pdf document", "desktop", "workspace", "chromium", "unknown", ""}

                if uia_info.get("name"):
                    elem_name = uia_info["name"].strip()
                    elem_type = uia_info.get("control_type", "").replace("Control", "").strip()
                    if elem_type.lower() not in GENERIC_CONTAINERS and elem_name.lower() not in GENERIC_TITLES:
                        sanitized_selection = f"{elem_name} ({elem_type})" if elem_type else elem_name
            except Exception as uia_err:
                print(f"[Glance] UIA inspection error: {uia_err}")

            # 3. Extract OCR page context from screenshot in full screen mode
            if payload.screenshot_image:
                try:
                    raw_ocr_context = cls.extract_ocr_text(payload.screenshot_image)
                    ocr_guardrail = PrivacyGuardrails.sanitize(
                        text=raw_ocr_context,
                        window_title=payload.window_title,
                        sensitivity=sensitivity,
                    )
                    sanitized_page_context = ocr_guardrail.sanitized_text if ocr_guardrail.is_safe else ""
                    if ocr_guardrail.redactions:
                        guardrail_result.redactions.extend(ocr_guardrail.redactions)
                except Exception as ocr_err:
                    print(f"[Glance] OCR page context error: {ocr_err}")

            if uia_info.get("summary"):
                sanitized_page_context = f"[Target Element under cursor: {uia_info['summary']}]\n\n{sanitized_page_context}".strip()

        return (
            sanitized_selection,
            sanitized_page_context,
            payload.screenshot_b64,
            guardrail_result,
        )
