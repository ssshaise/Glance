import os
import sys
from pathlib import Path
import asyncio
import threading
import uuid
import json
import dataclasses
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Depends, HTTPException, Response, UploadFile, File, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager

# Path resolution for backend imports
_backend_dir = Path(__file__).resolve().parent
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))

try:
    from agent.state import GlanceState
    from agent.graph import AgentRunner, stream_manager
    from core.capture import CapturePayload, ScreenCapture, WindowHelper
    from core.context import ContextExtractor
    from core.multimodal import transcribe_audio, parse_document_upload
    from core.tts import (
        get_tts,
        EDGE_VOICES,
        PIPER_VOICES,
        is_piper_voice_downloaded,
        prewarm_piper_voice,
        resolve_voice_for_engine,
        synthesize_edge_mp3,
        synthesize_piper_wav,
    )
    from core.auth import (
        is_supabase_configured,
        get_auth_session_status,
        supabase_sign_up,
        supabase_sign_in_password,
        supabase_exchange_oauth,
        supabase_send_password_reset,
        supabase_sign_out,
        has_ready_ai_provider,
    )
    from config import get_settings, get_settings_manager
    from db.database import get_database
    from security import verify_bearer_token, verify_websocket_connection
except ImportError:
    from agent.state import GlanceState
    from agent.graph import AgentRunner, stream_manager
    from core.capture import CapturePayload, ScreenCapture, WindowHelper
    from core.context import ContextExtractor
    from core.multimodal import transcribe_audio, parse_document_upload
    from core.tts import (
        get_tts,
        EDGE_VOICES,
        PIPER_VOICES,
        is_piper_voice_downloaded,
        prewarm_piper_voice,
        resolve_voice_for_engine,
        synthesize_edge_mp3,
        synthesize_piper_wav,
    )
    from core.auth import (
        is_supabase_configured,
        get_auth_session_status,
        supabase_sign_up,
        supabase_sign_in_password,
        supabase_exchange_oauth,
        supabase_send_password_reset,
        supabase_sign_out,
        has_ready_ai_provider,
    )
    from config import get_settings, get_settings_manager
    from db.database import get_database
    from security import verify_bearer_token, verify_websocket_connection

_main_loop: Optional[asyncio.AbstractEventLoop] = None
_bound_port: int = 8000

def set_bound_port(port: int):
    global _bound_port
    _bound_port = port

def get_bound_port() -> int:
    return _bound_port

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_text(json.dumps(message))
            except Exception:
                self.disconnect(connection)

manager = ConnectionManager()

_capture_listener = None
_overlay_bounds = {"x": 0, "y": 0, "width": 0, "height": 0, "visible": False, "focused": False}

def get_overlay_bounds():
    b = _overlay_bounds
    return (b["x"], b["y"], b["width"], b["height"], b["visible"], 0)

def is_overlay_focused() -> bool:
    return bool(_overlay_bounds.get("focused", False))

