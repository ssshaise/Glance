# ✦ Glance — Comprehensive Technical Architecture & System Documentation

> **Version:** 1.0.0  
> **Target OS:** Windows 10 / Windows 11 (64-bit)  
> **Last Updated:** November 2026  
> **Repository:** `c:\GITHUB UPLOADS\glance`  

---

## 1. Executive Overview & System Philosophy

**Glance** is a context-aware, multimodal AI desktop spotlight and research companion designed for Windows. It provides instant explanations, deep-dive syntheses, code breakdowns, and contextual intelligence for whatever is on the user's screen.

### Core Philosophy
1. **Zero-Friction Activation:** Invoke with a single global hotkey (`Alt+G`) or automatically upon mouse drag text selection. No copy-pasting into a separate browser tab.
2. **Multimodal Context Awareness:** Gathers what is selected, surrounding screen pixels, active application window hierarchies, process names, and system state to ground the AI's understanding.
3. **Native Desktop Performance:** Blends a high-performance **PySide6 (Qt 6)** desktop shell with an embedded **Chromium (QtWebEngine)** runtime driving a modern **React 18 + Tailwind CSS** UI.
4. **Resilient Local-First Execution:** Runs an internal **FastAPI + Uvicorn** server on `127.0.0.1:8000`, using bi-directional WebSockets for token streaming, tool status notifications, and native OS window movement without network overhead.
5. **Agnostic Multi-Provider Intelligence:** Powered by **LangGraph** orchestration supporting Google Gemini, Groq, OpenAI, Anthropic Claude, Ollama, and local OpenAI-compatible endpoints with automated web search when recent context is required.
6. **Strict Privacy Guardrails:** Pre-LLM sanitization filter redacting API keys, credentials, PII, and automatically blacklisting password managers and banking applications.

---

## 2. Master Technology Stack Inventory

| Component / Layer | Technology / Library | Version / Standard | Purpose & Functionality |
| :--- | :--- | :--- | :--- |
| **Host Language & Runtime** | Python | 3.11+ (64-bit) | Backend core, OS hooks, API server, AI state machine, database. |
| **Desktop GUI Shell** | PySide6 (Qt for Python) | 6.7.x / 6.8.x | Native window container, translucent canvas, system tray, settings dialogs. |
| **Web Rendering Engine** | QtWebEngineWidgets | Qt 6 Chromium | Embedded Chromium browser rendering the modern React overlay UI. |
| **Window Compositing** | Windows DWM / DirectComposition | Win32 API (`ctypes`) | Translucent, frameless, topmost windowing (`Qt.WindowStaysOnTopHint`). |
| **Native Window Control** | Qt6 Native Modal Move / Resize | `QWindow.startSystemMove` | Native OS dragging and sizing without GPU swapchain destruction or flicker. |
| **Input Hooks & Hotkeys** | `pynput` | 1.7.7 | Low-level OS mouse (`WH_MOUSE_LL`) and keyboard (`WH_KEYBOARD_LL`) listeners. |
| **Screen Capture** | `mss` | 9.0.1+ | Hardware-accelerated multi-monitor screen grabber (physical coordinates). |
| **Image Processing** | `Pillow` (PIL) | 10.x / 11.x | Screenshot cropping, format conversion, thumbnailing, base64 encoding. |
| **Native Windows OCR** | `winsdk` | Windows.Media.Ocr | Hardware-accelerated Windows native OCR engine. |
| **Fallback OCR** | `pytesseract` | Tesseract 5.x | Open-source OCR fallback for text extraction from screen regions. |
| **UI Automation (DOM)** | Windows UIAutomation | `UIAutomationCore.dll` | Inspects foreground application DOM trees for accessibility text. |
| **Local API Server** | `FastAPI` + `uvicorn` | FastAPI 0.115 / Uvicorn 0.32 | High-throughput local REST API and WebSocket server on `127.0.0.1:8000`. |
| **Inter-Process IPC** | WebSockets | RFC 6455 | Low-latency bi-directional communication between Qt/FastAPI and React frontend. |
| **Frontend Framework** | React + TypeScript | React 18.3, TS 5.6 | Component hierarchy, state management, tab routing, chat rendering. |
| **Frontend Build Tool** | Vite | 5.4.x | Fast HMR development server (`:5173`) and optimized static production bundle. |
| **Frontend Styling** | Tailwind CSS | v4.0 | Responsive utility-first styling, glassmorphism, dark-mode color tokens. |
| **Typography & LaTeX** | `KaTeX` + `remark-math` | KaTeX 0.16.x | Hardware-accelerated inline and display mathematical formula rendering. |
| **Markdown Rendering** | `react-markdown` + `remark-gfm` | 9.x | Full GitHub Flavored Markdown (tables, code blocks, checklists, strikethrough). |
| **UI Iconography** | `lucide-react` | 0.468.x | Vector icon suite for dark-mode desktop interface. |
| **AI Orchestration** | `LangGraph` + `LangChain` | LangGraph 0.2.x | State machine graph (`classify` -> `route_and_plan` -> `web_search` -> `synthesize`). |
| **LLM Providers** | Multi-Provider Factory | Custom (`LLMFactory`) | Unified interface for Gemini, Groq, OpenAI, Anthropic, Ollama, and Local OpenAI. |
| **Web Search Tool** | `tavily-python` | Tavily API | Real-time web retrieval for current events, technical terms, and live data. |
| **Text-To-Speech (TTS)** | `pyttsx3` | Windows SAPI5 | Completely offline native Windows speech engine (`Speech.SpVoice`). |
| **Local Database** | SQLite 3 | WAL Mode | Persistent storage of research sessions, chat logs, and embeddings. |
| **Vector Search** | `sqlite-vec` / Fallback Cosine | 384-dimensional | Semantic similarity search over historical research sessions. |
| **Embedding Model** | `sentence-transformers` | `all-MiniLM-L6-v2` | Fast CPU-friendly 384-dimensional local dense text embeddings. |
| **Data Validation** | `pydantic` | v2.x | Strict settings schema parsing, validation, and JSON persistence. |
| **Packaging / Installer** | PyInstaller + Inno Setup | 6.x / Inno 6 | Standalone Windows `.exe` and single-file setup installer (`installer.iss`). |

