"""LangGraph Node implementations for Glance Agent."""

from __future__ import annotations

import json
import re
import threading
from typing import Dict, Any, List, Optional
import requests
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from agent.state import GlanceState
from agent.prompts import (
    CLASSIFICATION_PROMPT,
    ROUTING_AND_PLANNING_PROMPT,
    MODE_INSTRUCTIONS,
    SYNTHESIS_SYSTEM_PROMPT,
)
from agent.providers import get_llm, supports_vision, get_active_model_name, GROQ_VISION_MODEL
from config import get_settings, get_settings_manager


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
    if is_stream_cancelled(state.request_id):
        return {"classification": state.classification}

    if state.is_snip and not state.user_query:
        return {"classification": "visual_region"}
    if state.has_new_image and not state.attached_doc_text and not state.selected_text:
        return {"classification": "visual_region"}
    if state.attached_doc_text and not state.selected_text:
        return {"classification": "document"}

    # Fast heuristic check for obvious code snippets
    text = (state.selected_text or state.user_query or "").strip()
    code_indicators = [
        "def ", "class ", "function ", "import ", "const ", "let ", "var ",
        "return ", "public static", "SELECT ", "CREATE TABLE", "{\n", "};\n",
        "lambda ", "=> ", "#include ", "async def ", "for (", "while ("
    ]
    if any(ind in text for ind in code_indicators) or ("\n" in text and ("=" in text or "{" in text)):
        return {"classification": "code"}

    try:
        llm = get_llm(streaming=False)
        ctx_preview = (state.page_context or "")[:600]
        prompt = (
            f"{CLASSIFICATION_PROMPT}\n\n"
            f"Snippet:\n{text}\n\n"
            f"Active Window:\n{state.window_title}\n\n"
            f"Surrounding Context:\n{ctx_preview}"
        )
        res = llm.invoke(prompt)
        parsed = clean_json_response(res.content if hasattr(res, "content") else str(res))
        classification = parsed.get("classification", "prose")
        return {"classification": classification}
    except Exception as e:
        print(f"[Glance] Classification node error: {e}")
        return {"classification": "prose"}


