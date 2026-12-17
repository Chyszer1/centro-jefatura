"""Centralized local Windows paths and external tool discovery for Centro Jefatura."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_FOLDER_NAME = "Centro Jefatura"


def get_local_app_data() -> Path:
    raw = os.environ.get("LOCALAPPDATA")
    if raw:
        return Path(raw)
    return Path.home() / "AppData" / "Local"


def get_app_root() -> Path:
    override = os.environ.get("CENTRO_JEFATURA_ROOT")
    if override:
        return Path(override)
    return get_local_app_data() / APP_FOLDER_NAME


def get_install_dir() -> Path:
    override = os.environ.get("CENTRO_JEFATURA_APP_DIR")
    if override:
        return Path(override)
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_bundle_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            cand = Path(meipass)
            if (cand / "ui" / "app.html").is_file() or (cand / "assets").is_dir():
                return cand
        return get_install_dir()
    return Path(__file__).resolve().parent.parent


def get_default_data_dir() -> Path:
    override = os.environ.get("CENTRO_JEFATURA_DATA_DIR")
    if override:
        return Path(override)
    if getattr(sys, "frozen", False):
        return get_app_root() / "data"
    return Path.home() / ".gemini" / "antigravity" / "plugin_data" / "lirmi-jefatura-ppt"


def get_backups_dir(data_dir: Path | str | None = None) -> Path:
    base = Path(data_dir) if data_dir else get_default_data_dir()
    d = base / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def find_node() -> str | None:
    bundle = get_bundle_dir()
    install = get_install_dir()
    for cand in (
        bundle / "node" / "node.exe",
        install / "node" / "node.exe",
        bundle / "node.exe",
        install / "node.exe",
    ):
        if cand.is_file():
            return str(cand)
    hit = shutil.which("node")
    if hit and os.path.isfile(hit):
        return hit
    return None


def _reg_app_path(exe_name: str) -> str | None:
    if os.name != "nt":
        return None
    try:
        import winreg

        subkey = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}"
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, subkey) as k:
                    val, _ = winreg.QueryValueEx(k, "")
                    if val and os.path.isfile(val):
                        return val
            except OSError:
                continue
    except Exception:
        pass
    return None


def find_browser() -> str | None:
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local = str(get_local_app_data())
    candidates = [
        Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    for exe in ("chrome.exe", "msedge.exe"):
        reg = _reg_app_path(exe)
        if reg:
            return reg
        which = shutil.which(exe)
        if which and os.path.isfile(which):
            return which
    return None
