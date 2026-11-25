# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['server.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops.auto',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets.auto',
        'sqlite_vec',
        'onnxruntime',
        'fastembed',
        'winrt.windows.media.ocr',
        'winrt.windows.media.speechsynthesis',
        'winrt.windows.graphics.imaging',
        'winrt.windows.storage.streams'
    ],
    excludes=[
        'PySide6', 'PyQt6', 'PyQt5', 'torch', 'torchvision', 
        'torchaudio', 'matplotlib', 'scipy', 'tkinter'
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
