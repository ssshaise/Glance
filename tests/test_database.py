"""Unit tests for SQLite storage layer."""

import pytest
import uuid
from glance.db.database import GlanceDatabase


def test_save_and_retrieve_session():
    db = GlanceDatabase()
    sess_id = f"test_sess_{uuid.uuid4().hex[:8]}"
    
    db.save_session(
        session_id=sess_id,
        window_title="Research_Paper.pdf",
        selected_text="Attention is All You Need",
        classification="technical_term",
        mode="deep_dive",
        plan="Step 1: Transformer Architecture | Step 2: Self Attention",
        full_explanation="The Transformer model uses self-attention mechanisms...",
        search_queries=["Transformer self attention", "Vaswani 2017"],
    )

    db.add_message(sess_id, "user", "What is query, key, value?")
    db.add_message(sess_id, "assistant", "In self-attention, Q, K, and V represent vectors...")

    # Retrieve
    retrieved = db.get_session(sess_id)
    assert retrieved is not None
    assert retrieved["window_title"] == "Research_Paper.pdf"
    assert retrieved["classification"] == "technical_term"
    assert len(retrieved["messages"]) == 2

    # Search
    search_res = db.get_sessions(query="Attention")
    assert any(s["id"] == sess_id for s in search_res)

    # Semantic Vector Search
    semantic_res = db.search_semantic("neural network transformer attention mechanism", limit=5)
    assert any(s["session_id"] == sess_id for s in semantic_res)

    # Clean up
    db.delete_session(sess_id)
    assert db.get_session(sess_id) is None
