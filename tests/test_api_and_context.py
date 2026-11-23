"""Tests for Glance API endpoints and Native Windows Context extraction."""

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from glance.api import app
from glance.core.context import ContextExtractor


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
