"""MCP server + MCP App for Centro Jefatura · Colegio Santa María."""

from __future__ import annotations

import argparse
import copy
from datetime import datetime
import glob
import json
import math
import os
import re
import shutil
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
import history_db
import jefatura_cdp_sync
import lirmi_exports
import traspaso_docx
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


def _default_settings() -> dict[str, Any]:
    cur_year = datetime.now().year
    return {
        "out_dir": DEFAULT_OUT_DIR,
        "sync_folder": DEFAULT_SYNC_FOLDER,
        "school_name": "Colegio Santa María",
        "institution_id": 21069,
        "school_year": cur_year,
        "default_course": "",
        "s1_start": f"04-03-{cur_year}",
        "s1_end": f"03-07-{cur_year}",
        "s2_start": f"27-07-{cur_year}",
        "s2_end": f"18-12-{cur_year}",
        "inactivity_minutes": 0,
        "courses_catalog": lirmi_exports.DEFAULT_COURSES_CATALOG,
    }


def _backup_file() -> str:
    base = os.path.dirname(STATE_FILE) or DATA_DIR
    return os.path.join(base, "last_valid_backup.json")


def _load_settings() -> dict[str, Any]:
    defaults = _default_settings()
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    merged = {**defaults, **data}
                    if not isinstance(merged.get("courses_catalog"), list) or not merged["courses_catalog"]:
                        merged["courses_catalog"] = defaults["courses_catalog"]
                    return merged
        except Exception:
            pass
    return defaults


def _save_settings(**updates: Any) -> dict[str, Any]:
    cur = _load_settings()
    for k, v in updates.items():
        if v is None:
            continue
        if isinstance(v, str):
            if v.strip() or k in ("default_course",):
                cur[k] = v.strip()
        else:
            cur[k] = v
    os.makedirs(os.path.dirname(SETTINGS_FILE) or DATA_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)
    return cur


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


def _compute_report_diffs(official: dict[str, Any] | None, current: dict[str, Any]) -> tuple[list[str], bool]:
    if not isinstance(official, dict):
        return [], False
    diffs: list[str] = []
    for key, label in (
        ("course", "Curso"),
        ("period", "Período"),
        ("cutoff", "Corte"),
        ("classGrade", "Promedio curso"),
        ("classAttendance", "Asistencia curso"),
        ("positive", "Anot. positivas"),
        ("negative", "Anot. negativas"),
    ):
        if official.get(key) != current.get(key):
            diffs.append(f"{label}: {official.get(key)} → {current.get(key)}")

    orig_students = official.get("students") or []
    cur_students = current.get("students") or []
    orig_names = [s.get("name", "") for s in orig_students]
    cur_names = [s.get("name", "") for s in cur_students]
    roster_changed = orig_names != cur_names
    if roster_changed:
        added = set(cur_names) - set(orig_names)
        removed = set(orig_names) - set(cur_names)
        if added:
            diffs.append(f"Agregado(s) en nómina: {len(added)}")
        if removed:
            diffs.append(f"Quitado(s) de nómina: {len(removed)}")
        if not added and not removed:
            diffs.append("Orden o nombres de nómina modificados")

    orig_map = {s.get("name", ""): s for s in orig_students}
    st_changes = 0
    for s in cur_students:
        o = orig_map.get(s.get("name", ""))
        if o and (o.get("grade") != s.get("grade") or o.get("attendance") != s.get("attendance")):
            st_changes += 1
    if st_changes:
        diffs.append(f"{st_changes} estudiante(s) con nota o asistencia editada")
    return diffs, roster_changed


def _backup_current_state() -> None:
    cur = _load_state()
    if cur is None or cur.get("is_demo"):
        return
    bak = {
        "backed_up_at": datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
        "state": cur,
        "details": _load_details(),
    }
    os.makedirs(os.path.dirname(_backup_file()) or DATA_DIR, exist_ok=True)
    with open(_backup_file(), "w", encoding="utf-8") as f:
        json.dump(bak, f, ensure_ascii=False, indent=2)


def _has_backup() -> dict[str, Any] | None:
    bp = _backup_file()
    if not os.path.isfile(bp):
        return None
    try:
        with open(bp, encoding="utf-8") as f:
            raw = json.load(f)
        st = raw.get("state") or {}
        rep = st.get("report") or {}
        return {
            "backed_up_at": raw.get("backed_up_at", ""),
            "course": rep.get("course", ""),
            "period": rep.get("period", ""),
            "cutoff": rep.get("cutoff", ""),
        }
    except Exception:
        return None


def _save_state(
    report: dict[str, Any],
    is_demo: bool = False,
    source_label: str = "Edición en panel",
    sync_meta: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
    preserve_details: bool = False,
    official_report: dict[str, Any] | None = None,
    official_source_label: str | None = None,
    official_updated_at: str | None = None,
    has_manual_edits: bool = False,
    draft_diffs: list[str] | None = None,
    details_stale: bool = False,
    snapshot_id: int | None = None,
) -> dict[str, Any]:
    validate_report(report)
    now_str = datetime.now().strftime("%d-%m-%Y %H:%M")
    off_rep = copy.deepcopy(official_report if official_report is not None else report)
    state: dict[str, Any] = {
        "updated_at": now_str,
        "is_demo": is_demo,
        "source_label": source_label,
        "official_source_label": official_source_label or source_label,
        "official_updated_at": official_updated_at or now_str,
        "has_manual_edits": has_manual_edits,
        "draft_diffs": draft_diffs or [],
        "details_stale": details_stale,
        "official_report": off_rep,
        "report": report,
    }
    if snapshot_id is not None:
        state["snapshot_id"] = int(snapshot_id)
    if sync_meta is not None:
        state["sync_meta"] = sync_meta
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    if not preserve_details:
        _save_details(details)
    return state


