"""Standalone Windows desktop launcher for Centro Jefatura."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
else:
    ROOT_DIR = Path(__file__).resolve().parent

SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import local_web_server  # noqa: E402


def open_app_window(url: str) -> None:
    browser_exe = app_paths.find_browser()
    if browser_exe:
        try:
            subprocess.Popen(
                [browser_exe, f"--app={url}", "--new-window"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
            return
        except Exception:
            pass
    webbrowser.open(url, new=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Centro Jefatura - Lanzador de escritorio Windows")
    parser.add_argument("--data-dir", default=str(app_paths.get_default_data_dir()))
    parser.add_argument("--port-start", type=int, default=local_web_server.DEFAULT_PORT_START)
    parser.add_argument("--port-end", type=int, default=local_web_server.DEFAULT_PORT_END)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true", help="Inicia solo el servidor local sin abrir ventana.")
    args, _ = parser.parse_known_args(argv)

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    local_web_server.DATA_DIR = data_dir
    local_web_server.app_server.DATA_DIR = str(data_dir)
    local_web_server.app_server.STATE_FILE = str(data_dir / "current_report.json")
    local_web_server.app_server.DETAILS_FILE = str(data_dir / "current_details.json")
    local_web_server.app_server.SETTINGS_FILE = str(data_dir / "settings.json")

    runtime_state_path = data_dir / "centro_jefatura_runtime.json"
    existing_port = local_web_server.check_existing_instance(runtime_state_path)
    if existing_port is not None:
        if not args.no_browser:
            open_app_window(f"http://127.0.0.1:{existing_port}/")
        return 0

    no_browser = args.no_browser or os.environ.get("CENTRO_JEFATURA_NO_BROWSER") == "1"
    if not no_browser:
        def _wait_and_open() -> None:
            for _ in range(40):
                port = local_web_server.check_existing_instance(runtime_state_path)
                if port:
                    open_app_window(f"http://127.0.0.1:{port}/")
                    return
                time.sleep(0.15)

        t = threading.Thread(target=_wait_and_open, daemon=True)
        t.start()

    server_argv = [
        "--data-dir",
        str(data_dir),
        "--port-start",
        str(args.port_start),
        "--port-end",
        str(args.port_end),
        "--port",
        str(args.port),
    ]
    return local_web_server.main(server_argv)


if __name__ == "__main__":
    raise SystemExit(main())
