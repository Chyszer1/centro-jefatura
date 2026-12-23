# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Centro Jefatura (standalone Windows onedir bundle)."""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT / "ui" / "app.html"), "ui"),
    (str(ROOT / "assets" / "colegio_santa_maria.ico"), "assets"),
    (str(ROOT / "assets" / "logo.svg"), "assets"),
    (str(ROOT / "assets" / "Traspaso-de-curso-Plantilla.docx"), "assets"),
    (str(ROOT / "skills" / "lirmi-jefatura-ppt" / "assets"), "skills/lirmi-jefatura-ppt/assets"),
    (str(ROOT / "skills" / "lirmi-jefatura-ppt" / "scripts" / "generar.cjs"), "skills/lirmi-jefatura-ppt/scripts"),
    (str(ROOT / "skills" / "lirmi-jefatura-ppt" / "package.json"), "skills/lirmi-jefatura-ppt"),
    (str(ROOT / "server"), "server"),
]

skill_nm = ROOT / "skills" / "lirmi-jefatura-ppt" / "node_modules"
if skill_nm.is_dir():
    datas.append((str(skill_nm), "skills/lirmi-jefatura-ppt/node_modules"))

dist_node_exe = ROOT / "dist_node" / "node.exe"
if dist_node_exe.is_file():
    datas.append((str(dist_node_exe), "node"))

hiddenimports = [
    "app_paths",
    "app_server",
    "history_db",
    "jefatura_cdp_sync",
    "lirmi_exports",
    "local_web_server",
    "sqlite3",
    "updater",
    "version",
    "xlrd",
    "openpyxl",
    "requests",
    "websockets",
    "docx",
    "lxml",
    "lxml.etree",
    "traspaso_docx",
]

a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[str(ROOT), str(ROOT / "server")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PySide6", "IPython", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CentroJefatura",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "assets" / "colegio_santa_maria.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="CentroJefatura",
)
