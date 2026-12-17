"""Local versioned SQLite history & student dossier store for Centro Jefatura.

Privacy & architecture notes:
- Stores data strictly locally inside DATA_DIR (never in repo or shared drives).
- Keeps JSON interchange format untouched for scripts/generar.cjs.
- Uses versioned DDL migrations and sqlite3.Connection.backup() for safe hot backups.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Iterator
import zipfile

import lirmi_exports

SCHEMA_VERSION = 1

MIGRATIONS: list[tuple[int, str, list[str]]] = [
    (
        1,
        "Esquema inicial normalizado: cursos, estudiantes, matriculas, cortes, fuentes, indicadores, eventos y versiones PPTX",
        [
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL,
                description TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                school_name TEXT NOT NULL,
                institution_id INTEGER,
                course_name TEXT NOT NULL,
                course_norm TEXT NOT NULL,
                school_year INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(course_norm, school_year, institution_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_key TEXT NOT NULL UNIQUE,
                run_hash TEXT NOT NULL DEFAULT '',
                canonical_name TEXT NOT NULL,
                name_norm TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                n_lista INTEGER,
                status TEXT NOT NULL DEFAULT 'active',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                UNIQUE(course_id, student_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                period TEXT NOT NULL,
                period_norm TEXT NOT NULL,
                cutoff TEXT NOT NULL,
                start_date TEXT NOT NULL DEFAULT '',
                extracted_at TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                is_partial INTEGER NOT NULL DEFAULT 0,
                is_meeting_ref INTEGER NOT NULL DEFAULT 0,
                meeting_label TEXT NOT NULL DEFAULT '',
                source_label TEXT NOT NULL,
                class_grade REAL,
                class_attendance REAL,
                positive INTEGER,
                negative INTEGER,
                student_count INTEGER NOT NULL DEFAULT 0,
                report_json TEXT NOT NULL,
                details_meta_json TEXT NOT NULL,
                sync_meta_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(course_id, period_norm, cutoff, content_hash)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS snapshot_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                source_key TEXT NOT NULL,
                label TEXT NOT NULL,
                file_name TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                rows_read INTEGER NOT NULL DEFAULT 0,
                unique_students INTEGER NOT NULL DEFAULT 0,
                matched INTEGER NOT NULL DEFAULT 0,
                unmatched_count INTEGER NOT NULL DEFAULT 0,
                duplicates_count INTEGER NOT NULL DEFAULT 0,
                ambiguities_count INTEGER NOT NULL DEFAULT 0,
                withdrawn_count INTEGER NOT NULL DEFAULT 0,
                scope_note TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS snapshot_indicators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                student_name TEXT NOT NULL,
                n_lista INTEGER,
                grade REAL,
                grade_s1 REAL,
                grade_s2 REAL,
                attendance REAL,
                attendance_with_medical REAL,
                attendance_with_justified REAL,
                working_days INTEGER,
                attended_days INTEGER,
                absences INTEGER,
                medical_leaves INTEGER,
                justified_days INTEGER,
                unjustified_days INTEGER,
                positive INTEGER,
                negative INTEGER,
                observations INTEGER,
                interviews INTEGER,
                tardies INTEGER,
                tardies_justified INTEGER,
                tardies_time TEXT NOT NULL DEFAULT '',
                risk_alert TEXT NOT NULL DEFAULT '',
                risk_insufficient TEXT NOT NULL DEFAULT '',
                subjects_json TEXT NOT NULL DEFAULT '{}',
                provenance_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(snapshot_id, student_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS snapshot_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                student_id INTEGER REFERENCES students(id) ON DELETE SET NULL,
                student_name TEXT NOT NULL,
                event_kind TEXT NOT NULL,
                event_hash TEXT NOT NULL,
                event_date TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '',
                subject TEXT NOT NULL DEFAULT '',
                detail TEXT NOT NULL DEFAULT '',
                agreements TEXT NOT NULL DEFAULT '',
                extra_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(snapshot_id, event_kind, event_hash)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS report_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL,
                target_dir TEXT NOT NULL,
                course TEXT NOT NULL,
                period TEXT NOT NULL,
                cutoff TEXT NOT NULL,
                had_manual_edits INTEGER NOT NULL DEFAULT 0,
                draft_diffs_json TEXT NOT NULL DEFAULT '[]',
                files_json TEXT NOT NULL DEFAULT '[]'
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_snapshots_course ON snapshots(course_id, id DESC)",
            "CREATE INDEX IF NOT EXISTS idx_indicators_student ON snapshot_indicators(student_id, snapshot_id)",
            "CREATE INDEX IF NOT EXISTS idx_events_student ON snapshot_events(student_id, snapshot_id)",
        ],
    ),
]


def get_db_path(data_dir: str) -> Path:
    return Path(data_dir) / "jefatura_history.db"


def get_backups_dir(data_dir: str) -> Path:
    return Path(data_dir) / "backups"


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _current_schema_version(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if not row:
        return 0
    ver = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    return int(ver[0]) if ver else 0


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _extract_year(text: str, fallback: int | None = None) -> int:
    import re

    m = re.search(r"(20\d{2})", text or "")
    if m:
        return int(m.group(1))
    return fallback if fallback is not None else datetime.now().year


def _period_family(period: str) -> str:
    p_low = lirmi_exports.norm_text(period)
    if "primer" in p_low:
        return "s1"
    if "segundo" in p_low:
        return "s2"
    if any(k in p_low for k in ("anual", "completo", "todos")):
        return "annual"
    return p_low or "unknown"


def _dmy_sort_key(date_str: str) -> tuple[int, int, int]:
    import re

    s = (date_str or "").strip()
    m = re.match(r"^(\d{2})[-/](\d{2})[-/](\d{4})", s)
    if m:
        return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    m2 = re.match(r"^(\d{4})[-/](\d{2})[-/](\d{2})", s)
    if m2:
        return (int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
    return (0, 0, 0)


def compute_snapshot_hash(report: dict[str, Any], details: dict[str, Any] | None) -> str:
    det = details or {}
    ind_compact = [
        {
            "key": st.get("student_key") or lirmi_exports.norm_name(st.get("name", "")),
            "grade": st.get("grade"),
            "grade_s1": st.get("grade_s1"),
            "grade_s2": st.get("grade_s2"),
            "att": st.get("attendance"),
            "pos": st.get("positive"),
            "neg": st.get("negative"),
            "obs": st.get("observations"),
            "ent": st.get("interviews"),
            "tar": st.get("tardies"),
            "abs": st.get("absences"),
            "med": st.get("medical_leaves"),
            "jus": st.get("justified_days"),
            "risk": st.get("risk_alert", ""),
        }
        for st in (det.get("students_detail") or [])
    ]
    payload = {
        "report": report,
        "indicators": ind_compact,
        "ann_count": len(det.get("annotations_records") or []),
        "abs_count": len((det.get("attendance_summary") or {}).get("absence_records") or []),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _create_pre_migration_zip(data_dir: str) -> str | None:
    d_path = Path(data_dir)
    db_path = get_db_path(data_dir)
    files_to_save = [
        p
        for p in (
            db_path,
            d_path / "current_report.json",
            d_path / "current_details.json",
            d_path / "settings.json",
        )
        if p.is_file()
    ]
    if not files_to_save:
        return None
    bdir = get_backups_dir(data_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zpath = bdir / f"pre_migration_{stamp}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in files_to_save:
            zf.write(p, arcname=p.name)
    return str(zpath)


def ensure_initialized(
    data_dir: str,
    *,
    existing_state: dict[str, Any] | None = None,
    existing_details: dict[str, Any] | None = None,
    school_config: dict[str, Any] | None = None,
) -> Path:
    db_path = get_db_path(data_dir)
    needs_migration = not db_path.is_file()
    if not needs_migration:
        with _connect(db_path) as conn:
            needs_migration = _current_schema_version(conn) < SCHEMA_VERSION

    if needs_migration:
        _create_pre_migration_zip(data_dir)

    with _connect(db_path) as conn:
        cur_ver = _current_schema_version(conn)
        for ver, desc, stmts in MIGRATIONS:
            if ver > cur_ver:
                for sql in stmts:
                    conn.execute(sql)
                conn.execute(
                    "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                    (ver, _now_iso(), desc),
                )

    # Import existing non-demo current_report.json once without inventing historical cuts
    if existing_state and not existing_state.get("is_demo") and existing_state.get("report"):
        with _connect(db_path) as conn:
            snap_count = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        if snap_count == 0:
            cfg = school_config or {}
            rep = existing_state.get("official_report") or existing_state["report"]
            ingest_snapshot(
                data_dir,
                school_name=str(cfg.get("school_name") or "Colegio Santa María"),
                institution_id=cfg.get("institution_id"),
                school_year=_extract_year(rep.get("period", ""), cfg.get("school_year")),
                report=rep,
                details=existing_details,
                sync_meta=existing_state.get("sync_meta"),
                source_label=str(existing_state.get("official_source_label") or existing_state.get("source_label") or "Estado migrado"),
                extracted_at=str(existing_state.get("official_updated_at") or existing_state.get("updated_at") or _now_iso()),
            )
    return db_path


def _upsert_course(
    conn: sqlite3.Connection,
    *,
    school_name: str,
    institution_id: int | None,
    course_name: str,
    school_year: int,
) -> int:
    cnorm = lirmi_exports.norm_text(course_name) or "sin_curso"
    inst_val = int(institution_id) if institution_id else 0
    row = conn.execute(
        "SELECT id FROM courses WHERE course_norm = ? AND school_year = ? AND COALESCE(institution_id, 0) = ?",
        (cnorm, int(school_year), inst_val),
    ).fetchone()
    if row:
        return int(row["id"])
    cur = conn.execute(
        "INSERT INTO courses(school_name, institution_id, course_name, course_norm, school_year, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (school_name, inst_val, course_name, cnorm, int(school_year), _now_iso()),
    )
    return int(cur.lastrowid)


def _upsert_student(
    conn: sqlite3.Connection,
    *,
    student_key: str,
    run_hash: str,
    name: str,
    now_str: str,
) -> int:
    n_norm = lirmi_exports.norm_name(name)
    row = conn.execute("SELECT id, canonical_name, run_hash FROM students WHERE student_key = ?", (student_key,)).fetchone()
    if row:
        if name and (row["canonical_name"] != name or (run_hash and not row["run_hash"])):
            conn.execute(
                "UPDATE students SET canonical_name = ?, name_norm = ?, run_hash = CASE WHEN run_hash = '' THEN ? ELSE run_hash END, updated_at = ? WHERE id = ?",
                (name, n_norm, run_hash, now_str, row["id"]),
            )
        return int(row["id"])
    cur = conn.execute(
        "INSERT INTO students(student_key, run_hash, canonical_name, name_norm, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (student_key, run_hash, name, n_norm, now_str, now_str),
    )
    return int(cur.lastrowid)


def _upsert_enrollment(
    conn: sqlite3.Connection,
    *,
    course_id: int,
    student_id: int,
    n_lista: int | None,
    status: str,
    now_str: str,
) -> None:
    row = conn.execute(
        "SELECT id FROM enrollments WHERE course_id = ? AND student_id = ?",
        (course_id, student_id),
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE enrollments SET n_lista = COALESCE(?, n_lista), status = ?, last_seen_at = ? WHERE id = ?",
            (n_lista, status, now_str, row["id"]),
        )
    else:
        conn.execute(
            "INSERT INTO enrollments(course_id, student_id, n_lista, status, first_seen_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?)",
            (course_id, student_id, n_lista, status, now_str, now_str),
        )


def ingest_snapshot(
    data_dir: str,
    *,
    school_name: str,
    institution_id: int | None,
    school_year: int,
    report: dict[str, Any],
    details: dict[str, Any] | None,
    sync_meta: dict[str, Any] | None,
    source_label: str,
    extracted_at: str = "",
) -> dict[str, Any]:
    db_path = ensure_initialized(data_dir)
    now_str = extracted_at or _now_iso()
    det = details or {}
    meta = sync_meta or {}
    c_hash = compute_snapshot_hash(report, det)
    p_norm = lirmi_exports.norm_text(report.get("period", ""))

    with _connect(db_path) as conn:
        course_id = _upsert_course(
            conn,
            school_name=school_name,
            institution_id=institution_id,
            course_name=report["course"],
            school_year=school_year,
        )
        existing = conn.execute(
            "SELECT id FROM snapshots WHERE course_id = ? AND period_norm = ? AND cutoff = ? AND content_hash = ?",
            (course_id, p_norm, report["cutoff"], c_hash),
        ).fetchone()
        if existing:
            return {"snapshot_id": int(existing["id"]), "deduplicated": True, "course_id": course_id}

        details_meta = {
            k: v
            for k, v in det.items()
            if k not in ("annotations_records", "students_detail")
        }
        cur = conn.execute(
            """
            INSERT INTO snapshots(
                course_id, period, period_norm, cutoff, start_date, extracted_at, content_hash,
                is_partial, source_label, class_grade, class_attendance, positive, negative,
                student_count, report_json, details_meta_json, sync_meta_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                course_id,
                report["period"],
                p_norm,
                report["cutoff"],
                str(det.get("start_date") or ""),
                now_str,
                c_hash,
                1 if meta.get("is_partial") else 0,
                source_label,
                report.get("classGrade"),
                report.get("classAttendance"),
                report.get("positive"),
                report.get("negative"),
                len(report.get("students") or []),
                json.dumps(report, ensure_ascii=False),
                json.dumps(details_meta, ensure_ascii=False),
                json.dumps(meta, ensure_ascii=False),
            ),
        )
        snapshot_id = int(cur.lastrowid)

        # Sources audit rows
        reconcil_sources = ((det.get("reconciliation") or {}).get("sources") or [])
        src_detected = meta.get("sources_detected") or {}
        key_to_fname = {
            "calificaciones": src_detected.get("grades_file") or "",
            "asistencia_estudiantes": src_detected.get("attendance_file") or "",
            "detalle_inasistencias": src_detected.get("absences_file") or "",
            "registros_cursos": src_detected.get("annotations_file") or "",
            "atrasos_estudiantes": src_detected.get("tardies_file") or "",
            "riesgo_repitencia": src_detected.get("risk_file") or "",
        }
        scope_note = (
            f"Inicio={det.get('start_date') or 'N/A'} | Corte={report['cutoff']}"
            + (f" | CalifHeader={det.get('calif_cutoff_header')}" if det.get("calif_cutoff_header") else "")
        )
        for src in reconcil_sources:
            conn.execute(
                """
                INSERT INTO snapshot_sources(
                    snapshot_id, source_key, label, file_name, status, rows_read, unique_students,
                    matched, unmatched_count, duplicates_count, ambiguities_count, withdrawn_count, scope_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    src.get("key", ""),
                    src.get("label", ""),
                    str(key_to_fname.get(src.get("key", ""), "") or ""),
                    src.get("status", "unknown"),
                    int(src.get("rows_read") or 0),
                    int(src.get("unique_students") or 0),
                    int(src.get("matched") or 0),
                    len(src.get("unmatched_base") or []) + len(src.get("extra_in_source") or []),
                    len(src.get("duplicates") or []),
                    len(src.get("ambiguities") or []),
                    int(src.get("withdrawn") or 0),
                    scope_note,
                ),
            )

        # Student rows (use students_detail if available, else fall back cleanly to report.students)
        detail_rows = det.get("students_detail") or []
        if not detail_rows:
            detail_rows = [
                {
                    "n_lista": idx,
                    "student_key": f"name:{lirmi_exports.norm_name(s['name'])}",
                    "name": s["name"],
                    "grade": s.get("grade"),
                    "attendance": s.get("attendance"),
                    "subjects": {},
                }
                for idx, s in enumerate(report.get("students") or [], start=1)
            ]

        name_to_sid: dict[str, int] = {}
        dup_names = {
            lirmi_exports.norm_name(x)
            for s_item in reconcil_sources
            for x in (s_item.get("duplicates") or [])
        }
        for row in detail_rows:
            sname = str(row.get("name") or "").strip()
            if not sname:
                continue
            skey = str(row.get("student_key") or f"name:{lirmi_exports.norm_name(sname)}")
            r_hash = skey.replace("runh:", "") if skey.startswith("runh:") else ""
            sid = _upsert_student(conn, student_key=skey, run_hash=r_hash, name=sname, now_str=now_str)
            _upsert_enrollment(
                conn,
                course_id=course_id,
                student_id=sid,
                n_lista=row.get("n_lista"),
                status="active",
                now_str=now_str,
            )
            n_key = lirmi_exports.norm_name(sname)
            if n_key not in dup_names and n_key not in name_to_sid:
                name_to_sid[n_key] = sid

            provenance = {
                "att": row.get("att_status_kind", ""),
                "abs": row.get("absences_status", ""),
                "ann": row.get("annotations_status", ""),
                "tar": row.get("tardies_status", ""),
                "risk": row.get("risk_status", ""),
            }
            conn.execute(
                """
                INSERT INTO snapshot_indicators(
                    snapshot_id, student_id, student_name, n_lista, grade, grade_s1, grade_s2,
                    attendance, attendance_with_medical, attendance_with_justified, working_days, attended_days,
                    absences, medical_leaves, justified_days, unjustified_days,
                    positive, negative, observations, interviews,
                    tardies, tardies_justified, tardies_time, risk_alert, risk_insufficient,
                    subjects_json, provenance_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    sid,
                    sname,
                    row.get("n_lista"),
                    row.get("grade"),
                    row.get("grade_s1"),
                    row.get("grade_s2"),
                    row.get("attendance"),
                    row.get("attendance_with_medical"),
                    row.get("attendance_with_justified"),
                    row.get("working_days"),
                    row.get("attended_days"),
                    row.get("absences"),
                    row.get("medical_leaves"),
                    row.get("justified_days"),
                    row.get("unjustified_days"),
                    row.get("positive"),
                    row.get("negative"),
                    row.get("observations"),
                    row.get("interviews"),
                    row.get("tardies"),
                    row.get("tardies_justified"),
                    str(row.get("tardies_time") or ""),
                    str(row.get("risk_alert") or ""),
                    str(row.get("risk_insufficient") or ""),
                    json.dumps(row.get("subjects") or {}, ensure_ascii=False),
                    json.dumps(provenance, ensure_ascii=False),
                ),
            )

        # Withdrawn students enrollment status
        for wname in (det.get("withdrawn_names") or []):
            w_norm = lirmi_exports.norm_name(wname)
            if w_norm:
                w_key = f"name:{w_norm}"
                wid = _upsert_student(conn, student_key=w_key, run_hash="", name=wname, now_str=now_str)
                _upsert_enrollment(conn, course_id=course_id, student_id=wid, n_lista=None, status="withdrawn", now_str=now_str)

        # Deduplicated events (annotations + absences)
        for rec in (det.get("annotations_records") or []):
            st_name = str(rec.get("student") or "")
            sid = name_to_sid.get(lirmi_exports.norm_name(st_name))
            raw_sig = json.dumps(rec, ensure_ascii=False, sort_keys=True)
            ehash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:20]
            conn.execute(
                """
                INSERT OR IGNORE INTO snapshot_events(
                    snapshot_id, student_id, student_name, event_kind, event_hash, event_date,
                    category, title, author, subject, detail, agreements, extra_json
                ) VALUES (?, ?, ?, 'annotation', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    sid,
                    st_name,
                    ehash,
                    str(rec.get("date") or ""),
                    str(rec.get("kind") or rec.get("type") or ""),
                    str(rec.get("motivo") or rec.get("type") or "Registro"),
                    str(rec.get("author") or ""),
                    str(rec.get("subject") or ""),
                    str(rec.get("detail") or ""),
                    str(rec.get("agreements") or ""),
                    json.dumps({"type": rec.get("type", ""), "category": rec.get("category", "")}, ensure_ascii=False),
                ),
            )

        att_sum = det.get("attendance_summary") or {}
        for idx_abs, rec in enumerate(att_sum.get("absence_records") or []):
            st_name = str(rec.get("student") or "")
            sid = name_to_sid.get(lirmi_exports.norm_name(st_name))
            raw_sig = f"{idx_abs}|" + json.dumps(rec, ensure_ascii=False, sort_keys=True)
            ehash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:20]
            conn.execute(
                """
                INSERT OR IGNORE INTO snapshot_events(
                    snapshot_id, student_id, student_name, event_kind, event_hash, event_date,
                    category, title, author, subject, detail, agreements, extra_json
                ) VALUES (?, ?, ?, 'absence', ?, ?, ?, ?, ?, '', '', '', ?)
                """,
                (
                    snapshot_id,
                    sid,
                    st_name,
                    ehash,
                    str(rec.get("date") or ""),
                    "medical_leave" if rec.get("is_medical_leave") == "1" else ("justified" if rec.get("is_justified") == "1" else "unjustified"),
                    str(rec.get("motivo") or "Inasistencia"),
                    str(rec.get("justified_by") or ""),
                    json.dumps(rec, ensure_ascii=False),
                ),
            )

    return {"snapshot_id": snapshot_id, "deduplicated": False, "course_id": course_id}


def list_snapshots(data_dir: str, course_name: str = "", limit: int = 50) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        sql = """
            SELECT s.id, s.course_id, c.course_name, c.school_name, c.school_year,
                   s.period, s.cutoff, s.start_date, s.extracted_at, s.content_hash,
                   s.is_partial, s.is_meeting_ref, s.meeting_label, s.source_label,
                   s.class_grade, s.class_attendance, s.positive, s.negative, s.student_count
            FROM snapshots s
            JOIN courses c ON c.id = s.course_id
        """
        params: list[Any] = []
        if course_name.strip():
            sql += " WHERE c.course_norm = ?"
            params.append(lirmi_exports.norm_text(course_name))
        sql += " ORDER BY s.id DESC LIMIT ?"
        params.append(int(limit))
        rows = conn.execute(sql, params).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            srcs = conn.execute(
                "SELECT source_key, label, file_name, status, rows_read, matched, unmatched_count, duplicates_count, ambiguities_count FROM snapshot_sources WHERE snapshot_id = ?",
                (r["id"],),
            ).fetchall()
            out.append(
                {
                    "id": r["id"],
                    "course_id": r["course_id"],
                    "course": r["course_name"],
                    "school_name": r["school_name"],
                    "school_year": r["school_year"],
                    "period": r["period"],
                    "cutoff": r["cutoff"],
                    "start_date": r["start_date"],
                    "extracted_at": r["extracted_at"],
                    "content_hash": r["content_hash"][:12],
                    "is_partial": bool(r["is_partial"]),
                    "is_meeting_ref": bool(r["is_meeting_ref"]),
                    "meeting_label": r["meeting_label"],
                    "source_label": r["source_label"],
                    "classGrade": r["class_grade"],
                    "classAttendance": r["class_attendance"],
                    "positive": r["positive"],
                    "negative": r["negative"],
                    "student_count": r["student_count"],
                    "sources": [dict(s) for s in srcs],
                }
            )
        return out


def get_snapshot_bundle(data_dir: str, snapshot_id: int) -> dict[str, Any] | None:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return None
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT s.*, c.course_name, c.school_name, c.school_year
            FROM snapshots s JOIN courses c ON c.id = s.course_id
            WHERE s.id = ?
            """,
            (int(snapshot_id),),
        ).fetchone()
        if not row:
            return None
        report = json.loads(row["report_json"])
        details_meta = json.loads(row["details_meta_json"]) if row["details_meta_json"] else {}
        sync_meta = json.loads(row["sync_meta_json"]) if row["sync_meta_json"] else {}

        inds = conn.execute(
            """
            SELECT i.*, st.student_key
            FROM snapshot_indicators i JOIN students st ON st.id = i.student_id
            WHERE i.snapshot_id = ?
            ORDER BY COALESCE(i.n_lista, 9999), i.student_name
            """,
            (row["id"],),
        ).fetchall()
        students_detail: list[dict[str, Any]] = []
        for i in inds:
            prov = json.loads(i["provenance_json"]) if i["provenance_json"] else {}
            students_detail.append(
                {
                    "n_lista": i["n_lista"],
                    "student_key": i["student_key"],
                    "name": i["student_name"],
                    "grade": i["grade"],
                    "grade_s1": i["grade_s1"],
                    "grade_s2": i["grade_s2"],
                    "attendance": i["attendance"],
                    "attendance_status": "",
                    "att_status_kind": prov.get("att", ""),
                    "working_days": i["working_days"],
                    "attended_days": i["attended_days"],
                    "absences": i["absences"],
                    "absences_status": prov.get("abs", ""),
                    "medical_leaves": i["medical_leaves"],
                    "medical_appts": None,
                    "justified_days": i["justified_days"],
                    "unjustified_days": i["unjustified_days"],
                    "attendance_with_medical": i["attendance_with_medical"],
                    "attendance_with_justified": i["attendance_with_justified"],
                    "subjects": json.loads(i["subjects_json"]) if i["subjects_json"] else {},
                    "positive": i["positive"],
                    "negative": i["negative"],
                    "observations": i["observations"],
                    "interviews": i["interviews"],
                    "annotations_total": (
                        (i["positive"] or 0) + (i["negative"] or 0) + (i["observations"] or 0) + (i["interviews"] or 0)
                        if i["positive"] is not None
                        else None
                    ),
                    "annotations_status": prov.get("ann", ""),
                    "tardies": i["tardies"],
                    "tardies_justified": i["tardies_justified"],
                    "tardies_time": i["tardies_time"],
                    "tardies_status": prov.get("tar", ""),
                    "risk_alert": i["risk_alert"],
                    "risk_insufficient": i["risk_insufficient"],
                    "risk_status": prov.get("risk", ""),
                }
            )

        anns = conn.execute(
            "SELECT * FROM snapshot_events WHERE snapshot_id = ? AND event_kind = 'annotation' ORDER BY id ASC",
            (row["id"],),
        ).fetchall()
        ann_records = [
            {
                "student": a["student_name"],
                "date": a["event_date"],
                "subject": a["subject"],
                "type": json.loads(a["extra_json"] or "{}").get("type") or a["category"],
                "kind": a["category"],
                "motivo": a["title"],
                "category": json.loads(a["extra_json"] or "{}").get("category") or "",
                "author": a["author"],
                "detail": a["detail"],
                "agreements": a["agreements"],
            }
            for a in anns
        ]

        details = {
            **details_meta,
            "annotations_records": ann_records,
            "students_detail": students_detail,
        }
        return {
            "snapshot_id": row["id"],
            "report": report,
            "details": details,
            "sync_meta": sync_meta,
            "source_label": row["source_label"],
            "extracted_at": row["extracted_at"],
            "is_meeting_ref": bool(row["is_meeting_ref"]),
            "meeting_label": row["meeting_label"],
        }