---

## 3. High-Level System Architecture

Glance adopts a **Decoupled Quad-Layer Architecture**:

```mermaid
flowchart TD
    subgraph OS_Layer ["Windows 10 / 11 Operating System Layer"]
        InputHook["Low-Level Hooks (WH_MOUSE_LL / WH_KEYBOARD_LL)"]
        ScreenGrab["Screen Compositor / MSS Screen Grabber"]
        Win32API["Win32 User32 / DWM / SAPI5 Audio"]
        UIA["Windows UIAutomationCore DOM"]
    end

    subgraph Desktop_Shell ["Desktop UI Shell (PySide6 / Qt 6.7+)"]
        AppController["GlanceAppController (run.py)"]
        Tray["System Tray Icon (tray.py)"]
        WebOverlay["WebOverlay Container (web_overlay.py)"]
        SettingsUI["Settings & Models Dialog (settings_dialog.py)"]
        HistoryUI["History Dialog (history_dialog.py)"]
        QWebEngine["QWebEngineView (Chromium Embedded)"]
    end

    subgraph Local_Backend ["Local Backend Engine (FastAPI & LangGraph)"]
        FastAPIApp["FastAPI Server (127.0.0.1:8000)"]
        WSManager["WebSocket Connection Manager (/ws)"]
        CaptureEngine["Capture Engine & Bounds Cache (capture.py)"]
        ContextExtractor["Context Extractor & Hybrid OCR (context.py)"]
        Guardrails["Privacy Guardrails & PII Sanitizer (guardrails.py)"]
        AgentRunner["LangGraph Agent State Machine (graph.py)"]
        LLMFactory["Multi-Provider LLM Factory (providers.py)"]
        SQLiteDB["SQLite + sqlite-vec Storage (database.py)"]
        TTSWorker["pyttsx3 SAPI5 Worker (tts.py)"]
    end

    subgraph Frontend_UI ["Frontend Presentation Layer (React 18 / Vite / Tailwind)"]
        ReactApp["OverlayPanel.tsx & App.tsx"]
        ChatBubble["ChatBubble.tsx (KaTeX + GFM Tables)"]
        HeaderBar["Header & Native Drag Handle"]
        ResizeGrip["8-Direction Native Resize Grips"]
        TabsView["Chat / Context / History Views"]
    end

    InputHook -->|Selection / Hotkey Event| CaptureEngine
    CaptureEngine -->|Screen & Text Payload| ContextExtractor
    ContextExtractor -->|Sanitized Context| FastAPIApp
    AppController -->|Native Signals| WebOverlay
    WebOverlay --> QWebEngine
    QWebEngine <-->|WebSocket ws://127.0.0.1:8000/ws| WSManager
    WSManager <--> FastAPIApp
    FastAPIApp --> AgentRunner
    AgentRunner --> LLMFactory
    AgentRunner --> SQLiteDB
    LLMFactory -->|Streamed Tokens| WSManager
    WSManager -->|Live Stream| ReactApp
    ReactApp --> ChatBubble
    HeaderBar -->|start_drag| WebOverlay
    ResizeGrip -->|start_resize| WebOverlay
    WebOverlay -->|startSystemMove / startSystemResize| Win32API
```

