# Glance

**Context-Aware Multimodal AI Desktop Companion for Windows**

[![CI](https://github.com/ssshaise/Glance/actions/workflows/ci.yml/badge.svg?branch=Main)](https://github.com/ssshaise/Glance/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ssshaise/Glance?label=Release)](https://github.com/ssshaise/Glance/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-0078D4)](https://github.com/ssshaise/Glance/releases)

Glance is a lightweight, always-accessible desktop AI tutor built with **Electron**, **React**, **FastAPI**, and **LangGraph**. Highlight text (`Alt+G`), circle any diagram or equation (`Alt+Shift+G`), paste images, drop PDFs, or speak via your microphone to get intuition-first, step-by-step explanations grounded in your live workspace—with API keys encrypted locally per account via Windows DPAPI.

---

## Download & Installation (End Users)

1. Download the latest Windows installer (`Glance Setup <version>.exe`) from [**GitHub Releases**](https://github.com/ssshaise/Glance/releases).
2. Run the NSIS installer (if Windows Defender SmartScreen prompts on an unsigned build, select **More info → Run anyway**).
3. Launch **Glance**—the overlay opens centered on screen.
4. Sign in with **Google** or **Email / Password** (Supabase Auth) and complete the 1-step AI setup with an API key (**Gemini**, **Groq**, **OpenAI**, **Anthropic**) or local **Ollama** for free offline inference.

> **System Requirements:** Windows 10 or Windows 11 (x64). No separate Python or Node.js installation is required for packaged releases.

---

## Key Capabilities

- **Instant Screen & Selection Capture (`Alt+G`)**: Captures highlighted text, active window metadata, Windows UIAutomation element trees, native Windows OCR (`Windows.Media.Ocr`), and screen context without overwriting your clipboard. DPI-aware foreground checks ensure selecting text inside Glance itself never triggers capture.
- **Figure-First Freehand & Box Snip (`Alt+Shift+G`)**: Circle diagrams, plots, equations, or UI controls on any monitor. Snipped figures bypass text-only planners so vision models inspect arrows, axes, and layout directly rather than parroting OCR labels.
- **Multimodal Chat Inputs (Images, PDFs, Code & Voice)**:
  - **Paste or Attach Images**: Press `Ctrl+V` in the chat bar, drag-and-drop, or click the paperclip to attach screenshots/diagrams across follow-up turns.
  - **PDF & Document Drop**: Drop or upload `.pdf`, `.md`, `.txt`, or source files—parsed via **PyMuPDF** (`backend/core/multimodal.py`) with extracted text plus a rendered page preview for visual inspection.
  - **Voice Input (STT)**: Click the **Mic** button to record speech and transcribe via **Groq Whisper** (`whisper-large-v3-turbo`), **OpenAI Whisper** (`whisper-1`), or **Gemini Audio**.
- **Human-Tutor Explanations & Floating Pill**: Teaches intuition-first and step-by-step with concrete examples, **KaTeX** math rendering, and syntax-highlighted code. Minimize to a draggable **Floating Pill** without losing or resetting your active chat.
- **Agentic Workflow & Live Web Grounding**: Powered by a **LangGraph** pipeline (`backend/agent/graph.py`) with WebSocket streaming and conditional web search (**Tavily** with free **DuckDuckGo** fallback).
- **Dual-Engine Voice Narration (TTS)**: Listen to responses via offline **Piper ONNX** neural voices or cloud **Microsoft Edge Neural** voices with speed presets (`0.9x`–`1.5x`) and Auto-Read.
- **Local Semantic History**: Persists sessions in SQLite with **384-dimensional ONNX FastEmbed (`BAAI/bge-small-en-v1.5`)** embeddings and **`sqlite-vec`** similarity search—with zero PyTorch runtime overhead.
- **Sensitive Data Guardrails & Auto-Updates**: Redacts detected credentials/tokens (both text and screenshot pixels), blocks protected password managers, and checks GitHub Releases via `electron-updater`.

---

## Keyboard Shortcuts & Controls

| Shortcut / Action | Behavior |
| :--- | :--- |
| `Alt+G` *(customizable in Settings)* | Capture screen/selection context & toggle the Glance overlay |
| `Alt+Shift+G` | Open the multi-monitor Freehand / Box Region Snip canvas |
| `Ctrl+V` *(in chat input)* | Paste a clipboard image directly into the conversation |
| `Esc` | Hide the overlay to tray (or cancel active region snip) |
| **Floating Pill** | Drag to reposition · Click to restore chat · Right-click to dismiss |
| **System Tray Icon** | Quick access to Open, Freehand Snip Region, Settings, History, and Quit |

---

## Supported AI Providers

| Provider | Examples / Default Models | Capabilities |
| :--- | :--- | :--- |
| **Google Gemini** | `gemini-3.8-flash`, `gemini-3.5-flash`, `gemini-pro-latest` | Multimodal Vision + Audio STT |
| **Groq** | `meta-llama/llama-4-scout-17b-16e-instruct`, `openai/gpt-oss-120b` | Fast LPU + Auto-Vision Snips + Whisper STT |
| **OpenAI** | `gpt-4o-mini`, `gpt-4o`, `o3-mini` | Multimodal Vision (`4o`) + Whisper STT |
| **Anthropic** | `claude-3-5-sonnet-20241022`, `claude-3-5-haiku-20241022` | Multimodal Vision |
| **Ollama** | `llama3.2-vision`, `llama3.2`, `qwen2.5-coder`, `mistral` | Free Offline (`http://localhost:11434`) |
| **Local OpenAI** | Custom model via LM Studio / vLLM | Local (`http://localhost:1234/v1`) |

---

## Architecture

Glance separates OS window management and encrypted credential storage from AI inference and multimodal processing across an authenticated local IPC boundary:

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Electron Main & Preload (electron/)                                  │
│  • Frameless Overlay (#/), Floating Pill (#/pill), Snip Canvas (#/snip)│
│  • Global Hotkeys, System Tray, Google OAuth PKCE Loopback, Updater  │
│  • Media/Mic Permission Gate & Windows DPAPI Vault (safeStorage)     │
└───────────────────────────┬──────────────────────────────────────────┘
                            │ Ephemeral 127.0.0.1 HTTP + WebSocket
                            │ Bearer Token (GLANCE_IPC_TOKEN) + Origin Check
┌───────────────────────────▼──────────────────────────────────────────┐
│ Python AI Sidecar (backend/)                                         │
│  • FastAPI + Uvicorn + WebSockets (api.py, server.py, security.py)   │
│  • LangGraph Agent & Multi-Provider Vision Routing (agent/)          │
│  • MSS Capture, Windows OCR, UIA, Guardrails (core/capture, context) │
│  • Multimodal STT & PyMuPDF Document Parser (core/multimodal.py)     │
│  • Piper ONNX & Edge TTS Narration (core/tts.py)                     │
│  • SQLite + sqlite-vec + FastEmbed Semantic History (db/)            │
└──────────────────────────────────────────────────────────────────────┘
```

### Repository Structure

```text
glance/
├── electron/
│   ├── main/                 # App lifecycle, shortcuts, tray, DPAPI vault, OAuth, sidecar, windows/
│   └── preload/              # Context-isolated window.glanceAPI bridge & IPC types
├── renderer/
│   └── src/                  # React 18 + Vite + Tailwind v4 UI (Chat, Context, History, Settings, Snip, Pill)
├── backend/
│   ├── agent/                # LangGraph workflow, nodes, Human Tutor prompts, provider factory
│   ├── core/                 # Auth, capture, OCR/UIA context, multimodal STT/PDF, guardrails, TTS
│   ├── db/                   # SQLite persistence, migrations, FastEmbed + sqlite-vec search
│   ├── tests/                # Pytest suite (API, auth, multimodal, capture, guardrails, DB, security)
│   ├── api.py                # FastAPI REST, multipart upload & WebSocket streaming server
│   ├── config.py             # Settings schema, bundled Supabase client defaults, in-memory secrets
│   ├── glance_backend.spec   # PyInstaller (--onedir) bundle specification
│   └── pyproject.toml        # Python 3.11+ dependencies managed via uv
├── .github/workflows/
│   ├── ci.yml                # Automated Windows CI (pytest + tsc + electron-vite build)
│   └── release.yml           # Automated PyInstaller + electron-builder NSIS release on v* tags
├── electron-builder.yml      # NSIS Windows installer & GitHub Releases publisher config
└── package.json              # Node scripts, TypeScript & Electron build config
```

---

## Security & Privacy Design

- **Per-User DPAPI Vault:** API keys and auth tokens are encrypted at rest via Electron's `safeStorage` (Windows DPAPI) and namespaced by authenticated Supabase user ID—switching accounts on the same machine never leaks keys across profiles.
- **Zero-Plaintext Runtime Injection:** Decrypted secrets live in Python process memory only during the active session and are cleared on sign-out rather than written to plaintext config files.
- **Hardened Local Sidecar IPC:** The Python sidecar binds strictly to `127.0.0.1` on an ephemeral port and enforces constant-time Bearer token validation (`GLANCE_IPC_TOKEN`) plus WebSocket Host/Origin CSWSH checks.
- **Built-in Guardrails:** Outbound text and screenshots pass through privacy guardrails (`backend/core/guardrails.py`) to redact credentials, blur sensitive pixels, and block restricted password-manager windows.

---

## Development Setup

### Prerequisites

- **Windows 10 / 11 (x64)**
- **Node.js 22+** and **npm**
- **Python 3.11+** and **`uv`** (`winget install astral-sh.uv` or `pip install uv`)

> **PowerShell Note:** If Windows blocks `npm.ps1` with an execution-policy error on a fresh PC, either run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once or substitute `npm.cmd` for `npm`.

### 1. Clone & Install Dependencies

```powershell
git clone https://github.com/ssshaise/Glance.git
cd Glance

# Frontend & Electron dependencies
npm install

# Python sidecar virtual environment & dev dependencies
cd backend
uv sync --extra dev
cd ..
```

*(Optional)* Copy `.env.example` to `.env` if you want local environment overrides for standalone backend CLI runs.

### 2. Run in Development Mode

```powershell
npm run dev
```

This launches the Vite dev server and Electron main process alongside the local Python sidecar.

---

## Testing & Verification

```powershell
# TypeScript checks + Electron/Vite production build
npm run build

# Run backend test suite (36 tests)
cd backend
uv run pytest tests/ -v
```

---

## Packaging & Releases

### Local Windows Installer Build

```powershell
# 1. Build Python sidecar (--onedir) via PyInstaller
cd backend
uv run python -s -m PyInstaller glance_backend.spec --noconfirm --clean
cd ..

# 2. Build Electron & package NSIS installer into release/
npm run build:win
```

### Automated GitHub Releases

Pushing a version tag matching `v*` (e.g. `v2.0.3`) triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which builds the PyInstaller sidecar, compiles Electron, packages the NSIS installer + `.blockmap` + `latest.yml`, and publishes directly to **GitHub Releases**.

---

## License

MIT License. Feel free to use, modify, and distribute.
