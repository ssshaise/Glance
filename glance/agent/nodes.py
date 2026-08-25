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
from glance.config import get_settings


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


def web_search_node(state: GlanceState) -> Dict[str, Any]:
    """Node 3: Executes Tavily web search if required and API key is present."""
    settings = get_settings()
    tavily_key = settings.get_tavily_key()

    if not state.needs_search or not state.search_queries or not tavily_key:
        return {"search_results": ""}

    query = state.search_queries[0] if state.search_queries else state.selected_text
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
            snippets = []
            if answer:
                snippets.append(f"Direct Search Answer: {answer}")
            for r in results:
                snippets.append(f"- {r.get('title')}: {r.get('content')}")
            return {"search_results": "\n".join(snippets)}
    except Exception as e:
        print(f"[Glance] Web search node error: {e}")

    return {"search_results": ""}


def synthesize_node(state: GlanceState) -> Dict[str, Any]:
    """Node 4: Synthesizes final response using the configured LLM and instructions."""
    mode_instruction = MODE_INSTRUCTIONS.get(state.mode, MODE_INSTRUCTIONS["deep_dive"])
    
    system_text = SYNTHESIS_SYSTEM_PROMPT.format(
        window_title=state.window_title or "Document / Desktop",
        classification=state.classification,
        selected_text=state.selected_text,
        page_context=state.page_context if state.page_context else "None available",
        search_results=state.search_results if state.search_results else "No external search needed",
        mode_instruction=mode_instruction,
    )

    # Build message chain
    history_messages = list(state.messages) if state.messages else []
    
    # If follow up query from user
    if state.user_query:
        history_messages.append(HumanMessage(content=state.user_query))
    elif not history_messages:
        prompt_text = f"Explain the following snippet from '{state.window_title}':\n\n```\n{state.selected_text}\n```"
        history_messages.append(HumanMessage(content=prompt_text))

    full_messages = [SystemMessage(content=system_text)] + history_messages

    try:
        llm = get_llm(streaming=False)
        response = llm.invoke(full_messages)
        content = response.content if hasattr(response, "content") else str(response)
        
        updated_messages = history_messages + [AIMessage(content=content)]
        return {
            "explanation": content,
            "messages": updated_messages,
        }
    except Exception as e:
        err = f"Error generating response: {e}"
        print(f"[Glance] Synthesize node error: {err}")
        return {
            "explanation": f"⚠️ **Could not generate response**: {e}\n\nPlease check your API key or Local LLM endpoint in Settings.",
            "messages": history_messages + [AIMessage(content=err)],
        }
