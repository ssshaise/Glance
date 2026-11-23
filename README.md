# ✦ Glance — Live Context-Aware AI Cursor Companion (Inspired by HeyClicky)

**Glance** is a live, context-aware AI desktop companion inspired by [HeyClicky](https://github.com/farzaa/clicky). It lives quietly in your Windows System Tray and next to your cursor. Whenever you press **`Alt+G`** or highlight text, Glance instantly captures your active screen, reads the surrounding UI/document context with native Windows OCR & multimodal vision, and explains whatever you highlighted or are looking at **in direct relation to the context of your screen**.

---

## 🌟 How It Works

1. **Instant Screen & Context Understanding (`Alt+G`)**:
   - Press **`Alt+G`** anywhere across Windows.
   - If text is highlighted: Glance explains the snippet in the **exact context of the active window/document**.
   - If no text is highlighted: Glance inspects the window and screen area around your cursor, recognizes what you are looking at, and explains it!

2. **HeyClicky-Style Visual Companion**:
   - The glowing **✦ Glance** mascot smoothly hovers near your mouse cursor.
   - Transparent to mouse clicks so your workflow is never obstructed.
   - Dragging to highlight text while the mascot is active automatically triggers the explanation popup without extra clicks.

3. **Hybrid Vision & Native Windows OCR + UIAutomation**:
   - **Zero-Install Hardware-Accelerated Windows OCR**: Uses `Windows.Media.Ocr` natively (via `winsdk`) to read text from any window or screen without needing external binaries.
   - **Windows UIAutomation (UIA) DOM Tree**: Deeply inspects native UI controls, element types (buttons, textboxes, links), automation IDs, and bounding rectangles directly under the cursor.
   - **Multimodal Screen Vision**: Directly feeds high-resolution screen captures to vision models (Gemini, GPT-4o, Claude 3.5 Sonnet) so the agent literally **sees** your screen layout, diagrams, code line numbers, and buttons.

4. **Visual Pointing Beacon (`[POINT:x,y]`)**:
   - When Glance explains an element, it renders an animated, pulsing radar beacon and callout pill directly on your screen targeting the exact UI feature or button.
   - Transparent click-through overlay (`WS_EX_TRANSPARENT | WS_EX_LAYERED`) with clickable target chips in the chat bubble.

5. **Multi-Monitor Per-Monitor High-DPI Scaling**:
   - True `DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2` support across mixed 100%, 150%, 200% scaling monitors.
   - Handles negative desktop coordinates and multi-monitor bounds seamlessly.

6. **Semantic History with `sqlite-vec`**:
   - Local 384-dimensional dense vector embeddings generated via `sentence-transformers` (`all-MiniLM-L6-v2`) with deterministic fallback.
   - In-database vector similarity search (`sqlite-vec` `vec0` virtual table) allowing natural-language semantic querying of past explanations and screen sessions.

7. **Multi-Provider Fast Inference**:
   - **Groq LPU (Ultra-Fast Cloud Inference)**: Real-time streaming with `openai/gpt-oss-20b`, `llama-3.1-8b-instant`, `qwen/qwen3.8-27b`.
   - **Google Gemini**: `gemini-2.0-flash`, `gemini-1.5-pro` (multimodal vision + text).
   - **OpenAI**: `gpt-4o`, `gpt-4o-mini`.
   - **Anthropic Claude**: `claude-3-5-sonnet`.
   - **Local LLMs (100% Offline)**: Ollama (`llama3.2`, `qwen2.5-coder`) or LM Studio.

8. **Production Packaging & Code Signing**:
   - Turnkey PyInstaller single-folder/one-file bundle (`glance.spec`).
   - Professional Windows installer generation with Inno Setup (`installer.iss`).
   - Automated build & Authenticode signing scripts (`scripts/build.py`, `scripts/sign.ps1`).

5. **Voice Narration (TTS)**:
   - Built-in offline speech synthesis (Windows SAPI5 / `pyttsx3`) allows Clicky to read explanations aloud with a single click.

6. **Modern Shadcn Overlay Panel**:
   - Real-time token streaming with syntax highlighting.
   - **Screen Context Tab**: Live view of captured screenshot, active window title, and OCR extracted document text.
   - **History Tab**: Review and restore past sessions from SQLite.
   - **Quick Mode Chips**: Switch between ELI5, Deep Dive, Code Logic, Translate, and Summary with one click.
   - Interactive follow-up Q&A input.

---

## 🚀 Quickstart

### 1. Installation

```bash
git clone https://github.com/your-username/glance.git
cd glance
pip install -r requirements.txt
```

### 2. Launching Glance

```bash
python run.py
```

### 3. Usage Workflow

1. Right-click the **✦ Glance** icon in the Windows taskbar tray $\rightarrow$ click **⚙️ Settings...** to choose your LLM provider (Groq, Gemini, OpenAI, Ollama, etc.) and enter your API Key.
2. Press **`Alt+G`** to awaken the companion mascot near your cursor.
3. Highlight any phrase, paragraph, or code snippet in any document $\rightarrow$ the explanation popup opens automatically!
4. Press **`Alt+G`** again or double-click the tray icon to put the companion to sleep when done.

---

## 🧪 Running Tests

```bash
python -m pytest tests/ -v
```

---

## 📄 License

MIT License. Feel free to use, modify, and distribute.
