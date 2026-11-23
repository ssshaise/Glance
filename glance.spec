# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification file for Glance AI Cursor Companion."""

import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

project_dir = Path.cwd()
web_dist_dir = project_dir / "web" / "dist"

# Collect data files
datas = []
if web_dist_dir.exists():
    datas.append((str(web_dist_dir), os.path.join("web", "dist")))

# Collect required hidden imports for FastAPI, Uvicorn, LangChain, Winsdk, UIA
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespans",
    "uvicorn.lifespans.on",
    "fastapi.staticfiles",
    "starlette.staticfiles",
    "winsdk",
    "winsdk.windows.media.ocr",
    "winsdk.windows.graphics.imaging",
    "winsdk.windows.storage.streams",
    "uiautomation",
    "comtypes",
    "sqlite3",
    "langgraph",
    "langgraph.checkpoint.sqlite",
    "langchain_core",
    "langchain_groq",
    "langchain_google_genai",
    "langchain_openai",
    "langchain_anthropic",
    "langchain_ollama",
    "pyttsx3.drivers",
    "pyttsx3.drivers.sapi5",
]

a = Analysis(
    ["run.py"],
    pathex=[str(project_dir)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "notebook", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Glance",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed GUI application (no cmd console)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Glance",
)
