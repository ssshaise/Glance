"""Multimodal input helpers for Glance: Speech-to-Text and Document/PDF parsing."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any, Dict, List

import httpx
from PIL import Image

from config import get_settings, get_settings_manager

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_DOC_BYTES = 30 * 1024 * 1024    # 30 MB
MAX_TEXT_CHARS = 18000
MAX_PDF_PAGES = 20

TEXT_FILE_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".rst", ".csv", ".tsv", ".json", ".jsonl",
    ".yaml", ".yml", ".toml", ".ini", ".env", ".log", ".xml", ".html", ".htm",
    ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".py", ".java", ".c", ".cpp",
    ".h", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".sh", ".ps1", ".sql",
}


async def _transcribe_openai_compatible(
    endpoint: str,
    api_key: str,
    model: str,
    audio_bytes: bytes,
    filename: str,
    content_type: str,
) -> str:
    files = {
        "file": (filename or "recording.webm", audio_bytes, content_type or "audio/webm"),
    }
    data = {"model": model}
    async with httpx.AsyncClient(timeout=45.0) as client:
        res = await client.post(
            endpoint,
            headers={"Authorization": f"Bearer {api_key}"},
            data=data,
            files=files,
        )
    if res.status_code >= 400:
        detail = res.text[:200]
        raise ValueError(f"Transcription failed ({res.status_code}): {detail}")
    payload = res.json()
    return (payload.get("text") or "").strip()


def _transcribe_gemini_sync(api_key: str, model_name: str, audio_bytes: bytes, content_type: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime)
    prompt = "Transcribe the spoken audio accurately as plain text with punctuation. Output only the transcription."

    candidates = []
    if model_name:
        candidates.append(model_name)
    for fallback in ("gemini-2.5-flash", "gemini-2.0-flash"):
        if fallback not in candidates:
            candidates.append(fallback)

    last_err: Exception | None = None
    for candidate in candidates:
        try:
            resp = client.models.generate_content(
                model=candidate,
                contents=[prompt, audio_part],
            )
            text = (getattr(resp, "text", None) or "").strip()
            if text:
                return text
        except Exception as err:
            last_err = err
    raise ValueError(f"Gemini audio transcription failed: {last_err}")


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> Dict[str, Any]:
    """Transcribes microphone audio using Groq Whisper, OpenAI Whisper, or Gemini Audio."""
    if not audio_bytes:
        raise ValueError("Audio recording is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Audio recording exceeds 25 MB limit.")

    mgr = get_settings_manager()
    settings = get_settings()
    active = settings.active_provider

    # Prefer active provider if it supports STT, otherwise try available keys
    order: List[str] = []
    for p in (active, "groq", "openai", "gemini"):
        if p in ("groq", "openai", "gemini") and p not in order:
            order.append(p)

    errors: List[str] = []
    for provider in order:
        key = mgr.get_api_key(provider)  # type: ignore[arg-type]
        if not key:
            continue
        try:
            if provider == "groq":
                text = await _transcribe_openai_compatible(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    key,
                    "whisper-large-v3-turbo",
                    audio_bytes,
                    filename,
                    content_type,
                )
                return {"text": text, "provider": "groq"}
            if provider == "openai":
                text = await _transcribe_openai_compatible(
                    "https://api.openai.com/v1/audio/transcriptions",
                    key,
                    "whisper-1",
                    audio_bytes,
                    filename,
                    content_type,
                )
                return {"text": text, "provider": "openai"}
            if provider == "gemini":
                import asyncio
                text = await asyncio.to_thread(
                    _transcribe_gemini_sync,
                    key,
                    settings.gemini_model,
                    audio_bytes,
                    content_type,
                )
                return {"text": text, "provider": "gemini"}
        except Exception as err:
            errors.append(f"{provider}: {err}")

    if not errors:
        raise ValueError(
            "Voice input requires a Groq, OpenAI, or Gemini API key configured in Settings."
        )
    raise ValueError(" | ".join(errors))


def _encode_pil_jpeg(img: Image.Image, max_width: int = 1400, quality: int = 88) -> str:
    if img.mode != "RGB":
        img = img.convert("RGB")
    if img.width > max_width:
        scale = max_width / img.width
        img = img.resize((max_width, max(1, int(img.height * scale))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def parse_document_upload(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Extracts text and optional page preview image from uploaded PDFs or text/code files."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(file_bytes) > MAX_DOC_BYTES:
        raise ValueError("Uploaded file exceeds 30 MB limit.")

    name = Path(filename or "document").name
    ext = Path(name).suffix.lower()

    if ext == ".pdf":
        import fitz  # PyMuPDF

        doc = fitz.open(stream=file_bytes, filetype="pdf")
        try:
            total_pages = len(doc)
            if total_pages == 0:
                raise ValueError("PDF contains no pages.")

            chunks: List[str] = []
            char_count = 0
            truncated = False
            for idx in range(min(total_pages, MAX_PDF_PAGES)):
                page_text = (doc[idx].get_text("text") or "").strip()
                if not page_text:
                    continue
                block = f"--- Page {idx + 1} of {total_pages} ---\n{page_text}"
                if char_count + len(block) > MAX_TEXT_CHARS:
                    remaining = max(0, MAX_TEXT_CHARS - char_count)
                    if remaining > 100:
                        chunks.append(block[:remaining] + "\n...[truncated]")
                    truncated = True
                    break
                chunks.append(block)
                char_count += len(block) + 2

            if total_pages > MAX_PDF_PAGES:
                truncated = True

            # Render first page for multimodal figure/layout inspection
            preview_b64 = ""
            try:
                pix = doc[0].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                pil_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                preview_b64 = _encode_pil_jpeg(pil_img)
            except Exception:
                preview_b64 = ""

            extracted = "\n\n".join(chunks).strip()
            if not extracted:
                extracted = f"[Scanned or image-only PDF '{name}' ({total_pages} pages) — inspect attached page preview.]"

            return {
                "filename": name,
                "file_type": "pdf",
                "page_count": total_pages,
                "truncated": truncated,
                "extracted_text": extracted,
                "preview_b64": preview_b64,
            }
        finally:
            doc.close()

    if ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
        pil_img = Image.open(io.BytesIO(file_bytes))
        preview_b64 = _encode_pil_jpeg(pil_img, max_width=1920, quality=92)
        return {
            "filename": name,
            "file_type": "image",
            "page_count": 1,
            "truncated": False,
            "extracted_text": "",
            "preview_b64": preview_b64,
        }

    if ext in TEXT_FILE_EXTENSIONS or not ext:
        raw_text = file_bytes.decode("utf-8", errors="replace").strip()
        truncated = len(raw_text) > MAX_TEXT_CHARS
        extracted = raw_text[:MAX_TEXT_CHARS] + ("\n...[truncated]" if truncated else "")
        return {
            "filename": name,
            "file_type": ext.lstrip(".") or "text",
            "page_count": 1,
            "truncated": truncated,
            "extracted_text": extracted,
            "preview_b64": "",
        }

    raise ValueError(
        f"Unsupported file type '{ext}'. Supported formats: PDF, images (PNG/JPG/WEBP), and text/code/markdown files."
    )
