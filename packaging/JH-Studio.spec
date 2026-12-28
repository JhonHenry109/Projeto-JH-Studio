# -*- mode: python ; coding: utf-8 -*-
"""Especificação PyInstaller do JH Studio (one-folder, Windows x64, sem console).

Build reproduzível: .venv\\Scripts\\python.exe scripts\\build_distribuicao.py
"""
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ICON = ROOT / "packaging" / "assets" / "jh_studio.ico"
VERSION_FILE = ROOT / "packaging" / "version_info.txt"

datas = [
    (str(ROOT / "app" / "templates"), "app/templates"),
    (str(ROOT / "app" / "static"), "app/static"),
    (str(ROOT / "demo" / "projeto_demonstracao"), "demo/projeto_demonstracao"),
    (str(ICON), "recursos"),
]

a = Analysis(
    [str(ROOT / "packaging" / "jh_studio_launcher.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=["webview.platforms.winforms", "webview.platforms.edgechromium"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PIL",
        "pytest",
        "_pytest",
        "playwright",
        "setuptools",
        "pip",
        "wheel",
        "pyinstaller",
        "PyInstaller",
        "altgraph",
        "pefile",
        "win32ctypes",
        "tkinter.test",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="JH-Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ICON),
    version=str(VERSION_FILE),
    contents_directory="Recursos internos",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="JH-Studio",
)