def route_and_plan_node(state: GlanceState) -> Dict[str, Any]:
    """Node 2: Generates an internal thought plan and decides if web search is needed."""
    if is_stream_cancelled(state.request_id):
        return {"needs_search": False, "search_queries": [], "plan": "Cancelled"}
    if state.is_snip and not state.user_query:
        return {
            "needs_search": False,
            "search_queries": [],
            "plan": "Step 1: Inspect the figure visually (layout, axes, arrows, components) | Step 2: Walk through how the visual parts connect step by step | Step 3: Teach the intuition with an analogy or concrete example",
        }
    if state.has_new_image and state.screenshot_b64 and not state.attached_doc_text:
        return {
            "needs_search": False,
            "search_queries": [],
            "plan": "Step 1: Inspect the attached image visually | Step 2: Address the user's question directly using visual evidence | Step 3: Teach the underlying concept clearly",
        }
    try:
        llm = get_llm(streaming=False)
        doc_ctx = (
            f"[Document: {state.attached_doc_name}]\n{state.attached_doc_text[:1800]}\n\n"
            if state.attached_doc_text
            else ""
        )
        combined_ctx = (doc_ctx + (state.page_context or "")).strip()[:2500] or "None"
        prompt = ROUTING_AND_PLANNING_PROMPT.format(
            selected_text=state.selected_text or state.user_query or "User question",
            window_title=state.window_title or "Desktop",
            page_context=combined_ctx,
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
_cancel_local = threading.local()


def set_token_callback(callback):
    """Sets a global callback for real-time streaming tokens."""
    global _token_callback
    _token_callback = callback


def set_cancel_event(event: Optional[threading.Event]):
    """Sets the thread-local cancellation event for the active agent run."""
    _cancel_local.event = event


def is_stream_cancelled(request_id: str = "") -> bool:
    """Checks whether the current agent run has been cancelled."""
    ev = getattr(_cancel_local, "event", None)
    if ev is not None and ev.is_set():
        return True
    if request_id:
        try:
            from agent.graph import stream_manager
            return stream_manager.is_cancelled(request_id)
        except Exception:
            pass
    return False


def _history_has_image(messages: List[Any]) -> bool:
    """Returns True if any message in conversation history already contains an image_url block."""
    for msg in messages:
        content = getattr(msg, "content", None)
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False


def _build_human_message(prompt_text: str, screenshot_b64: str, include_image: bool) -> HumanMessage:
    """Builds a plain text or multimodal HumanMessage with optional JPEG screenshot payload."""
    if include_image and screenshot_b64:
        return HumanMessage(
            content=[
                {"type": "text", "text": prompt_text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{screenshot_b64}"},
                },
            ]
        )
    return HumanMessage(content=prompt_text)


def _strip_images(messages: List[Any]) -> List[Any]:
    """Converts any multimodal HumanMessage blocks back to plain text for text-only fallback."""
    cleaned: List[Any] = []
    for msg in messages:
        content = getattr(msg, "content", None)
        if isinstance(msg, HumanMessage) and isinstance(content, list):
            text_parts = [p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text"]
            cleaned.append(HumanMessage(content="\n".join(t for t in text_parts if t)))
        else:
            cleaned.append(msg)
    return cleaned


def synthesize_node(state: GlanceState) -> Dict[str, Any]:
    """Node 4: Synthesizes final response using the configured LLM with real-time streaming and vision."""
    if is_stream_cancelled(state.request_id):
        return {"explanation": "", "messages": list(state.messages) if state.messages else []}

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

    doc_block = ""
    if state.attached_doc_text:
        doc_label = state.attached_doc_name or "Uploaded Document"
        doc_block = f"[Attached Document: {doc_label}]\n{state.attached_doc_text}\n\n"

    page_ctx = (doc_block + (state.page_context or "") + cursor_info).strip() or "None available"

    system_text = SYNTHESIS_SYSTEM_PROMPT.format(
        window_title=state.window_title or "Document / Desktop",
        classification=state.classification,
        selected_text=state.selected_text or state.user_query or "User question",
        page_context=page_ctx,
        search_results=state.search_results if state.search_results else "No external search needed",
        mode_instruction=mode_instruction,
    )

    history_messages = list(state.messages) if state.messages else []
    settings = get_settings()
    active_model = get_active_model_name(settings)
    model_has_vision = supports_vision(settings.active_provider, active_model)

    attach_image = False
    vision_model_override: Optional[str] = None
    if state.screenshot_b64:
        if model_has_vision:
            attach_image = True
        elif settings.active_provider == "groq" and (state.is_snip or state.has_new_image or state.user_query or not state.selected_text):
            attach_image = True
            vision_model_override = GROQ_VISION_MODEL

    if state.user_query:
        # api.py appends HumanMessage(content=state.user_query) to state.messages before invoking;
        # upgrade that trailing plain message in-place so context snippet + screenshot are included.
        already_queued_tail = (
            bool(history_messages)
            and isinstance(history_messages[-1], HumanMessage)
            and history_messages[-1].content == state.user_query
        )
        prior_messages = history_messages[:-1] if already_queued_tail else history_messages
        include_img_this_turn = attach_image and (state.has_new_image or not _history_has_image(prior_messages))

        has_real_selection = bool(state.selected_text and not state.selected_text.startswith("[Snipped"))
        if state.has_new_image and state.screenshot_b64:
            doc_note = (
                f" (along with attached document '{state.attached_doc_name}')"
                if state.attached_doc_text
                else ""
            )
            prompt_text = f"Referring to the newly attached image{doc_note}, answer:\n\n{state.user_query}"
        elif state.attached_doc_text:
            prompt_text = (
                f"Referring to the attached document '{state.attached_doc_name or 'document'}' in context, "
                f"answer:\n\n{state.user_query}"
            )
        elif has_real_selection:
            prompt_text = f"Context snippet:\n```\n{state.selected_text}\n```\n\nQuestion: {state.user_query}"
        elif state.is_snip:
            prompt_text = f"Referring to the attached snipped screen region from '{state.window_title}', answer:\n\n{state.user_query}"
        else:
            prompt_text = f"Question about active window '{state.window_title}': {state.user_query}"

        if not include_img_this_turn and state.screenshot_b64 and (state.has_new_image or not _history_has_image(prior_messages)) and not attach_image:
            prompt_text += (
                "\n\n(Note: Current model is text-only and cannot visually inspect the attached image. "
                "Suggest switching to a vision-capable model such as Gemini, GPT-4o, Claude, or Groq Llama 4 Scout in Settings.)"
            )

        history_messages = prior_messages + [_build_human_message(prompt_text, state.screenshot_b64, include_img_this_turn)]
    elif not history_messages:
        if state.is_snip:
            ocr_hint = (
                f"\n\nSecondary text labels detected inside region (for spelling reference only — do NOT just summarize this text):\n```\n{state.selected_text}\n```"
                if state.selected_text and not state.selected_text.startswith("[Snipped")
                else ""
            )
            prompt_text = (
                f"The user circled/snipped a figure or visual region from '{state.window_title}' to understand it.{ocr_hint}\n\n"
                "Treat the attached image as your primary source:\n"
                "1. Identify what kind of visual this is (diagram, chart, architecture, equation, UI, etc.) and the big-picture idea.\n"
                "2. Walk the user through the visual step by step (axes, trends, arrows, flow, or components) and explain *why* it works that way—do not merely list OCR labels.\n"
                "3. Teach the underlying concept intuitively like a human mentor, using a concrete example or analogy."
            )
        else:
            prompt_text = f"Explain and teach the following target from '{state.window_title}':\n\n```\n{state.selected_text}\n```"

        if state.is_snip and not attach_image:
            prompt_text += (
                "\n\n(Note: Current model is text-only and cannot visually see the figure—only OCR text/context is available. "
                "Explicitly tell the user at the top to switch to a vision-capable model such as Gemini, GPT-4o, Claude, or Groq Llama 4 Scout in Settings to inspect figures visually.)"
            )
        history_messages.append(_build_human_message(prompt_text, state.screenshot_b64, attach_image))

    full_messages = [SystemMessage(content=system_text)] + history_messages

    def _stream_once(messages_to_send: List[Any], override: Optional[str]) -> str:
        llm = get_llm(streaming=True, model_override=override)
        chunks: List[str] = []
        stream_iter = llm.stream(messages_to_send)
        try:
            for chunk in stream_iter:
                if is_stream_cancelled(state.request_id):
                    break
                chunk_text = chunk.content if hasattr(chunk, "content") else str(chunk)
                chunks.append(chunk_text)
                if _token_callback and not is_stream_cancelled(state.request_id):
                    _token_callback(chunk_text)
        finally:
            if hasattr(stream_iter, "close"):
                try:
                    stream_iter.close()
                except Exception:
                    pass
        return "".join(chunks)

    try:
        try:
            content = _stream_once(full_messages, vision_model_override)
        except Exception as vision_err:
            if vision_model_override is not None:
                print(f"[Glance] Vision override '{vision_model_override}' failed ({vision_err}); falling back to text model.")
                notice = "> *Note: Vision model was unavailable, so this explanation fell back to extracted text only.*\n\n"
                if _token_callback and not is_stream_cancelled(state.request_id):
                    _token_callback(notice)
                fallback_messages = _strip_images(full_messages)
                content = notice + _stream_once(fallback_messages, None)
            else:
                raise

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