---

## 4. Detailed Component Breakdown

### 4.1 PySide6 Desktop Shell & Native Window Lifecycle
- **Entrypoint:** [run.py](file:///c:/GITHUB%20UPLOADS/glance/run.py)
- **Window Class:** [WebOverlay](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/web_overlay.py) in `glance/ui/web_overlay.py`
- **Key Window Flags:**
  ```python
  self.setWindowFlags(
      Qt.WindowStaysOnTopHint      # Always visible above target applications
      | Qt.FramelessWindowHint    # Strips default Windows titlebar and borders
      | Qt.Tool                   # Hides window from Windows Alt+Tab switcher & taskbar
  )
  self.setAttribute(Qt.WA_TranslucentBackground) # Transparent background canvas
  ```
- **Thread Safety & Signal Marshalling:**
  Qt widgets are strictly single-threaded and must only be manipulated on the main Qt GUI thread. All background events (WebSocket messages, global hotkeys, mouse click detections) emit strongly typed Qt `Signal`s (`hotkey_triggered_signal`, `move_window_signal`, `start_drag_signal`, `start_resize_signal`) connected to `@Slot` methods on `GlanceAppController`.

### 4.2 Chromium WebEngine & React Frontend
- **Browser Widget:** `QWebEngineView` embedded inside `WebOverlay`'s `QVBoxLayout`.
- **Transparency Configuration:**
  ```python
  self.browser.page().setBackgroundColor(Qt.transparent)
  ```
- **Dual-Mode URL Resolution:**
  [get_overlay_url()](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/web_overlay.py#L8-L16) automatically probes port `5173`. If the Vite development server is running, Glance connects to `http://localhost:5173` for instant Hot Module Replacement (HMR). Otherwise, it serves the production-compiled bundle directly from FastAPI at `http://127.0.0.1:8000/` (`web/dist`).
- **Frontend Stack:**
  - **Framework:** React 18 with TypeScript.
  - **Styling:** Tailwind CSS v4 featuring macOS dark-mode aesthetics (`bg-[#18181b]/95`, backdrop-blur, subtle 1px border `border-white/[0.08]`).
  - **Markdown & Math Rendering:** [ChatBubble.tsx](file:///c:/GITHUB%20UPLOADS/glance/web/src/components/ChatBubble.tsx) integrates `react-markdown` with `remark-math`, `remark-gfm`, and `rehype-katex`. LaTeX equations (both inline `$...$` and display `$$...$$`) render via hardware-accelerated KaTeX CSS. Tables feature border collapsing, monospace font styling, and horizontal scrollbars.

### 4.3 FastAPI & Uvicorn IPC Architecture
- **Location:** [glance/api.py](file:///c:/GITHUB%20UPLOADS/glance/glance/api.py)
- **Server Initialization:** Spawns in a dedicated Python background daemon thread inside [GlanceAppController.__init__](file:///c:/GITHUB%20UPLOADS/glance/run.py#L55-L57):
  ```python
  self.api_thread = threading.Thread(
      target=lambda: uvicorn.run(glance.api.app, host="127.0.0.1", port=8000, log_level="error"),
      daemon=True
  )
  self.api_thread.start()
  ```
- **WebSocket Protocol (`/ws`):**
  Handles real-time bidirectional messaging between the React UI and the Python engine:
  - **Inbound (React -> Python):**
    - `start_analysis`: Triggers LangGraph agent execution for captured text and image.
    - `user_query`: Handles follow-up conversational messages from the user input bar.
    - `start_drag`: Tells PySide6 to initiate an OS-native window drag (`startSystemMove`).
    - `start_resize`: Tells PySide6 to initiate an OS-native resize (`startSystemResize`) with the target edge.
    - `speak` / `stop_speech`: Invokes or aborts the offline `pyttsx3` speech narrator.
    - `open_settings` / `minimize` / `close`: Triggers native desktop UI dialogs.
  - **Outbound (Python -> React):**
    - `capture`: Emitted when new text or screen area is captured, transmitting the `GlanceState` payload.
    - `token`: Streams individual LLM output tokens in real-time.
    - `status`: Transmits UI status indicators (e.g., `"🔍 Classifying selection..."`, `"🌐 Searching web..."`).
    - `tool`: Transmits tool execution state (e.g., Tavily web search queries and summary).
    - `finished`: Notifies frontend that streaming generation is complete.
    - `error`: Dispatches error diagnostics to the chat view.

### 4.4 LangGraph State Machine & Multi-Provider Architecture
- **Graph Definition:** [glance/agent/graph.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/graph.py)
- **State Schema:** [GlanceState](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/state.py)
  - `session_id: str`
  - `selected_text: str`
  - `window_title: str`
  - `page_context: str`
  - `screenshot_b64: str`
  - `classification: str` ("code", "concept", "data", "general")
  - `mode: str` ("eli5", "deep_dive", "code", "translate", "summarize")
  - `plan: str`
  - `needs_search: bool`
  - `search_queries: List[str]`
  - `search_results: str`
  - `explanation: str`
  - `messages: List[BaseMessage]`
- **State Graph Pipeline:**
  ```mermaid
  stateDiagram-v2
      [*] --> ClassifyNode: START
      ClassifyNode --> RouteAndPlanNode: Classification Complete
      RouteAndPlanNode --> WebSearchNode: needs_search == True
      RouteAndPlanNode --> SynthesizeNode: needs_search == False
      WebSearchNode --> SynthesizeNode: Web Results Injected
      SynthesizeNode --> [*]: END (Persist to SQLite)
  ```
- **Node Mechanics:**
  1. **`classify_node`:** Determines selection category (e.g., Python code snippet, financial table, legal term).
  2. **`route_and_plan_node`:** Formulates an analysis plan and determines if external web search is needed (e.g., current events, specific library docs).
  3. **`web_search_node`:** Executes Tavily search queries if required, injecting findings into the state context.
  4. **`synthesize_node`:** Streams the final explanation using provider-specific system prompts with structured formatting, KaTeX math expressions, and markdown tables.
- **Provider Abstraction ([glance/agent/providers.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/providers.py)):**
  The `LLMFactory` instantiates standard LangChain chat models:
  - **Google Gemini:** `ChatGoogleGenerativeAI` (`gemini-2.0-flash`, `gemini-1.5-pro`).
  - **Groq:** `ChatGroq` (`llama-3.3-70b-versatile`, `openai/gpt-oss-20b`).
  - **OpenAI:** `ChatOpenAI` (`gpt-4o-mini`, `gpt-4o`, `o3-mini`).
  - **Anthropic:** `ChatAnthropic` (`claude-3-5-sonnet-20241022`).
  - **Ollama:** `ChatOllama` (`llama3.2`, `qwen2.5-coder`).
  - **Local OpenAI Compatible:** `ChatOpenAI(base_url="http://localhost:1234/v1")` for LM Studio, LocalAI, vLLM.

### 4.5 OS-Level Capture Engine, Input Hooks & Hook Safety
- **Module:** [glance/core/capture.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/capture.py)
- **Global Hotkey Listener:** Uses `pynput.keyboard.GlobalHotKeys` configured for `<alt>+g` (configurable in settings).
- **Mouse Selection Listener:** Uses `pynput.mouse.Listener` monitoring `on_click`.
- **Critical Windows Hook Safety (Preventing `LowLevelHooksTimeout`):**
  Windows enforces a strict timeout (typically 200ms–1000ms) on low-level hooks (`WH_MOUSE_LL`). If a hook callback blocks or deadlocks waiting on a GUI thread, Windows silently unhooks the application, freezes the system input queue, and causes a 10–15 second system-wide lag.
  - **Resolution in Glance:** `_on_mouse_click` returns in **< 0.05 milliseconds** without calling any Qt widget methods or Win32 message queues. It queries a thread-safe primitive bounds cache (`get_cached_bounds()` in `WebOverlay`), instantly checks if the click occurred inside the Glance window, and offloads all text/screen extraction to detached background daemon threads (`_mouse_worker` and `_hotkey_worker`).

### 4.6 Context Extraction, Hybrid OCR & UI Automation
- **Module:** [glance/core/context.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/context.py)
- **Hierarchical Extraction Pipeline:**
  1. **Non-Destructive Clipboard Capture:**
     Backs up existing clipboard contents, emulates `Ctrl+C` via Win32 `keybd_event`, reads selected text via `pyperclip.paste()`, and restores original clipboard contents.
  2. **Hardware-Accelerated Windows OCR:**
     If no text was highlighted (e.g. user snipped a diagram, image, or scanned PDF), Glance passes the screenshot to `winsdk.windows.media.ocr.OcrEngine`.
  3. **Pytesseract Fallback:**
     If `winsdk` is unavailable, Glance falls back to local Tesseract OCR binaries.
  4. **Windows UIAutomation Inspection ([glance/core/uia.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/uia.py)):**
     Uses `UIAutomationCore.dll` COM interface to inspect the accessibility DOM tree of the target foreground window, extracting surrounding text context when available.

### 4.7 Privacy Guardrails & PII Sanitization
- **Module:** [glance/core/guardrails.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/guardrails.py)
- **Pre-LLM Inspection:** Every captured text snippet and window title passes through `PrivacyGuardrails.sanitize()` before being sent to any LLM.
- **Blacklisted Window Titles:**
  Windows matching `1password`, `bitwarden`, `keepass`, `lastpass`, `windows security`, `credential manager`, `online banking`, `paypal checkout`, etc., are blocked outright.
- **Automated PII Redaction:**
  Regex filters automatically detect and redact:
  - Credit Card numbers (`[REDACTED_CREDIT_CARD]`)
  - US Social Security Numbers (`[REDACTED_SSN]`)
  - OpenAI / Anthropic / Groq / Google API Keys (`[REDACTED_API_KEY]`)
  - GitHub Personal Access Tokens (`[REDACTED_GITHUB_TOKEN]`)
  - AWS Access Keys (`[REDACTED_AWS_KEY]`)
  - JWT Authentication Tokens (`[REDACTED_JWT]`)
  - RSA / EC / SSH Private Keys (`[REDACTED_PRIVATE_KEY]`)
  - Plaintext password assignments (`password = "..."`)

### 4.8 Speech Synthesis (TTS / SAPI5)
- **Module:** [glance/core/tts.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/tts.py)
- **Engine:** `pyttsx3` wrapping the native Windows SAPI5 COM engine (`Speech.SpVoice`).
- **Characteristics:** Completely offline, zero latency, zero cloud API cost, runs in an asynchronous worker thread with instant abort support via `/api/tts/stop`.

### 4.9 Persistence, History & Vector Search (SQLite + sqlite-vec)
- **Module:** [glance/db/database.py](file:///c:/GITHUB%20UPLOADS/glance/glance/db/database.py)
- **Database File:** `~/.glance/glance_history.db` (configured with `PRAGMA journal_mode=WAL` and `busy_timeout=30000`).
- **Schema:**
  - `sessions`: Stores session ID, timestamp, window title, selected text, classification, mode, plan, full explanation, search queries, and favorite flag.
  - `messages`: Stores conversational follow-up turns associated with a session.
  - `vec_sessions`: Virtual table using `sqlite-vec` (`vec0`) storing 384-dimensional dense vectors for semantic similarity queries.
- **Vector Search Fallback:**
  If `sqlite-vec` binary extensions cannot be loaded, Glance automatically falls back to an internal numpy/pure-Python cosine similarity implementation over historical embeddings.

### 4.10 System Tray & Settings Management
- **Tray Module:** [glance/ui/tray.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/tray.py)
  - Features an anti-aliased glowing purple sparkle (`✦`) icon pixmap.
  - Menu options:
    - **Open Glance Overlay** (Bold primary action)
    - **Automatic Text Capture (`<hotkey>`)** (Checkable toggle)
    - **Snip / Capture Selection Now** (Immediate foreground capture)
    - **Re-center Window on Screen** (Recovers window if off-screen)
    - **Settings & AI Models...** (Opens settings dialog)
    - **History & Insights...** (Opens history browser)
    - **Exit Glance** (Graceful shutdown)
- **Settings Module:** [glance/ui/settings_dialog.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/settings_dialog.py)
  - macOS dark-themed `QTabWidget` with tabs for **AI Models**, **Hotkeys & Capture**, **Speech & Audio**, and **Privacy & Security**.
  - Dynamic `QStackedWidget` displaying provider-specific input fields (API keys, endpoints, model preset dropdowns).
  - Background `ConnectionTestWorker` (`QThread`) validating provider API keys and model availability with live visual status feedback without freezing the UI.

---

## 5. End-to-End Event Lifecycle & Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant OS as Windows OS (DWM / User32)
    participant Hook as pynput Capture Listener
    participant Controller as GlanceAppController (run.py)
    participant WebOverlay as PySide6 WebOverlay
    participant API as FastAPI / Uvicorn Server
    participant React as React 18 OverlayPanel
    participant Agent as LangGraph Orchestrator
    participant LLM as Active LLM Provider

    User->>OS: Highlights text or presses Alt+G
    OS->>Hook: Triggers WH_KEYBOARD_LL or WH_MOUSE_LL
    Hook->>Hook: Immediate return (<0.05ms) + spawn background thread
    Hook->>OS: Capture foreground window info, cursor pos & screen via MSS
    Hook->>Controller: Emit Qt Signal (hotkey_triggered or selection_captured)
    Controller->>WebOverlay: display_capture(payload)
    WebOverlay->>OS: Position near cursor, show(), raise_(), activateWindow()
    Controller->>API: trigger_capture_broadcast(payload)
    API->>React: WebSocket broadcast ("type": "capture", state)
    React->>React: Display captured snippet & window title
    React->>API: WebSocket send ("type": "start_analysis")
    API->>Agent: AgentRunner.run_stream(state)
    Agent->>API: on_status("🔍 Classifying...")
    API->>React: WebSocket broadcast ("type": "status")
    Agent->>LLM: Stream prompt with context & screenshot
    loop Streaming Generation
        LLM-->>Agent: Token chunk
        Agent-->>API: on_token(chunk)
        API-->>React: WebSocket broadcast ("type": "token")
        React-->>React: Render Markdown, KaTeX & GFM Tables
    end
    Agent->>API: Complete & persist to SQLite
    API->>React: WebSocket broadcast ("type": "finished")
```

---

## 6. Deep-Dive: Windows OS Integration Mechanics

### 6.1 Native Window Dragging & Resizing vs. Coordinate Delta Spam
#### The Problem
Early desktop overlay implementations attempted to handle frameless window movement and resizing by intercepting JavaScript `pointermove` events in React, calculating coordinate deltas (`dx`, `dy`), sending them across WebSockets to Python, and calling `self.move()` or `self.resize()` 60 times per second.
This caused two critical failures:
1. **Direct3D 11 Swapchain Destruction Crash (`0xC0000005`):** Rapid continuous resizing destroyed and recreated the underlying Direct3D 11 swapchains inside `Qt6WebEngineCore.dll`, triggering fatal memory access violations.
2. **Window Blinking & Stutter:** The browser paint loop fought against the Qt window manager layout engine, resulting in severe visual blinking.

#### The Solution: Native OS-Level Modal Moving & Sizing
Glance delegates all dragging and resizing directly to Windows OS modal loops:
- **Native Dragging:** On header `pointerdown`, React sends `{ "type": "start_drag" }`. PySide6 executes:
  ```python
  wh = self.windowHandle()
  if wh and wh.startSystemMove():
      return
  # Win32 fallback
  import ctypes
  hwnd = int(self.winId())
  ctypes.windll.user32.ReleaseCapture()
  ctypes.windll.user32.SendMessageW(hwnd, 0x0112, 0xF012, 0) # WM_SYSCOMMAND, SC_MOVE + HTCAPTION
  ```
- **Native Resizing:** On edge/corner grip `pointerdown`, React sends `{ "type": "start_resize", "edge": edge }`. PySide6 executes:
  ```python
  wh = self.windowHandle()
  if wh and wh.startSystemResize(qt_edge):
      return
  # Win32 fallback
  ctypes.windll.user32.ReleaseCapture()
  ctypes.windll.user32.SendMessageW(hwnd, 0x0112, 0xF000 + win32_hit, 0)
  ```
Windows OS takes over the message pump, perfectly synchronizing DirectComposition frames with zero flicker, zero WebSocket traffic, and zero crash risk.

### 6.2 Per-Monitor v2 DPI Awareness
Glance initializes Windows Per-Monitor v2 DPI Awareness on process startup:
```python
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
```
This ensures:
- Crisply rendered text on 4K, 1440p, and high-DPI displays (125%, 150%, 200% scaling).
- Exact physical pixel coordinate mapping when cropping screen regions with `mss`.
- Seamless window dragging across multi-monitor setups with mismatched DPI scaling factors.

---

## 7. Complete File-by-File Codebase Map

### Root Directory
| File | Purpose |
| :--- | :--- |
| [run.py](file:///c:/GITHUB%20UPLOADS/glance/run.py) | Main application entrypoint. Initializes Qt `QApplication`, spawns FastAPI server in background thread, sets up `GlanceAppController`, and starts system tray and capture listeners. |
| [glance.spec](file:///c:/GITHUB%20UPLOADS/glance/glance.spec) | PyInstaller build specification file for compiling Glance into a standalone Windows executable. |
| [installer.iss](file:///c:/GITHUB%20UPLOADS/glance/installer.iss) | Inno Setup script for generating the Windows installer package with shortcuts and uninstallers. |
| [requirements.txt](file:///c:/GITHUB%20UPLOADS/glance/requirements.txt) | Python dependencies specification. |
| [.env.example](file:///c:/GITHUB%20UPLOADS/glance/.env.example) | Template for API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, etc.). |
| [fix_new.md](file:///c:/GITHUB%20UPLOADS/glance/fix_new.md) | Architectural changelog documenting all bug fixes, hook safety improvements, and UI enhancements. |

### `glance/` Core Backend Package
| File | Purpose |
| :--- | :--- |
| [glance/config.py](file:///c:/GITHUB%20UPLOADS/glance/glance/config.py) | Configuration manager using Pydantic. Loads/persists settings to `~/.glance/settings.json` and `.env`. |
| [glance/api.py](file:///c:/GITHUB%20UPLOADS/glance/glance/api.py) | FastAPI application, WebSocket endpoint (`/ws`), broadcast manager, and static file mount for the React build. |
| [glance/core/capture.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/capture.py) | Global hotkey & mouse hook listeners (`pynput`), `WindowHelper` for foreground window detection, and `mss` screen capture. |
| [glance/core/context.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/context.py) | Context extraction pipeline: clipboard text grab, Windows native OCR, pytesseract fallback, and image bundling. |
| [glance/core/guardrails.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/guardrails.py) | Privacy filter redacting sensitive PII (credit cards, SSNs, API tokens) and blacklisting sensitive apps. |
| [glance/core/tts.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/tts.py) | Offline text-to-speech engine wrapping native Windows SAPI5 (`pyttsx3`). |
| [glance/core/uia.py](file:///c:/GITHUB%20UPLOADS/glance/glance/core/uia.py) | Windows UIAutomation helper for reading accessibility trees of target foreground windows. |
| [glance/db/database.py](file:///c:/GITHUB%20UPLOADS/glance/glance/db/database.py) | SQLite database manager storing sessions, messages, and vector embeddings (`sqlite-vec`). |
| [glance/db/embeddings.py](file:///c:/GITHUB%20UPLOADS/glance/glance/db/embeddings.py) | Embedding generator producing 384-dimensional vectors with local deterministic fallback. |
| [glance/agent/graph.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/graph.py) | LangGraph state machine workflow definition (`classify` -> `plan` -> `search` -> `synthesize`). |
| [glance/agent/nodes.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/nodes.py) | Implementation of individual LangGraph node execution logic and prompt calls. |
| [glance/agent/prompts.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/prompts.py) | System prompts for explanation modes (`deep_dive`, `eli5`, `code`, `translate`, `summarize`). |
| [glance/agent/providers.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/providers.py) | `LLMFactory` supporting Gemini, Groq, OpenAI, Anthropic, Ollama, and local endpoints. |
| [glance/agent/state.py](file:///c:/GITHUB%20UPLOADS/glance/glance/agent/state.py) | `GlanceState` dataclass defining state variables passed between LangGraph nodes. |
| [glance/ui/web_overlay.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/web_overlay.py) | PySide6 frameless translucent window hosting `QWebEngineView`, native move/resize handlers, and cached bounds. |
| [glance/ui/tray.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/tray.py) | Modern macOS-inspired dark theme system tray icon (`QSystemTrayIcon`) and context menu. |
| [glance/ui/settings_dialog.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/settings_dialog.py) | Tabbed configuration dialog for LLM providers, API keys, presets, hotkeys, and async connection testing. |
| [glance/ui/history_dialog.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/history_dialog.py) | Standalone desktop dialog for searching and reviewing historical research sessions. |
| [glance/ui/buddy.py](file:///c:/GITHUB%20UPLOADS/glance/glance/ui/buddy.py) | Decoupled companion stub maintaining architectural backward compatibility. |

### `web/` Frontend Application Package
| File | Purpose |
| :--- | :--- |
| [web/src/App.tsx](file:///c:/GITHUB%20UPLOADS/glance/web/src/App.tsx) | Root React component setting transparent canvas container. |
| [web/src/components/OverlayPanel.tsx](file:///c:/GITHUB%20UPLOADS/glance/web/src/components/OverlayPanel.tsx) | Main UI panel: WebSocket client, header, tabs (Chat/Context/History), input bar, and 8-direction resize handles. |
| [web/src/components/ChatBubble.tsx](file:///c:/GITHUB%20UPLOADS/glance/web/src/components/ChatBubble.tsx) | Markdown renderer supporting KaTeX math formulas, GFM tables, code syntax highlighting, copy, and TTS speak buttons. |
| [web/vite.config.ts](file:///c:/GITHUB%20UPLOADS/glance/web/vite.config.ts) | Vite build configuration with `@` path aliasing and production build output to `web/dist`. |
| [web/tsconfig.app.json](file:///c:/GITHUB%20UPLOADS/glance/web/tsconfig.app.json) | TypeScript compilation configuration for frontend application code. |

---

## 8. Configuration & Environment Variables Reference

Settings are stored at `~/.glance/settings.json` and can be overridden via environment variables or `.env`:

| Key / Variable | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `active_provider` / `GLANCE_ACTIVE_PROVIDER` | string | `"gemini"` | Currently selected LLM provider (`gemini`, `groq`, `openai`, `anthropic`, `ollama`, `local_openai`). |
| `gemini_api_key` / `GEMINI_API_KEY` | string | `""` | Google Gemini API key. |
| `gemini_model` | string | `"gemini-2.0-flash"` | Gemini model identifier. |
| `groq_api_key` / `GROQ_API_KEY` | string | `""` | Groq Cloud API key. |
| `groq_model` | string | `"openai/gpt-oss-20b"` | Groq model identifier (`llama-3.3-70b-versatile`, etc.). |
| `openai_api_key` / `OPENAI_API_KEY` | string | `""` | OpenAI API key. |
| `openai_model` | string | `"gpt-4o-mini"` | OpenAI model identifier (`gpt-4o`, `o3-mini`, etc.). |
| `anthropic_api_key` / `ANTHROPIC_API_KEY` | string | `""` | Anthropic Claude API key. |
| `anthropic_model` | string | `"claude-3-5-sonnet-20241022"` | Claude model identifier. |
| `tavily_api_key` / `TAVILY_API_KEY` | string | `""` | Tavily Web Search API key for real-time web retrieval. |
| `ollama_base_url` | string | `"http://localhost:11434"` | Local Ollama server URL. |
| `ollama_model` | string | `"llama3.2"` | Model name running in Ollama. |
| `local_openai_url` | string | `"http://localhost:1234/v1"` | Local OpenAI-compatible server URL (LM Studio, vLLM). |
| `hotkey` / `GLANCE_HOTKEY` | string | `"<alt>+g"` | Global activation hotkey combination. |
| `default_mode` | string | `"deep_dive"` | Default explanation mode (`deep_dive`, `eli5`, `code`, `translate`, `summarize`). |
| `guardrail_sensitivity` | string | `"auto_redact"` | Privacy sensitivity level (`auto_redact`, `block_and_alert`, `strict_blacklist`, `disabled`). |
| `tts_enabled` | boolean | `true` | Enables/disables speech synthesis narration via Windows SAPI5. |
| `tts_rate` | integer | `175` | Speech narration speed in words per minute. |
| `tts_volume` | float | `1.0` | Speech volume (0.0 to 1.0). |
| `restore_clipboard` | boolean | `true` | Restores original user clipboard after non-destructive text capture. |

---

## 9. Verification & Build Procedures

### Running in Development
1. Start the Vite React development server:
   ```powershell
   cd "c:\GITHUB UPLOADS\glance\web"
   npm run dev
   ```
2. In a separate terminal, launch the Python backend:
   ```powershell
   cd "c:\GITHUB UPLOADS\glance"
   python run.py
   ```

### Building for Production
1. Compile the React frontend into static assets:
   ```powershell
   cd "c:\GITHUB UPLOADS\glance\web"
   npm run build
   ```
   *(Assets compile to `web/dist` and are served automatically by FastAPI).*
2. Execute the test suite:
   ```powershell
   cd "c:\GITHUB UPLOADS\glance"
   python -m pytest tests/ -v
   ```
3. Compile the standalone executable:
   ```powershell
   pyinstaller glance.spec --noconfirm
   ```