def mark_meeting_reference(
    data_dir: str,
    snapshot_id: int,
    *,
    is_ref: bool = True,
    label: str = "",
) -> dict[str, Any]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        raise FileNotFoundError("No existe base de historial todavía.")
    with _connect(db_path) as conn:
        row = conn.execute("SELECT id, cutoff, period FROM snapshots WHERE id = ?", (int(snapshot_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró el corte #{snapshot_id}.")
        final_label = label.strip() or (f"Reunión apoderados ({row['cutoff']})" if is_ref else "")
        conn.execute(
            "UPDATE snapshots SET is_meeting_ref = ?, meeting_label = ? WHERE id = ?",
            (1 if is_ref else 0, final_label, int(snapshot_id)),
        )
    return {"snapshot_id": int(snapshot_id), "is_meeting_ref": is_ref, "meeting_label": final_label}


def log_report_version(
    data_dir: str,
    *,
    snapshot_id: int | None,
    target_dir: str,
    course: str,
    period: str,
    cutoff: str,
    had_manual_edits: bool,
    draft_diffs: list[str],
    files: list[dict[str, Any]],
) -> int:
    db_path = ensure_initialized(data_dir)
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO report_versions(
                snapshot_id, created_at, target_dir, course, period, cutoff,
                had_manual_edits, draft_diffs_json, files_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot_id,
                _now_iso(),
                target_dir,
                course,
                period,
                cutoff,
                1 if had_manual_edits else 0,
                json.dumps(draft_diffs, ensure_ascii=False),
                json.dumps(files, ensure_ascii=False),
            ),
        )
        return int(cur.lastrowid)


def list_report_versions(data_dir: str, limit: int = 30) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT rv.*, s.cutoff AS snap_cutoff, s.is_meeting_ref, s.meeting_label
            FROM report_versions rv
            LEFT JOIN snapshots s ON s.id = rv.snapshot_id
            ORDER BY rv.id DESC LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "snapshot_id": r["snapshot_id"],
                "created_at": r["created_at"],
                "target_dir": r["target_dir"],
                "course": r["course"],
                "period": r["period"],
                "cutoff": r["cutoff"],
                "had_manual_edits": bool(r["had_manual_edits"]),
                "draft_diffs": json.loads(r["draft_diffs_json"] or "[]"),
                "files": json.loads(r["files_json"] or "[]"),
                "is_meeting_ref": bool(r["is_meeting_ref"]),
                "meeting_label": r["meeting_label"] or "",
            }
            for r in rows
        ]


