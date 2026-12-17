"""MCP server + MCP App for Centro Jefatura · Colegio Santa María."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import unicodedata
from typing import Any

from fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app_paths
import jefatura_cdp_sync
import lirmi_exports
import updater
import version

PLUGIN_ROOT = str(app_paths.get_bundle_dir())
UI_HTML_PATH = os.path.join(PLUGIN_ROOT, "ui", "app.html")
GENERATOR_SCRIPT = os.path.join(PLUGIN_ROOT, "skills", "lirmi-jefatura-ppt", "scripts", "generar.cjs")
APP_URI = "ui://lirmi-jefatura-ppt/panel.html"

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument("--data-dir", default=str(app_paths.get_default_data_dir()))
args, _ = parser.parse_known_args()
DATA_DIR = args.data_dir
os.makedirs(DATA_DIR, exist_ok=True)

STATE_FILE = os.path.join(DATA_DIR, "current_report.json")
DETAILS_FILE = os.path.join(DATA_DIR, "current_details.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
DEFAULT_OUT_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Jefatura_Colegio_Santa_Maria")
DEFAULT_SYNC_FOLDER = os.path.join(os.path.expanduser("~"), "Downloads")

_SHUTDOWN_CALLBACK = None


def _schedule_shutdown() -> None:
    if callable(_SHUTDOWN_CALLBACK):
        t = threading.Timer(0.5, _SHUTDOWN_CALLBACK)
        t.daemon = True
        t.start()


mcp = FastMCP("lirmi-jefatura-ppt-centro")

REQUIRED_TOP_KEYS = {
    "course",
    "period",
    "cutoff",
    "classGrade",
    "classAttendance",
    "positive",
    "negative",
    "students",
}
REQUIRED_STUDENT_KEYS = {"name", "grade", "attendance"}


def _is_valid_str(v: Any) -> bool:
    return isinstance(v, str) and len(v.strip()) > 0 and len(v) < 140


def _is_valid_num(v: Any, min_val: float, max_val: float) -> bool:
    if v is None:
        return True
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return math.isfinite(v) and min_val <= float(v) <= max_val


def _is_valid_count(v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, bool) or not isinstance(v, int):
        return False
    return v >= 0


def validate_report(data: Any) -> dict[str, Any]:
    """Validate report payload matching scripts/generar.cjs schema."""
    if not isinstance(data, dict) or set(data.keys()) != REQUIRED_TOP_KEYS:
        raise ValueError(
            "El JSON debe tener exactamente las claves: course, period, cutoff, classGrade, classAttendance, positive, negative, students."
        )
    for key in ("course", "period", "cutoff"):
        if not _is_valid_str(data[key]):
            raise ValueError(f"El campo '{key}' debe ser un texto no vacío (< 140 caracteres).")
    if not _is_valid_num(data["classGrade"], 1, 7):
        raise ValueError("classGrade debe ser null o un número entre 1 y 7.")
    if not _is_valid_num(data["classAttendance"], 0, 100):
        raise ValueError("classAttendance debe ser null o un número entre 0 y 100.")
    for key in ("positive", "negative"):
        if not _is_valid_count(data[key]):
            raise ValueError(f"'{key}' debe ser null o un entero >= 0.")
    students = data["students"]
    if not isinstance(students, list):
        raise ValueError("'students' debe ser una lista.")
    for idx, st in enumerate(students, start=1):
        if not isinstance(st, dict) or set(st.keys()) != REQUIRED_STUDENT_KEYS:
            raise ValueError(f"Estudiante #{idx} debe tener exactamente: name, grade, attendance.")
        if not _is_valid_str(st["name"]):
            raise ValueError(f"Estudiante #{idx}: 'name' inválido.")
        if not _is_valid_num(st["grade"], 1, 7):
            raise ValueError(f"Estudiante #{idx}: 'grade' debe ser null o 1..7.")
        if not _is_valid_num(st["attendance"], 0, 100):
            raise ValueError(f"Estudiante #{idx}: 'attendance' debe ser null o 0..100.")
    return data


def _es_sort_key(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def compute_top(students: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """Compute top-10 ranking with shared ties matching generar.cjs."""
    valid = [s for s in students if s.get(key) is not None]
    valid.sort(key=lambda s: (-float(s[key]), _es_sort_key(s["name"])))
    out: list[dict[str, Any]] = []
    rank = 0
    prev_val: float | None = None
    for idx, row in enumerate(valid):
        val = float(row[key])
        if idx == 0 or val != prev_val:
            rank = idx + 1
            prev_val = val
        if rank <= 10:
            out.append({"rank": rank, "name": row["name"], "value": row[key]})
    return out


def compute_stats(report: dict[str, Any]) -> dict[str, Any]:
    students = report["students"]
    top_grade = compute_top(students, "grade")
    top_attendance = compute_top(students, "attendance")
    grade_pages = max(1, math.ceil(len(top_grade) / 8))
    att_pages = max(1, math.ceil(len(top_attendance) / 8))
    return {
        "total_students": len(students),
        "with_grade": sum(1 for s in students if s.get("grade") is not None),
        "with_attendance": sum(1 for s in students if s.get("attendance") is not None),
        "top_grade": top_grade,
        "top_attendance": top_attendance,
        "grade_ties_past_10": max(0, len(top_grade) - 10),
        "attendance_ties_past_10": max(0, len(top_attendance) - 10),
        "slides_count": 4 + grade_pages + att_pages,
    }


def _load_settings() -> dict[str, Any]:
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {"out_dir": DEFAULT_OUT_DIR, "sync_folder": DEFAULT_SYNC_FOLDER}


def _save_settings(out_dir: str | None = None, sync_folder: str | None = None) -> None:
    cur = _load_settings()
    if out_dir is not None and out_dir.strip():
        cur["out_dir"] = out_dir.strip()
    if sync_folder is not None and sync_folder.strip():
        cur["sync_folder"] = sync_folder.strip()
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)


def _load_state() -> dict[str, Any] | None:
    if not os.path.isfile(STATE_FILE):
        return None
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict) and "report" in raw:
            validate_report(raw["report"])
            return raw
    except Exception:
        return None
    return None


def _load_details() -> dict[str, Any] | None:
    if not os.path.isfile(DETAILS_FILE):
        return None
    try:
        with open(DETAILS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        return raw if isinstance(raw, dict) else None
    except Exception:
        return None


def _save_details(details: dict[str, Any] | None) -> None:
    if details is None:
        if os.path.isfile(DETAILS_FILE):
            os.remove(DETAILS_FILE)
        return
    with open(DETAILS_FILE, "w", encoding="utf-8") as f:
        json.dump(details, f, ensure_ascii=False, indent=2)


def _save_state(
    report: dict[str, Any],
    is_demo: bool = False,
    source_label: str = "Edición en panel",
    sync_meta: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
    preserve_details: bool = False,
) -> dict[str, Any]:
    validate_report(report)
    state: dict[str, Any] = {
        "updated_at": datetime.now().strftime("%d-%m-%Y %H:%M"),
        "is_demo": is_demo,
        "source_label": source_label,
        "report": report,
    }
    if sync_meta is not None:
        state["sync_meta"] = sync_meta
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    if not preserve_details:
        _save_details(details)
    return state


def _list_pptx_files(out_dir: str) -> list[dict[str, Any]]:
    if not out_dir or not os.path.isdir(out_dir):
        return []
    found: list[tuple[float, dict[str, Any]]] = []
    for root, dirs, files in os.walk(out_dir):
        rel = os.path.relpath(root, out_dir)
        if rel != "." and os.sep in rel:
            dirs[:] = []
            continue
        for fname in files:
            if fname.lower().endswith(".pptx"):
                fp = os.path.join(root, fname)
                mtime = os.path.getmtime(fp)
                rel_name = fname if rel == "." else os.path.join(rel, fname)
                found.append(
                    (
                        mtime,
                        {
                            "name": rel_name,
                            "filename": fname,
                            "path": fp,
                            "uri": "file:///" + fp.replace("\\", "/"),
                            "size_kb": round(os.path.getsize(fp) / 1024, 1),
                            "modified": datetime.fromtimestamp(mtime).strftime("%d-%m-%Y %H:%M"),
                            "audience": "Equipo Interno" if "interno" in fname.lower() else "Apoderados",
                        },
                    )
                )
    found.sort(key=lambda item: item[0], reverse=True)
    return [entry for _, entry in found[:20]]


def _demo_report() -> dict[str, Any]:
    return {
        "course": "6° básico A (Demo ficticio)",
        "period": "Segundo semestre 2026",
        "cutoff": datetime.now().strftime("%d-%m-%Y"),
        "classGrade": 5.9,
        "classAttendance": 93.4,
        "positive": 24,
        "negative": 6,
        "students": [
            {"name": "Estudiante Demo 01", "grade": 6.8, "attendance": 100},
            {"name": "Estudiante Demo 02", "grade": 6.7, "attendance": 98.5},
            {"name": "Estudiante Demo 03", "grade": 6.6, "attendance": 100},
            {"name": "Estudiante Demo 04", "grade": 6.5, "attendance": 96.2},
            {"name": "Estudiante Demo 05", "grade": 6.4, "attendance": 97.0},
            {"name": "Estudiante Demo 06", "grade": 6.4, "attendance": 95.1},
            {"name": "Estudiante Demo 07", "grade": 6.3, "attendance": 94.0},
            {"name": "Estudiante Demo 08", "grade": 6.2, "attendance": 99.0},
            {"name": "Estudiante Demo 09", "grade": 6.1, "attendance": 92.5},
            {"name": "Estudiante Demo 10", "grade": 6.0, "attendance": 95.1},
            {"name": "Estudiante Demo 11", "grade": 6.0, "attendance": 91.0},
            {"name": "Estudiante Demo 12", "grade": 5.7, "attendance": 89.4},
            {"name": "Estudiante Demo 13", "grade": None, "attendance": 0},
        ],
    }


def _dashboard_payload(out_dir: str = "") -> dict[str, Any]:
    settings = _load_settings()
    resolved_out = out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR)
    sync_folder = settings.get("sync_folder", DEFAULT_SYNC_FOLDER)
    state = _load_state()
    rb = updater._latest_rollback_backup(DATA_DIR)
    base = {
        "out_dir": resolved_out,
        "sync_folder": sync_folder,
        "courses_catalog": lirmi_exports.SANTA_MARIA_2026_COURSES,
        "existing_files": _list_pptx_files(resolved_out),
        "app_version": version.APP_VERSION,
        "github_repo": updater._resolve_repo(DATA_DIR),
        "self_update_supported": updater.can_self_update(),
        "has_rollback": bool(rb),
        "rollback_version": rb["version"] if rb else "",
        "last_update_status": updater.get_last_update_status(DATA_DIR),
    }
    if state is None:
        return {
            **base,
            "has_data": False,
            "is_demo": False,
            "updated_at": "Sin datos cargados",
            "source_label": "Esperando conciliación",
            "sync_meta": None,
            "report": None,
            "stats": None,
            "details": None,
        }
    report = state["report"]
    return {
        **base,
        "has_data": True,
        "is_demo": bool(state.get("is_demo", False)),
        "updated_at": state.get("updated_at", ""),
        "source_label": state.get("source_label", "Sesión local"),
        "sync_meta": state.get("sync_meta"),
        "report": report,
        "stats": compute_stats(report),
        "details": _load_details(),
    }


@mcp.resource(
    APP_URI,
    name="Centro Jefatura · Colegio Santa María",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def get_app_html() -> str:
    override = os.environ.get("JEFATURA_CSM_APP_HTML")
    path = override if (override and os.path.isfile(override)) else UI_HTML_PATH
    with open(path, encoding="utf-8") as f:
        return f.read()


@mcp.tool(
    name="open_jefatura_panel",
    title="Centro Jefatura CSM",
    description=(
        "Abre el panel Centro Jefatura del Colegio Santa María (estilo Centro Lirmi) para sincronizar "
        "o consultar notas, asistencia, anotaciones, atrasos, riesgo de repitencia y generar los PowerPoint de Equipo Interno y Apoderados."
    ),
    meta={
        "ui": {"resourceUri": APP_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "Centro Jefatura"},
                {"type": "global", "title": "Centro Jefatura"},
            ]
        },
    },
)
def open_jefatura_panel(out_dir: str = "") -> CallToolResult:
    if out_dir and out_dir.strip():
        _save_settings(out_dir=out_dir.strip())
    dash = _dashboard_payload(out_dir)
    if dash["has_data"]:
        rep = dash["report"]
        st = dash["stats"]
        summary = (
            f"Centro Jefatura CSM abierto: {rep['course']} ({rep['period']}, corte {rep['cutoff']}). "
            f"Promedio {rep['classGrade']}, asistencia {rep['classAttendance']}%, "
            f"{st['total_students']} estudiantes en nómina."
        )
    else:
        summary = (
            "Centro Jefatura CSM abierto sin nómina cargada aún. Puedes usar 'Abrir Chrome Lirmi' y 'Sincronizar rápido', "
            "cargar una carpeta de exportaciones o activar el ejemplo ficticio."
        )
    return CallToolResult(
        content=[TextContent(type="text", text=summary)],
        structuredContent={
            "ready": True,
            "has_data": dash["has_data"],
            "is_demo": dash["is_demo"],
            "updated_at": dash["updated_at"],
            "out_dir": dash["out_dir"],
        },
    )


@mcp.tool(name="get_jefatura_dashboard", title="Obtener estado de Centro Jefatura", meta={"ui": {"visibility": ["app"]}})
def get_jefatura_dashboard(out_dir: str = "") -> CallToolResult:
    if out_dir and out_dir.strip():
        _save_settings(out_dir=out_dir.strip())
    dash = _dashboard_payload(out_dir)
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=dash)


@mcp.tool(
    name="launch_lirmi_cdp",
    title="Abrir Chrome Lirmi (CDP)",
    description="Abre una ventana dedicada de Chrome/Edge con sesión persistente en reflexion.lirmi.com para sincronización rápida.",
    meta={"ui": {"visibility": ["model", "app"]}},
)
def launch_lirmi_cdp(cdp_url: str = "") -> CallToolResult:
    res = jefatura_cdp_sync.launch_lirmi_browser(DATA_DIR, cdp_url=cdp_url.strip() or None)
    return CallToolResult(
        content=[TextContent(type="text", text=res.get("message", ""))],
        structuredContent=res,
    )


@mcp.tool(
    name="sync_jefatura_fast_cdp",
    title="Sincronizar rápido Jefatura desde Lirmi (CDP)",
    description=(
        "Descarga en paralelo vía Chrome Lirmi (solo lectura) calificaciones, asistencia, registros/anotaciones, "
        "atrasos y riesgo de repitencia del curso seleccionado y actualiza Centro Jefatura."
    ),
    meta={"ui": {"visibility": ["model", "app"]}},
)
def sync_jefatura_fast_cdp(
    course: str = "6° Básico A",
    period: str = "Segundo semestre 2026",
    start_date: str = "",
    cutoff: str = "",
    cdp_url: str = "",
) -> CallToolResult:
    res = jefatura_cdp_sync.sync_jefatura_fast_cdp(
        DATA_DIR,
        course=course,
        period=period,
        start_date=start_date,
        cutoff=cutoff,
        cdp_url=cdp_url.strip() or None,
    )
    if res.get("status") != "OK":
        return CallToolResult(
            content=[TextContent(type="text", text=res.get("message", "No se pudo sincronizar."))],
            structuredContent={"sync_status": res.get("status"), "sync_message": res.get("message")},
        )

    report = validate_report(res["report"])
    details = res.get("details")
    sync_meta = {
        "sources_detected": res.get("sources_detected"),
        "warnings": res.get("warnings", []),
        "elapsed_s": res.get("elapsed_s"),
    }
    _save_state(
        report,
        is_demo=False,
        source_label=f"Lirmi CDP rápido ({res.get('elapsed_s', '?')}s)",
        sync_meta=sync_meta,
        details=details,
    )
    dash = _dashboard_payload()
    dash["sync_status"] = "OK"
    dash["sync_message"] = (
        f"Sincronizado en {res.get('elapsed_s', '?')}s: {report['course']} ({len(report['students'])} activos)."
    )
    st = dash["stats"]
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=f"Sincronizado rápido en {res.get('elapsed_s', '?')}s: {report['course']} ({st['total_students']} estudiantes activos).",
            )
        ],
        structuredContent=dash,
    )


@mcp.tool(
    name="sync_from_lirmi_exports",
    title="Sincronizar desde exportaciones oficiales de Lirmi",
    description=(
        "Lee localmente archivos .xls/.xlsx/.csv exportados desde Lirmi (Promedios, Asistencia, Anotaciones, Atrasos, Repitencia) "
        "en una carpeta privada, concilia los registros por estudiante activo y actualiza Centro Jefatura."
    ),
    meta={"ui": {"visibility": ["model", "app"]}},
)
def sync_from_lirmi_exports(
    folder_path: str,
    course: str = "",
    period: str = "",
    cutoff: str = "",
) -> CallToolResult:
    parsed = lirmi_exports.sync_from_folder(folder_path, course=course, period=period, cutoff=cutoff)
    report = validate_report(parsed["report"])
    _save_settings(sync_folder=parsed["sources_detected"]["folder"])
    sync_meta = {
        "sources_detected": parsed["sources_detected"],
        "warnings": parsed["warnings"],
    }
    _save_state(
        report,
        is_demo=False,
        source_label="Exportaciones oficiales Lirmi",
        sync_meta=sync_meta,
        details=parsed.get("details"),
    )
    dash = _dashboard_payload()
    st = dash["stats"]
    warn_txt = (" Avisos: " + " | ".join(parsed["warnings"])) if parsed["warnings"] else ""
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=(
                    f"Sincronizado desde exportaciones Lirmi: {report['course']} ({report['period']}), "
                    f"{st['total_students']} estudiantes activos.{warn_txt}"
                ),
            )
        ],
        structuredContent=dash,
    )


@mcp.tool(
    name="load_jefatura_json",
    title="Cargar JSON de jefatura en el panel",
    description="Valida y carga un archivo JSON o un objeto de curso conciliado en Centro Jefatura (solo almacenamiento local de sesión).",
    meta={"ui": {"visibility": ["model", "app"]}},
)
def load_jefatura_json(json_path: str = "", data: dict[str, Any] | None = None) -> CallToolResult:
    if data is not None:
        payload = validate_report(data)
        source_label = "Datos cargados desde Lirmi / sesión"
    elif json_path and json_path.strip():
        clean_path = json_path.strip()
        if not os.path.isfile(clean_path):
            raise FileNotFoundError(f"No se encontró el archivo JSON: {clean_path}")
        with open(clean_path, encoding="utf-8-sig") as f:
            payload = validate_report(json.load(f))
        source_label = os.path.basename(clean_path)
    else:
        raise ValueError("Debes indicar 'json_path' o entregar el objeto 'data'.")

    _save_state(payload, is_demo=False, source_label=source_label, details=None)
    dash = _dashboard_payload()
    st = dash["stats"]
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=(
                    f"Cargado en Centro Jefatura: {payload['course']} · {payload['period']} "
                    f"({st['total_students']} estudiantes, {st['slides_count']} diapositivas estimadas)."
                ),
            )
        ],
        structuredContent=dash,
    )


@mcp.tool(name="save_jefatura_draft", title="Guardar borrador de jefatura", meta={"ui": {"visibility": ["app"]}})
def save_jefatura_draft(report: dict[str, Any], out_dir: str = "") -> CallToolResult:
    validate_report(report)
    if out_dir and out_dir.strip():
        _save_settings(out_dir=out_dir.strip())
    _save_state(report, is_demo=False, source_label="Editado en panel", preserve_details=True)
    return CallToolResult(
        content=[TextContent(type="text", text="Cambios guardados.")],
        structuredContent=_dashboard_payload(out_dir),
    )


@mcp.tool(name="load_demo_sample", title="Cargar ejemplo ficticio", meta={"ui": {"visibility": ["app"]}})
def load_demo_sample() -> CallToolResult:
    _save_state(_demo_report(), is_demo=True, source_label="Ejemplo demostrativo ficticio", details=None)
    return CallToolResult(
        content=[TextContent(type="text", text="Ejemplo ficticio cargado.")],
        structuredContent=_dashboard_payload(),
    )


@mcp.tool(name="clear_jefatura_data", title="Limpiar datos temporales de jefatura", meta={"ui": {"visibility": ["app"]}})
def clear_jefatura_data() -> CallToolResult:
    if os.path.isfile(STATE_FILE):
        os.remove(STATE_FILE)
    if os.path.isfile(DETAILS_FILE):
        os.remove(DETAILS_FILE)
    return CallToolResult(
        content=[TextContent(type="text", text="Datos temporales eliminados.")],
        structuredContent=_dashboard_payload(),
    )


def _slugify_folder(text: str) -> str:
    clean = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    clean = re.sub(r"[^A-Za-z0-9_-]+", "_", clean).strip("_")
    return clean or "Informe"


@mcp.tool(
    name="generate_jefatura_ppts",
    title="Generar PPTX de Jefatura (Interno y Apoderados)",
    description="Ejecuta scripts/generar.cjs con los datos validados actuales y crea jefatura-interno.pptx y jefatura-apoderados.pptx en la carpeta destino.",
    meta={"ui": {"visibility": ["model", "app"]}},
)
def generate_jefatura_ppts(out_dir: str = "", create_subfolder: bool = True) -> CallToolResult:
    state = _load_state()
    if state is None:
        raise ValueError("No hay datos de curso cargados en Centro Jefatura.")
    report = validate_report(state["report"])
    settings = _load_settings()
    base_dir = os.path.abspath(out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR))
    _save_settings(out_dir=base_dir)

    target_dir = base_dir
    existing_pair = any(os.path.exists(os.path.join(base_dir, name)) for name in ("jefatura-interno.pptx", "jefatura-apoderados.pptx"))
    if create_subfolder or existing_pair:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = _slugify_folder(report["course"])[:32]
        target_dir = os.path.join(base_dir, f"{slug}_{stamp}")

    node_exe = app_paths.find_node()
    if not node_exe:
        raise RuntimeError("No se encontró Node.js para generar las presentaciones PPTX.")

    with tempfile.TemporaryDirectory(prefix="jefatura_csm_") as tmp_dir:
        tmp_json = os.path.join(tmp_dir, "entrada.json")
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
        proc = subprocess.run(
            [node_exe, GENERATOR_SCRIPT, tmp_json, target_dir],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Error ejecutando generar.cjs").strip()
            raise RuntimeError(err)

    generated = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    dash = _dashboard_payload(base_dir)
    dash["generated"] = [
        {
            "name": os.path.basename(p),
            "path": p,
            "uri": "file:///" + p.replace("\\", "/"),
            "size_kb": round(os.path.getsize(p) / 1024, 1) if os.path.isfile(p) else 0,
        }
        for p in generated
    ]
    dash["target_dir"] = target_dir
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text="Presentaciones generadas en:\n" + "\n".join(generated),
            )
        ],
        structuredContent=dash,
    )


@mcp.tool(name="check_app_updates", title="Buscar actualizaciones en GitHub Releases", meta={"ui": {"visibility": ["app"]}})
def check_app_updates() -> CallToolResult:
    res = updater.check_updates(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="apply_app_update", title="Descargar y aplicar actualización", meta={"ui": {"visibility": ["app"]}})
def apply_app_update() -> CallToolResult:
    res = updater.apply_update(DATA_DIR, shutdown_cb=_schedule_shutdown)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="rollback_app_update", title="Volver a la versión anterior", meta={"ui": {"visibility": ["app"]}})
def rollback_app_update() -> CallToolResult:
    res = updater.rollback_update(DATA_DIR, shutdown_cb=_schedule_shutdown)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


if __name__ == "__main__":
    mcp.run()
