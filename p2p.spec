# -*- mode: python ; encoding: utf-8 -*-
"""PyInstaller spec: onedir build for fast startup (no extraction delay)."""

datas = [
    ("assets/logo.png", "assets"),
    ("assets/app.ico", "assets"),
    ("assets/Inter-Regular.ttf", "assets"),
    ("assets/Inter-Medium.ttf", "assets"),
    ("assets/Inter-SemiBold.ttf", "assets"),
    ("assets/Inter-Bold.ttf", "assets"),
    ("assets/Inter-ExtraBold.ttf", "assets"),
]

hiddenimports = [
    "PySide6.QtSvg",
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "win32api",
    "win32security",
    "win32process",
    "psutil",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="port2process",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/app.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="port2process",
)
