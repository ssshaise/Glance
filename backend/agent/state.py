"""Agent State definitions for the LangGraph workflow."""

from __future__ import annotations

from typing import List, Dict, Any, Optional, Sequence, Annotated, Tuple
from dataclasses import dataclass, field
from langchain_core.messages import BaseMessage
import operator


@dataclass
class GlanceState:
    """State schema for the Glance research and explanation graph."""

    session_id: str = ""
    request_id: str = ""
    selected_text: str = ""
    window_title: str = ""
    page_context: str = ""  # Surrounding OCR or document context
    screenshot_b64: str = ""
    image: str = ""  # Alias for screenshot_b64
    is_snip: bool = False
    has_new_image: bool = False
    attached_doc_name: str = ""
    attached_doc_text: str = ""
    mode: str = "deep_dive"  # eli5, deep_dive, code, translate, summarize
    
    # Classification & Planning
    classification: str = "general"  # code, technical_term, entity, claim, math, prose
    needs_search: bool = False
    search_queries: List[str] = field(default_factory=list)
    search_results: str = ""
    plan: str = ""
    
    # Output & Conversation
    explanation: str = ""
    user_query: str = ""  # Follow up prompt if multi-turn
    messages: Annotated[Sequence[BaseMessage], operator.add] = field(default_factory=list)
    
    # Coordinate info for visual pointing
    cursor_pos: Tuple[int, int] = (0, 0)
    window_rect: Tuple[int, int, int, int] = (0, 0, 1920, 1080)

    # Security/Guardrail info
    guardrail_status: Dict[str, Any] = field(default_factory=dict)
