"""LangGraph Node implementations for Glance Agent."""

from __future__ import annotations

import json
import re
from typing import Dict, Any, List
import requests
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from glance.agent.state import GlanceState
from glance.agent.prompts import (
    CLASSIFICATION_PROMPT,
    ROUTING_AND_PLANNING_PROMPT,
    MODE_INSTRUCTIONS,
    SYNTHESIS_SYSTEM_PROMPT,
)
from glance.agent.providers import get_llm
from glance.config import get_settings, get_settings_manager


def clean_json_response(content: str) -> Dict[str, Any]:
    """Parses JSON even if wrapped in markdown code blocks."""
    content = content.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content)
    if match:
        content = match.group(1).strip()
    try:
        return json.loads(content)
    except Exception:
        return {}


def classify_node(state: GlanceState) -> Dict[str, Any]:
    """Node 1: Classifies the highlighted snippet into a category."""
    # Fast heuristic check for obvious code snippets
    text = state.selected_text.strip()
    code_indicators = [
        "def ", "class ", "function ", "import ", "const ", "let ", "var ",
        "return ", "public static", "SELECT ", "CREATE TABLE", "{\n", "};\n",
        "lambda ", "=> ", "#include ", "async def ", "for (", "while ("
    ]
    if any(ind in text for ind in code_indicators) or ("\n" in text and ("=" in text or "{" in text)):
        return {"classification": "code"}

    try:
        llm = get_llm(streaming=False)
        prompt = f"{CLASSIFICATION_PROMPT}\n\nSnippet:\n{text}\n\nActive Window:\n{state.window_title}"
        res = llm.invoke(prompt)
        parsed = clean_json_response(res.content if hasattr(res, "content") else str(res))
        classification = parsed.get("classification", "prose")
        return {"classification": classification}
    except Exception as e:
        print(f"[Glance] Classification node error: {e}")
        return {"classification": "prose"}


def route_and_plan_node(state: GlanceState) -> Dict[str, Any]:
    """Node 2: Generates an internal thought plan and decides if web search is needed."""
    try:
        llm = get_llm(streaming=False)
        prompt = ROUTING_AND_PLANNING_PROMPT.format(
            selected_text=state.selected_text,
            window_title=state.window_title,
            page_context=state.page_context[:500] if state.page_context else "None",
            classification=state.classification,
            mode=state.mode,
        )
        res = llm.invoke(prompt)
        parsed = clean_json_response(res.content if hasattr(res, "content") else str(res))
        
        needs_search = bool(parsed.get("needs_search", False))
        search_queries = parsed.get("search_queries", [])
        plan = parsed.get("plan", "Step 1: Extract core concept | Step 2: Synthesize context-aware explanation")

        # Fallback plan if empty
        if not plan:
            plan = f"Analyze {state.classification} -> Apply {state.mode} framing -> Synthesize response"

        return {
            "needs_search": needs_search,
            "search_queries": search_queries,
            "plan": plan,
        }
    except Exception as e:
        print(f"[Glance] Route & Plan node error: {e}")
        return {
            "needs_search": False,
            "search_queries": [],
            "plan": f"Direct analysis of {state.classification} in {state.mode} mode",
        }


_tool_callback = None


def set_tool_callback(callback):
    """Sets a global callback for tool call lifecycle events."""
    global _tool_callback
    _tool_callback = callback


