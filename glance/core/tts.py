"""Offline Text-To-Speech (TTS) engine for Glance.

Provides asynchronous, non-blocking audio narration using Windows SAPI5 via pyttsx3.
"""

from __future__ import annotations

import queue
import re
import threading
from typing import Optional

from glance.config import get_settings


def clean_markdown_for_speech(text: str) -> str:
    """Strips markdown code blocks, URLs, and formatting for clean natural speech."""
    # Remove code blocks
    text = re.sub(r"```[\s\S]*?```", " Code block omitted. ", text)
    # Remove inline code
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Remove markdown links [title](url) -> title
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Remove markdown headers and bullets
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s*", "", text, flags=re.MULTILINE)
    # Remove bold/italics
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)
    return text.strip()


class TTSEngine:
    """Thread-safe background speech synthesizer."""

    _instance: Optional[TTSEngine] = None

    def __new__(cls) -> TTSEngine:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        self._queue: queue.Queue[Optional[str]] = queue.Queue()
        self._is_speaking = False
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._thread.start()

    def _worker_loop(self) -> None:
        """Background worker thread initializing and running pyttsx3."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            settings = get_settings()
            engine.setProperty("rate", settings.tts_rate)
            engine.setProperty("volume", settings.tts_volume)
        except Exception as e:
            print(f"[Glance] TTSEngine initialization failed: {e}")
            engine = None

        while True:
            text = self._queue.get()
            if text is None:
                break

            if not engine or not get_settings().tts_enabled:
                self._queue.task_done()
                continue

            self._is_speaking = True
            try:
                clean_text = clean_markdown_for_speech(text)
                if clean_text:
                    engine.say(clean_text)
                    engine.runAndWait()
            except Exception as e:
                print(f"[Glance] TTSEngine playback error: {e}")
            finally:
                self._is_speaking = False
                self._queue.task_done()

    def speak(self, text: str) -> None:
        """Queues text to be spoken."""
        self.stop()
        self._queue.put(text)

    def stop(self) -> None:
        """Interrupts ongoing speech queue."""
        with self._queue.mutex:
            self._queue.queue.clear()
        self._is_speaking = False

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking


def get_tts() -> TTSEngine:
    return TTSEngine()
