"""LangGraph StateGraph builder and streaming orchestrator for Glance."""

from __future__ import annotations

import sqlite3
from typing import Callable, Optional, Dict, Any, Generator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage

from glance.agent.state import GlanceState
from glance.agent.nodes import (
    classify_node,
    route_and_plan_node,
    web_search_node,
    synthesize_node,
)
from glance.config import CONFIG_DIR, get_settings
from glance.db.database import get_database

CHECKPOINT_DB_PATH = str(CONFIG_DIR / "glance_checkpoints.db")


def should_search_edge(state: GlanceState) -> str:
    """Conditional edge determining whether web search is required."""
    if state.needs_search and state.search_queries:
        return "web_search"
    return "synthesize"


def build_glance_graph() -> Any:
    """Constructs and compiles the Glance LangGraph workflow."""
    workflow = StateGraph(GlanceState)

    # Add Nodes
    workflow.add_node("classify", classify_node)
    workflow.add_node("route_and_plan", route_and_plan_node)
    workflow.add_node("web_search", web_search_node)
    workflow.add_node("synthesize", synthesize_node)

    # Define Edges
    workflow.add_edge(START, "classify")
    workflow.add_edge("classify", "route_and_plan")
    workflow.add_conditional_edges(
        "route_and_plan",
        should_search_edge,
        {
            "web_search": "web_search",
            "synthesize": "synthesize",
        },
    )
    workflow.add_edge("web_search", "synthesize")
    workflow.add_edge("synthesize", END)

    # In-memory checkpointer for fast, lock-free thread-safe execution
    checkpointer = MemorySaver()
    return workflow.compile(checkpointer=checkpointer)


class AgentRunner:
    """Executes the LangGraph agent with real-time streaming and persistence."""

    _app = None

    @classmethod
    def get_app(cls):
        if cls._app is None:
            cls._app = build_glance_graph()
        return cls._app

    @classmethod
    def run_stream(
        cls,
        state: GlanceState,
        on_status: Optional[Callable[[str], None]] = None,
        on_plan: Optional[Callable[[str, list, str], None]] = None,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> GlanceState:
        """Runs the LangGraph agent synchronously or in a thread, dispatching status & streaming tokens."""
        app = cls.get_app()
        thread_config = {"configurable": {"thread_id": state.session_id or "default_session"}}

        if on_status:
            on_status("🔍 Classifying selection...")

        from glance.agent.nodes import set_token_callback
        set_token_callback(on_token)

        # Run up to synthesis node to gather plan/search results
        final_state = state
        try:
            for event in app.stream(state, thread_config, stream_mode="updates"):
                for node_name, node_output in event.items():
                    if node_name == "classify":
                        state.classification = node_output.get("classification", state.classification)
                        if on_status:
                            on_status(f"🎯 Category: {state.classification.upper()}")
                    
                    elif node_name == "route_and_plan":
                        state.plan = node_output.get("plan", state.plan)
                        state.needs_search = node_output.get("needs_search", False)
                        state.search_queries = node_output.get("search_queries", [])
                        if on_plan:
                            on_plan(state.plan, state.search_queries, state.page_context)
                        if state.needs_search and on_status:
                            on_status("🌐 Searching web for context...")
                    
                    elif node_name == "web_search":
                        state.search_results = node_output.get("search_results", "")
                        if on_status:
                            on_status("✨ Synthesizing explanation...")
                    
                    elif node_name == "synthesize":
                        state.explanation = node_output.get("explanation", "")
                        state.messages = node_output.get("messages", state.messages)
            
            final_state = state

            # Persist to Glance SQLite Database
            db = get_database()
            db.save_session(
                session_id=state.session_id,
                window_title=state.window_title,
                selected_text=state.selected_text,
                classification=state.classification,
                mode=state.mode,
                plan=state.plan,
                full_explanation=state.explanation,
                search_queries=state.search_queries,
            )
            if state.user_query:
                db.add_message(state.session_id, "user", state.user_query)
            db.add_message(state.session_id, "assistant", state.explanation)

        except Exception as e:
            err = f"Agent Execution Error: {e}"
            print(f"[Glance] {err}")
            state.explanation = f"⚠️ **Error**: {e}\n\nPlease check API Keys and Model Settings in the Dashboard."
            if on_token:
                on_token(state.explanation)
        finally:
            set_token_callback(None)

        if on_status:
            on_status("Ready")

        return final_state