def web_search_node(state: GlanceState) -> Dict[str, Any]:
    """Node 3: Executes web search with Tavily or DuckDuckGo fallback and emits tool call events."""
    if not state.needs_search or not state.search_queries:
        return {"search_results": ""}

    query = state.search_queries[0] if state.search_queries else state.selected_text

    # Emit tool call running event
    if _tool_callback:
        _tool_callback({
            "type": "tool_call",
            "tool": "web_search",
            "status": "running",
            "query": query,
        })

    settings_manager = get_settings_manager()
    tavily_key = settings_manager.get_tavily_key()

    snippets = []
    
    # 1. Try Tavily if key configured
    if tavily_key:
        try:
            resp = requests.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": tavily_key,
                    "query": query,
                    "search_depth": "basic",
                    "include_answer": True,
                    "max_results": 3,
                },
                timeout=5.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                answer = data.get("answer", "")
                results = data.get("results", [])
                if answer:
                    snippets.append(f"Direct Search Answer: {answer}")
                for r in results:
                    snippets.append(f"- {r.get('title')}: {r.get('content')}")
        except Exception as e:
            print(f"[Glance] Tavily search error: {e}")

    # 2. Free DuckDuckGo search fallback if Tavily was not configured or produced no results
    if not snippets:
        try:
            try:
                from ddgs import DDGS
            except ImportError:
                from duckduckgo_search import DDGS
            ddg_results = list(DDGS().text(query, max_results=3))
            for r in ddg_results:
                title = r.get("title", "")
                body = r.get("body", "")
                if title or body:
                    snippets.append(f"- {title}: {body}")
        except Exception as e:
            print(f"[Glance] DuckDuckGo search fallback error: {e}")

    result_text = "\n".join(snippets)

    # Emit tool call completed event
    if _tool_callback:
        _tool_callback({
            "type": "tool_call",
            "tool": "web_search",
            "status": "completed",
            "query": query,
            "results_count": len(snippets),
            "summary": snippets[0][:120] if snippets else "No sources found",
        })

    return {"search_results": result_text}


_token_callback = None


def set_token_callback(callback):
    """Sets a global callback for real-time streaming tokens."""
    global _token_callback
    _token_callback = callback


def synthesize_node(state: GlanceState) -> Dict[str, Any]:
    """Node 4: Synthesizes final response using the configured LLM with real-time streaming and vision."""
    mode_instruction = MODE_INSTRUCTIONS.get(state.mode, MODE_INSTRUCTIONS["deep_dive"])
    
    # Provide spatial anchor if cursor and window bounds are available
    cursor_info = ""
    if state.window_rect and len(state.window_rect) == 4 and state.window_rect[2] > state.window_rect[0]:
        w = state.window_rect[2] - state.window_rect[0]
        h = state.window_rect[3] - state.window_rect[1]
        if w > 0 and h > 0 and state.cursor_pos and state.cursor_pos[0] > 0:
            cx_pct = max(0, min(100, int((state.cursor_pos[0] - state.window_rect[0]) / w * 100)))
            cy_pct = max(0, min(100, int((state.cursor_pos[1] - state.window_rect[1]) / h * 100)))
            cursor_info = f"\nUser Selection / Cursor Location in Window: approximately {cx_pct}%, {cy_pct}% (X, Y)"

    page_ctx = ((state.page_context or "None available") + cursor_info).strip()

    system_text = SYNTHESIS_SYSTEM_PROMPT.format(
        window_title=state.window_title or "Document / Desktop",
        classification=state.classification,
        selected_text=state.selected_text,
        page_context=page_ctx,
        search_results=state.search_results if state.search_results else "No external search needed",
        mode_instruction=mode_instruction,
    )

    # Build message chain
    history_messages = list(state.messages) if state.messages else []
    settings = get_settings()
    
    # If follow up query from user
    if state.user_query:
        history_messages.append(HumanMessage(content=state.user_query))
    elif not history_messages:
        prompt_text = f"Explain the following target from '{state.window_title}':\n\n```\n{state.selected_text}\n```"
        # Support vision for providers that accept multimodal images
        if state.screenshot_b64 and settings.active_provider in ("gemini", "openai", "anthropic"):
            history_messages.append(
                HumanMessage(
                    content=[
                        {"type": "text", "text": prompt_text},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{state.screenshot_b64}"},
                        },
                    ]
                )
            )
        else:
            history_messages.append(HumanMessage(content=prompt_text))

    full_messages = [SystemMessage(content=system_text)] + history_messages

    try:
        llm = get_llm(streaming=True)
        chunks = []
        for chunk in llm.stream(full_messages):
            chunk_text = chunk.content if hasattr(chunk, "content") else str(chunk)
            chunks.append(chunk_text)
            if _token_callback:
                _token_callback(chunk_text)

        content = "".join(chunks)
        updated_messages = history_messages + [AIMessage(content=content)]
        return {
            "explanation": content,
            "messages": updated_messages,
        }
    except Exception as e:
        err = f"Error generating response: {e}"
        print(f"[Glance] Synthesize node error: {err}")
        err_msg = f"⚠️ **Could not generate response**: {e}\n\nPlease check your API key or Local LLM endpoint in Settings."
        if _token_callback:
            _token_callback(err_msg)
        return {
            "explanation": err_msg,
            "messages": history_messages + [AIMessage(content=err)],
        }