def _ingest_current_to_history(
    *,
    report: dict[str, Any],
    details: dict[str, Any] | None,
    sync_meta: dict[str, Any] | None,
    source_label: str,
) -> dict[str, Any]:
    settings = _load_settings()
    yr = history_db._extract_year(report.get("period", ""), settings.get("school_year"))
    res = history_db.ingest_snapshot(
        DATA_DIR,
        school_name=str(settings.get("school_name") or "Colegio Santa María"),
        institution_id=settings.get("institution_id"),
        school_year=yr,
        report=report,
        details=details,
        sync_meta=sync_meta,
        source_label=source_label,
    )
    # Persist resolved snapshot_id in STATE_FILE
    cur = _load_state()
    if cur is not None:
        cur["snapshot_id"] = int(res["snapshot_id"])
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=2)
    return res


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
            low_f = fname.lower()
            if low_f.endswith((".pptx", ".docx")):
                fp = os.path.join(root, fname)
                mtime = os.path.getmtime(fp)
                rel_name = fname if rel == "." else os.path.join(rel, fname)
                if low_f.endswith(".docx"):
                    audience = "Traspaso de Curso (Word)"
                elif "anonim" in low_f:
                    audience = "Resumen Anónimo"
                elif "interno" in low_f:
                    audience = "Equipo Interno"
                else:
                    audience = "Apoderados"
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
                            "audience": audience,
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


def _build_export_readiness(state: dict[str, Any], details: dict[str, Any] | None) -> dict[str, Any]:
    report = state["report"]
    sync_meta = state.get("sync_meta") or {}
    reconcil = (details or {}).get("reconciliation") or {}
    blocking: list[str] = []
    critical: list[str] = []
    unoverridable_critical = False
    warnings: list[str] = []

    if not report.get("students"):
        blocking.append("La nómina no tiene estudiantes registrados.")
    if reconcil.get("course_verified") is False:
        critical.append("El curso de la planilla de calificaciones no coincide con el curso seleccionado.")
        unoverridable_critical = True
    if reconcil.get("period_verified") is False:
        critical.append("Las columnas de notas (X1/X2/XF) no coinciden con el período seleccionado.")
        unoverridable_critical = True
    if state.get("details_stale"):
        warnings.append("Se modificó la nómina manualmente respecto al corte conciliado de Lirmi.")
    if state.get("has_manual_edits"):
        warnings.append("Incluye ajustes manuales respecto al corte oficial original.")
    if sync_meta.get("is_partial"):
        warnings.append("El corte actual proviene de una sincronización parcial con fuentes pendientes.")
    for w in (sync_meta.get("warnings") or []):
        if w not in warnings:
            warnings.append(w)

    return {
        "can_export_clean": not blocking and not critical and not warnings,
        "has_blocking": bool(blocking),
        "has_critical": bool(critical),
        "unoverridable_critical": unoverridable_critical,
        "blocking": blocking,
        "critical": critical,
        "warnings": warnings,
        "draft_diffs": list(state.get("draft_diffs") or []),
        "is_partial": bool(sync_meta.get("is_partial")),
        "details_stale": bool(state.get("details_stale")),
    }


