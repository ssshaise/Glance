from pathlib import Path
import asyncio
import uuid
import json
import dataclasses
import requests
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from glance.agent.state import GlanceState
from glance.agent.graph import AgentRunner
from glance.core.capture import CapturePayload
from glance.core.context import ContextExtractor
from glance.core.tts import get_tts
from glance.config import get_settings
from glance.db.database import get_database

from contextlib import asynccontextmanager

_main_loop: Optional[asyncio.AbstractEventLoop] = None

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

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _main_loop
    _main_loop = asyncio.get_running_loop()
    yield

app = FastAPI(title="Glance API", lifespan=lifespan)

@app.post("/broadcast")
async def broadcast_endpoint(request: Request):
    data = await request.json()
    await manager.broadcast(data)
    return {"status": "ok"}

@app.get("/api/history")
async def get_history_endpoint(q: str = ""):
    """Returns analysis sessions from SQLite database, supporting sqlite-vec semantic search."""
    try:
        db = get_database()
        if q.strip():
            history = db.search_semantic(query=q.strip(), limit=30)
        else:
            history = db.get_recent_sessions(limit=30)
        return {"sessions": history}
    except Exception as e:
        return {"sessions": [], "error": str(e)}

@app.get("/api/config")
async def get_config_endpoint():
    """Returns current active LLM provider and settings."""
    settings = get_settings()
    return {
        "active_provider": settings.active_provider,
        "model": getattr(settings, f"{settings.active_provider}_model", "default"),
        "hotkey": settings.hotkey,
        "default_mode": settings.default_mode,
        "tts_enabled": settings.tts_enabled,
    }

class TTSRequest(BaseModel):
    text: str

@app.post("/api/tts/speak")
async def tts_speak_endpoint(req: TTSRequest):
    """Speaks text aloud using offline pyttsx3 / Windows SAPI5."""
    try:
        get_tts().speak(req.text)
        return {"status": "speaking"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/tts/stop")
async def tts_stop_endpoint():
    """Stops ongoing speech narration."""
    get_tts().stop()
    return {"status": "stopped"}

def trigger_capture_broadcast(payload: CapturePayload, waiting_for_selection: bool = False):
    """Called from PySide6 main thread to trigger the UI."""
    global _last_window_rect, _last_cursor_pos
    _last_window_rect = payload.window_rect
    _last_cursor_pos = (payload.cursor_x, payload.cursor_y)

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
        mode=mode,
        cursor_pos=(payload.cursor_x, payload.cursor_y),
        window_rect=payload.window_rect,
    )
    
    state_dict = dataclasses.asdict(state)
    state_dict.pop("messages", None)
    # Provide both keys for frontend convenience
    state_dict["image"] = b64_img
    state_dict["screenshot_b64"] = b64_img
    state_dict["cursor_x"] = payload.cursor_x
    state_dict["cursor_y"] = payload.cursor_y
    state_dict["window_rect"] = list(payload.window_rect)
    
    broadcast_data = {
        "type": "capture",
        "waiting_for_selection": waiting_for_selection,
        "state": state_dict
    }

    # Broadcast directly if event loop is known, otherwise fallback to HTTP post
    if _main_loop and _main_loop.is_running():
        asyncio.run_coroutine_threadsafe(manager.broadcast(broadcast_data), _main_loop)
    else:
        try:
            requests.post("http://127.0.0.1:8000/broadcast", json=broadcast_data, timeout=2)
        except Exception as e:
            print(f"[Glance] Capture broadcast failed: {e}")

on_open_settings = None
on_close = None
on_minimize = None
on_move_window = None
on_resize_window = None
on_analysis_state = None
_last_window_rect = (0, 0, 1920, 1080)
_last_cursor_pos = (0, 0)

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg.get("type") == "open_settings":
                if on_open_settings:
                    on_open_settings()
            
            elif msg.get("type") == "close":
                if on_close:
                    on_close()

            elif msg.get("type") == "minimize":
                if on_minimize:
                    on_minimize()

            elif msg.get("type") == "move_window":
                dx = int(msg.get("dx", 0))
                dy = int(msg.get("dy", 0))
                if on_move_window:
                    on_move_window(dx, dy)

            elif msg.get("type") == "resize_window":
                dw = int(msg.get("dw", 0))
                dh = int(msg.get("dh", 0))
                if on_resize_window:
                    on_resize_window(dw, dh)

            elif msg.get("type") == "speak":
                text = msg.get("text", "")
                if text:
                    get_tts().speak(text)

            elif msg.get("type") == "stop_speech":
                get_tts().stop()

            elif msg.get("type") in ("start_analysis", "user_query"):
                state_data = msg.get("state", {})
                valid_fields = {f.name for f in dataclasses.fields(GlanceState)}
                clean_state = {k: v for k, v in state_data.items() if k in valid_fields}
                if not clean_state.get("screenshot_b64") and state_data.get("image"):
                    clean_state["screenshot_b64"] = state_data["image"]
                state = GlanceState(**clean_state)
                
                # If user_query, append to messages
                if msg.get("type") == "user_query":
                    query = msg.get("query", "")
                    state.user_query = query
                    from langchain_core.messages import HumanMessage
                    if not state.messages:
                        state.messages = []
                    state.messages.append(HumanMessage(content=query))
                
                loop = asyncio.get_running_loop()
                
                def on_token(t):
                    asyncio.run_coroutine_threadsafe(
                        manager.broadcast({"type": "token", "content": t}),
                        loop
                    )

                def on_status(s):
                    asyncio.run_coroutine_threadsafe(
                        manager.broadcast({"type": "status", "content": s}),
                        loop
                    )

                def on_tool(tool_info):
                    asyncio.run_coroutine_threadsafe(
                        manager.broadcast(tool_info),
                        loop
                    )

                from glance.agent.nodes import set_tool_callback
                set_tool_callback(on_tool)
                
                def run_agent():
                    try:
                        if on_analysis_state:
                            on_analysis_state(True)
                        AgentRunner.run_stream(
                            state=state,
                            on_token=on_token,
                            on_status=on_status,
                            on_plan=lambda p, q, c: None,
                        )
                        asyncio.run_coroutine_threadsafe(
                            manager.broadcast({"type": "finished"}),
                            loop
                        )
                    except Exception as e:
                        asyncio.run_coroutine_threadsafe(
                            manager.broadcast({"type": "error", "content": str(e)}),
                            loop
                        )
                    finally:
                        if on_analysis_state:
                            on_analysis_state(False)
                
                # Start agent in background thread
                import threading
                threading.Thread(target=run_agent, daemon=True).start()
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Mount frontend production build if dist directory exists
web_dist = Path(__file__).resolve().parent.parent / "web" / "dist"
if web_dist.exists():
    app.mount("/", StaticFiles(directory=str(web_dist), html=True), name="static")