def trigger_capture_broadcast(
    payload: CapturePayload,
    waiting_for_selection: bool = False,
    is_snip: bool = False,
    override_context: str = "",
):
    """Processes capture and broadcasts to all active WebSocket clients."""
    if is_supabase_configured() and not get_settings().supabase_access_token:
        if _main_loop and _main_loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast({"type": "auth_required"}), _main_loop)
        return

    if is_snip:
        selected = payload.selected_text
        page_context = override_context or ""
        b64_img = payload.screenshot_b64
        guardrail = {}
    else:
        selected, page_context, b64_img, guardrail = ContextExtractor.process_capture(payload)
        if waiting_for_selection or not selected:
            selected = ""

    session_id = f"sess_{uuid.uuid4().hex[:10]}"
    mode = get_settings().default_mode

    state = GlanceState(
        session_id=session_id,
        selected_text=selected,
        window_title=payload.window_title,
        page_context=page_context,
        screenshot_b64=b64_img,
        is_snip=is_snip,
        mode=mode,
        cursor_pos=(payload.cursor_x, payload.cursor_y),
        window_rect=payload.window_rect,
        guardrail_status=guardrail or {},
    )

    state_dict = dataclasses.asdict(state)
    state_dict.pop("messages", None)
    state_dict["image"] = b64_img
    state_dict["screenshot_b64"] = b64_img
    state_dict["is_snip"] = is_snip
    state_dict["cursor_x"] = payload.cursor_x
    state_dict["cursor_y"] = payload.cursor_y
    state_dict["window_rect"] = list(payload.window_rect)

    broadcast_data = {
        "type": "capture",
        "waiting_for_selection": waiting_for_selection,
        "is_snip": is_snip,
        "state": state_dict,
    }

    if _main_loop and _main_loop.is_running():
        asyncio.run_coroutine_threadsafe(manager.broadcast(broadcast_data), _main_loop)

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _main_loop, _capture_listener
    _main_loop = asyncio.get_running_loop()

    # Start global capture & text-selection listener
    try:
        from core.capture import GlobalCaptureListener
        _capture_listener = GlobalCaptureListener(
            on_hotkey_triggered=lambda p: trigger_capture_broadcast(p, waiting_for_selection=not bool(p.selected_text)),
            on_selection_captured=lambda p: trigger_capture_broadcast(p, waiting_for_selection=False),
            on_preselected_hotkey=lambda p: trigger_capture_broadcast(p, waiting_for_selection=False),
            get_overlay_bounds_fn=get_overlay_bounds,
            is_overlay_focused_fn=is_overlay_focused,
        )
        # Keep auto-selection inactive until user opens Glance via hotkey/tray
        _capture_listener.set_buddy_active(False)
        _capture_listener.start()
        print("[Glance Sidecar] GlobalCaptureListener started successfully.")
    except Exception as e:
        print(f"[Glance Sidecar] Failed to start GlobalCaptureListener: {e}", file=sys.stderr)

    # Pre-warm local Piper neural runtime in background if enabled and already cached on disk
    try:
        startup_settings = get_settings()
        if startup_settings.tts_enabled and startup_settings.tts_engine == "piper":
            threading.Thread(
                target=prewarm_piper_voice,
                args=(startup_settings.tts_voice,),
                daemon=True,
            ).start()
    except Exception:
        pass

    # Emit ready handshake once event loop and app are active
    sys.stdout.write(f"GLANCE_SIDECAR_READY:{json.dumps({'port': _bound_port, 'pid': os.getpid()})}\n")
    sys.stdout.flush()
    yield

    if _capture_listener:
        try:
            _capture_listener.stop()
        except Exception:
            pass

app = FastAPI(title="Glance Sidecar API", lifespan=lifespan)

