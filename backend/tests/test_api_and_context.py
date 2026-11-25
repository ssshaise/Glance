"""Tests for Glance API endpoints and Native Windows Context extraction."""

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from api import app
from core.context import ContextExtractor


@pytest.fixture
def client():
    return TestClient(app)


def test_api_config_endpoint(client):
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "active_provider" in data
    assert "hotkey" in data
    assert "tts_enabled" in data


def test_api_history_endpoint(client):
    response = client.get("/api/history")
    assert response.status_code == 200
    data = response.json()
    assert "sessions" in data
    assert isinstance(data["sessions"], list)

    # Test semantic query param
    search_resp = client.get("/api/history?q=transformer")
    assert search_resp.status_code == 200
    search_data = search_resp.json()
    assert "sessions" in search_data
    assert isinstance(search_data["sessions"], list)


def test_context_extractor_windows_ocr_availability():
    # Verify windows OCR availability check runs without error
    is_available = ContextExtractor.is_windows_ocr_available()
    assert isinstance(is_available, bool)


def test_context_extractor_ocr_on_empty():
    assert ContextExtractor.extract_ocr_text(None) == ""


def test_api_capture_and_bounds_endpoints(client, monkeypatch):
    test_token = "test-token-capture"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    headers = {"Authorization": f"Bearer {test_token}"}

    # Test overlay-bounds endpoint
    resp = client.post("/api/overlay-bounds", headers=headers, json={"x": 100, "y": 200, "width": 500, "height": 600, "visible": True})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    # Test capture endpoint
    resp = client.post("/api/capture", headers=headers)
    assert resp.status_code == 200
    assert "status" in resp.json()


def test_websocket_user_query_null_state(monkeypatch):
    test_token = "test-token-ws"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    from api import app
    client = TestClient(app)

    with client.websocket_connect(f"/ws?token={test_token}", headers={"host": "127.0.0.1:8000"}) as ws:
        # Send user query with null state (reproduces user's issue)
        ws.send_json({
            "type": "user_query",
            "request_id": "test_req_1",
            "query": "hello world",
            "state": None
        })
        # Should NOT crash with AttributeError: 'NoneType' object has no attribute 'items'
        ws.send_json({"type": "cancel_stream", "request_id": "test_req_1"})


def test_api_history_delete_and_clear(monkeypatch, tmp_path):
    test_token = "test-token-hist"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    from db.database import GlanceDatabase
    import api as api_mod
    from fastapi.testclient import TestClient

    # Isolate DB path to tmp_path so real history is untouched
    test_db = GlanceDatabase.__new__(GlanceDatabase)
    monkeypatch.setattr("db.database.DB_PATH", tmp_path / "test_hist.db")
    monkeypatch.setattr("db.database.CONFIG_DIR", tmp_path)
    test_db._init()
    test_db.save_session("s1", "Doc", "text1", "prose", "deep_dive", "plan", "exp1", [])
    test_db.save_session("s2", "Doc", "text2", "code", "deep_dive", "plan", "exp2", [])

    monkeypatch.setattr(api_mod, "get_database", lambda: test_db)
    client = TestClient(api_mod.app)
    headers = {"Authorization": f"Bearer {test_token}"}

    res = client.delete("/api/history/s1", headers=headers)
    assert res.status_code == 200
    assert test_db.get_session("s1") is None
    assert test_db.get_session("s2") is not None

    res_all = client.delete("/api/history", headers=headers)
    assert res_all.status_code == 200
    assert res_all.json()["deleted"] == 1
    assert test_db.get_recent_sessions() == []


def test_api_snip_and_buddy_visibility(monkeypatch):
    test_token = "test-token-snip"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    import api as api_mod
    from fastapi.testclient import TestClient

    with TestClient(api_mod.app) as client:
        headers = {"Authorization": f"Bearer {test_token}"}

        # On boot, buddy listener should default to inactive
        assert api_mod._capture_listener.is_buddy_active is False

        # Opening overlay sets active, hiding sets inactive
        client.post("/api/overlay-bounds", headers=headers, json={"x": 10, "y": 10, "width": 500, "height": 600, "visible": True})
        assert api_mod._capture_listener.is_buddy_active is True

        client.post("/api/overlay-bounds", headers=headers, json={"x": 10, "y": 10, "width": 500, "height": 600, "visible": False})
        assert api_mod._capture_listener.is_buddy_active is False

        # Invalid snip rect rejected
        bad_snip = client.post("/api/snip", headers=headers, json={"rect": [10, 10], "mode": "freehand"})
        assert bad_snip.status_code == 400

        empty_snip = client.post("/api/snip", headers=headers, json={"rect": [100, 100, 50, 50], "mode": "freehand"})
        assert empty_snip.status_code == 400


