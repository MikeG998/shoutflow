# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file for ShoutFlow.

Build with:
    pyinstaller shoutflow.spec

Output: dist/ShoutFlow/ShoutFlow.exe (one-dir mode for faster startup)
"""

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Collect hidden imports that PyInstaller may miss
hidden_imports = [
    # PyQt6 — must include platform plugin and all used modules
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
    "PyQt6.sip",
    # pystray backend for Windows
    "pystray._win32",
    # sounddevice and its PortAudio backend
    "sounddevice",
    "_sounddevice_data",
    # pynput backend for Windows
    "pynput.keyboard._win32",
    "pynput.mouse._win32",
    # pywin32 modules used by the app
    "win32gui",
    "win32process",
    "win32api",
    "win32con",
    # Other standard library / deps
    "numpy",
    "PIL",
    "pyperclip",
    "psutil",
    "dotenv",
    "openai",
    "httpx",
    "httpcore",
    "anyio",
    "certifi",
    "idna",
    "sniffio",
    "h11",
    "distro",
    "jiter",
    "pydantic",
    "pydantic_core",
    "annotated_types",
    "typing_extensions",
]

# Collect all submodules for packages that use dynamic imports
hidden_imports += collect_submodules("pydantic")
hidden_imports += collect_submodules("pydantic_core")
hidden_imports += collect_submodules("openai")

# Collect data files needed at runtime
datas = []
datas += collect_data_files("sounddevice")          # PortAudio shared library
datas += collect_data_files("_sounddevice_data")     # PortAudio DLL
datas += collect_data_files("certifi")               # CA certificates for HTTPS
datas += collect_data_files("pystray")               # pystray resources

a = Analysis(
    ["shoutflow/main.py"],
    pathex=[os.path.abspath(".")],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude unused heavy modules to reduce size
        "tkinter",
        "matplotlib",
        "scipy",
        "pandas",
        "pytest",
        "setuptools",
        "pip",
        "wheel",
        "PyQt6.QtWebEngine",
        "PyQt6.QtWebEngineCore",
        "PyQt6.QtWebEngineWidgets",
        "PyQt6.QtNetwork",
        "PyQt6.QtSvg",
        "PyQt6.QtMultimedia",
        "PyQt6.QtDBus",
        "PyQt6.QtDesigner",
        "PyQt6.QtHelp",
        "PyQt6.QtOpenGL",
        "PyQt6.QtPrintSupport",
        "PyQt6.QtQml",
        "PyQt6.QtQuick",
        "PyQt6.QtSql",
        "PyQt6.QtTest",
        "PyQt6.QtXml",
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
    name="ShoutFlow",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # No console window — GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="shoutflow.ico",   # Application icon
    version_info=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="ShoutFlow",
)