def _dashboard_payload(out_dir: str = "") -> dict[str, Any]:
    settings = _load_settings()
    resolved_out = out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR)
    sync_folder = settings.get("sync_folder", DEFAULT_SYNC_FOLDER)
    state = _load_state()
    details = _load_details()
    history_db.ensure_initialized(
        DATA_DIR,
        existing_state=state,
        existing_details=details,
        school_config=settings,
    )
    snapshots = history_db.list_snapshots(DATA_DIR)
    report_versions = history_db.list_report_versions(DATA_DIR)
    db_backups = history_db.list_backups(DATA_DIR)
    course_hint = (state.get("report") or {}).get("course", "") if (state and not state.get("is_demo")) else ""
    active_jefatura = history_db.get_mi_jefatura_hoy(DATA_DIR, course_name=course_hint)

    rb = updater._latest_rollback_backup(DATA_DIR)
    backup_info = _has_backup()
    sync_dir = os.path.join(DATA_DIR, "cdp_latest_exports")
    downloads_count = len(glob.glob(os.path.join(sync_dir, "*.xlsx"))) if os.path.isdir(sync_dir) else 0
    base = {
        "out_dir": resolved_out,
        "sync_folder": sync_folder,
        "school_config": {
            "school_name": settings.get("school_name", "Colegio Santa María"),
            "institution_id": settings.get("institution_id"),
            "school_year": int(settings.get("school_year") or datetime.now().year),
            "default_course": settings.get("default_course", ""),
            "s1_start": settings.get("s1_start", f"04-03-{datetime.now().year}"),
            "s1_end": settings.get("s1_end", f"03-07-{datetime.now().year}"),
            "s2_start": settings.get("s2_start", f"27-07-{datetime.now().year}"),
            "s2_end": settings.get("s2_end", f"18-12-{datetime.now().year}"),
            "inactivity_minutes": int(settings.get("inactivity_minutes") or 0),
        },
        "courses_catalog": settings.get("courses_catalog") or lirmi_exports.DEFAULT_COURSES_CATALOG,
        "existing_files": _list_pptx_files(resolved_out),
        "has_backup": bool(backup_info),
        "backup_info": backup_info,
        "downloads_count": downloads_count,
        "history_snapshots": snapshots,
        "report_versions": report_versions,
        "db_backups": db_backups,
        "active_jefatura": active_jefatura,
        "pedagogical": history_db.get_pedagogical_analytics(
            DATA_DIR,
            snapshot_id=state.get("snapshot_id") if (state and not state.get("is_demo")) else None,
            course_name=course_hint,
        ),
        "attendance_simulation": history_db.simulate_attendance_projection(
            DATA_DIR,
            snapshot_id=state.get("snapshot_id") if (state and not state.get("is_demo")) else None,
            course_name=course_hint,
            s2_end=str(settings.get("s2_end") or f"18-12-{int(settings.get('school_year') or datetime.now().year)}"),
        ),
        "storage_summary": history_db.get_storage_summary(DATA_DIR, out_dir=resolved_out),
        "current_snapshot_id": state.get("snapshot_id") if state else None,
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
            "official_source_label": "",
            "official_updated_at": "",
            "has_manual_edits": False,
            "draft_diffs": [],
            "details_stale": False,
            "sync_meta": None,
            "export_readiness": None,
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
        "official_source_label": state.get("official_source_label", state.get("source_label", "")),
        "official_updated_at": state.get("official_updated_at", state.get("updated_at", "")),
        "has_manual_edits": bool(state.get("has_manual_edits", False)),
        "draft_diffs": list(state.get("draft_diffs") or []),
        "details_stale": bool(state.get("details_stale", False)),
        "sync_meta": state.get("sync_meta"),
        "export_readiness": _build_export_readiness(state, details),
        "report": report,
        "stats": compute_stats(report),
        "details": details,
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
    name="save_school_config",
    title="Guardar configuración institucional y calendario",
    meta={"ui": {"visibility": ["app"]}},
)
def save_school_config(
    school_name: str = "",
    school_year: int | None = None,
    institution_id: int | None = None,
    default_course: str | None = None,
    s1_start: str = "",
    s1_end: str = "",
    s2_start: str = "",
    s2_end: str = "",
    inactivity_minutes: int | None = None,
    courses_catalog: list[dict[str, Any]] | None = None,
) -> CallToolResult:
    cur = _load_settings()
    yr = int(school_year) if (school_year and 2020 <= int(school_year) <= 2100) else int(cur.get("school_year") or datetime.now().year)
    s1s = s1_start.strip() or f"04-03-{yr}"
    s1e = s1_end.strip() or f"03-07-{yr}"
    s2s = s2_start.strip() or f"27-07-{yr}"
    s2e = s2_end.strip() or str(cur.get("s2_end") or f"18-12-{yr}")
    dt_s1s = jefatura_cdp_sync._parse_date_dmy_or_iso(s1s)
    dt_s1e = jefatura_cdp_sync._parse_date_dmy_or_iso(s1e)
    dt_s2s = jefatura_cdp_sync._parse_date_dmy_or_iso(s2s)
    dt_s2e = jefatura_cdp_sync._parse_date_dmy_or_iso(s2e)
    if not (dt_s1s and dt_s1e and dt_s2s and dt_s2e):
        raise ValueError("Formato de fecha inválido en calendario escolar (usa DD-MM-AAAA).")
    if dt_s1s > dt_s1e:
        raise ValueError("El inicio del 1° semestre debe ser anterior o igual al término del 1° semestre.")
    if dt_s1e >= dt_s2s:
        raise ValueError("El inicio del 2° semestre debe ser posterior al cierre del 1° semestre.")
    if dt_s2s > dt_s2e:
        raise ValueError("El cierre del 2° semestre / año debe ser posterior o igual al inicio del 2° semestre.")

    updates: dict[str, Any] = {
        "school_year": yr,
        "s1_start": dt_s1s.strftime("%d-%m-%Y"),
        "s1_end": dt_s1e.strftime("%d-%m-%Y"),
        "s2_start": dt_s2s.strftime("%d-%m-%Y"),
        "s2_end": dt_s2e.strftime("%d-%m-%Y"),
    }
    if school_name.strip():
        updates["school_name"] = school_name.strip()[:120]
    if institution_id is not None and int(institution_id) > 0:
        updates["institution_id"] = int(institution_id)
    if default_course is not None:
        updates["default_course"] = default_course.strip()[:120]
    if inactivity_minutes is not None:
        updates["inactivity_minutes"] = max(0, min(120, int(inactivity_minutes)))
    if courses_catalog is not None and len(courses_catalog) > 0:
        clean_cat: list[dict[str, Any]] = []
        for item in courses_catalog:
            cname = str(item.get("name") or "").strip()
            cid = item.get("grupo_id") if "grupo_id" in item else item.get("id")
            if cname and cid:
                clean_cat.append({"name": cname, "short": str(item.get("short") or cname), "grupo_id": int(cid)})
        if clean_cat:
            updates["courses_catalog"] = clean_cat

    _save_settings(**updates)
    return CallToolResult(
        content=[TextContent(type="text", text="Configuración institucional guardada.")],
        structuredContent=_dashboard_payload(),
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
    course: str = "",
    period: str = "",
    start_date: str = "",
    cutoff: str = "",
    cdp_url: str = "",
    only_sources: list[str] | None = None,
) -> CallToolResult:
    settings = _load_settings()
    req_course = course.strip() or str(settings.get("default_course") or "").strip()
    cur_yr = int(settings.get("school_year") or datetime.now().year)
    req_period = period.strip() or f"Segundo semestre {cur_yr}"

    res = jefatura_cdp_sync.sync_jefatura_fast_cdp(
        DATA_DIR,
        course=req_course,
        period=req_period,
        start_date=start_date,
        cutoff=cutoff,
        cdp_url=cdp_url.strip() or None,
        courses_catalog=settings.get("courses_catalog"),
        configured_institution_id=settings.get("institution_id"),
        s1_start_default=settings.get("s1_start", ""),
        s1_end_default=settings.get("s1_end", ""),
        s2_start_default=settings.get("s2_start", ""),
        only_sources=only_sources,
    )
    if res.get("status") != "OK":
        return CallToolResult(
            content=[TextContent(type="text", text=res.get("message", "No se pudo sincronizar."))],
            structuredContent={
                "sync_status": res.get("status"),
                "sync_message": res.get("message"),
                "source_statuses": res.get("source_statuses"),
                "cursos_detected": res.get("cursos_detected"),
            },
        )

    cfg_updates: dict[str, Any] = {"default_course": res["course"]}
    if res.get("institucion_id"):
        cfg_updates["institution_id"] = int(res["institucion_id"])
    detected = res.get("cursos_detected") or []
    if detected:
        cfg_updates["courses_catalog"] = [
            {"name": c["name"], "short": c["name"], "grupo_id": int(c["id"])} for c in detected if c.get("name") and c.get("id")
        ]
    _save_settings(**cfg_updates)

    _backup_current_state()
    report = validate_report(res["report"])
    details = res.get("details")
    sync_meta = {
        "sources_detected": res.get("sources_detected"),
        "source_statuses": res.get("source_statuses"),
        "failed_sources": res.get("failed_sources", []),
        "is_partial": bool(res.get("is_partial")),
        "start_iso": res.get("start_iso"),
        "end_iso": res.get("end_iso"),
        "warnings": res.get("warnings", []),
        "elapsed_s": res.get("elapsed_s"),
    }
    label = (
        f"Lirmi CDP parcial ({res.get('elapsed_s', '?')}s)"
        if res.get("is_partial")
        else f"Lirmi CDP rápido ({res.get('elapsed_s', '?')}s)"
    )
    _save_state(
        report,
        is_demo=False,
        source_label=label,
        sync_meta=sync_meta,
        details=details,
    )
    hist_res = _ingest_current_to_history(
        report=report,
        details=details,
        sync_meta=sync_meta,
        source_label=label,
    )
    dash = _dashboard_payload()
    dash["sync_status"] = "OK"
    dup_note = " (corte idéntico ya guardado)" if hist_res.get("deduplicated") else ""
    dash["sync_message"] = (
        f"Sincronizado{' parcialmente' if res.get('is_partial') else ''} en {res.get('elapsed_s', '?')}s: {report['course']} ({len(report['students'])} activos){dup_note}."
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
    _backup_current_state()
    _save_settings(sync_folder=parsed["sources_detected"]["folder"])
    sync_meta = {
        "sources_detected": parsed["sources_detected"],
        "is_partial": bool(parsed["warnings"]),
        "warnings": parsed["warnings"],
    }
    _save_state(
        report,
        is_demo=False,
        source_label="Exportaciones oficiales Lirmi",
        sync_meta=sync_meta,
        details=parsed.get("details"),
    )
    _ingest_current_to_history(
        report=report,
        details=parsed.get("details"),
        sync_meta=sync_meta,
        source_label="Exportaciones oficiales Lirmi",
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

    _backup_current_state()
    _save_state(payload, is_demo=False, source_label=source_label, details=None)
    _ingest_current_to_history(
        report=payload,
        details=None,
        sync_meta=None,
        source_label=source_label,
    )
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

    prev = _load_state()
    prev_sync_meta = prev.get("sync_meta") if prev else None
    official_rep = (prev.get("official_report") or prev.get("report")) if (prev and not prev.get("is_demo")) else None
    official_label = (prev.get("official_source_label") or prev.get("source_label")) if prev else "Edición en panel"
    official_updated = (prev.get("official_updated_at") or prev.get("updated_at")) if prev else None

    diffs, roster_changed = _compute_report_diffs(official_rep, report)
    details = _load_details()
    details_stale = False
    if details is not None:
        if roster_changed or (prev and prev.get("details_stale")):
            details_stale = True
            details["details_stale"] = True
            details["stale_reason"] = (
                "La nómina fue editada manualmente respecto al corte conciliado de Lirmi; las fichas individuales deben re-sincronizarse."
            )
            _save_details(details)

    if official_rep is not None:
        label = f"{official_label} (borrador editado)" if diffs else official_label
    else:
        label = "Editado en panel"

    _save_state(
        report,
        is_demo=bool(prev.get("is_demo", False)) if prev else False,
        source_label=label,
        sync_meta=prev_sync_meta,
        preserve_details=True,
        official_report=official_rep,
        official_source_label=official_label,
        official_updated_at=official_updated,
        has_manual_edits=bool(diffs),
        draft_diffs=diffs,
        details_stale=details_stale,
        snapshot_id=prev.get("snapshot_id") if prev else None,
    )
    return CallToolResult(
        content=[TextContent(type="text", text="Cambios guardados conservando el corte oficial y advertencias.")],
        structuredContent=_dashboard_payload(out_dir),
    )


@mcp.tool(name="restore_official_report", title="Restaurar corte oficial original", meta={"ui": {"visibility": ["app"]}})
def restore_official_report() -> CallToolResult:
    prev = _load_state()
    if prev is None:
        raise ValueError("No hay datos cargados para restaurar.")
    official_rep = prev.get("official_report") or prev.get("report")
    official_label = prev.get("official_source_label") or prev.get("source_label") or "Corte oficial"
    official_updated = prev.get("official_updated_at") or prev.get("updated_at")
    details = _load_details()
    if details is not None and details.get("details_stale"):
        details["details_stale"] = False
        details.pop("stale_reason", None)
        _save_details(details)
    _save_state(
        official_rep,
        is_demo=bool(prev.get("is_demo", False)),
        source_label=official_label,
        sync_meta=prev.get("sync_meta"),
        preserve_details=True,
        official_report=official_rep,
        official_source_label=official_label,
        official_updated_at=official_updated,
        has_manual_edits=False,
        draft_diffs=[],
        details_stale=False,
        snapshot_id=prev.get("snapshot_id"),
    )
    return CallToolResult(
        content=[TextContent(type="text", text="Se restauraron los datos oficiales originales del corte.")],
        structuredContent=_dashboard_payload(),
    )


@mcp.tool(name="restore_last_valid_snapshot", title="Restaurar último corte respaldado", meta={"ui": {"visibility": ["app"]}})
def restore_last_valid_snapshot() -> CallToolResult:
    bp = _backup_file()
    if not os.path.isfile(bp):
        raise FileNotFoundError("No existe un respaldo de corte anterior disponible.")
    with open(bp, encoding="utf-8") as f:
        raw = json.load(f)
    st = raw.get("state")
    if not isinstance(st, dict) or "report" not in st:
        raise ValueError("El archivo de respaldo está dañado.")
    validate_report(st["report"])
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    _save_details(raw.get("details"))
    return CallToolResult(
        content=[TextContent(type="text", text="Se restauró el corte anterior respaldado.")],
        structuredContent=_dashboard_payload(),
    )


@mcp.tool(name="load_demo_sample", title="Cargar ejemplo ficticio", meta={"ui": {"visibility": ["app"]}})
def load_demo_sample() -> CallToolResult:
    _save_state(_demo_report(), is_demo=True, source_label="Ejemplo demostrativo ficticio", details=None)
    return CallToolResult(
        content=[TextContent(type="text", text="Ejemplo ficticio cargado.")],
        structuredContent=_dashboard_payload(),
    )


@mcp.tool(name="clear_jefatura_data", title="Limpiar datos temporales de jefatura", meta={"ui": {"visibility": ["app"]}})
def clear_jefatura_data(scope: str = "session") -> CallToolResult:
    clean_scope = (scope or "session").strip().lower()
    msg = "Datos temporales de sesión eliminados."
    if clean_scope == "draft_only":
        return restore_official_report()
    if clean_scope in ("session", "all"):
        if os.path.isfile(STATE_FILE):
            os.remove(STATE_FILE)
        if os.path.isfile(DETAILS_FILE):
            os.remove(DETAILS_FILE)
    if clean_scope in ("downloads", "all"):
        sync_dir = os.path.join(DATA_DIR, "cdp_latest_exports")
        if os.path.isdir(sync_dir):
            for fp in glob.glob(os.path.join(sync_dir, "*.xlsx")):
                os.remove(fp)
        msg = "Descargas temporales eliminadas." if clean_scope == "downloads" else "Sesión y descargas temporales eliminadas."
    if clean_scope in ("backup", "all"):
        bp = _backup_file()
        if os.path.isfile(bp):
            os.remove(bp)
        if clean_scope == "backup":
            msg = "Respaldo de corte anterior eliminado."
    return CallToolResult(
        content=[TextContent(type="text", text=msg)],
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
def generate_jefatura_ppts(out_dir: str = "", create_subfolder: bool = True, allow_critical: bool = False, anonymous: bool = False) -> CallToolResult:
    state = _load_state()
    if state is None:
        raise ValueError("No hay datos de curso cargados en Centro Jefatura.")
    report = validate_report(state["report"])
    details = _load_details()
    readiness = _build_export_readiness(state, details)
    if readiness["has_blocking"]:
        raise ValueError("No se puede exportar PPTX: " + " | ".join(readiness["blocking"]))
    if readiness.get("unoverridable_critical"):
        raise ValueError("Exportación bloqueada por discrepancia crítica de curso, año o período: " + " | ".join(readiness["critical"]))
    if readiness["has_critical"] and not allow_critical:
        raise ValueError("Exportación bloqueada por discrepancia crítica: " + " | ".join(readiness["critical"]))

    settings = _load_settings()
    base_dir = os.path.abspath(out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR))
    _save_settings(out_dir=base_dir)

    target_dir = base_dir
    out_names = ("jefatura-anonima.pptx",) if anonymous else ("jefatura-interno.pptx", "jefatura-apoderados.pptx")
    existing_pair = any(os.path.exists(os.path.join(base_dir, name)) for name in out_names)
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
        cmd = [node_exe, GENERATOR_SCRIPT, tmp_json, target_dir]
        if anonymous:
            cmd.append("--anonymous")
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Error ejecutando generar.cjs").strip()
            raise RuntimeError(err)

    generated = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    gen_files_meta = [
        {
            "name": os.path.basename(p),
            "path": p,
            "uri": "file:///" + p.replace("\\", "/"),
            "size_kb": round(os.path.getsize(p) / 1024, 1) if os.path.isfile(p) else 0,
        }
        for p in generated
    ]
    if not state.get("is_demo"):
        history_db.log_report_version(
            DATA_DIR,
            snapshot_id=state.get("snapshot_id"),
            target_dir=target_dir,
            course=report["course"],
            period=report["period"],
            cutoff=report["cutoff"],
            had_manual_edits=bool(state.get("has_manual_edits")),
            draft_diffs=list(state.get("draft_diffs") or []),
            files=[{"name": f["name"], "path": f["path"]} for f in gen_files_meta],
        )

    dash = _dashboard_payload(base_dir)
    dash["generated"] = gen_files_meta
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


@mcp.tool(name="generate_traspaso_docx", title="Generar Traspaso de Curso institucional (.docx)", meta={"ui": {"visibility": ["app"]}})
def generate_traspaso_docx(
    out_dir: str = "",
    template_path: str = "",
    teacher_name: str = "",
    create_subfolder: bool = True,
    allow_critical: bool = False,
) -> CallToolResult:
    state = _load_state()
    if state is None:
        raise ValueError("No hay datos de curso cargados en Centro Jefatura.")
    report = validate_report(state["report"])
    details = _load_details()
    readiness = _build_export_readiness(state, details)
    if readiness["has_blocking"]:
        raise ValueError("No se puede generar Traspaso (.docx): " + " | ".join(readiness["blocking"]))
    if readiness.get("unoverridable_critical"):
        raise ValueError("Exportación bloqueada por discrepancia crítica de curso, año o período: " + " | ".join(readiness["critical"]))
    if readiness["has_critical"] and not allow_critical:
        raise ValueError("Exportación bloqueada por discrepancia crítica: " + " | ".join(readiness["critical"]))

    settings = _load_settings()
    base_dir = os.path.abspath(out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR))
    _save_settings(out_dir=base_dir)

    recogs = history_db.list_recognitions(DATA_DIR, course_name=report["course"])
    goals = history_db.list_course_goals(DATA_DIR, course_name=report["course"])

    res_doc = traspaso_docx.generate_traspaso_docx(
        report=report,
        details=details,
        out_dir=base_dir,
        template_path=template_path,
        teacher_name=teacher_name,
        school_year=int(settings.get("school_year") or datetime.now().year),
        confirmed_recognitions=[r for r in recogs if r.get("status") == "confirmed"],
        course_goals=goals,
        data_dir=DATA_DIR,
        create_subfolder=create_subfolder,
    )

    gen_meta = [
        {
            "name": res_doc["filename"],
            "path": res_doc["output_path"],
            "uri": res_doc["uri"],
            "size_kb": res_doc["size_kb"],
        }
    ]
    if not state.get("is_demo"):
        history_db.log_report_version(
            DATA_DIR,
            snapshot_id=state.get("snapshot_id"),
            target_dir=res_doc["target_dir"],
            course=report["course"],
            period=report["period"],
            cutoff=report["cutoff"],
            had_manual_edits=bool(state.get("has_manual_edits")),
            draft_diffs=list(state.get("draft_diffs") or []),
            files=[{"name": res_doc["filename"], "path": res_doc["output_path"]}],
        )

    dash = _dashboard_payload(base_dir)
    dash["traspaso_result"] = res_doc
    dash["generated"] = gen_meta
    dash["target_dir"] = res_doc["target_dir"]
    return CallToolResult(
        content=[TextContent(type="text", text=f"Traspaso generado en: {res_doc['output_path']}")],
        structuredContent=dash,
    )


@mcp.tool(name="load_history_snapshot", title="Cargar corte histórico guardado", meta={"ui": {"visibility": ["app"]}})
def load_history_snapshot(snapshot_id: int) -> CallToolResult:
    bundle = history_db.get_snapshot_bundle(DATA_DIR, snapshot_id)
    if not bundle:
        raise ValueError(f"No se encontró el corte #{snapshot_id} en el historial.")
    _backup_current_state()
    _save_state(
        bundle["report"],
        is_demo=False,
        source_label=f"Historial · {bundle['source_label']}",
        sync_meta=bundle.get("sync_meta"),
        details=bundle.get("details"),
        official_source_label=bundle["source_label"],
        official_updated_at=bundle["extracted_at"],
        snapshot_id=bundle["snapshot_id"],
    )
    return CallToolResult(
        content=[TextContent(type="text", text=f"Corte histórico #{snapshot_id} cargado.")],
        structuredContent=_dashboard_payload(),
    )


@mcp.tool(name="compare_history_snapshots", title="Comparar dos cortes del historial", meta={"ui": {"visibility": ["app"]}})
def compare_history_snapshots(snapshot_a_id: int, snapshot_b_id: int) -> CallToolResult:
    comp = history_db.compare_snapshots(DATA_DIR, snapshot_a_id, snapshot_b_id)
    return CallToolResult(
        content=[TextContent(type="text", text="Comparación completada." if comp.get("compatible") else comp.get("reason", ""))],
        structuredContent=comp,
    )


@mcp.tool(name="mark_meeting_reference", title="Marcar corte como referencia para reunión", meta={"ui": {"visibility": ["app"]}})
def mark_meeting_reference(snapshot_id: int, is_ref: bool = True, label: str = "") -> CallToolResult:
    res = history_db.mark_meeting_reference(DATA_DIR, snapshot_id, is_ref=is_ref, label=label)
    dash = _dashboard_payload()
    dash["meeting_ref_result"] = res
    return CallToolResult(
        content=[TextContent(type="text", text=f"Corte #{snapshot_id} actualizado.")],
        structuredContent=dash,
    )


@mcp.tool(name="get_student_dossier", title="Obtener ficha integral histórica del estudiante", meta={"ui": {"visibility": ["app"]}})
def get_student_dossier(
    student_key: str = "",
    student_name: str = "",
    course_name: str = "",
    school_year: int | None = None,
    include_cross_year: bool = False,
) -> CallToolResult:
    dossier = history_db.get_student_dossier(
        DATA_DIR,
        student_key=student_key,
        student_name=student_name,
        course_name=course_name,
        school_year=school_year,
        include_cross_year=include_cross_year,
    )
    if not dossier:
        return CallToolResult(
            content=[TextContent(type="text", text="Sin ficha histórica para ese estudiante.")],
            structuredContent={"found": False},
        )
    return CallToolResult(
        content=[TextContent(type="text", text="Ficha integral cargada.")],
        structuredContent={"found": True, "dossier": dossier},
    )


@mcp.tool(name="search_history_students", title="Buscar estudiantes en todo el historial", meta={"ui": {"visibility": ["app"]}})
def search_history_students(query: str = "", course_name: str = "") -> CallToolResult:
    items = history_db.search_students(DATA_DIR, query=query, course_name=course_name)
    return CallToolResult(
        content=[TextContent(type="text", text=f"{len(items)} coincidencia(s).")],
        structuredContent={"items": items},
    )


@mcp.tool(name="backup_history_db", title="Crear respaldo protegido de base SQLite", meta={"ui": {"visibility": ["app"]}})
def backup_history_db(reason: str = "manual") -> CallToolResult:
    bak = history_db.create_backup(DATA_DIR, reason=reason)
    dash = _dashboard_payload()
    dash["backup_created"] = bak
    return CallToolResult(
        content=[TextContent(type="text", text=f"Respaldo creado: {bak['name']} ({bak['size_kb']} KB).")],
        structuredContent=dash,
    )


@mcp.tool(name="restore_history_db", title="Restaurar base SQLite desde respaldo", meta={"ui": {"visibility": ["app"]}})
def restore_history_db(backup_path: str) -> CallToolResult:
    res = history_db.restore_backup(DATA_DIR, backup_path)
    dash = _dashboard_payload()
    dash["restore_result"] = res
    return CallToolResult(
        content=[TextContent(type="text", text=f"Base restaurada desde {res['restored_from']} ({res['snapshots_count']} cortes).")],
        structuredContent=dash,
    )


@mcp.tool(name="rectify_event_link", title="Rectificar vínculo de evento ambiguo", meta={"ui": {"visibility": ["app"]}})
def rectify_event_link(
    event_id: int,
    student_key: str = "",
    student_id: int | None = None,
    reason: str = "",
) -> CallToolResult:
    res = history_db.rectify_event_link(
        DATA_DIR,
        event_id,
        student_key=student_key,
        student_id=student_id,
        reason=reason,
    )
    dash = _dashboard_payload()
    dash["rectify_result"] = res
    return CallToolResult(
        content=[TextContent(type="text", text=f"Evento #{event_id} vinculado a {res['student_name']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="admin_manage_storage", title="Administrar cursos, cortes, respaldos y archivos", meta={"ui": {"visibility": ["app"]}})
def admin_manage_storage(
    action: str,
    target_id: str = "",
    target_year: int | None = None,
    out_dir: str = "",
    dry_run: bool = False,
) -> CallToolResult:
    settings = _load_settings()
    resolved_out = os.path.abspath(out_dir.strip() if out_dir and out_dir.strip() else settings.get("out_dir", DEFAULT_OUT_DIR))
    res = history_db.admin_manage_storage(
        DATA_DIR,
        action=action,
        target_id=target_id,
        target_year=target_year,
        out_dir=resolved_out,
        dry_run=dry_run,
    )
    dash = _dashboard_payload(resolved_out)
    dash["admin_result"] = res
    return CallToolResult(
        content=[TextContent(type="text", text=res.get("message", "Operación completada."))],
        structuredContent=dash,
    )
    dash["restore_result"] = res
    return CallToolResult(
        content=[TextContent(type="text", text=f"Base restaurada desde {res['restored_from']} ({res['snapshots_count']} cortes).")],
        structuredContent=dash,
    )


@mcp.tool(name="save_alert_rules", title="Guardar reglas configurables de alertas", meta={"ui": {"visibility": ["app"]}})
def save_alert_rules(rules: list[dict[str, Any]]) -> CallToolResult:
    updated = history_db.save_alert_rules(DATA_DIR, rules)
    dash = _dashboard_payload()
    dash["saved_rules"] = updated
    return CallToolResult(
        content=[TextContent(type="text", text="Reglas de alerta guardadas y re-evaluadas.")],
        structuredContent=dash,
    )


@mcp.tool(name="update_alert_status", title="Actualizar estado de alerta local", meta={"ui": {"visibility": ["app"]}})
def update_alert_status(
    alert_id: int,
    action: str,
    reason: str = "",
    snooze_until: str = "",
    resolution_note: str = "",
) -> CallToolResult:
    al = history_db.update_alert_status(
        DATA_DIR,
        alert_id,
        action=action,
        reason=reason,
        snooze_until=snooze_until,
        resolution_note=resolution_note,
    )
    dash = _dashboard_payload()
    dash["updated_alert"] = al
    return CallToolResult(
        content=[TextContent(type="text", text=f"Alerta #{alert_id} → {al['status']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="save_student_interview", title="Registrar o actualizar entrevista", meta={"ui": {"visibility": ["app"]}})
def save_student_interview(
    student_name: str,
    interview_date: str,
    topic: str,
    student_key: str = "",
    course_name: str = "",
    participants: str = "",
    responsible: str = "Docente jefe",
    linked_event_ref: str = "",
    notes_local: str = "",
    status: str = "scheduled",
    next_review_date: str = "",
    interview_id: int | None = None,
) -> CallToolResult:
    iv = history_db.save_student_interview(
        DATA_DIR,
        student_key=student_key,
        student_name=student_name,
        course_name=course_name,
        interview_date=interview_date,
        participants=participants,
        responsible=responsible,
        topic=topic,
        linked_event_ref=linked_event_ref,
        notes_local=notes_local,
        status=status,
        next_review_date=next_review_date,
        interview_id=interview_id,
    )
    dash = _dashboard_payload()
    dash["saved_interview"] = iv
    return CallToolResult(
        content=[TextContent(type="text", text=f"Entrevista registrada para {iv['student_name']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="save_student_commitment", title="Asignar compromiso de estudiante/apoderado", meta={"ui": {"visibility": ["app"]}})
def save_student_commitment(
    student_name: str,
    action_text: str,
    due_date: str,
    student_key: str = "",
    course_name: str = "",
    interview_id: int | None = None,
    alert_id: int | None = None,
    responsible: str = "Estudiante / Apoderado",
    next_review_date: str = "",
) -> CallToolResult:
    cm = history_db.save_student_commitment(
        DATA_DIR,
        student_key=student_key,
        student_name=student_name,
        course_name=course_name,
        interview_id=interview_id,
        alert_id=alert_id,
        responsible=responsible,
        action_text=action_text,
        due_date=due_date,
        next_review_date=next_review_date,
    )
    dash = _dashboard_payload()
    dash["saved_commitment"] = cm
    return CallToolResult(
        content=[TextContent(type="text", text=f"Compromiso guardado (vence {cm['due_date']}).")],
        structuredContent=dash,
    )


@mcp.tool(name="update_commitment_outcome", title="Registrar resultado de compromiso", meta={"ui": {"visibility": ["app"]}})
def update_commitment_outcome(
    commitment_id: int,
    status: str,
    outcome_note: str = "",
    outcome_snapshot_id: int | None = None,
    next_review_date: str = "",
) -> CallToolResult:
    st = _load_state()
    snap_id = outcome_snapshot_id if outcome_snapshot_id is not None else (st.get("snapshot_id") if st else None)
    cm = history_db.update_commitment_outcome(
        DATA_DIR,
        commitment_id,
        status=status,
        outcome_note=outcome_note,
        outcome_snapshot_id=snap_id,
        next_review_date=next_review_date,
    )
    dash = _dashboard_payload()
    dash["updated_commitment"] = cm
    return CallToolResult(
        content=[TextContent(type="text", text=f"Compromiso #{commitment_id} → {cm['status']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="save_student_referral", title="Registrar derivación interna", meta={"ui": {"visibility": ["app"]}})
def save_student_referral(
    student_name: str,
    target_area: str,
    referral_date: str,
    reason_summary: str,
    student_key: str = "",
    course_name: str = "",
    linked_event_ref: str = "",
    next_review_date: str = "",
) -> CallToolResult:
    rf = history_db.save_student_referral(
        DATA_DIR,
        student_key=student_key,
        student_name=student_name,
        course_name=course_name,
        target_area=target_area,
        referral_date=referral_date,
        reason_summary=reason_summary,
        linked_event_ref=linked_event_ref,
        next_review_date=next_review_date,
    )
    dash = _dashboard_payload()
    dash["saved_referral"] = rf
    return CallToolResult(
        content=[TextContent(type="text", text=f"Derivación a {rf['target_area']} registrada.")],
        structuredContent=dash,
    )


@mcp.tool(name="update_referral_status", title="Actualizar estado de derivación", meta={"ui": {"visibility": ["app"]}})
def update_referral_status(
    referral_id: int,
    status: str,
    outcome_note: str = "",
    next_review_date: str = "",
) -> CallToolResult:
    rf = history_db.update_referral_status(
        DATA_DIR,
        referral_id,
        status=status,
        outcome_note=outcome_note,
        next_review_date=next_review_date,
    )
    dash = _dashboard_payload()
    dash["updated_referral"] = rf
    return CallToolResult(
        content=[TextContent(type="text", text=f"Derivación #{referral_id} → {rf['status']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="simulate_attendance_projection", title="Simular proyección de asistencia (no oficial)", meta={"ui": {"visibility": ["app"]}})
def simulate_attendance_projection(
    snapshot_id: int | None = None,
    course_name: str = "",
    target_pct: float = 85.0,
    remaining_days: int | None = None,
    s2_end: str = "",
) -> CallToolResult:
    settings = _load_settings()
    st = _load_state()
    c_hint = course_name.strip() or ((st.get("report") or {}).get("course", "") if (st and not st.get("is_demo")) else "")
    s2e = s2_end.strip() or str(settings.get("s2_end") or "")
    sim = history_db.simulate_attendance_projection(
        DATA_DIR,
        snapshot_id=snapshot_id if snapshot_id is not None else (st.get("snapshot_id") if (st and not st.get("is_demo")) else None),
        course_name=c_hint,
        target_pct=target_pct,
        remaining_days=remaining_days,
        s2_end=s2e,
    )
    return CallToolResult(
        content=[TextContent(type="text", text="Simulación referencial calculada sin modificar asistencia oficial.")],
        structuredContent={"simulation": sim},
    )


@mcp.tool(name="suggest_recognitions", title="Calcular sugerencias de reconocimiento", meta={"ui": {"visibility": ["app"]}})
def suggest_recognitions(
    snapshot_id: int | None = None,
    baseline_snapshot_id: int | None = None,
    course_name: str = "",
) -> CallToolResult:
    st = _load_state()
    c_hint = course_name.strip() or ((st.get("report") or {}).get("course", "") if (st and not st.get("is_demo")) else "")
    sid = snapshot_id if snapshot_id is not None else (st.get("snapshot_id") if (st and not st.get("is_demo")) else None)
    res = history_db.suggest_recognitions(
        DATA_DIR,
        snapshot_id=sid,
        baseline_snapshot_id=baseline_snapshot_id,
        course_name=c_hint,
    )
    dash = _dashboard_payload()
    dash["recognitions_result"] = res
    msg = res.get("progress_blocked_reason") or f"{len(res.get('items') or [])} reconocimiento(s) listos para revisión."
    return CallToolResult(content=[TextContent(type="text", text=msg)], structuredContent=dash)


@mcp.tool(name="save_student_recognition", title="Guardar reconocimiento manual docente", meta={"ui": {"visibility": ["app"]}})
def save_student_recognition(
    student_name: str,
    basis_summary: str,
    student_key: str = "",
    course_name: str = "",
    snapshot_id: int | None = None,
    category: str = "seleccion_docente",
    note: str = "",
) -> CallToolResult:
    st = _load_state()
    sid = snapshot_id if snapshot_id is not None else (st.get("snapshot_id") if (st and not st.get("is_demo")) else None)
    c_hint = course_name.strip() or ((st.get("report") or {}).get("course", "") if (st and not st.get("is_demo")) else "")
    rec = history_db.save_student_recognition(
        DATA_DIR,
        student_key=student_key,
        student_name=student_name,
        course_name=c_hint,
        snapshot_id=sid,
        category=category,
        basis_summary=basis_summary,
        note=note,
    )
    dash = _dashboard_payload()
    dash["saved_recognition"] = rec
    return CallToolResult(
        content=[TextContent(type="text", text=f"Reconocimiento registrado para {rec['student_name']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="update_recognition_status", title="Confirmar o descartar reconocimiento", meta={"ui": {"visibility": ["app"]}})
def update_recognition_status(recognition_id: int, status: str, note: str = "") -> CallToolResult:
    rec = history_db.update_recognition_status(DATA_DIR, recognition_id, status=status, note=note)
    dash = _dashboard_payload()
    dash["updated_recognition"] = rec
    return CallToolResult(
        content=[TextContent(type="text", text=f"Reconocimiento #{recognition_id} → {rec['status']}.")],
        structuredContent=dash,
    )


@mcp.tool(name="save_course_goal", title="Registrar meta colectiva o actividad de orientación", meta={"ui": {"visibility": ["app"]}})
def save_course_goal(
    title: str,
    course_name: str = "",
    category: str = "meta_colectiva",
    target_description: str = "",
    activity_plan: str = "",
    next_review_date: str = "",
    meeting_snapshot_id: int | None = None,
) -> CallToolResult:
    st = _load_state()
    c_hint = course_name.strip() or ((st.get("report") or {}).get("course", "") if (st and not st.get("is_demo")) else "")
    goal = history_db.save_course_goal(
        DATA_DIR,
        title=title,
        course_name=c_hint,
        category=category,
        target_description=target_description,
        activity_plan=activity_plan,
        next_review_date=next_review_date,
        meeting_snapshot_id=meeting_snapshot_id,
    )
    dash = _dashboard_payload()
    dash["saved_goal"] = goal
    return CallToolResult(
        content=[TextContent(type="text", text=f"Meta '{goal['title']}' guardada.")],
        structuredContent=dash,
    )


@mcp.tool(name="update_course_goal", title="Actualizar estado de meta colectiva", meta={"ui": {"visibility": ["app"]}})
def update_course_goal(
    goal_id: int,
    status: str = "",
    review_note: str = "",
    next_review_date: str = "",
) -> CallToolResult:
    goal = history_db.update_course_goal(
        DATA_DIR,
        goal_id,
        status=status,
        review_note=review_note,
        next_review_date=next_review_date,
    )
    dash = _dashboard_payload()
    dash["updated_goal"] = goal
    return CallToolResult(
        content=[TextContent(type="text", text=f"Meta #{goal_id} → {goal['status']}.")],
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
