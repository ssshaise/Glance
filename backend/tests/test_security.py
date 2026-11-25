import os
import pytest
from fastapi.testclient import TestClient

def test_unauthorized_access_rejected(monkeypatch):
    test_token = "secret-token-12345"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    
    from api import app
    client = TestClient(app)
    
    # 1. No auth header -> 401
    resp = client.get("/api/config")
    assert resp.status_code == 401
    
    # 2. Invalid auth header -> 401
    resp = client.get("/api/config", headers={"Authorization": "Bearer wrong-token"})
    assert resp.status_code == 401
    
    # 3. Valid auth header -> 200
    resp = client.get("/api/config", headers={"Authorization": f"Bearer {test_token}"})
    assert resp.status_code == 200
    assert "active_provider" in resp.json()

def test_sync_secrets_in_memory(monkeypatch):
    test_token = "secret-token-abcde"
    monkeypatch.setenv("GLANCE_IPC_TOKEN", test_token)
    
    from api import app
    from config import get_settings_manager
    client = TestClient(app)
    
    secrets_payload = {
        "OPENAI_API_KEY": "sk-test-openai-key-999",
        "GEMINI_API_KEY": "AIzaSyTestGeminiKey999"
    }
    
    # Unauthorized attempt
    resp = client.post("/api/internal/secrets", json=secrets_payload)
    assert resp.status_code == 401
    
    # Authorized attempt
    resp = client.post(
        "/api/internal/secrets",
        headers={"Authorization": f"Bearer {test_token}"},
        json=secrets_payload
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    
    # Verify injected into SettingsManager in-memory
    manager = get_settings_manager()
    assert manager.settings.openai_api_key == "sk-test-openai-key-999"
    assert manager.settings.gemini_api_key == "AIzaSyTestGeminiKey999"

def test_health_endpoint():
    from api import app
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