def test_clean_markdown_for_speech_beyond_just_voice():
    from core.tts import clean_markdown_for_speech

    sample = (
        "### Overview\n"
        "| Aspect | Explanation |\n"
        "| --- | --- |\n"
        "| Core idea | Uses **PEFT** adapters.<br>Saves RAM 😊 |\n"
        "Formula: $\\frac{a}{b} = x^2$ and cost is $100.\n"
        "```python\nprint('hi')\n```"
    )
    cleaned = clean_markdown_for_speech(sample)
    assert "<br>" not in cleaned
    assert "|" not in cleaned
    assert "Aspect: Core idea" in cleaned
    assert "Explanation: Uses PEFT adapters" in cleaned
    assert "a over b" in cleaned
    assert "x squared" in cleaned
    assert "$100" in cleaned
    assert "😊" not in cleaned
    assert "Code snippet omitted" in cleaned


def test_api_tts_voices_and_config_persistence(monkeypatch):
    test_token = "test-token-tts"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    import api as api_mod
    from core.tts import resolve_voice_for_engine, is_piper_voice_downloaded, synthesize_piper_wav
    from fastapi.testclient import TestClient

    client = TestClient(api_mod.app)
    headers = {"Authorization": f"Bearer {test_token}"}

    res_voices = client.get("/api/tts/voices", headers=headers)
    assert res_voices.status_code == 200
    vdata = res_voices.json()
    assert any(v["id"] == "en-CA-LiamNeural" for v in vdata["edge_voices"])
    assert any(v["id"] == "en_US-lessac-medium" for v in vdata["piper_voices"])

    res_cfg = client.get("/api/config", headers=headers)
    assert res_cfg.status_code == 200
    cfg = res_cfg.json()
    assert cfg["tts_engine"] in ("piper", "edge")
    assert "tts_voice" in cfg
    assert "tts_speed" in cfg
    assert "tts_auto_read" in cfg

    assert resolve_voice_for_engine("piper", "en-CA-LiamNeural") == "en_US-lessac-medium"
    assert resolve_voice_for_engine("edge", "en_US-lessac-medium") == "en-CA-LiamNeural"

    if is_piper_voice_downloaded("en_US-lessac-medium"):
        wav_bytes = synthesize_piper_wav("Hello Glance local voice.", "en_US-lessac-medium", 1.15)
        assert wav_bytes[:4] == b"RIFF"
        assert len(wav_bytes) > 1000


def test_supabase_auth_session_and_byok_gating(monkeypatch):
    test_token = "test-token-auth"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    import api as api_mod
    from config import get_settings_manager
    from core.auth import normalize_supabase_user, has_ready_ai_provider
    from fastapi.testclient import TestClient

    mgr = get_settings_manager()
    mgr.clear_auth_session()
    client = TestClient(api_mod.app)
    headers = {"Authorization": f"Bearer {test_token}"}

    res = client.get("/api/auth/session", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "configured" in data
    assert "authenticated" in data
    assert "needs_onboarding" in data

    user = normalize_supabase_user({
        "id": "usr_123",
        "email": "test@glance.ai",
        "user_metadata": {"full_name": "Glance User"},
        "app_metadata": {"provider": "google"},
    })
    assert user["email"] == "test@glance.ai"
    assert user["provider"] == "google"
    assert isinstance(has_ready_ai_provider(), bool)

    # Verify per-user secret clearing and onboarding isolation
    mgr.inject_secrets({
        "SUPABASE_USER_JSON": '{"id": "user_a", "email": "a@glance.ai"}',
        "GROQ_API_KEY": "gsk_user_a_secret",
    })
    assert mgr.get_api_key("groq") == "gsk_user_a_secret"
    assert has_ready_ai_provider() is True
    mgr.mark_user_onboarded("user_a")

    # Switching to user_b with empty synced secret must clear user_a's key & require onboarding
    mgr.inject_secrets({
        "SUPABASE_USER_JSON": '{"id": "user_b", "email": "b@glance.ai"}',
        "GROQ_API_KEY": "",
    })
    assert mgr.get_api_key("groq") == ""
    assert has_ready_ai_provider() is False
