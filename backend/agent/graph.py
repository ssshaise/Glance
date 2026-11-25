"""LangGraph StateGraph builder and streaming orchestrator for Glance."""

from __future__ import annotations

import sqlite3
import threading
from typing import Callable, Optional, Dict, Any, Generator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage

try:
    from agent.state import GlanceState
    from agent.nodes import (
        classify_node,
        route_and_plan_node,
        web_search_node,
        synthesize_node,
    )
    from config import CONFIG_DIR, get_settings
    from db.database import get_database
except ImportError:
    from agent.state import GlanceState
    from agent.nodes import (
        classify_node,
        route_and_plan_node,
        web_search_node,
        synthesize_node,
    )
    from config import CONFIG_DIR, get_settings
    from db.database import get_database

class ActiveStreamManager:
    """Manages active streaming tasks and cooperative cancellation events."""

    def __init__(self):
        self._lock = threading.RLock()
        self.active_events: dict[str, threading.Event] = {}

    def register_request(self, request_id: str) -> threading.Event:
        with self._lock:
            self.cancel_request(request_id)
            ev = threading.Event()
            self.active_events[request_id] = ev
            return ev

    def cancel_request(self, request_id: str) -> bool:
        with self._lock:
            if not request_id or request_id == "*":
                cancelled = False
                for ev in self.active_events.values():
                    ev.set()
                    cancelled = True
                return cancelled
            if request_id in self.active_events:
                self.active_events[request_id].set()
                return True
            return False

    def is_cancelled(self, request_id: str) -> bool:
        with self._lock:
            ev = self.active_events.get(request_id)
            return bool(ev and ev.is_set())

    def cleanup_request(self, request_id: str) -> None:
        with self._lock:
            self.active_events.pop(request_id, None)


stream_manager = ActiveStreamManager()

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
        cancel_event: Optional[threading.Event] = None,
    ) -> GlanceState:
        """Runs the LangGraph agent synchronously or in a thread, dispatching status & streaming tokens."""
        app = cls.get_app()
        thread_config = {"configurable": {"thread_id": state.session_id or "default_session"}}

        def _is_cancelled() -> bool:
            if cancel_event is not None and cancel_event.is_set():
                return True
            if state.request_id:
                return stream_manager.is_cancelled(state.request_id)
            return False

        if _is_cancelled():
            return state

        if on_status:
            on_status("Classifying selection & intent...")

        from agent.nodes import set_token_callback, set_cancel_event
        set_token_callback(on_token)
        set_cancel_event(cancel_event)

        # Run up to synthesis node to gather plan/search results
        final_state = state
        try:
            for event in app.stream(state, thread_config, stream_mode="updates"):
                if _is_cancelled():
                    break
                for node_name, node_output in event.items():
                    if _is_cancelled():
                        break
                    if node_name == "classify":
                        state.classification = node_output.get("classification", state.classification)
                        if on_status:
                            on_status(f"Classified as {state.classification.upper()} — building plan...")
                    
                    elif node_name == "route_and_plan":
                        state.plan = node_output.get("plan", state.plan)
                        state.needs_search = node_output.get("needs_search", False)
                        state.search_queries = node_output.get("search_queries", [])
                        if on_plan:
                            on_plan(state.plan, state.search_queries, state.classification)
                        if state.needs_search and on_status:
                            on_status("Searching web for live context...")
                        elif on_status:
                            on_status("Synthesizing explanation...")
                    
                    elif node_name == "web_search":
                        state.search_results = node_output.get("search_results", "")
                        if on_status:
                            on_status("Synthesizing explanation...")
                    
                    elif node_name == "synthesize":
                        state.explanation = node_output.get("explanation", "")
                        state.messages = node_output.get("messages", state.messages)
            
            final_state = state

            if not _is_cancelled() and state.explanation:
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
            if not _is_cancelled():
                err = f"Agent Execution Error: {e}"
                print(f"[Glance] {err}")
                state.explanation = f"⚠️ **Error**: {e}\n\nPlease check API Keys and Model Settings in the Dashboard."
                if on_token:
                    on_token(state.explanation)
        finally:
            set_token_callback(None)
            set_cancel_event(None)

        if on_status and not _is_cancelled():
            on_status("Ready")

        return final_state