# Allow packaged Electron renderer (file:// / app:// / null) and local Vite dev server
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(file://.*|app://.*|null|http://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health_endpoint():
    """Healthcheck endpoint for Electron lifecycle and supervisor watchdog."""
    return {"status": "ok", "port": _bound_port, "pid": os.getpid()}

@app.post("/broadcast", dependencies=[Depends(verify_bearer_token)])
async def broadcast_endpoint(request: Request):
    data = await request.json()
    await manager.broadcast(data)
    return {"status": "ok"}

@app.post("/api/capture", dependencies=[Depends(verify_bearer_token)])
async def manual_capture_endpoint():
    """Triggers screen and selection capture on demand."""
    if is_supabase_configured() and not get_settings().supabase_access_token:
        await manager.broadcast({"type": "auth_required"})
        return {"status": "auth_required", "has_selection": False}
    if _capture_listener:
        payload = await asyncio.to_thread(_capture_listener.manual_capture)
        waiting = not bool(payload.selected_text)
        _capture_listener.set_buddy_active(True)
        trigger_capture_broadcast(payload, waiting_for_selection=waiting)
        return {"status": "ok", "has_selection": bool(payload.selected_text)}
    return {"status": "error", "message": "Capture listener not active"}

@app.post("/api/overlay-bounds", dependencies=[Depends(verify_bearer_token)])
async def overlay_bounds_endpoint(request: Request):
    """Updates overlay bounds from Electron and syncs active capture state with visibility."""
    global _overlay_bounds
    try:
        data = await request.json()
        if isinstance(data, dict):
            _overlay_bounds.update(data)
            if "visible" in data and _capture_listener:
                _capture_listener.set_buddy_active(bool(data["visible"]))
            return {"status": "ok"}
    except Exception:
        pass
    return {"status": "ignored"}

class SnipRequest(BaseModel):
    rect: List[int]  # [left, top, right, bottom] in physical screen pixels
    points: Optional[List[List[int]]] = None  # Freehand stroke points relative to rect
    mode: str = "freehand"

@app.post("/api/snip", dependencies=[Depends(verify_bearer_token)])
async def snip_capture_endpoint(req: SnipRequest):
    """Captures a user-drawn/snipped screen region, extracts OCR, and triggers AI analysis."""
    if len(req.rect) != 4:
        raise HTTPException(status_code=400, detail="Invalid snip rectangle")

    left, top, right, bottom = [int(v) for v in req.rect]
    if right <= left or bottom <= top:
        raise HTTPException(status_code=400, detail="Empty snip region")

    if is_supabase_configured() and not get_settings().supabase_access_token:
        await manager.broadcast({"type": "auth_required"})
        return {"status": "auth_required", "has_ocr": False}

    pil_img, b64_img = ScreenCapture.capture_region(rect=(left, top, right, bottom), min_size=16)
    if not pil_img:
        return {"status": "error", "message": "Failed to capture screen region"}

    ocr_text = ContextExtractor.extract_ocr_text(pil_img)
    title, win_rect = WindowHelper.get_foreground_window_info()

    # Annotate freehand stroke on image copy for visual highlight after clean OCR extraction
    if req.points and len(req.points) >= 2:
        try:
            rel_pts = [(int(p[0]), int(p[1])) for p in req.points if len(p) >= 2]
            annotated = ScreenCapture.annotate_freehand_region(pil_img, rel_pts)
            b64_img = ScreenCapture.encode_image(annotated)
        except Exception:
            pass

    if _capture_listener:
        _capture_listener.set_buddy_active(True)

    width = right - left
    height = bottom - top
    payload = CapturePayload(
        selected_text="[Snipped Visual Region]",
        window_title=title,
        screenshot_image=pil_img,
        screenshot_b64=b64_img,
        cursor_x=(left + right) // 2,
        cursor_y=(top + bottom) // 2,
        window_rect=(left, top, right, bottom),
    )
    extra_ctx = f"Snipped {req.mode} region ({width}x{height}px) from '{title}'."
    if ocr_text.strip():
        extra_ctx += (
            "\n\nOCR labels detected inside snipped figure "
            "(secondary reference only — prioritize inspecting the visual image itself):\n"
            f"{ocr_text.strip()}"
        )

    # Capture brief background window text only so the tutor knows what document/topic the figure belongs to
    if win_rect and win_rect[2] > win_rect[0] and win_rect[3] > win_rect[1]:
        try:
            win_img, _ = await asyncio.to_thread(ScreenCapture.capture_region, win_rect, None, 100)
            if win_img:
                win_ocr = await asyncio.to_thread(ContextExtractor.extract_ocr_text, win_img)
                focused_win_ocr = ContextExtractor._extract_focused_context(win_ocr, ocr_text, max_chars=1200)
                if focused_win_ocr:
                    extra_ctx += (
                        "\n\nBackground Window Topic Context "
                        "(use only to understand the surrounding document, not to replace explaining the circled figure):\n"
                        f"{focused_win_ocr}"
                    )
        except Exception:
            pass

    trigger_capture_broadcast(payload, waiting_for_selection=False, is_snip=True, override_context=extra_ctx)
    return {"status": "ok", "has_ocr": bool(ocr_text.strip())}

@app.post("/api/internal/secrets", dependencies=[Depends(verify_bearer_token)])
async def sync_secrets_endpoint(request: Request):
    """Receives decrypted secrets from Electron safeStorage (DPAPI) and caches in memory."""
    try:
        secrets = await request.json()
        if isinstance(secrets, dict):
            get_settings_manager().inject_secrets(secrets)
            return {"status": "ok", "synced_keys": list(secrets.keys())}
        return {"status": "error", "message": "Expected JSON dictionary"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class AuthConfigureRequest(BaseModel):
    supabase_url: str
    supabase_anon_key: str


class AuthSignUpRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""


class AuthLoginRequest(BaseModel):
    email: str
    password: str


class AuthOAuthExchangeRequest(BaseModel):
    code: str = ""
    code_verifier: str = ""
    access_token: str = ""
    refresh_token: str = ""


class AuthResetRequest(BaseModel):
    email: str


@app.get("/api/auth/session", dependencies=[Depends(verify_bearer_token)])
async def auth_session_endpoint():
    """Returns live Supabase auth status, user profile, and BYOK onboarding state."""
    return await get_auth_session_status()


@app.post("/api/auth/configure", dependencies=[Depends(verify_bearer_token)])
async def auth_configure_endpoint(req: AuthConfigureRequest):
    """Configures Supabase project URL and Anon Key in settings."""
    url = req.supabase_url.strip().rstrip("/")
    key = req.supabase_anon_key.strip()
    if not url.startswith("http") or not key:
        raise HTTPException(status_code=400, detail="Valid Supabase URL and Anon Key are required.")
    get_settings_manager().update(supabase_url=url, supabase_anon_key=key)
    return await get_auth_session_status()


@app.post("/api/auth/signup", dependencies=[Depends(verify_bearer_token)])
async def auth_signup_endpoint(req: AuthSignUpRequest):
    """Registers a new user via Supabase Auth."""
    try:
        return await supabase_sign_up(req.email, req.password, req.full_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Auth service error: {e}")


@app.post("/api/auth/login", dependencies=[Depends(verify_bearer_token)])
async def auth_login_endpoint(req: AuthLoginRequest):
    """Signs in an existing user with email and password via Supabase Auth."""
    try:
        return await supabase_sign_in_password(req.email, req.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Auth service error: {e}")


@app.post("/api/auth/oauth/exchange", dependencies=[Depends(verify_bearer_token)])
async def auth_oauth_exchange_endpoint(req: AuthOAuthExchangeRequest):
    """Exchanges Google OAuth PKCE code or token for a verified Supabase session."""
    try:
        return await supabase_exchange_oauth(
            code=req.code,
            code_verifier=req.code_verifier,
            access_token=req.access_token,
            refresh_token=req.refresh_token,
        )
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"OAuth exchange failed: {e}")


@app.post("/api/auth/reset-password", dependencies=[Depends(verify_bearer_token)])
async def auth_reset_password_endpoint(req: AuthResetRequest):
    """Triggers a Supabase password reset email."""
    try:
        await supabase_send_password_reset(req.email)
        return {"status": "ok"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Reset failed: {e}")


@app.post("/api/auth/complete-onboarding", dependencies=[Depends(verify_bearer_token)])
async def auth_complete_onboarding_endpoint():
    """Marks BYOK/Ollama onboarding step complete for the active user."""
    get_settings_manager().mark_user_onboarded()
    return {"status": "ok", "needs_onboarding": not has_ready_ai_provider()}


@app.post("/api/auth/logout", dependencies=[Depends(verify_bearer_token)])
async def auth_logout_endpoint():
    """Logs user out, revokes token, clears in-memory session, and pauses auto-capture."""
    await supabase_sign_out()
    if _capture_listener:
        _capture_listener.set_buddy_active(False)
    return {"status": "ok"}

@app.get("/api/history", dependencies=[Depends(verify_bearer_token)])
async def get_history_endpoint(q: str = ""):
    """Returns analysis sessions from SQLite database, supporting semantic search."""
    try:
        db = get_database()
        if q.strip():
            history = db.search_semantic(query=q.strip(), limit=30)
        else:
            history = db.get_recent_sessions(limit=30)
        return {"sessions": history}
    except Exception as e:
        return {"sessions": [], "error": str(e)}

@app.delete("/api/history", dependencies=[Depends(verify_bearer_token)])
async def clear_history_endpoint():
    """Clears all saved analysis sessions and messages from SQLite database."""
    try:
        deleted = get_database().clear_all_sessions()
        return {"status": "ok", "deleted": deleted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/history/{session_id}", dependencies=[Depends(verify_bearer_token)])
async def delete_history_session_endpoint(session_id: str):
    """Deletes a single session from history."""
    try:
        get_database().delete_session(session_id)
        return {"status": "ok", "session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/config", dependencies=[Depends(verify_bearer_token)])
async def get_config_endpoint():
    """Returns current active LLM provider and settings."""
    settings = get_settings()
    return {
        "active_provider": settings.active_provider,
        "model": getattr(settings, f"{settings.active_provider}_model", "default"),
        "hotkey": settings.hotkey,
        "default_mode": settings.default_mode,
        "tts_enabled": settings.tts_enabled,
        "tts_engine": settings.tts_engine,
        "tts_voice": resolve_voice_for_engine(settings.tts_engine, settings.tts_voice),
        "tts_speed": settings.tts_speed,
        "tts_auto_read": settings.tts_auto_read,
        "theme_mode": settings.theme_mode,
    }

class UpdateConfigRequest(BaseModel):
    active_provider: Optional[str] = None
    model: Optional[str] = None
    hotkey: Optional[str] = None
    default_mode: Optional[str] = None
    tts_enabled: Optional[bool] = None
    tts_engine: Optional[str] = None
    tts_voice: Optional[str] = None
    tts_speed: Optional[float] = None
    tts_auto_read: Optional[bool] = None
    theme_mode: Optional[str] = None

@app.post("/api/config", dependencies=[Depends(verify_bearer_token)])
async def update_config_endpoint(req: UpdateConfigRequest):
    """Updates settings in memory and persists to settings.json."""
    mgr = get_settings_manager()
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    if "model" in updates and req.active_provider:
        updates[f"{req.active_provider}_model"] = updates.pop("model")
    mgr.update(**updates)
    settings = mgr.settings
    return {
        "status": "ok",
        "active_provider": settings.active_provider,
        "model": getattr(settings, f"{settings.active_provider}_model", "default"),
        "hotkey": settings.hotkey,
        "default_mode": settings.default_mode,
        "tts_enabled": settings.tts_enabled,
        "tts_engine": settings.tts_engine,
        "tts_voice": resolve_voice_for_engine(settings.tts_engine, settings.tts_voice),
        "tts_speed": settings.tts_speed,
        "tts_auto_read": settings.tts_auto_read,
        "theme_mode": settings.theme_mode,
    }

class TestConnectionRequest(BaseModel):
    provider: str
    api_key: Optional[str] = ""
    model: Optional[str] = ""
    base_url: Optional[str] = ""

@app.post("/api/test-connection", dependencies=[Depends(verify_bearer_token)])
async def test_connection_endpoint(req: TestConnectionRequest):
    """Tests live LLM connectivity."""
    from agent.providers import LLMFactory
    success, message = LLMFactory.test_connection(
        provider=req.provider,
        api_key=req.api_key or "",
        model=req.model or "",
        base_url=req.base_url or "",
    )
    return {"success": success, "message": message}

class TTSRequest(BaseModel):
    text: str
    engine: Optional[str] = None
    voice: Optional[str] = None
    speed: Optional[float] = None

@app.get("/api/tts/voices", dependencies=[Depends(verify_bearer_token)])
async def tts_voices_endpoint():
    """Returns curated local Piper ONNX and cloud Microsoft Edge Neural voices."""
    settings = get_settings()
    piper_with_status = [
        {**v, "downloaded": is_piper_voice_downloaded(v["id"])}
        for v in PIPER_VOICES
    ]
    return {
        "piper_voices": piper_with_status,
        "edge_voices": EDGE_VOICES,
        "voices": piper_with_status if settings.tts_engine == "piper" else EDGE_VOICES,
        "default_engine": settings.tts_engine,
        "default_voice": resolve_voice_for_engine(settings.tts_engine, settings.tts_voice),
        "default_speed": settings.tts_speed,
        "auto_read": settings.tts_auto_read,
    }

@app.post("/api/tts/synthesize", dependencies=[Depends(verify_bearer_token)])
async def tts_synthesize_endpoint(req: TTSRequest):
    """Synthesizes cleaned markdown/math text using fast local Piper ONNX or Edge Neural."""
    settings = get_settings()
    if not settings.tts_enabled:
        raise HTTPException(status_code=403, detail="TTS is disabled in settings.")
    engine = (req.engine or settings.tts_engine or "piper").lower()
    voice = resolve_voice_for_engine(engine, req.voice or settings.tts_voice)
    speed = req.speed if req.speed is not None else settings.tts_speed
    try:
        if engine == "piper":
            audio_bytes = await asyncio.to_thread(synthesize_piper_wav, req.text, voice, speed)
            media_type = "audio/wav"
        else:
            audio_bytes = await synthesize_edge_mp3(req.text, voice=voice, speed=speed)
            media_type = "audio/mpeg"
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="No speakable text provided.")
        return Response(
            content=audio_bytes,
            media_type=media_type,
            headers={"Cache-Control": "no-store"},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"TTS unavailable ({engine}): {e}")

@app.post("/api/tts/speak", dependencies=[Depends(verify_bearer_token)])
async def tts_speak_endpoint(req: TTSRequest):
    """Speaks text aloud using offline speech synthesis."""
    try:
        get_tts().speak(req.text)
        return {"status": "speaking"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/tts/stop", dependencies=[Depends(verify_bearer_token)])
async def tts_stop_endpoint():
    """Stops ongoing speech narration."""
    get_tts().stop()
    return {"status": "stopped"}


@app.post("/api/stt/transcribe", dependencies=[Depends(verify_bearer_token)])
async def stt_transcribe_endpoint(file: UploadFile = File(...)):
    """Transcribes uploaded microphone audio using Groq Whisper, OpenAI Whisper, or Gemini."""
    try:
        audio_bytes = await file.read()
        return await transcribe_audio(
            audio_bytes=audio_bytes,
            filename=file.filename or "recording.webm",
            content_type=file.content_type or "audio/webm",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Speech transcription failed: {e}")


@app.post("/api/documents/parse", dependencies=[Depends(verify_bearer_token)])
async def parse_document_endpoint(file: UploadFile = File(...)):
    """Parses uploaded PDFs, images, or text/code files into text + optional page preview."""
    try:
        file_bytes = await file.read()
        return await asyncio.to_thread(parse_document_upload, file_bytes, file.filename or "document")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document parsing failed: {e}")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    # Cross-process authentication & CSWSH verification
    token = websocket.query_params.get("token", "")
    host_header = websocket.headers.get("host", "")
    origin_header = websocket.headers.get("origin")
    
    if not verify_websocket_connection(websocket, token, host_header, _bound_port, origin_header):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            msg_type = msg.get("type")
            
            if msg_type == "cancel_stream":
                req_id = msg.get("request_id") or "*"
                stream_manager.cancel_request(req_id)
                await manager.broadcast({"type": "cancelled", "request_id": req_id})

            elif msg_type == "speak":
                text = msg.get("text", "")
                if text:
                    get_tts().speak(text)

            elif msg_type == "stop_speech":
                get_tts().stop()

            elif msg_type in ("start_analysis", "user_query"):
                request_id = msg.get("request_id", f"req_{uuid.uuid4().hex[:8]}")
                if is_supabase_configured() and not get_settings().supabase_access_token:
                    await websocket.send_text(json.dumps({
                        "type": "auth_required",
                        "request_id": request_id,
                    }))
                    continue
                cancel_event = stream_manager.register_request(request_id)
                state_data = msg.get("state") or {}
                if not isinstance(state_data, dict):
                    state_data = {}
                valid_fields = {f.name for f in dataclasses.fields(GlanceState)}
                clean_state = {k: v for k, v in state_data.items() if k in valid_fields}
                if not clean_state.get("screenshot_b64") and state_data.get("image"):
                    clean_state["screenshot_b64"] = state_data["image"]
                if not clean_state.get("session_id"):
                    clean_state["session_id"] = f"sess_{uuid.uuid4().hex[:10]}"
                clean_state["request_id"] = request_id
                state = GlanceState(**clean_state)
                
                if msg_type == "user_query":
                    query = msg.get("query", "")
                    state.user_query = query
                    from langchain_core.messages import HumanMessage
                    if not state.messages:
                        state.messages = []
                    state.messages.append(HumanMessage(content=query))
                
                loop = asyncio.get_running_loop()
                
                def safe_broadcast(payload):
                    if loop and not loop.is_closed():
                        try:
                            coro = manager.broadcast(payload)
                            asyncio.run_coroutine_threadsafe(coro, loop)
                        except Exception:
                            pass

                def on_token(t):
                    if not cancel_event.is_set():
                        safe_broadcast({"type": "token", "request_id": request_id, "token": t, "content": t})

                def on_status(s):
                    if not cancel_event.is_set():
                        safe_broadcast({"type": "status", "request_id": request_id, "content": s})

                def on_plan(plan_text, queries, classification):
                    if not cancel_event.is_set():
                        safe_broadcast({
                            "type": "plan",
                            "request_id": request_id,
                            "plan": plan_text,
                            "search_queries": queries or [],
                            "classification": classification or "general",
                        })

                def on_tool(tool_info):
                    if not cancel_event.is_set():
                        payload = dict(tool_info)
                        payload["request_id"] = request_id
                        safe_broadcast(payload)

                try:
                    from agent.nodes import set_tool_callback
                    set_tool_callback(on_tool)
                except Exception:
                    pass
                
                def run_agent():
                    try:
                        AgentRunner.run_stream(
                            state=state,
                            on_token=on_token,
                            on_status=on_status,
                            on_plan=on_plan,
                            cancel_event=cancel_event,
                        )
                        if not cancel_event.is_set():
                            safe_broadcast({"type": "finished", "request_id": request_id})
                    except Exception as e:
                        if not cancel_event.is_set():
                            safe_broadcast({"type": "error", "request_id": request_id, "error": str(e), "content": str(e)})
                    finally:
                        stream_manager.cleanup_request(request_id)
                
                import threading
                task_thread = threading.Thread(target=run_agent, daemon=True)
                task_thread.start()
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
