# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

block_cipher = None

extra_datas = []
extra_binaries = []
extra_hidden = []

for pkg in ('piper', 'edge_tts', 'sqlite_vec'):
    try:
        d, b, h = collect_all(pkg)
        if pkg == 'piper':
            # Keep piper Python modules intact; exclude only training scripts
            h = [item for item in h if not item.startswith('piper.train')]
        extra_datas += d
        extra_binaries += b
        extra_hidden += h
    except Exception:
        pass

a = Analysis(
    ['server.py'],
    pathex=['.'],
    binaries=extra_binaries,
    datas=extra_datas,
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops.auto',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets.auto',
        'sqlite_vec',
        'onnxruntime',
        'fastembed',
        'piper',
        'edge_tts',
        'pyttsx3',
        'pyttsx3.drivers',
        'pyttsx3.drivers.sapi5',
        'pathvalidate',
        'langchain_google_genai',
        'langchain_openai',
        'langchain_anthropic',
        'langchain_groq',
        'langchain_ollama',
        'ddgs',
        'winsdk.windows.media.ocr',
        'winsdk.windows.graphics.imaging',
        'winsdk.windows.storage.streams',
        'fitz',
        'pymupdf',
        'multipart',
        'python_multipart',
    ] + extra_hidden,
    excludes=[
        'PySide6', 'PyQt6', 'PyQt5', 'tkinter',
        'torch', 'torchvision', 'torchaudio',
        'tensorflow', 'tensorboard', 'keras',
        'matplotlib', 'scipy', 'pandas', 'polars', '_polars_runtime_32',
        'cv2', 'pyarrow', 'duckdb', '_duckdb',
        'transformers', 'datasets', 'accelerate', 'bitsandbytes', 'diffusers',
        'patchright', 'playwright', 'selenium', 'googleapiclient', 'nltk',
        'botocore', 'boto3', 'sympy', 'gevent', 'psycopg2', 'pytest',
        'IPython', 'jupyter', 'notebook',
        'piper.train',
    ],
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
    name='glance-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # Hidden at runtime via windowsHide: true in Electron spawn
    icon='../build/icon.ico'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='glance-backend',
)
