"""Text-To-Speech (TTS) engine for Glance.

Provides:
1. Fast Local Neural ONNX speech via `piper-tts` (~130 ms latency, offline)
2. Natural Microsoft Edge Neural TTS MP3 synthesis (`edge-tts`)
3. Markdown / LaTeX / table / HTML speech pre-processor & LRU audio cache
4. Offline Windows SAPI5 fallback via `pyttsx3`
"""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import io
from pathlib import Path
import queue
import re
import threading
from typing import Dict, List, Optional, Tuple
import wave

from config import CONFIG_DIR, get_settings


PIPER_VOICES: List[Dict[str, str]] = [
    {"id": "en_US-lessac-medium", "label": "Lessac (US) — Natural Female", "locale": "en-US"},
    {"id": "en_US-ryan-medium", "label": "Ryan (US) — Crisp Male", "locale": "en-US"},
    {"id": "en_US-amy-medium", "label": "Amy (US) — Warm Female", "locale": "en-US"},
    {"id": "en_GB-alan-medium", "label": "Alan (UK) — Clear Male", "locale": "en-GB"},
    {"id": "en_GB-alba-medium", "label": "Alba (UK) — Natural Female", "locale": "en-GB"},
]

DEFAULT_PIPER_VOICE = "en_US-lessac-medium"
DEFAULT_EDGE_VOICE = "en-CA-LiamNeural"

_PIPER_VOICE_IDS = {v["id"] for v in PIPER_VOICES}
_PIPER_CACHE_LOCK = threading.Lock()
_PIPER_VOICES_LOADED: Dict[str, object] = {}

_AUDIO_CACHE_LOCK = threading.Lock()
_AUDIO_CACHE: "OrderedDict[Tuple[str, str, float, str], bytes]" = OrderedDict()
_AUDIO_CACHE_MAX = 64


def get_voices_dir() -> Path:
    voices_dir = CONFIG_DIR / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    return voices_dir


def is_piper_voice_downloaded(voice_id: str) -> bool:
    vdir = get_voices_dir()
    return (vdir / f"{voice_id}.onnx").exists() and (vdir / f"{voice_id}.onnx.json").exists()


def resolve_voice_for_engine(engine: str, voice: Optional[str]) -> str:
    """Returns a valid voice ID matching the chosen TTS engine."""
    candidate = (voice or "").strip()
    if (engine or "piper").lower() == "piper":
        if candidate in _PIPER_VOICE_IDS:
            return candidate
        return DEFAULT_PIPER_VOICE
    if candidate and candidate not in _PIPER_VOICE_IDS and "-" in candidate:
        return candidate
    return DEFAULT_EDGE_VOICE


def _cache_get(key: Tuple[str, str, float, str]) -> Optional[bytes]:
    with _AUDIO_CACHE_LOCK:
        hit = _AUDIO_CACHE.get(key)
        if hit is not None:
            _AUDIO_CACHE.move_to_end(key)
        return hit


def _cache_put(key: Tuple[str, str, float, str], data: bytes) -> None:
    if not data:
        return
    with _AUDIO_CACHE_LOCK:
        _AUDIO_CACHE[key] = data
        _AUDIO_CACHE.move_to_end(key)
        while len(_AUDIO_CACHE) > _AUDIO_CACHE_MAX:
            _AUDIO_CACHE.popitem(last=False)


EDGE_VOICES: List[Dict[str, str]] = [
    {"id": "en-CA-LiamNeural", "label": "Liam (Canada) — Natural Male", "locale": "en-CA"},
    {"id": "en-CA-ClaraNeural", "label": "Clara (Canada) — Natural Female", "locale": "en-CA"},
    {"id": "en-US-AndrewNeural", "label": "Andrew (US) — Warm Male", "locale": "en-US"},
    {"id": "en-US-AriaNeural", "label": "Aria (US) — Natural Female", "locale": "en-US"},
    {"id": "en-US-AvaNeural", "label": "Ava (US) — Conversational Female", "locale": "en-US"},
    {"id": "en-GB-RyanNeural", "label": "Ryan (UK) — Natural Male", "locale": "en-GB"},
    {"id": "en-GB-SoniaNeural", "label": "Sonia (UK) — Natural Female", "locale": "en-GB"},
    {"id": "en-AU-WilliamNeural", "label": "William (Australia) — Natural Male", "locale": "en-AU"},
    {"id": "en-IN-NeerjaNeural", "label": "Neerja (India) — Natural Female", "locale": "en-IN"},
    {"id": "en-IN-PrabhatNeural", "label": "Prabhat (India) — Natural Male", "locale": "en-IN"},
    {"id": "en-HK-YanNeural", "label": "Yan (Hong Kong) — Natural Female", "locale": "en-HK"},
    {"id": "en-HK-SamNeural", "label": "Sam (Hong Kong) — Natural Male", "locale": "en-HK"},
]