def _delta(a: float | int | None, b: float | int | None, decimals: int = 2) -> float | int | None:
    if a is None or b is None:
        return None
    diff = b - a
    if isinstance(a, int) and isinstance(b, int):
        return int(diff)
    return round(float(diff), decimals)


def compare_snapshots(data_dir: str, snapshot_a_id: int, snapshot_b_id: int) -> dict[str, Any]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return {"compatible": False, "reason": "No hay cortes guardados en el historial aún."}
    if int(snapshot_a_id) == int(snapshot_b_id):
        return {"compatible": False, "reason": "Selecciona dos cortes distintos para comparar."}

    with _connect(db_path) as conn:
        sa = conn.execute(
            "SELECT s.*, c.course_name, c.course_norm, c.school_year FROM snapshots s JOIN courses c ON c.id = s.course_id WHERE s.id = ?",
            (int(snapshot_a_id),),
        ).fetchone()
        sb = conn.execute(
            "SELECT s.*, c.course_name, c.course_norm, c.school_year FROM snapshots s JOIN courses c ON c.id = s.course_id WHERE s.id = ?",
            (int(snapshot_b_id),),
        ).fetchone()
        if not sa or not sb:
            return {"compatible": False, "reason": "Uno de los cortes seleccionados ya no existe en el historial."}

        if sa["course_norm"] != sb["course_norm"]:
            return {
                "compatible": False,
                "reason": f"No se pueden comparar cursos distintos ({sa['course_name']} vs {sb['course_name']}).",
            }
        if int(sa["school_year"]) != int(sb["school_year"]):
            return {
                "compatible": False,
                "reason": f"Los cortes pertenecen a años escolares distintos ({sa['school_year']} vs {sb['school_year']}).",
            }
        fam_a, fam_b = _period_family(sa["period"]), _period_family(sb["period"])
        if fam_a != fam_b:
            return {
                "compatible": False,
                "reason": f"Períodos no comparables directamente ({sa['period']} vs {sb['period']}). Selecciona dos cortes del mismo período o etapa.",
            }

        inds_a = {
            r["student_key"]: dict(r)
            for r in conn.execute(
                "SELECT i.*, st.student_key FROM snapshot_indicators i JOIN students st ON st.id = i.student_id WHERE i.snapshot_id = ?",
                (sa["id"],),
            ).fetchall()
        }
        inds_b = {
            r["student_key"]: dict(r)
            for r in conn.execute(
                "SELECT i.*, st.student_key FROM snapshot_indicators i JOIN students st ON st.id = i.student_id WHERE i.snapshot_id = ?",
                (sb["id"],),
            ).fetchall()
        }

        keys_a = set(inds_a.keys())
        keys_b = set(inds_b.keys())
        common = sorted(keys_a & keys_b, key=lambda k: inds_b[k]["student_name"])
        entered = [{"student_key": k, "name": inds_b[k]["student_name"]} for k in sorted(keys_b - keys_a)]
        exited = [{"student_key": k, "name": inds_a[k]["student_name"]} for k in sorted(keys_a - keys_b)]

        same_start = (sa["start_date"] or "") == (sb["start_date"] or "")
        range_note = (
            f"Indicadores acumulados desde la misma fecha de inicio ({sb['start_date'] or 'N/A'}); deltas reflejan evolución neta del período."
            if same_start
            else f"Fecha de inicio distinta entre cortes ({sa['start_date'] or 'N/A'} vs {sb['start_date'] or 'N/A'}): revisar alcance antes de interpretar acumulados."
        )

        student_deltas: list[dict[str, Any]] = []
        for k in common:
            ra, rb = inds_a[k], inds_b[k]
            sub_a = json.loads(ra["subjects_json"] or "{}")
            sub_b = json.loads(rb["subjects_json"] or "{}")
            subj_changes = []
            for sname, vb in sub_b.items():
                va = sub_a.get(sname)
                if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and round(vb - va, 2) != 0:
                    subj_changes.append({"subject": sname, "a": va, "b": vb, "delta": round(vb - va, 2)})

            student_deltas.append(
                {
                    "student_key": k,
                    "name": rb["student_name"],
                    "grade_a": ra["grade"],
                    "grade_b": rb["grade"],
                    "grade_delta": _delta(ra["grade"], rb["grade"], 2),
                    "att_a": ra["attendance"],
                    "att_b": rb["attendance"],
                    "att_delta": _delta(ra["attendance"], rb["attendance"], 1),
                    "pos_a": ra["positive"],
                    "pos_b": rb["positive"],
                    "pos_delta": _delta(ra["positive"], rb["positive"], 0),
                    "neg_a": ra["negative"],
                    "neg_b": rb["negative"],
                    "neg_delta": _delta(ra["negative"], rb["negative"], 0),
                    "tardies_a": ra["tardies"],
                    "tardies_b": rb["tardies"],
                    "tardies_delta": _delta(ra["tardies"], rb["tardies"], 0),
                    "subject_changes": subj_changes,
                }
            )

        return {
            "compatible": True,
            "same_start_date": same_start,
            "range_note": range_note,
            "snapshot_a": {
                "id": sa["id"],
                "course": sa["course_name"],
                "period": sa["period"],
                "cutoff": sa["cutoff"],
                "start_date": sa["start_date"],
                "extracted_at": sa["extracted_at"],
                "is_partial": bool(sa["is_partial"]),
                "classGrade": sa["class_grade"],
                "classAttendance": sa["class_attendance"],
                "positive": sa["positive"],
                "negative": sa["negative"],
            },
            "snapshot_b": {
                "id": sb["id"],
                "course": sb["course_name"],
                "period": sb["period"],
                "cutoff": sb["cutoff"],
                "start_date": sb["start_date"],
                "extracted_at": sb["extracted_at"],
                "is_partial": bool(sb["is_partial"]),
                "classGrade": sb["class_grade"],
                "classAttendance": sb["class_attendance"],
                "positive": sb["positive"],
                "negative": sb["negative"],
            },
            "population": {
                "count_a": len(keys_a),
                "count_b": len(keys_b),
                "compared": len(common),
                "entered": entered,
                "exited": exited,
            },
            "class_deltas": {
                "grade_delta": _delta(sa["class_grade"], sb["class_grade"], 2),
                "att_delta": _delta(sa["class_attendance"], sb["class_attendance"], 1),
                "pos_delta": _delta(sa["positive"], sb["positive"], 0),
                "neg_delta": _delta(sa["negative"], sb["negative"], 0),
            },
            "student_deltas": student_deltas,
        }


