"""Unit tests for LangGraph graph compilation and nodes."""

import pytest
from agent.graph import build_glance_graph
from agent.state import GlanceState
from agent.nodes import classify_node


def test_graph_compiles_successfully():
    app = build_glance_graph()
    assert app is not None


def test_code_heuristic_classification():
    state = GlanceState(
        selected_text="def quick_sort(arr):\n    if len(arr) <= 1: return arr",
        window_title="editor.py"
    )
    res = classify_node(state)
    assert res.get("classification") == "code"


def test_stream_manager_cancellation():
    from agent.graph import stream_manager
    from agent.nodes import set_cancel_event, is_stream_cancelled

    ev = stream_manager.register_request("req_cancel_test")
    set_cancel_event(ev)
    assert is_stream_cancelled("req_cancel_test") is False

    assert stream_manager.cancel_request("req_cancel_test") is True
    assert ev.is_set() is True
    assert is_stream_cancelled("req_cancel_test") is True

    set_cancel_event(None)
    stream_manager.cleanup_request("req_cancel_test")


def test_freehand_crop_annotation():
    from PIL import Image
    from core.capture import ScreenCapture

    img = Image.new("RGB", (100, 100), color="white")
    annotated = ScreenCapture.annotate_freehand_region(img, [(10, 10), (50, 20), (80, 70), (10, 10)])
    assert annotated.size == (100, 100)
    b64 = ScreenCapture.encode_image(annotated)
    assert isinstance(b64, str) and len(b64) > 50