_GREEK_AND_SYMBOLS = {
    r"\\alpha": "alpha",
    r"\\beta": "beta",
    r"\\gamma": "gamma",
    r"\\delta": "delta",
    r"\\Delta": "delta",
    r"\\epsilon": "epsilon",
    r"\\theta": "theta",
    r"\\lambda": "lambda",
    r"\\mu": "mu",
    r"\\pi": "pi",
    r"\\sigma": "sigma",
    r"\\Sigma": "sum of",
    r"\\phi": "phi",
    r"\\omega": "omega",
    r"\\infty": "infinity",
    r"\\times": " times ",
    r"\\cdot": " times ",
    r"\\div": " divided by ",
    r"\\pm": " plus or minus ",
    r"\\approx": " approximately equals ",
    r"\\leq": " less than or equal to ",
    r"\\le": " less than or equal to ",
    r"\\geq": " greater than or equal to ",
    r"\\ge": " greater than or equal to ",
    r"\\neq": " not equal to ",
    r"\\rightarrow": " approaches ",
    r"\\to": " to ",
}


def _convert_latex_expr(expr: str) -> str:
    """Turns a LaTeX math fragment into readable spoken English."""
    expr = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1 over \2", expr)
    expr = re.sub(r"\\sqrt\{([^{}]+)\}", r"square root of \1", expr)
    expr = re.sub(r"\^\{2\}|\^2\b", " squared", expr)
    expr = re.sub(r"\^\{3\}|\^3\b", " cubed", expr)
    expr = re.sub(r"\^\{([^{}]+)\}", r" to the power of \1", expr)
    expr = re.sub(r"_\{([^{}]+)\}", r" sub \1", expr)
    for pattern, spoken in _GREEK_AND_SYMBOLS.items():
        expr = re.sub(pattern + r"\b", spoken, expr)
    # Strip remaining braces and LaTeX formatting commands (\mathbf, \text, etc.)
    expr = re.sub(r"\\[a-zA-Z]+", " ", expr)
    expr = expr.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", expr).strip()


