# ✦ Glance — Context-Aware AI Cursor Companion

**Glance** is an educational and research AI companion that lives in your Windows System Tray, hovers near your cursor when awakened, automatically captures active screen and highlighted context from any document or application without friction, routes queries through a multi-provider LangGraph agent with privacy guardrails and web search, and presents rich explanations with interactive follow-up chat, thought drawers, and offline TTS in a modern PySide6 overlay.

---

## 🌟 How It Works

1. **System Tray Lifecycle**:
   - Launching `python run.py` puts Glance quietly into your **Windows System Tray**.
   - **Right-click the tray icon** to access `⚙️ Settings...`, `📚 Research History...`, or toggle the companion.
   - No unnecessary large windows on startup.

2. **Cursor Companion (`Alt+G`)**:
   - Press **`Alt+G`** anywhere on Windows to awaken the mascot.
   - The glowing **✦ Glance** companion icon will smoothly follow and hover near your mouse cursor.
   - It is transparent to mouse clicks, allowing you to highlight text effortlessly without obstruction.

3. **Zero-Click Automatic Selection Capture**:
   - With the mascot hovering near your cursor, **simply highlight any text** (in a PDF, browser, IDE, or doc).
   - Glance **automatically** captures the highlighted text, active window, and OCR context, and opens the Explanation Overlay popup immediately — **zero extra clicks or permission prompts required**!

4. **Pre-Selected Text Trigger**:
   - If you highlight text first and *then* press **`Alt+G`**, Glance automatically awakens and opens the Explanation Overlay with your pre-selected text right at your cursor.

5. **Privacy Guardrails**:
   - Automatically detects and redacts API keys (Groq, OpenAI, Google AI, GitHub, AWS, JWTs), passwords, credit cards, and SSNs.
   - Sensitive window blacklist prevents captures from password vaults (1Password, Bitwarden, KeePass) and banking portals.

6. **Multi-Provider LLM Engine**:
   - **Groq LPU (Ultra-Fast Cloud Inference)**: `llama-3.3-70b-versatile`, `llama-3.1-8b-instant`, `mixtral-8x7b-32768`.
   - **Google Gemini**: `gemini-2.0-flash`, `gemini-1.5-pro`.
   - **OpenAI**: `gpt-4o`, `gpt-4o-mini`.
   - **Anthropic Claude**: `claude-3-5-sonnet`.
   - **Local LLMs (100% Offline)**: Ollama (`llama3.2`, `qwen2.5-coder`, `deepseek-r1`) or LM Studio / LocalAI.
   - **Live "Test Connection"**: One-click verification tool in the Settings window.

7. **Explanation Modes & Thought Drawer**:
   - 🧒 **ELI5** | 🔬 **Deep Dive** | 💻 **Code Logic** | 🌐 **Translate** | 📝 **Summary**.
   - Collapsible **"Thought Process & Plan Drawer"** showing the agent's internal reasoning, category classification, and OCR context.
   - Built-in offline speech synthesis (`pyttsx3` / Windows SAPI5) to listen to explanations read aloud.
   - Follow-up chat input for interactive multi-turn Q&A.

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
