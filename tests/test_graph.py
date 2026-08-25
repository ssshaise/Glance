"""Unit tests for LangGraph graph compilation and nodes."""

import pytest
from glance.agent.graph import build_glance_graph
from glance.agent.state import GlanceState
from glance.agent.nodes import classify_node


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