def _convert_markdown_tables(text: str) -> str:
    """Converts GFM markdown tables into smooth spoken sentences."""
    lines = text.splitlines()
    out: List[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        is_table_row = "|" in line and line.strip().startswith("|")
        if is_table_row and i + 1 < len(lines) and re.match(r"^\s*\|[\s:\-\|]+\|\s*$", lines[i + 1]):
            headers = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2  # skip header and divider
            while i < len(lines) and "|" in lines[i] and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                parts = []
                for idx, cell in enumerate(cells):
                    if not cell:
                        continue
                    if idx < len(headers) and headers[idx]:
                        parts.append(f"{headers[idx]}: {cell}")
                    else:
                        parts.append(cell)
                if parts:
                    out.append(". ".join(parts) + ".")
                i += 1
            continue
        out.append(line)
        i += 1
    return "\n".join(out)


def clean_markdown_for_speech(text: str) -> str:
    """Strips markdown, tables, HTML, emojis, and LaTeX into clean natural speech."""
    if not text:
        return ""

    # Replace fenced code blocks with a short spoken pause note
    text = re.sub(r"```[\s\S]*?```", ". Code snippet omitted. ", text)
    # Remove HTML line breaks and simple tags like <br>, <br/>, <b>, <code>
    text = re.sub(r"<br\s*/?>", ". ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?[a-zA-Z][^>]*>", " ", text)
    # Convert Markdown tables before stripping formatting
    text = _convert_markdown_tables(text)
    # Inline code
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Markdown images & links
    text = re.sub(r"!\[([^\]]*)\]\([^\)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Convert LaTeX block and inline math (leave lone currency like $100 untouched)
    text = re.sub(r"\$\$([\s\S]*?)\$\$", lambda m: " " + _convert_latex_expr(m.group(1)) + " ", text)
    text = re.sub(r"\\\[([\s\S]*?)\\\]", lambda m: " " + _convert_latex_expr(m.group(1)) + " ", text)
    text = re.sub(r"\\\(([\s\S]*?)\\\)", lambda m: " " + _convert_latex_expr(m.group(1)) + " ", text)
    text = re.sub(r"(?<!\d)\$([^\$\n]+?)\$(?!\d)", lambda m: " " + _convert_latex_expr(m.group(1)) + " ", text)
    # Remove horizontal rules, blockquotes, headers, and list markers
    text = re.sub(r"^\s*[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    # Remove bold/italics/strikethrough
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"(?<!\w)_([^_]+)_(?!\w)", r"\1", text)
    text = re.sub(r"~~([^~]+)~~", r"\1", text)
    # Strip emojis & pictographs so TTS does not read symbol names or pause awkwardly
    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", text)
    # Collapse excessive newlines/spaces into clean pauses
    text = re.sub(r"\n{2,}", ". ", text)
    text = re.sub(r"\n", " ", text)
    text = re.sub(r"\.\s*\.", ".", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _get_or_load_piper_voice(voice_id: str, allow_download: bool = True):
    """Loads (and downloads once if needed) a Piper ONNX voice into memory."""
    safe_id = resolve_voice_for_engine("piper", voice_id)
    with _PIPER_CACHE_LOCK:
        cached = _PIPER_VOICES_LOADED.get(safe_id)
        if cached is not None:
            return cached

        vdir = get_voices_dir()
        model_path = vdir / f"{safe_id}.onnx"
        cfg_path = vdir / f"{safe_id}.onnx.json"

        if not (model_path.exists() and cfg_path.exists()):
            if not allow_download:
                return None
            from piper.download_voices import download_voice
            download_voice(safe_id, vdir)

        from piper.voice import PiperVoice
        voice_obj = PiperVoice.load(model_path, config_path=cfg_path)
        _PIPER_VOICES_LOADED[safe_id] = voice_obj
        return voice_obj


def prewarm_piper_voice(voice_id: str = DEFAULT_PIPER_VOICE) -> None:
    """Warms up the local Piper ONNX runtime if the model is already on disk."""
    try:
        safe_id = resolve_voice_for_engine("piper", voice_id)
        if not is_piper_voice_downloaded(safe_id):
            return
        voice_obj = _get_or_load_piper_voice(safe_id, allow_download=False)
        if voice_obj is not None:
            # Single dummy inference warms up ONNX/espeak graph so first user click is ~130ms
            list(voice_obj.synthesize("Ready."))
    except Exception as e:
        print(f"[Glance] Piper prewarm skipped: {e}")


def synthesize_piper_wav(
    text: str,
    voice: str = DEFAULT_PIPER_VOICE,
    speed: float = 1.0,
) -> bytes:
    """Synthesizes cleaned speech to WAV bytes using local offline Piper ONNX."""
    clean = clean_markdown_for_speech(text)
    if not clean:
        return b""

    safe_voice = resolve_voice_for_engine("piper", voice)
    clamped_speed = round(max(0.5, min(2.0, float(speed or 1.0))), 2)
    text_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]
    cache_key = ("piper", safe_voice, clamped_speed, text_hash)

    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    from piper.config import SynthesisConfig
    voice_obj = _get_or_load_piper_voice(safe_voice, allow_download=True)
    if voice_obj is None:
        raise RuntimeError(f"Failed to load Piper voice: {safe_voice}")

    syn_cfg = SynthesisConfig(length_scale=round(1.0 / clamped_speed, 3))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        voice_obj.synthesize_wav(clean, wav_file, syn_config=syn_cfg)

    audio_bytes = buf.getvalue()
    _cache_put(cache_key, audio_bytes)
    return audio_bytes


async def synthesize_edge_mp3(
    text: str,
    voice: str = DEFAULT_EDGE_VOICE,
    speed: float = 1.0,
) -> bytes:
    """Synthesizes natural neural speech to MP3 bytes using Microsoft Edge TTS."""
    clean = clean_markdown_for_speech(text)
    if not clean:
        return b""

    import edge_tts

    selected_voice = resolve_voice_for_engine("edge", voice)
    clamped_speed = round(max(0.5, min(2.0, float(speed or 1.0))), 2)
    text_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]
    cache_key = ("edge", selected_voice, clamped_speed, text_hash)

    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    pct = round((clamped_speed - 1.0) * 100)
    rate_str = f"{pct:+d}%"

    communicate = edge_tts.Communicate(clean, voice=selected_voice, rate=rate_str)
    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            audio_chunks.extend(chunk["data"])
    audio_bytes = bytes(audio_chunks)
    _cache_put(cache_key, audio_bytes)
    return audio_bytes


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

    async def speak_text_to_audio_bytes(self, text: str) -> bytes:
        """Synthesizes text to audio stream bytes using local Piper ONNX."""
        try:
            return synthesize_piper_wav(text)
        except Exception:
            return b""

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
