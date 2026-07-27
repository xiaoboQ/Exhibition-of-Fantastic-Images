# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_dynamic_libs

block_cipher = None

datas = [
    ("src/beadpixel/resources/palettes", "beadpixel/resources/palettes"),
    ("src/beadpixel/resources/icons", "beadpixel/resources/icons"),
]
binaries = collect_dynamic_libs("cv2")

analysis = Analysis(
    ["src/beadpixel/__main__.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=["PIL.ImageCms"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PyQt5", "PyQt6"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="Exhibition of Fantastic Images",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon="src/beadpixel/resources/icons/app.ico",
)

collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Exhibition of Fantastic Images",
)