def search_students(data_dir: str, query: str = "", course_name: str = "", limit: int = 30) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    q_norm = lirmi_exports.norm_name(query)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT st.student_key, st.canonical_name, st.name_norm, c.course_name, c.school_year,
                   e.n_lista, e.status,
                   (SELECT COUNT(*) FROM snapshot_indicators si WHERE si.student_id = st.id) AS snapshots_count
            FROM students st
            JOIN enrollments e ON e.student_id = st.id
            JOIN courses c ON c.id = e.course_id
            ORDER BY c.school_year DESC, c.course_name ASC, COALESCE(e.n_lista, 9999), st.canonical_name ASC
            """
        ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            if course_name.strip() and lirmi_exports.norm_text(r["course_name"]) != lirmi_exports.norm_text(course_name):
                continue
            if q_norm and q_norm not in r["name_norm"]:
                continue
            results.append(
                {
                    "student_key": r["student_key"],
                    "name": r["canonical_name"],
                    "course": r["course_name"],
                    "school_year": r["school_year"],
                    "n_lista": r["n_lista"],
                    "status": r["status"],
                    "snapshots_count": r["snapshots_count"],
                }
            )
            if len(results) >= int(limit):
                break
        return results


def get_student_dossier(
    data_dir: str,
    *,
    student_key: str = "",
    student_name: str = "",
    course_name: str = "",
) -> dict[str, Any] | None:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return None
    with _connect(db_path) as conn:
        st_row = None
        if student_key.strip():
            st_row = conn.execute("SELECT * FROM students WHERE student_key = ?", (student_key.strip(),)).fetchone()
        if not st_row and student_name.strip():
            n_norm = lirmi_exports.norm_name(student_name)
            cands = conn.execute("SELECT * FROM students WHERE name_norm = ?", (n_norm,)).fetchall()
            if len(cands) == 1:
                st_row = cands[0]
            elif len(cands) > 1 and course_name.strip():
                cn = lirmi_exports.norm_text(course_name)
                filtered = [
                    c
                    for c in cands
                    if conn.execute(
                        "SELECT 1 FROM enrollments e JOIN courses co ON co.id = e.course_id WHERE e.student_id = ? AND co.course_norm = ?",
                        (c["id"], cn),
                    ).fetchone()
                ]
                if len(filtered) == 1:
                    st_row = filtered[0]
        if not st_row:
            return None

        sid = int(st_row["id"])
        enr = conn.execute(
            """
            SELECT e.n_lista, e.status, c.course_name, c.school_year, c.id AS course_id
            FROM enrollments e JOIN courses c ON c.id = e.course_id
            WHERE e.student_id = ?
            ORDER BY e.last_seen_at DESC LIMIT 1
            """,
            (sid,),
        ).fetchone()

        ind_rows = conn.execute(
            """
            SELECT si.*, s.period, s.cutoff, s.start_date, s.extracted_at, s.is_partial, s.is_meeting_ref, s.meeting_label, c.course_name
            FROM snapshot_indicators si
            JOIN snapshots s ON s.id = si.snapshot_id
            JOIN courses c ON c.id = s.course_id
            WHERE si.student_id = ?
            ORDER BY s.id ASC
            """,
            (sid,),
        ).fetchall()

        history: list[dict[str, Any]] = []
        subject_names: list[str] = []
        seen_subj: set[str] = set()
        for r in ind_rows:
            subjs = json.loads(r["subjects_json"] or "{}")
            for k in subjs.keys():
                if k not in seen_subj:
                    seen_subj.add(k)
                    subject_names.append(k)
            prov = json.loads(r["provenance_json"] or "{}")
            history.append(
                {
                    "snapshot_id": r["snapshot_id"],
                    "course": r["course_name"],
                    "period": r["period"],
                    "cutoff": r["cutoff"],
                    "extracted_at": r["extracted_at"],
                    "is_partial": bool(r["is_partial"]),
                    "is_meeting_ref": bool(r["is_meeting_ref"]),
                    "meeting_label": r["meeting_label"] or "",
                    "grade": r["grade"],
                    "grade_s1": r["grade_s1"],
                    "grade_s2": r["grade_s2"],
                    "attendance": r["attendance"],
                    "attendance_with_medical": r["attendance_with_medical"],
                    "attendance_with_justified": r["attendance_with_justified"],
                    "absences": r["absences"],
                    "medical_leaves": r["medical_leaves"],
                    "justified_days": r["justified_days"],
                    "positive": r["positive"],
                    "negative": r["negative"],
                    "observations": r["observations"],
                    "interviews": r["interviews"],
                    "tardies": r["tardies"],
                    "tardies_time": r["tardies_time"],
                    "risk_alert": r["risk_alert"],
                    "risk_insufficient": r["risk_insufficient"],
                    "subjects": subjs,
                    "provenance": prov,
                }
            )

        subjects_evolution = [
            {
                "subject": subj,
                "values": [
                    {"snapshot_id": h["snapshot_id"], "cutoff": h["cutoff"], "period": h["period"], "value": h["subjects"].get(subj)}
                    for h in history
                ],
            }
            for subj in subject_names
        ]

        # Deduplicated timeline across snapshots (using latest snapshot per unique event_hash)
        ev_rows = conn.execute(
            """
            SELECT ev.*, s.cutoff, s.period
            FROM snapshot_events ev
            JOIN snapshots s ON s.id = ev.snapshot_id
            WHERE ev.student_id = ?
            ORDER BY ev.snapshot_id DESC, ev.id DESC
            """,
            (sid,),
        ).fetchall()
        seen_ev: set[tuple[str, str]] = set()
        timeline: list[dict[str, Any]] = []
        for ev in ev_rows:
            sig = (ev["event_kind"], ev["event_hash"])
            if sig in seen_ev:
                continue
            seen_ev.add(sig)
            timeline.append(
                {
                    "kind": ev["event_kind"],
                    "category": ev["category"],
                    "date": ev["event_date"],
                    "title": ev["title"],
                    "subject": ev["subject"],
                    "author": ev["author"],
                    "detail": ev["detail"],
                    "agreements": ev["agreements"],
                    "cutoff": ev["cutoff"],
                }
            )
        timeline.sort(key=lambda item: _dmy_sort_key(item.get("date", "")), reverse=True)

        latest = history[-1] if history else None
        return {
            "student": {
                "student_key": st_row["student_key"],
                "name": st_row["canonical_name"],
                "course": enr["course_name"] if enr else "",
                "school_year": enr["school_year"] if enr else None,
                "n_lista": enr["n_lista"] if enr else None,
                "status": enr["status"] if enr else "active",
            },
            "latest": latest,
            "history": history,
            "subjects_evolution": subjects_evolution,
            "timeline": timeline,
        }


def create_backup(data_dir: str, reason: str = "manual") -> dict[str, Any]:
    db_path = ensure_initialized(data_dir)
    bdir = get_backups_dir(data_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    clean_reason = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in reason.strip()) or "manual"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = bdir / f"jefatura_backup_{stamp}_{clean_reason}.db"

    src = sqlite3.connect(str(db_path), timeout=15.0)
    dst = sqlite3.connect(str(dest), timeout=15.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    return {
        "name": dest.name,
        "path": str(dest),
        "size_kb": round(dest.stat().st_size / 1024, 1),
        "created_at": _now_iso(),
    }


def list_backups(data_dir: str) -> list[dict[str, Any]]:
    bdir = get_backups_dir(data_dir)
    if not bdir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(bdir.glob("*.db"), key=lambda x: x.stat().st_mtime, reverse=True):
        out.append(
            {
                "name": p.name,
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024, 1),
                "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d-%m-%Y %H:%M"),
            }
        )
    return out[:20]


def restore_backup(data_dir: str, backup_path: str) -> dict[str, Any]:
    src_path = Path(backup_path.strip())
    if not src_path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de respaldo: {backup_path}")
    # Verify SQLite integrity before replacing active DB
    check_conn = sqlite3.connect(str(src_path), timeout=10.0)
    try:
        chk = check_conn.execute("PRAGMA integrity_check").fetchone()
        if not chk or chk[0].lower() != "ok":
            raise ValueError("El archivo de respaldo no pasó la verificación de integridad SQLite.")
        has_snaps = check_conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='snapshots'"
        ).fetchone()
        if not has_snaps:
            raise ValueError("El respaldo no contiene la estructura de historial de Centro Jefatura.")
    finally:
        check_conn.close()

    db_path = get_db_path(data_dir)
    if db_path.is_file():
        create_backup(data_dir, reason="pre_restore")

    src = sqlite3.connect(str(src_path), timeout=15.0)
    dst = sqlite3.connect(str(db_path), timeout=15.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    return {"restored_from": src_path.name, "snapshots_count": len(list_snapshots(data_dir, limit=200))}
