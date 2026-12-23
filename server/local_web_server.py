"""Local standalone HTTP server + MCP Apps postMessage host bridge for Centro Jefatura."""

from __future__ import annotations

import argparse
import json
import logging
import os
import secrets
import signal
import sys
import threading
import types
import urllib.parse
import urllib.request
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import version  # noqa: E402

PLUGIN_ROOT = app_paths.get_bundle_dir()
DEFAULT_DATA_DIR = app_paths.get_default_data_dir()
DEFAULT_PORT_START = 8865
DEFAULT_PORT_END = 8885
APP_NAME = "centro-jefatura"


def _resolve_default_data_dir() -> Path:
    return app_paths.get_default_data_dir()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Servidor local standalone para Centro Jefatura.", add_help=False)
    parser.add_argument("--data-dir", default=str(_resolve_default_data_dir()))
    parser.add_argument("--port-start", type=int, default=DEFAULT_PORT_START)
    parser.add_argument("--port-end", type=int, default=DEFAULT_PORT_END)
    parser.add_argument("--port", type=int, default=0)
    args, _ = parser.parse_known_args(argv)
    return args


_ARGS = _parse_args()
DATA_DIR = Path(_ARGS.data_dir)
DATA_DIR.mkdir(parents=True, exist_ok=True)
sys.argv = [sys.argv[0], "--data-dir", str(DATA_DIR)]

