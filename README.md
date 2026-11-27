# Glance

**Context-Aware Multimodal AI Desktop Companion for Windows**

[![CI](https://github.com/ssshaise/Glance/actions/workflows/ci.yml/badge.svg?branch=Main)](https://github.com/ssshaise/Glance/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ssshaise/Glance?label=Release)](https://github.com/ssshaise/Glance/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-0078D4)](https://github.com/ssshaise/Glance/releases)

Glance is a lightweight, always-accessible desktop AI companion built with **Electron**, **React**, **FastAPI**, and **LangGraph**. Press `Alt+G` or snip any region on screen with `Alt+Shift+G` to capture active window context, run native Windows OCR and multimodal vision analysis, and stream explanations directly above your workspace—while keeping API keys encrypted locally per account via Windows DPAPI.

---

## Download & Installation (End Users)

1. Download the latest Windows installer (`Glance Setup <version>.exe`) from [**GitHub Releases**](https://github.com/ssshaise/Glance/releases).
2. Run the NSIS installer and launch **Glance** (starts in the Windows System Tray).
3. Sign in with **Google** or **Email / Password** (powered by Supabase Auth).
4. Complete the 1-step AI setup by entering an API key for your preferred provider (**Gemini**, **Groq**, **OpenAI**, **Anthropic**) or choosing **Ollama** for free offline inference.

> **System Requirements:** Windows 10 or Windows 11 (x64). No separate Python or Node.js installation is required for packaged releases.

---

## Key Capabilities

- **Instant Screen & Selection Capture (`Alt+G`)**: Captures highlighted text, active window metadata, Windows UIAutomation element trees, native Windows OCR (`Windows.Media.Ocr`), and screen context without leaving your active app.
- **Freehand & Box Region Snip (`Alt+Shift+G`)**: Opens a multi-monitor transparent capture canvas to circle diagrams, equations, UI controls, or code blocks for instant OCR + multimodal vision analysis.
- **Floating Pill & Frameless Overlay**: Minimize the overlay into a draggable **Floating Pill** anywhere on screen, pin/unpin Always-on-Top, toggle Dark/Light themes, and switch explanation modes (**ELI5**, **Deep Dive**, **Code**, **Translate**, **Summarize**).
- **Agentic Workflow & Live Web Grounding**: Powered by a **LangGraph** reasoning pipeline (`backend/agent/graph.py`) with live streaming over WebSockets, mathematical typesetting (`KaTeX`), syntax highlighting, and optional web search (`DuckDuckGo` / `Tavily`).
- **Dual-Engine Voice Narration (TTS)**: Listen to responses with offline **Piper ONNX** neural voices or cloud **Microsoft Edge Neural** voices, complete with speed presets (`0.9x`–`1.5x`) and optional Auto-Read.
- **Local Semantic History**: Persists sessions in local SQLite with **384-dimensional ONNX FastEmbed (`BAAI/bge-small-en-v1.5`)** vector embeddings and **`sqlite-vec`** similarity search—with zero PyTorch runtime overhead.
- **Sensitive Data Guardrails**: Redacts or blocks detected secrets, tokens, and blacklisted sensitive windows before sending context to cloud LLMs.
- **In-App Auto-Updates**: Checks GitHub Releases via `electron-updater` and surfaces one-click update banners inside the overlay.

---

## Keyboard Shortcuts & Controls

| Shortcut / Action | Behavior |
| :--- | :--- |
| `Alt+G` *(customizable in Settings)* | Capture screen/selection context & toggle the Glance overlay |
| `Alt+Shift+G` | Open the multi-monitor Freehand / Box Region Snip canvas |
| `Esc` | Hide the overlay to tray (or cancel active region snip) |
| **Floating Pill** | Drag to reposition · Click to expand overlay · Right-click to dismiss |
| **System Tray Icon** | Quick access to Open, Freehand Snip Region, Settings, History, and Quit |

---

## Supported AI Providers

| Provider | Examples / Default Model | Mode |
| :--- | :--- | :--- |
| **Google Gemini** | `gemini-3.8-flash`, `gemini-3.5-flash` | Cloud (Multimodal) |
| **Groq** | `openai/gpt-oss-120b`, `llama-3.3-70b-versatile` | Cloud (LPU) |
| **OpenAI** | `gpt-4o-mini`, `gpt-4o`, `o3-mini` | Cloud (Multimodal) |
| **Anthropic** | `claude-3-5-sonnet-20241022`, `claude-3-5-haiku-20241022` | Cloud (Multimodal) |
| **Ollama** | `llama3.2`, `qwen2.5-coder`, `mistral` | Local (`http://localhost:11434`) |
| **Local OpenAI** | Custom model via LM Studio / vLLM | Local (`http://localhost:1234/v1`) |

---

## Architecture

Glance separates UI presentation and OS window management from AI inference and screen inspection across an authenticated local IPC boundary:

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Electron Main & Preload (electron/)                                  │
│  • Frameless Overlay (#/), Floating Pill (#/pill), Snip Canvas (#/snip)│
│  • Global Hotkeys, System Tray, Google OAuth PKCE Loopback, Updater  │
│  • Windows DPAPI Secrets Vault (safeStorage, isolated per user ID)   │
└───────────────────────────┬──────────────────────────────────────────┘
                            │ Ephemeral 127.0.0.1 HTTP + WebSocket
                            │ Bearer Token (GLANCE_IPC_TOKEN) + Origin Check
┌───────────────────────────▼──────────────────────────────────────────┐
│ Python AI Sidecar (backend/)                                         │
│  • FastAPI + Uvicorn + WebSockets (api.py, server.py, security.py)   │
│  • LangGraph Agent & Multi-Provider Factory (agent/)                 │
│  • MSS Screen Capture, Windows OCR, UIAutomation, Guardrails (core/) │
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
│   ├── agent/                # LangGraph workflow, nodes, prompts, LLM provider factory
│   ├── core/                 # Auth, screen capture, OCR/UIA context, PII guardrails, TTS
│   ├── db/                   # SQLite persistence, migrations, FastEmbed + sqlite-vec search
│   ├── tests/                # Pytest suite covering API, auth, providers, guardrails, DB & security
│   ├── api.py                # FastAPI endpoints & WebSocket streaming server
│   ├── config.py             # Settings schema & in-memory secrets manager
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

- **Per-User DPAPI Vault:** API keys and auth tokens are encrypted at rest using Electron's `safeStorage` (Windows DPAPI) and namespaced by authenticated Supabase user ID—switching accounts on the same machine never leaks keys across profiles.
- **Zero-Plaintext Runtime Injection:** Decrypted keys are held in Python process memory only for the active session and cleared on sign-out rather than written to plaintext config files.
- **Hardened Local Sidecar IPC:** The Python sidecar binds strictly to `127.0.0.1` on an ephemeral port and enforces constant-time Bearer token validation (`GLANCE_IPC_TOKEN`) and WebSocket Host/Origin CSWSH checks.
- **Built-in Guardrails:** Outbound text passes through regex/pattern guardrails (`backend/core/guardrails.py`) to redact sensitive credentials or block restricted windows.

---

## Development Setup

### Prerequisites

- **Windows 10 / 11 (x64)**
- **Node.js 22+** and **npm**
- **Python 3.11+** and **`uv`** (`pip install uv`)

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/ssshaise/Glance.git
cd Glance
copy .env.example .env
```

Fill in optional environment variables in `.env` if you want pre-configured provider keys for local CLI testing.

### 2. Install Dependencies

```powershell
# Frontend & Electron dependencies
npm install

# Python sidecar virtual environment & dev dependencies
cd backend
python -m uv sync --extra dev
cd ..
```

### 3. Run in Development Mode

```powershell
npm run dev
```

This launches the Vite dev server and Electron main process alongside the local Python sidecar.

---

## Testing & Verification

```powershell
# TypeScript checks (Electron main + preload + React renderer)
npm run typecheck

# Build production Electron bundles (out/main, out/preload, out/renderer)
npm run build

# Run backend test suite
cd backend
python -m uv run pytest tests/ -v
```

---

## Packaging & Releases

### Local Windows Installer Build

```powershell
npm run dist:win
```

This freezes the Python sidecar via PyInstaller (`backend/dist/glance-backend`) and packages the Windows NSIS installer into `release/`.

### Automated GitHub Releases

Pushing a version tag matching `v*` (e.g. `v2.0.1`) triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which builds the PyInstaller sidecar, compiles Electron, packages the NSIS installer + differential `.blockmap` + `latest.yml`, and publishes directly to **GitHub Releases**.

---

## License

MIT License. Feel free to use, modify, and distribute.