# Stub fastmcp & mcp.types so standalone startup is instantaneous while reusing app_server.py tools
if "fastmcp" not in sys.modules:
    _fastmcp_mod = types.ModuleType("fastmcp")

    class _StubFastMCP:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        def resource(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

        def tool(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

        def run(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    _fastmcp_mod.FastMCP = _StubFastMCP  # type: ignore[attr-defined]
    sys.modules["fastmcp"] = _fastmcp_mod

if "mcp.types" not in sys.modules:
    _mcp_mod = types.ModuleType("mcp")
    _mcp_types_mod = types.ModuleType("mcp.types")

    class _StubTextContent:
        def __init__(self, type: str = "text", text: str = "") -> None:
            self.type = type
            self.text = text

    class _StubCallToolResult:
        def __init__(
            self,
            content: list[Any],
            structuredContent: Any = None,
            isError: bool = False,
        ) -> None:
            self.content = content
            self.structuredContent = structuredContent
            self.isError = isError

    _mcp_types_mod.TextContent = _StubTextContent  # type: ignore[attr-defined]
    _mcp_types_mod.CallToolResult = _StubCallToolResult  # type: ignore[attr-defined]
    _mcp_mod.types = _mcp_types_mod  # type: ignore[attr-defined]
    sys.modules["mcp"] = _mcp_mod
    sys.modules["mcp.types"] = _mcp_types_mod

import app_server  # noqa: E402


def _unwrap_tool(obj: Any) -> Any:
    return getattr(obj, "fn", obj)


TOOL_REGISTRY = {
    name: _unwrap_tool(getattr(app_server, name))
    for name in (
        "open_jefatura_panel",
        "get_jefatura_dashboard",
        "launch_lirmi_cdp",
        "save_school_config",
        "sync_jefatura_fast_cdp",
        "sync_from_lirmi_exports",
        "load_jefatura_json",
        "save_jefatura_draft",
        "restore_official_report",
        "restore_last_valid_snapshot",
        "load_history_snapshot",
        "compare_history_snapshots",
        "mark_meeting_reference",
        "get_student_dossier",
        "search_history_students",
        "backup_history_db",
        "restore_history_db",
        "rectify_event_link",
        "admin_manage_storage",
        "save_alert_rules",
        "update_alert_status",
        "save_student_interview",
        "save_student_commitment",
        "update_commitment_outcome",
        "save_student_referral",
        "update_referral_status",
        "simulate_attendance_projection",
        "suggest_recognitions",
        "save_student_recognition",
        "update_recognition_status",
        "save_course_goal",
        "update_course_goal",
        "load_demo_sample",
        "clear_jefatura_data",
        "generate_jefatura_ppts",
        "generate_traspaso_docx",
        "check_app_updates",
        "apply_app_update",
        "rollback_app_update",
    )
}


def setup_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("centro_jefatura_web")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_path, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    return logger


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _file_uri_to_path(uri: str) -> Path | None:
    if not uri:
        return None
    if uri.lower().startswith("file:///"):
        raw = urllib.parse.unquote(uri[8:])
        return Path(raw.replace("/", os.sep))
    if uri.lower().startswith("file://"):
        raw = urllib.parse.unquote(uri[7:])
        return Path(raw)
    return Path(uri)


def _serialize_tool_result(res: Any) -> dict[str, Any]:
    if isinstance(res, dict):
        return res
    content_out: list[dict[str, Any]] = []
    for item in getattr(res, "content", None) or []:
        if hasattr(item, "model_dump"):
            content_out.append(item.model_dump())
        elif isinstance(item, dict):
            content_out.append(item)
        else:
            content_out.append({"type": "text", "text": str(getattr(item, "text", item))})
    return {
        "content": content_out,
        "structuredContent": getattr(res, "structuredContent", None),
        "isError": bool(getattr(res, "isError", False)),
    }


def build_host_html(token: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Centro Jefatura · Colegio Santa María</title>
  <link rel="icon" type="image/x-icon" href="/favicon.ico" />
  <style>
    html, body {{
      margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
      background: #FCFAF5;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    }}
    iframe#jefaturaFrame {{ border: 0; width: 100%; height: 100%; display: block; }}
  </style>
</head>
<body>
  <iframe id="jefaturaFrame" src="/app.html" title="Centro Jefatura"></iframe>
  <script>
    (function () {{
      const HOST_TOKEN = {json.dumps(token)};
      const frame = document.getElementById("jefaturaFrame");

      function reply(id, result) {{
        if (!frame || !frame.contentWindow || id === undefined || id === null) return;
        frame.contentWindow.postMessage({{ jsonrpc: "2.0", id, result }}, "*");
      }}
      function replyError(id, message, code) {{
        if (!frame || !frame.contentWindow || id === undefined || id === null) return;
        frame.contentWindow.postMessage({{
          jsonrpc: "2.0", id,
          error: {{ code: code || -32000, message: String(message || "Error desconocido") }}
        }}, "*");
      }}
      async function postJson(url, body) {{
        const resp = await fetch(url, {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "X-Centro-Token": HOST_TOKEN }},
          body: JSON.stringify(body || {{}})
        }});
        const data = await resp.json();
        if (!resp.ok) throw new Error(data && data.error ? data.error : ("HTTP " + resp.status));
        return data;
      }}

      window.addEventListener("message", async (event) => {{
        if (!frame || event.source !== frame.contentWindow) return;
        const msg = event.data;
        if (!msg || typeof msg !== "object" || msg.jsonrpc !== "2.0") return;
        const id = msg.id;
        const method = msg.method;
        const params = msg.params || {{}};

        if (method === "ui/initialize") {{
          reply(id, {{
            protocolVersion: params.protocolVersion || "2026-01-26",
            hostInfo: {{ name: "Centro Jefatura Standalone", version: "2.0.0" }},
            hostCapabilities: {{ openLinks: {{}}, serverTools: {{}} }},
            hostContext: {{
              theme: "light",
              displayMode: "fullscreen",
              availableDisplayModes: ["fullscreen"],
              platform: "desktop",
              locale: "es-CL"
            }}
          }});
          return;
        }}
        if (method === "ui/notifications/initialized" || method === "ui/notifications/size-changed") return;
        if (method === "tools/call") {{
          try {{
            const toolResult = await postJson("/api/tool", {{ name: params.name, arguments: params.arguments || {{}} }});
            reply(id, toolResult);
          }} catch (err) {{
            replyError(id, err instanceof Error ? err.message : String(err));
          }}
          return;
        }}
        if (method === "ui/open-link") {{
          const targetUrl = String(params.url || "");
          if (targetUrl.startsWith("file://")) {{
            try {{
              const res = await postJson("/api/open-file", {{ uri: targetUrl }});
              reply(id, {{ isError: !res.ok }});
            }} catch {{
              reply(id, {{ isError: true }});
            }}
          }} else if (/^https?:\\/\\//i.test(targetUrl)) {{
            window.open(targetUrl, "_blank", "noopener,noreferrer");
            reply(id, {{ isError: false }});
          }} else {{
            reply(id, {{ isError: true }});
          }}
          return;
        }}
        if (id !== undefined && id !== null) {{
          replyError(id, "Método no soportado en modo standalone: " + method, -32601);
        }}
      }});
    }})();
  </script>
</body>
</html>
"""


class JefaturaWebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, server_address: tuple[str, int], handler_cls: type[BaseHTTPRequestHandler], state: dict[str, Any]):
        self.app_state = state
        super().__init__(server_address, handler_cls)

    def server_bind(self) -> None:
        if os.name == "nt":
            import socket

            so_excl = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            if so_excl is not None:
                try:
                    self.socket.setsockopt(socket.SOL_SOCKET, so_excl, 1)
                except OSError:
                    pass
        super().server_bind()


class JefaturaRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        self.server.app_state["logger"].info("%s - %s", self.client_address[0], format % args)

    def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: Any) -> None:
        self._send_bytes(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        if length > 20 * 1024 * 1024:
            raise ValueError("Payload demasiado grande.")
        parsed = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Se esperaba un objeto JSON.")
        return parsed

    def _authorized(self) -> bool:
        expected = self.server.app_state["token"]
        got = self.headers.get("X-Centro-Token", "")
        return bool(got) and secrets.compare_digest(got, expected)

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/index.html"):
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", build_host_html(self.server.app_state["token"]).encode("utf-8"))
            return
        if path == "/app.html":
            p = PLUGIN_ROOT / "ui" / "app.html"
            if not p.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró ui/app.html"})
                return
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", p.read_bytes())
            return
        if path == "/favicon.ico":
            ico = PLUGIN_ROOT / "assets" / "colegio_santa_maria.ico"
            if ico.is_file():
                self._send_bytes(HTTPStatus.OK, "image/x-icon", ico.read_bytes())
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "image/x-icon", b"")
            return
        if path == "/favicon.svg":
            svg = PLUGIN_ROOT / "assets" / "logo.svg"
            if svg.is_file():
                self._send_bytes(HTTPStatus.OK, "image/svg+xml; charset=utf-8", svg.read_bytes())
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "image/svg+xml", b"")
            return
        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "app": APP_NAME,
                    "version": version.APP_VERSION,
                    "pid": self.server.app_state["pid"],
                    "port": self.server.app_state["port"],
                    "data_dir": str(DATA_DIR),
                },
            )
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if not self._authorized():
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Token inválido."})
            return
        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/tool":
            tool_name = body.get("name")
            arguments = body.get("arguments") or {}
            if not isinstance(tool_name, str) or tool_name not in TOOL_REGISTRY:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Tool desconocida: {tool_name}"})
                return
            if not isinstance(arguments, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "arguments debe ser un objeto."})
                return
            try:
                fn = TOOL_REGISTRY[tool_name]
                with self.server.app_state["tool_lock"]:
                    result = fn(**arguments)
                self._send_json(HTTPStatus.OK, _serialize_tool_result(result))
            except Exception as exc:
                self.server.app_state["logger"].exception("Error ejecutando tool %s", tool_name)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        if path == "/api/open-file":
            uri = str(body.get("uri") or "").strip()
            target = _file_uri_to_path(uri)
            if target is None or not target.exists():
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Archivo no encontrado."})
                return
            try:
                os.startfile(str(target))  # type: ignore[attr-defined]
                self._send_json(HTTPStatus.OK, {"ok": True, "path": str(target)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Endpoint no encontrado."})


def check_existing_instance(runtime_state_path: Path) -> int | None:
    if not runtime_state_path.is_file():
        return None
    try:
        state = json.loads(runtime_state_path.read_text(encoding="utf-8"))
        port = int(state.get("port", 0))
        if port <= 0:
            return None
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.2) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("app") == APP_NAME and data.get("ok"):
                    return port
    except Exception:
        return None
    return None


def bind_server(state: dict[str, Any], port_start: int, port_end: int) -> JefaturaWebServer:
    last_err: OSError | None = None
    for port in range(port_start, port_end + 1):
        try:
            srv = JefaturaWebServer(("127.0.0.1", port), JefaturaRequestHandler, state)
            state["port"] = srv.server_address[1]
            return srv
        except OSError as exc:
            last_err = exc
    raise RuntimeError(f"No hay puertos disponibles en {port_start}-{port_end}: {last_err}")


def main(argv: list[str] | None = None) -> int:
    args = _ARGS if argv is None else _parse_args(argv)
    runtime_state_path = DATA_DIR / "centro_jefatura_runtime.json"
    log_path = DATA_DIR / "centro_jefatura_web.log"
    logger = setup_logger(log_path)

    existing_port = check_existing_instance(runtime_state_path)
    if existing_port is not None:
        logger.info("Instancia previa detectada en puerto %s.", existing_port)
        return 0

    state = {
        "pid": os.getpid(),
        "port": 0,
        "token": secrets.token_urlsafe(24),
        "logger": logger,
        "tool_lock": threading.Lock(),
    }

    httpd = bind_server(state, args.port, args.port) if args.port > 0 else bind_server(state, args.port_start, args.port_end)
    _atomic_write_json(
        runtime_state_path,
        {
            "app": APP_NAME,
            "pid": state["pid"],
            "port": state["port"],
            "data_dir": str(DATA_DIR),
            "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
    )
    logger.info("Centro Jefatura web iniciado en http://127.0.0.1:%s (PID %s)", state["port"], state["pid"])

    def _stop(*_args: Any) -> None:
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    app_server._SHUTDOWN_CALLBACK = _stop

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _stop)
            except Exception:
                pass

    try:
        httpd.serve_forever(poll_interval=0.4)
    finally:
        httpd.server_close()
        if runtime_state_path.is_file():
            try:
                cur = json.loads(runtime_state_path.read_text(encoding="utf-8"))
                if cur.get("pid") == state["pid"]:
                    runtime_state_path.unlink()
            except Exception:
                pass
        logger.info("Centro Jefatura web detenido (PID %s).", state["pid"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
