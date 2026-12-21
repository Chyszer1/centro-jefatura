"""Local versioned SQLite history & student dossier store for Centro Jefatura.

Privacy & architecture notes:
- Stores data strictly locally inside DATA_DIR (never in repo or shared drives).
- Keeps JSON interchange format untouched for scripts/generar.cjs.
- Uses versioned DDL migrations and sqlite3.Connection.backup() for safe hot backups.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import math
import sqlite3
from typing import Any, Iterator
import zipfile

import lirmi_exports

SCHEMA_VERSION = 4

DEFAULT_ALERT_RULES: list[dict[str, Any]] = [
    {
        "rule_key": "grade_low",
        "dimension": "rendimiento",
        "label": "Promedio general bajo umbral",
        "enabled": 1,
        "threshold": 4.0,
        "secondary_threshold": 0.0,
        "description": "Genera alerta si el promedio general verificado es menor que el umbral configurado.",
    },
    {
        "rule_key": "subjects_insufficient",
        "dimension": "rendimiento",
        "label": "Múltiples asignaturas bajo 4,0",
        "enabled": 1,
        "threshold": 2.0,
        "secondary_threshold": 4.0,
        "description": "Alerta si el estudiante tiene N o más asignaturas con nota numérica bajo el mínimo.",
    },
    {
        "rule_key": "grade_drop",
        "dimension": "rendimiento",
        "label": "Caída relevante de promedio entre cortes",
        "enabled": 1,
        "threshold": 0.5,
        "secondary_threshold": 0.0,
        "description": "Alerta si el promedio general bajó al menos X décimas respecto al corte anterior compatible.",
    },
    {
        "rule_key": "attendance_critical",
        "dimension": "asistencia",
        "label": "Asistencia oficial crítica (<85%)",
        "enabled": 1,
        "threshold": 85.0,
        "secondary_threshold": 0.0,
        "description": "Alerta alta si la asistencia oficial verificada está bajo el mínimo legal de promoción.",
    },
    {
        "rule_key": "attendance_preventive",
        "dimension": "asistencia",
        "label": "Asistencia oficial preventiva (<90%)",
        "enabled": 1,
        "threshold": 90.0,
        "secondary_threshold": 85.0,
        "description": "Alerta preventiva si la asistencia verificada está entre el mínimo crítico y este umbral.",
    },
    {
        "rule_key": "tardies_high",
        "dimension": "puntualidad",
        "label": "Atrasos acumulados reiterados",
        "enabled": 1,
        "threshold": 5.0,
        "secondary_threshold": 0.0,
        "description": "Alerta si los atrasos verificados en el período igualan o superan el umbral.",
    },
    {
        "rule_key": "convivencia_neg",
        "dimension": "convivencia",
        "label": "Acumulación de registros negativos",
        "enabled": 1,
        "threshold": 3.0,
        "secondary_threshold": 0.0,
        "description": "Alerta si las anotaciones negativas verificadas igualan o superan el umbral.",
    },
    {
        "rule_key": "commitment_overdue",
        "dimension": "compromisos",
        "label": "Compromiso local vencido",
        "enabled": 1,
        "threshold": 0.0,
        "secondary_threshold": 0.0,
        "description": "Alerta cuando existe un compromiso activo cuya fecha de vencimiento ya pasó.",
    },
]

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
    (
        2,
        "Fase 3 Jefatura activa: reglas de alertas, alertas deduplicadas, entrevistas, compromisos y derivaciones",
        [
            """
            CREATE TABLE IF NOT EXISTS alert_rules_config (
                rule_key TEXT PRIMARY KEY,
                dimension TEXT NOT NULL,
                label TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                threshold REAL NOT NULL DEFAULT 0,
                secondary_threshold REAL NOT NULL DEFAULT 0,
                description TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS student_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                student_key TEXT NOT NULL,
                student_name TEXT NOT NULL,
                rule_key TEXT NOT NULL,
                dimension TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'media',
                period TEXT NOT NULL,
                period_norm TEXT NOT NULL,
                evidence TEXT NOT NULL,
                source_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
                event_ref TEXT NOT NULL DEFAULT '',
                next_action TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                snooze_until TEXT NOT NULL DEFAULT '',
                dismiss_reason TEXT NOT NULL DEFAULT '',
                resolution_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(course_id, student_key, rule_key, period_norm)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS student_interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                student_key TEXT NOT NULL,
                student_name TEXT NOT NULL,
                interview_date TEXT NOT NULL,
                participants TEXT NOT NULL DEFAULT '',
                responsible TEXT NOT NULL DEFAULT 'Docente jefe',
                topic TEXT NOT NULL,
                linked_event_ref TEXT NOT NULL DEFAULT '',
                notes_local TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'scheduled',
                next_review_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS student_commitments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                student_key TEXT NOT NULL,
                student_name TEXT NOT NULL,
                interview_id INTEGER REFERENCES student_interviews(id) ON DELETE SET NULL,
                alert_id INTEGER REFERENCES student_alerts(id) ON DELETE SET NULL,
                responsible TEXT NOT NULL DEFAULT 'Estudiante / Apoderado',
                action_text TEXT NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                outcome_note TEXT NOT NULL DEFAULT '',
                outcome_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
                next_review_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS student_referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                student_key TEXT NOT NULL,
                student_name TEXT NOT NULL,
                target_area TEXT NOT NULL,
                referral_date TEXT NOT NULL,
                reason_summary TEXT NOT NULL,
                linked_event_ref TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                next_review_date TEXT NOT NULL DEFAULT '',
                outcome_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_alerts_course_status ON student_alerts(course_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_commitments_due ON student_commitments(status, due_date)",
            "CREATE INDEX IF NOT EXISTS idx_interviews_date ON student_interviews(status, interview_date)",
        ],
    ),
    (
        3,
        "Fase 3.1: huellas v2, revisiones del mismo corte, orden cronológico, vínculos ambiguos y aislamiento curso/año",
        [
            "ALTER TABLE courses ADD COLUMN archived INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE students ADD COLUMN alias_key TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE students ADD COLUMN institution_id INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE students ADD COLUMN school_year INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE students ADD COLUMN course_id INTEGER",
            "ALTER TABLE snapshots ADD COLUMN cutoff_iso TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE snapshots ADD COLUMN start_iso TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE snapshots ADD COLUMN hash_version INTEGER NOT NULL DEFAULT 2",
            "ALTER TABLE snapshots ADD COLUMN revision_of_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL",
            "ALTER TABLE snapshots ADD COLUMN revision_no INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE snapshots ADD COLUMN is_latest_revision INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE snapshot_events ADD COLUMN run_hash TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE snapshot_events ADD COLUMN link_status TEXT NOT NULL DEFAULT 'matched'",
            "ALTER TABLE snapshot_events ADD COLUMN candidate_ids_json TEXT NOT NULL DEFAULT '[]'",
            "ALTER TABLE snapshot_events ADD COLUMN rectified_note TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE student_alerts ADD COLUMN source_cutoff_iso TEXT NOT NULL DEFAULT ''",
            """
            CREATE TABLE IF NOT EXISTS snapshot_link_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL REFERENCES snapshot_events(id) ON DELETE CASCADE,
                old_student_id INTEGER,
                new_student_id INTEGER,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_snapshots_chron ON snapshots(course_id, is_latest_revision, cutoff_iso DESC, id DESC)",
            "CREATE INDEX IF NOT EXISTS idx_events_link_status ON snapshot_events(link_status, snapshot_id)",
        ],
    ),
    (
        4,
        "Fase 4: origen de días trabajados/asistidos, reconocimientos con historial y metas colectivas/orientación",
        [
            "ALTER TABLE snapshot_indicators ADD COLUMN working_days_origin TEXT NOT NULL DEFAULT ''",
            """
            CREATE TABLE IF NOT EXISTS student_recognitions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                baseline_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                student_key TEXT NOT NULL,
                student_name TEXT NOT NULL,
                category TEXT NOT NULL,
                basis_summary TEXT NOT NULL,
                metric_value REAL,
                is_manual INTEGER NOT NULL DEFAULT 0,
                tie_group INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'suggested',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(snapshot_id, student_key, category)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS course_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'meta_colectiva',
                target_description TEXT NOT NULL DEFAULT '',
                activity_plan TEXT NOT NULL DEFAULT '',
                next_review_date TEXT NOT NULL DEFAULT '',
                meeting_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
                status TEXT NOT NULL DEFAULT 'active',
                review_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_recog_course_status ON student_recognitions(course_id, status, snapshot_id)",
            "CREATE INDEX IF NOT EXISTS idx_goals_course_status ON course_goals(course_id, status, next_review_date)",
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
    """Normalized v2 hash invariant to row ordering/download paths while capturing subjects, event dates/details, coverage & provenance."""
    det = details or {}

    def _stable_student_row(st: dict[str, Any]) -> dict[str, Any]:
        subjs = st.get("subjects") or {}
        subj_pairs = sorted((str(k), v) for k, v in subjs.items())
        if st.get("working_days_origin"):
            row_out_origin = str(st.get("working_days_origin"))
        else:
            row_out_origin = ""
        base_dict = {
            "name_norm": lirmi_exports.norm_name(st.get("name", "")),
            "run_hash": str(st.get("run_hash") or ""),
            "n_lista": st.get("n_lista"),
            "grade": st.get("grade"),
            "grade_s1": st.get("grade_s1"),
            "grade_s2": st.get("grade_s2"),
            "att": st.get("attendance"),
            "att_st": st.get("att_status_kind", ""),
            "wd": st.get("working_days"),
            "ad": st.get("attended_days"),
            "abs": st.get("absences"),
            "abs_st": st.get("absences_status", ""),
            "med": st.get("medical_leaves"),
            "med_ap": st.get("medical_appts"),
            "jus": st.get("justified_days"),
            "unjus": st.get("unjustified_days"),
            "pos": st.get("positive"),
            "neg": st.get("negative"),
            "obs": st.get("observations"),
            "ent": st.get("interviews"),
            "ann_st": st.get("annotations_status", ""),
            "tar": st.get("tardies"),
            "tar_jus": st.get("tardies_justified"),
            "tar_time": str(st.get("tardies_time") or ""),
            "tar_st": st.get("tardies_status", ""),
            "risk": str(st.get("risk_alert") or ""),
            "risk_ins": str(st.get("risk_insufficient") or ""),
            "risk_st": st.get("risk_status", ""),
            "subjects": subj_pairs,
        }
        if row_out_origin:
            base_dict["wd_origin"] = row_out_origin
        return base_dict

    detail_rows = det.get("students_detail") or []
    if detail_rows:
        ind_compact = [_stable_student_row(st) for st in detail_rows]
    else:
        ind_compact = [_stable_student_row(st) for st in (report.get("students") or [])]

    ind_compact.sort(
        key=lambda x: (
            x["name_norm"],
            x["run_hash"],
            x["n_lista"] if x["n_lista"] is not None else -1,
            json.dumps(x, ensure_ascii=False, sort_keys=True),
        )
    )

    ann_norm = sorted(
        [
            {
                "student_norm": lirmi_exports.norm_name(ev.get("student", "")),
                "run_hash": str(ev.get("run_hash") or ""),
                "date": str(ev.get("date") or ""),
                "kind": str(ev.get("kind") or ""),
                "type": str(ev.get("type") or ""),
                "motivo": str(ev.get("motivo") or ""),
                "category": str(ev.get("category") or ""),
                "author": str(ev.get("author") or ""),
                "subject": str(ev.get("subject") or ""),
                "detail": str(ev.get("detail") or ""),
                "agreements": str(ev.get("agreements") or ""),
            }
            for ev in (det.get("annotations_records") or [])
        ],
        key=lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True),
    )

    abs_norm = sorted(
        [
            {
                "student_norm": lirmi_exports.norm_name(ev.get("student", "")),
                "run_hash": str(ev.get("run_hash") or ""),
                "date": str(ev.get("date") or ""),
                "motivo": str(ev.get("motivo") or ""),
                "justified_by": str(ev.get("justified_by") or ""),
                "is_justified": str(ev.get("is_justified") or ""),
                "is_medical_leave": str(ev.get("is_medical_leave") or ""),
            }
            for ev in ((det.get("attendance_summary") or {}).get("absence_records") or [])
        ],
        key=lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True),
    )

    reconcil_src = sorted(
        [
            {
                "key": str(s.get("key") or ""),
                "status": str(s.get("status") or ""),
                "rows_read": int(s.get("rows_read") or 0),
                "matched": int(s.get("matched") or 0),
                "unmatched": len(s.get("unmatched_base") or []) + len(s.get("extra_in_source") or []),
                "dups": len(s.get("duplicates") or []),
                "ambig": len(s.get("ambiguities") or []),
            }
            for s in ((det.get("reconciliation") or {}).get("sources") or [])
        ],
        key=lambda x: x["key"],
    )

    payload = {
        "hash_v": 2,
        "course": lirmi_exports.norm_text(report.get("course", "")),
        "period": lirmi_exports.norm_text(report.get("period", "")),
        "cutoff": str(report.get("cutoff") or "").strip(),
        "start_date": str(det.get("start_date") or "").strip(),
        "is_annual": bool(det.get("is_annual")),
        "classGrade": report.get("classGrade"),
        "classAttendance": report.get("classAttendance"),
        "positive": report.get("positive"),
        "negative": report.get("negative"),
        "tardies_summary": det.get("tardies_summary"),
        "withdrawn": sorted(lirmi_exports.norm_name(w) for w in (det.get("withdrawn_names") or [])),
        "students": ind_compact,
        "annotations": ann_norm,
        "absences": abs_norm,
        "sources": reconcil_src,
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
        _seed_alert_rules(conn)
        if cur_ver < 3:
            _post_v3_backfill(conn)
        if cur_ver < 4:
            _post_v4_backfill(conn)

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


def _post_v3_backfill(conn: sqlite3.Connection) -> None:
    """Populate v3 chronological, revision, scope, and verified-hash columns without fabricating missing fields."""
    snaps = conn.execute(
        "SELECT id, course_id, period_norm, cutoff, start_date, content_hash, report_json, details_meta_json FROM snapshots ORDER BY id ASC"
    ).fetchall()
    groups: dict[tuple[int, str, str], list[sqlite3.Row]] = {}
    for s in snaps:
        c_iso = _to_iso_cmp(s["cutoff"])
        st_iso = _to_iso_cmp(s["start_date"])
        conn.execute("UPDATE snapshots SET cutoff_iso = ?, start_iso = ? WHERE id = ?", (c_iso, st_iso, s["id"]))
        groups.setdefault((int(s["course_id"]), str(s["period_norm"]), str(s["cutoff"])), []).append(s)

    for _gk, items in groups.items():
        root_id = int(items[0]["id"])
        for idx, it in enumerate(items):
            rev_of = root_id if idx > 0 else None
            is_last = 1 if idx == len(items) - 1 else 0
            conn.execute(
                "UPDATE snapshots SET revision_of_snapshot_id = ?, revision_no = ?, is_latest_revision = ? WHERE id = ?",
                (rev_of, idx + 1, is_last, it["id"]),
            )

    # Populate source_cutoff_iso on alerts from source_snapshot_id
    conn.execute(
        """
        UPDATE student_alerts
        SET source_cutoff_iso = COALESCE(
            (SELECT s.cutoff_iso FROM snapshots s WHERE s.id = student_alerts.source_snapshot_id),
            ''
        )
        WHERE source_cutoff_iso = ''
        """
    )

    # Populate course/year scope metadata on single-course legacy student rows
    st_rows = conn.execute("SELECT id, run_hash FROM students WHERE course_id IS NULL").fetchall()
    for sr in st_rows:
        enr = conn.execute(
            """
            SELECT e.course_id, c.school_year, COALESCE(c.institution_id, 0) AS institution_id
            FROM enrollments e JOIN courses c ON c.id = e.course_id
            WHERE e.student_id = ?
            ORDER BY e.last_seen_at DESC LIMIT 1
            """,
            (sr["id"],),
        ).fetchone()
        if enr:
            conn.execute(
                "UPDATE students SET course_id = ?, school_year = ?, institution_id = ? WHERE id = ?",
                (enr["course_id"], enr["school_year"], enr["institution_id"], sr["id"]),
            )

    # Mark snapshots without complete stored detail/event structure as legacy hash_version = 1
    for s in snaps:
        inds = conn.execute("SELECT provenance_json, subjects_json FROM snapshot_indicators WHERE snapshot_id = ?", (s["id"],)).fetchall()
        has_complete_inds = bool(inds) and any(
            (r["provenance_json"] and r["provenance_json"] != "{}") or (r["subjects_json"] and r["subjects_json"] != "{}")
            for r in inds
        )
        conn.execute(
            "UPDATE snapshots SET hash_version = ? WHERE id = ?",
            (2 if has_complete_inds else 1, s["id"]),
        )


def _post_v4_backfill(conn: sqlite3.Connection) -> None:
    """Persist working_days_origin metadata on existing v1-v3 indicators without altering official counts."""
    conn.execute(
        """
        UPDATE snapshot_indicators
        SET working_days_origin = CASE
            WHEN working_days IS NOT NULL AND attended_days IS NOT NULL THEN 'reconstructed_from_pct_and_absences'
            ELSE 'missing'
        END
        WHERE working_days_origin = ''
        """
    )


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
    course_id: int | None = None,
    school_year: int = 0,
    institution_id: int | None = None,
) -> int:
    n_norm = lirmi_exports.norm_name(name)
    inst_val = int(institution_id) if institution_id else 0
    cid_val = int(course_id) if course_id else None

    if run_hash:
        row = conn.execute(
            """
            SELECT id, canonical_name, run_hash, institution_id
            FROM students
            WHERE (student_key = ? OR run_hash = ? OR alias_key = ?)
              AND (institution_id = 0 OR institution_id = ?)
            LIMIT 1
            """,
            (student_key, run_hash, student_key, inst_val),
        ).fetchone()
        if row:
            if name and (row["canonical_name"] != name or not row["run_hash"] or (inst_val and not row["institution_id"])):
                conn.execute(
                    """
                    UPDATE students
                    SET canonical_name = ?, name_norm = ?,
                        run_hash = CASE WHEN run_hash = '' THEN ? ELSE run_hash END,
                        institution_id = CASE WHEN institution_id = 0 THEN ? ELSE institution_id END,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (name, n_norm, run_hash, inst_val, now_str, row["id"]),
                )
            return int(row["id"])
        cand_key = student_key
        if conn.execute("SELECT 1 FROM students WHERE student_key = ?", (cand_key,)).fetchone():
            cand_key = f"inst{inst_val}:{student_key}"
        cur = conn.execute(
            """
            INSERT INTO students(student_key, alias_key, run_hash, canonical_name, name_norm, institution_id, school_year, course_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (cand_key, student_key, run_hash, name, n_norm, inst_val, int(school_year), cid_val, now_str, now_str),
        )
        return int(cur.lastrowid)

    # Non-RUN student keys stay strictly scoped to their active course/year so homonyms never collide across courses or years
    if cid_val is not None:
        scoped = conn.execute(
            """
            SELECT id, canonical_name
            FROM students
            WHERE (student_key = ? OR alias_key = ?) AND course_id = ?
            LIMIT 1
            """,
            (student_key, student_key, cid_val),
        ).fetchone()
        if scoped:
            if name and scoped["canonical_name"] != name:
                conn.execute(
                    "UPDATE students SET canonical_name = ?, name_norm = ?, updated_at = ? WHERE id = ?",
                    (name, n_norm, now_str, scoped["id"]),
                )
            return int(scoped["id"])

    existing_global = conn.execute(
        "SELECT id, canonical_name, course_id FROM students WHERE student_key = ?",
        (student_key,),
    ).fetchone()
    if existing_global:
        ex_cid = existing_global["course_id"]
        other_enr = None
        if cid_val is not None:
            other_enr = conn.execute(
                "SELECT course_id FROM enrollments WHERE student_id = ? AND course_id != ? LIMIT 1",
                (existing_global["id"], cid_val),
            ).fetchone()
        if (ex_cid is None or ex_cid == cid_val) and not other_enr:
            conn.execute(
                """
                UPDATE students
                SET canonical_name = COALESCE(NULLIF(?, ''), canonical_name),
                    name_norm = ?,
                    course_id = COALESCE(course_id, ?),
                    school_year = CASE WHEN school_year = 0 THEN ? ELSE school_year END,
                    institution_id = CASE WHEN institution_id = 0 THEN ? ELSE institution_id END,
                    updated_at = ?
                WHERE id = ?
                """,
                (name, n_norm, cid_val, int(school_year), inst_val, now_str, existing_global["id"]),
            )
            return int(existing_global["id"])

    db_key = f"c{cid_val}:{student_key}" if (existing_global and cid_val is not None) else student_key
    if conn.execute("SELECT 1 FROM students WHERE student_key = ?", (db_key,)).fetchone():
        db_key = f"c{cid_val}:{school_year}:{student_key}"
    cur = conn.execute(
        """
        INSERT INTO students(student_key, alias_key, run_hash, canonical_name, name_norm, institution_id, school_year, course_id, created_at, updated_at)
        VALUES (?, ?, '', ?, ?, ?, ?, ?, ?, ?)
        """,
        (db_key, student_key, name, n_norm, inst_val, int(school_year), cid_val, now_str, now_str),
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
    cutoff_str = str(report.get("cutoff") or "").strip()
    start_str = str(det.get("start_date") or "").strip()
    cutoff_iso = _to_iso_cmp(cutoff_str)
    start_iso = _to_iso_cmp(start_str)

    later_snap_ids: list[int] = []
    with _connect(db_path) as conn:
        course_id = _upsert_course(
            conn,
            school_name=school_name,
            institution_id=institution_id,
            course_name=report["course"],
            school_year=school_year,
        )
        existing = conn.execute(
            "SELECT id, revision_no, revision_of_snapshot_id FROM snapshots WHERE course_id = ? AND period_norm = ? AND cutoff = ? AND content_hash = ?",
            (course_id, p_norm, cutoff_str, c_hash),
        ).fetchone()
        if existing:
            return {
                "snapshot_id": int(existing["id"]),
                "deduplicated": True,
                "course_id": course_id,
                "revision_no": int(existing["revision_no"] or 1),
            }

        prior_same_cut = conn.execute(
            "SELECT id, revision_no, revision_of_snapshot_id FROM snapshots WHERE course_id = ? AND period_norm = ? AND cutoff = ? ORDER BY revision_no ASC, id ASC",
            (course_id, p_norm, cutoff_str),
        ).fetchall()
        revision_of_id: int | None = None
        revision_no = 1
        if prior_same_cut:
            revision_of_id = int(prior_same_cut[0]["revision_of_snapshot_id"] or prior_same_cut[0]["id"])
            revision_no = max(int(r["revision_no"] or 1) for r in prior_same_cut) + 1
            conn.execute(
                "UPDATE snapshots SET is_latest_revision = 0 WHERE course_id = ? AND period_norm = ? AND cutoff = ?",
                (course_id, p_norm, cutoff_str),
            )

        details_meta = {
            k: v
            for k, v in det.items()
            if k not in ("annotations_records", "students_detail")
        }
        cur = conn.execute(
            """
            INSERT INTO snapshots(
                course_id, period, period_norm, cutoff, cutoff_iso, start_date, start_iso, extracted_at,
                content_hash, hash_version, revision_of_snapshot_id, revision_no, is_latest_revision,
                is_partial, source_label, class_grade, class_attendance, positive, negative,
                student_count, report_json, details_meta_json, sync_meta_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 2, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                course_id,
                report["period"],
                p_norm,
                cutoff_str,
                cutoff_iso,
                start_str,
                start_iso,
                now_str,
                c_hash,
                revision_of_id,
                revision_no,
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

        run_to_sid: dict[str, int] = {}
        name_to_sids: dict[str, list[int]] = {}
        token_to_sids: dict[str, list[int]] = {}
        name_counts: dict[str, int] = {}
        for dr in detail_rows:
            dn = lirmi_exports.norm_name(dr.get("name", ""))
            if dn:
                name_counts[dn] = name_counts.get(dn, 0) + 1
        dup_names = {
            lirmi_exports.norm_name(x)
            for s_item in reconcil_sources
            for x in (s_item.get("duplicates") or [])
        } | {dn for dn, cnt in name_counts.items() if cnt > 1}

        for row in detail_rows:
            sname = str(row.get("name") or "").strip()
            if not sname:
                continue
            skey = str(row.get("student_key") or f"name:{lirmi_exports.norm_name(sname)}")
            r_hash = str(row.get("run_hash") or "")
            if not r_hash and (skey.startswith("runh:") or skey.startswith("ihash:")):
                r_hash = skey
            sid = _upsert_student(
                conn,
                student_key=skey,
                run_hash=r_hash,
                name=sname,
                now_str=now_str,
                course_id=course_id,
                school_year=school_year,
                institution_id=institution_id,
            )
            _upsert_enrollment(
                conn,
                course_id=course_id,
                student_id=sid,
                n_lista=row.get("n_lista"),
                status="active",
                now_str=now_str,
            )
            if r_hash:
                run_to_sid[r_hash] = sid
            n_key = lirmi_exports.norm_name(sname)
            t_key = lirmi_exports.name_token_key(sname)
            if n_key:
                name_to_sids.setdefault(n_key, [])
                if sid not in name_to_sids[n_key]:
                    name_to_sids[n_key].append(sid)
            if t_key:
                token_to_sids.setdefault(t_key, [])
                if sid not in token_to_sids[t_key]:
                    token_to_sids[t_key].append(sid)

            wd_origin = str(
                row.get("working_days_origin")
                or ("reconstructed_from_pct_and_absences" if (row.get("working_days") is not None and row.get("attended_days") is not None) else "missing")
            )
            provenance = {
                "att": row.get("att_status_kind", ""),
                "abs": row.get("absences_status", ""),
                "ann": row.get("annotations_status", ""),
                "tar": row.get("tardies_status", ""),
                "risk": row.get("risk_status", ""),
                "days_origin": wd_origin,
            }
            conn.execute(
                """
                INSERT INTO snapshot_indicators(
                    snapshot_id, student_id, student_name, n_lista, grade, grade_s1, grade_s2,
                    attendance, attendance_with_medical, attendance_with_justified, working_days, attended_days, working_days_origin,
                    absences, medical_leaves, justified_days, unjustified_days,
                    positive, negative, observations, interviews,
                    tardies, tardies_justified, tardies_time, risk_alert, risk_insufficient,
                    subjects_json, provenance_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    wd_origin,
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
                wid = _upsert_student(
                    conn,
                    student_key=w_key,
                    run_hash="",
                    name=wname,
                    now_str=now_str,
                    course_id=course_id,
                    school_year=school_year,
                    institution_id=institution_id,
                )
                _upsert_enrollment(conn, course_id=course_id, student_id=wid, n_lista=None, status="withdrawn", now_str=now_str)

        def _match_event_student(rec_item: dict[str, Any], st_name: str) -> tuple[int | None, str, str, list[int]]:
            ev_rhash = str(rec_item.get("run_hash") or "").strip()
            if ev_rhash and ev_rhash in run_to_sid:
                return run_to_sid[ev_rhash], ev_rhash, "matched", []
            n_norm = lirmi_exports.norm_name(st_name)
            if not n_norm or n_norm == lirmi_exports.norm_name("Registro general del curso"):
                return None, ev_rhash, "course_general", []
            exact_cands = name_to_sids.get(n_norm) or []
            if len(exact_cands) == 1 and n_norm not in dup_names:
                return exact_cands[0], ev_rhash, "matched", []
            if len(exact_cands) > 1 or n_norm in dup_names:
                return None, ev_rhash, "ambiguous", exact_cands
            tok_cands = token_to_sids.get(lirmi_exports.name_token_key(st_name)) or []
            if len(tok_cands) == 1:
                return tok_cands[0], ev_rhash, "matched", []
            if len(tok_cands) > 1:
                return None, ev_rhash, "ambiguous", tok_cands
            return None, ev_rhash, "unlinked", []

        # Deduplicated events (annotations + absences) sorted stably to avoid row-order hash churn
        ann_occ: dict[str, int] = {}
        for rec in (det.get("annotations_records") or []):
            st_name = str(rec.get("student") or "")
            sid, ev_rhash, l_status, cands = _match_event_student(rec, st_name)
            base_sig = json.dumps(rec, ensure_ascii=False, sort_keys=True)
            ann_occ[base_sig] = ann_occ.get(base_sig, 0) + 1
            raw_sig = f"{ann_occ[base_sig]}|{base_sig}"
            ehash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:20]
            conn.execute(
                """
                INSERT OR IGNORE INTO snapshot_events(
                    snapshot_id, student_id, student_name, run_hash, link_status, candidate_ids_json,
                    event_kind, event_hash, event_date, category, title, author, subject, detail, agreements, extra_json
                ) VALUES (?, ?, ?, ?, ?, ?, 'annotation', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    sid,
                    st_name,
                    ev_rhash,
                    l_status,
                    json.dumps(cands),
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
        abs_occ: dict[str, int] = {}
        for rec in (att_sum.get("absence_records") or []):
            st_name = str(rec.get("student") or "")
            sid, ev_rhash, l_status, cands = _match_event_student(rec, st_name)
            base_sig = json.dumps(rec, ensure_ascii=False, sort_keys=True)
            abs_occ[base_sig] = abs_occ.get(base_sig, 0) + 1
            raw_sig = f"{abs_occ[base_sig]}|{base_sig}"
            ehash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:20]
            conn.execute(
                """
                INSERT OR IGNORE INTO snapshot_events(
                    snapshot_id, student_id, student_name, run_hash, link_status, candidate_ids_json,
                    event_kind, event_hash, event_date, category, title, author, subject, detail, agreements, extra_json
                ) VALUES (?, ?, ?, ?, ?, ?, 'absence', ?, ?, ?, ?, ?, '', '', '', ?)
                """,
                (
                    snapshot_id,
                    sid,
                    st_name,
                    ev_rhash,
                    l_status,
                    json.dumps(cands),
                    ehash,
                    str(rec.get("date") or ""),
                    "medical_leave" if rec.get("is_medical_leave") == "1" else ("justified" if rec.get("is_justified") == "1" else "unjustified"),
                    str(rec.get("motivo") or "Inasistencia"),
                    str(rec.get("justified_by") or ""),
                    json.dumps(rec, ensure_ascii=False),
                ),
            )

        if cutoff_iso:
            later_rows = conn.execute(
                """
                SELECT id FROM snapshots
                WHERE course_id = ? AND is_latest_revision = 1 AND cutoff_iso > ?
                ORDER BY cutoff_iso ASC, id ASC
                """,
                (course_id, cutoff_iso),
            ).fetchall()
            later_snap_ids = [int(r["id"]) for r in later_rows]

    evaluate_snapshot_alerts(data_dir, snapshot_id)
    for lid in later_snap_ids:
        evaluate_snapshot_alerts(data_dir, lid, is_backfill_recalc=True)
    return {
        "snapshot_id": snapshot_id,
        "deduplicated": False,
        "course_id": course_id,
        "revision_no": revision_no,
        "revision_of_snapshot_id": revision_of_id,
    }


def list_snapshots(
    data_dir: str,
    course_name: str = "",
    limit: int = 50,
    *,
    include_revisions: bool = True,
    school_year: int | None = None,
) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        sql = """
            SELECT s.id, s.course_id, c.course_name, c.school_name, c.school_year, c.archived,
                   s.period, s.period_norm, s.cutoff, s.cutoff_iso, s.start_date, s.start_iso, s.extracted_at,
                   s.content_hash, s.hash_version, s.revision_of_snapshot_id, s.revision_no, s.is_latest_revision,
                   s.is_partial, s.is_meeting_ref, s.meeting_label, s.source_label,
                   s.class_grade, s.class_attendance, s.positive, s.negative, s.student_count
            FROM snapshots s
            JOIN courses c ON c.id = s.course_id
        """
        clauses: list[str] = []
        params: list[Any] = []
        if course_name.strip():
            clauses.append("c.course_norm = ?")
            params.append(lirmi_exports.norm_text(course_name))
        if school_year is not None:
            clauses.append("c.school_year = ?")
            params.append(int(school_year))
        if not include_revisions:
            clauses.append("s.is_latest_revision = 1")
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY s.cutoff_iso DESC, s.revision_no DESC, s.id DESC LIMIT ?"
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
                    "archived": bool(r["archived"]),
                    "period": r["period"],
                    "cutoff": r["cutoff"],
                    "cutoff_iso": r["cutoff_iso"],
                    "start_date": r["start_date"],
                    "extracted_at": r["extracted_at"],
                    "content_hash": r["content_hash"][:12],
                    "hash_version": int(r["hash_version"] or 1),
                    "revision_of_snapshot_id": r["revision_of_snapshot_id"],
                    "revision_no": int(r["revision_no"] or 1),
                    "is_latest_revision": bool(r["is_latest_revision"]),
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
                    "working_days_origin": i["working_days_origin"] or prov.get("days_origin", ""),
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
        if sa["period_norm"] == sb["period_norm"] and str(sa["cutoff"] or "").strip() == str(sb["cutoff"] or "").strip():
            return {
                "compatible": False,
                "is_same_cutoff_revision": True,
                "reason": f"Ambos registros son revisiones del mismo corte ({sa['cutoff']}); no representan evolución temporal.",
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
    school_year: int | None = None,
    include_cross_year: bool = False,
) -> dict[str, Any] | None:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return None
    with _connect(db_path) as conn:
        target_cid: int | None = None
        if course_name.strip():
            c_sql = "SELECT id FROM courses WHERE course_norm = ?"
            c_params: list[Any] = [lirmi_exports.norm_text(course_name)]
            if school_year is not None:
                c_sql += " AND school_year = ?"
                c_params.append(int(school_year))
            c_sql += " ORDER BY school_year DESC, id DESC LIMIT 1"
            c_match = conn.execute(c_sql, c_params).fetchone()
            if c_match:
                target_cid = int(c_match["id"])

        st_row = None
        if student_key.strip():
            sk = student_key.strip()
            if target_cid is not None:
                st_row = conn.execute(
                    """
                    SELECT st.* FROM students st
                    LEFT JOIN enrollments e ON e.student_id = st.id AND e.course_id = ?
                    WHERE (st.student_key = ? OR st.alias_key = ?)
                      AND (e.course_id = ? OR st.course_id = ? OR st.run_hash != '')
                    ORDER BY CASE WHEN e.course_id = ? THEN 0 ELSE 1 END, st.id DESC LIMIT 1
                    """,
                    (target_cid, sk, sk, target_cid, target_cid, target_cid),
                ).fetchone()
            if not st_row:
                st_row = conn.execute(
                    "SELECT * FROM students WHERE student_key = ? OR alias_key = ? ORDER BY id DESC LIMIT 1",
                    (sk, sk),
                ).fetchone()
        if not st_row and student_name.strip():
            n_norm = lirmi_exports.norm_name(student_name)
            cands = conn.execute("SELECT * FROM students WHERE name_norm = ?", (n_norm,)).fetchall()
            if len(cands) == 1:
                st_row = cands[0]
            elif len(cands) > 1 and target_cid is not None:
                filtered = [
                    c
                    for c in cands
                    if conn.execute(
                        "SELECT 1 FROM enrollments WHERE student_id = ? AND course_id = ?",
                        (c["id"], target_cid),
                    ).fetchone()
                ]
                if len(filtered) == 1:
                    st_row = filtered[0]
        if not st_row:
            return None

        sid = int(st_row["id"])
        enr_sql = """
            SELECT e.n_lista, e.status, c.course_name, c.school_year, c.id AS course_id
            FROM enrollments e JOIN courses c ON c.id = e.course_id
            WHERE e.student_id = ?
        """
        enr_params: list[Any] = [sid]
        if target_cid is not None:
            enr_sql += " AND e.course_id = ?"
            enr_params.append(target_cid)
        enr_sql += " ORDER BY e.last_seen_at DESC LIMIT 1"
        enr = conn.execute(enr_sql, enr_params).fetchone()
        if not enr and target_cid is None:
            enr = conn.execute(
                """
                SELECT e.n_lista, e.status, c.course_name, c.school_year, c.id AS course_id
                FROM enrollments e JOIN courses c ON c.id = e.course_id
                WHERE e.student_id = ?
                ORDER BY e.last_seen_at DESC LIMIT 1
                """,
                (sid,),
            ).fetchone()

        active_cid = target_cid or (int(enr["course_id"]) if enr else None)
        allow_cross = bool(include_cross_year and st_row["run_hash"])
        course_scope_sql = ""
        scope_params: list[Any] = []
        if active_cid is not None and not allow_cross:
            course_scope_sql = " AND s.course_id = ?"
            scope_params = [active_cid]

        ind_rows = conn.execute(
            f"""
            SELECT si.*, s.period, s.cutoff, s.cutoff_iso, s.start_date, s.extracted_at, s.is_partial,
                   s.is_meeting_ref, s.meeting_label, s.revision_no, c.course_name
            FROM snapshot_indicators si
            JOIN snapshots s ON s.id = si.snapshot_id
            JOIN courses c ON c.id = s.course_id
            WHERE si.student_id = ? AND s.is_latest_revision = 1 {course_scope_sql}
            ORDER BY s.cutoff_iso ASC, s.id ASC
            """,
            [sid, *scope_params],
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
                    "revision_no": int(r["revision_no"] or 1),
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

        # Deduplicated timeline across latest-revision snapshots in scope
        ev_rows = conn.execute(
            f"""
            SELECT ev.*, s.cutoff, s.period
            FROM snapshot_events ev
            JOIN snapshots s ON s.id = ev.snapshot_id
            WHERE ev.student_id = ? AND s.is_latest_revision = 1 {course_scope_sql}
            ORDER BY s.cutoff_iso DESC, ev.snapshot_id DESC, ev.id DESC
            """,
            [sid, *scope_params],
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
                    "event_ref": f"{ev['event_kind']}:{ev['event_hash']}",
                    "category": ev["category"],
                    "date": ev["event_date"],
                    "title": ev["title"],
                    "subject": ev["subject"],
                    "author": ev["author"],
                    "detail": ev["detail"],
                    "agreements": ev["agreements"],
                    "cutoff": ev["cutoff"],
                    "link_status": ev["link_status"] or "matched",
                }
            )
        timeline.sort(key=lambda item: _dmy_sort_key(item.get("date", "")), reverse=True)

        f_sql = " AND course_id = ?" if (active_cid is not None and not allow_cross) else ""
        f_params: list[Any] = [st_row["student_key"]]
        if f_sql:
            f_params.append(active_cid)
        alerts_rows = conn.execute(
            f"SELECT * FROM student_alerts WHERE student_key = ?{f_sql} ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'reviewed' THEN 1 WHEN 'snoozed' THEN 2 ELSE 3 END, id DESC",
            f_params,
        ).fetchall()
        interviews_rows = conn.execute(
            f"SELECT * FROM student_interviews WHERE student_key = ?{f_sql} ORDER BY id DESC",
            f_params,
        ).fetchall()
        commitments_rows = conn.execute(
            f"SELECT * FROM student_commitments WHERE student_key = ?{f_sql} ORDER BY id DESC",
            f_params,
        ).fetchall()
        referrals_rows = conn.execute(
            f"SELECT * FROM student_referrals WHERE student_key = ?{f_sql} ORDER BY id DESC",
            f_params,
        ).fetchall()

        latest = history[-1] if history else None
        return {
            "student": {
                "student_key": st_row["student_key"],
                "name": st_row["canonical_name"],
                "course": enr["course_name"] if enr else course_name,
                "school_year": enr["school_year"] if enr else school_year,
                "n_lista": enr["n_lista"] if enr else None,
                "status": enr["status"] if enr else "active",
                "has_verified_identity": bool(st_row["run_hash"]),
            },
            "latest": latest,
            "history": history,
            "subjects_evolution": subjects_evolution,
            "timeline": timeline,
            "alerts": [dict(r) for r in alerts_rows],
            "interviews": [dict(r) for r in interviews_rows],
            "commitments": [dict(r) for r in commitments_rows],
            "referrals": [dict(r) for r in referrals_rows],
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


# ---------------------------------------------------------------------------
# Phase 3 · Active Jefatura: Configurable Rules, Alerts, Interviews, Commitments, Agenda
# ---------------------------------------------------------------------------


def _to_iso_cmp(date_str: str) -> str:
    s = (date_str or "").strip()
    if not s:
        return ""
    y, m, d = _dmy_sort_key(s)
    if y > 0:
        return f"{y:04d}-{m:02d}-{d:02d}"
    return ""


def _seed_alert_rules(conn: sqlite3.Connection) -> None:
    now = _now_iso()
    for r in DEFAULT_ALERT_RULES:
        conn.execute(
            """
            INSERT OR IGNORE INTO alert_rules_config(
                rule_key, dimension, label, enabled, threshold, secondary_threshold, description, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["rule_key"],
                r["dimension"],
                r["label"],
                int(r["enabled"]),
                float(r["threshold"]),
                float(r["secondary_threshold"]),
                r["description"],
                now,
            ),
        )


def get_alert_rules(data_dir: str) -> list[dict[str, Any]]:
    db_path = ensure_initialized(data_dir)
    with _connect(db_path) as conn:
        _seed_alert_rules(conn)
        rows = conn.execute("SELECT * FROM alert_rules_config ORDER BY rowid ASC").fetchall()
        return [
            {
                "rule_key": r["rule_key"],
                "dimension": r["dimension"],
                "label": r["label"],
                "enabled": bool(r["enabled"]),
                "threshold": r["threshold"],
                "secondary_threshold": r["secondary_threshold"],
                "description": r["description"],
            }
            for r in rows
        ]


def save_alert_rules(data_dir: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        _seed_alert_rules(conn)
        for item in rules:
            rkey = str(item.get("rule_key") or "").strip()
            if not rkey:
                continue
            enabled = 1 if item.get("enabled", True) else 0
            thr = float(item.get("threshold") or 0.0)
            sec = float(item.get("secondary_threshold") or 0.0)
            conn.execute(
                "UPDATE alert_rules_config SET enabled = ?, threshold = ?, secondary_threshold = ?, updated_at = ? WHERE rule_key = ?",
                (enabled, thr, sec, now, rkey),
            )
    snaps = list_snapshots(data_dir, limit=1)
    if snaps:
        evaluate_snapshot_alerts(data_dir, snaps[0]["id"])
    return get_alert_rules(data_dir)


def _upsert_alert_row(
    conn: sqlite3.Connection,
    *,
    course_id: int,
    student_id: int | None,
    student_key: str,
    student_name: str,
    rule_key: str,
    dimension: str,
    severity: str,
    period: str,
    period_norm: str,
    evidence: str,
    snapshot_id: int | None,
    event_ref: str,
    next_action: str,
    source_cutoff_iso: str = "",
    is_backfill_recalc: bool = False,
) -> None:
    now = _now_iso()
    today_iso = datetime.now().strftime("%Y-%m-%d")
    existing = conn.execute(
        """
        SELECT id, status, snooze_until, event_ref, source_cutoff_iso
        FROM student_alerts
        WHERE course_id = ? AND student_key = ? AND rule_key = ? AND period_norm = ?
        """,
        (course_id, student_key, rule_key, period_norm),
    ).fetchone()
    if not existing:
        conn.execute(
            """
            INSERT INTO student_alerts(
                course_id, student_id, student_key, student_name, rule_key, dimension,
                severity, period, period_norm, evidence, source_snapshot_id, source_cutoff_iso,
                event_ref, next_action, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
            """,
            (
                course_id,
                student_id,
                student_key,
                student_name,
                rule_key,
                dimension,
                severity,
                period,
                period_norm,
                evidence,
                snapshot_id,
                source_cutoff_iso,
                event_ref,
                next_action,
                now,
                now,
            ),
        )
        return

    cur_status = existing["status"]
    new_status = cur_status
    prev_cutoff_iso = str(existing["source_cutoff_iso"] or "")
    if cur_status == "snoozed":
        sn_iso = _to_iso_cmp(existing["snooze_until"] or "")
        if not sn_iso or today_iso > sn_iso:
            new_status = "open"
    elif cur_status in ("dismissed", "closed"):
        # Never automatically reopen docente-resolved alerts during retroactive backfill or same-cutoff recalculation
        if (
            not is_backfill_recalc
            and source_cutoff_iso
            and prev_cutoff_iso
            and source_cutoff_iso > prev_cutoff_iso
            and existing["event_ref"] != event_ref
        ):
            new_status = "open"

    conn.execute(
        """
        UPDATE student_alerts
        SET severity = ?, evidence = ?, source_snapshot_id = COALESCE(?, source_snapshot_id),
            source_cutoff_iso = CASE WHEN ? != '' THEN ? ELSE source_cutoff_iso END,
            event_ref = ?, status = ?, updated_at = ?
        WHERE id = ?
        """,
        (severity, evidence, snapshot_id, source_cutoff_iso, source_cutoff_iso, event_ref, new_status, now, existing["id"]),
    )


def evaluate_snapshot_alerts(data_dir: str, snapshot_id: int, *, is_backfill_recalc: bool = False) -> dict[str, Any]:
    """Evaluate local configurable rules chronologically without evaluating missing/ambiguous sources as favorable."""
    db_path = ensure_initialized(data_dir)
    today_iso = datetime.now().strftime("%Y-%m-%d")
    created_or_updated = 0

    with _connect(db_path) as conn:
        _seed_alert_rules(conn)
        snap = conn.execute(
            "SELECT s.*, c.school_year FROM snapshots s JOIN courses c ON c.id = s.course_id WHERE s.id = ?",
            (int(snapshot_id),),
        ).fetchone()
        if not snap:
            return {"evaluated": 0}

        rules = {
            r["rule_key"]: dict(r)
            for r in conn.execute("SELECT * FROM alert_rules_config").fetchall()
        }
        course_id = int(snap["course_id"])
        period = str(snap["period"])
        period_norm = str(snap["period_norm"])
        snap_cutoff_iso = str(snap["cutoff_iso"] or _to_iso_cmp(snap["cutoff"]))

        # Previous compatible snapshot ordered by effective cutoff date (excluding revisions of same cutoff)
        prev_candidates = conn.execute(
            """
            SELECT s.id, s.period, s.period_norm, s.cutoff, s.cutoff_iso
            FROM snapshots s JOIN courses c ON c.id = s.course_id
            WHERE s.course_id = ? AND c.school_year = ? AND s.is_latest_revision = 1 AND s.id != ?
            ORDER BY s.cutoff_iso DESC, s.revision_no DESC, s.id DESC
            """,
            (course_id, snap["school_year"], snap["id"]),
        ).fetchall()
        prev_map: dict[str, float] = {}
        target_fam = _period_family(period)
        compat_prev = None
        for p in prev_candidates:
            if _period_family(p["period"]) != target_fam:
                continue
            if p["period_norm"] == period_norm and str(p["cutoff"] or "").strip() == str(snap["cutoff"] or "").strip():
                continue
            p_iso = str(p["cutoff_iso"] or _to_iso_cmp(p["cutoff"]))
            if snap_cutoff_iso and p_iso:
                if p_iso < snap_cutoff_iso:
                    compat_prev = p
                    break
            elif int(p["id"]) < int(snap["id"]):
                compat_prev = p
                break
        if compat_prev:
            for pr in conn.execute(
                "SELECT st.student_key, si.grade FROM snapshot_indicators si JOIN students st ON st.id = si.student_id WHERE si.snapshot_id = ?",
                (compat_prev["id"],),
            ).fetchall():
                if pr["grade"] is not None:
                    prev_map[pr["student_key"]] = float(pr["grade"])

        rows = conn.execute(
            """
            SELECT si.*, st.student_key
            FROM snapshot_indicators si JOIN students st ON st.id = si.student_id
            WHERE si.snapshot_id = ?
            """,
            (snap["id"],),
        ).fetchall()

        for row in rows:
            skey = row["student_key"]
            sid = int(row["student_id"])
            sname = row["student_name"]
            prov = json.loads(row["provenance_json"] or "{}")
            subjs = json.loads(row["subjects_json"] or "{}")

            # 1. Rendimiento: grade_low
            r_gl = rules.get("grade_low")
            if r_gl and r_gl["enabled"] and row["grade"] is not None:
                g = float(row["grade"])
                if g < float(r_gl["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="grade_low",
                        dimension="rendimiento",
                        severity="alta",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"Promedio general {g:.1f} (< {float(r_gl['threshold']):.1f})",
                        snapshot_id=snap["id"],
                        event_ref=f"grade_low:{period_norm}",
                        next_action="Revisar asignaturas descendidas y citar entrevista de apoyo académico.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

            # 2. Rendimiento: subjects_insufficient
            r_si = rules.get("subjects_insufficient")
            if r_si and r_si["enabled"] and subjs:
                min_sub = float(r_si["secondary_threshold"] or 4.0)
                low_subjs = [
                    (k.replace("(**) ", ""), float(v))
                    for k, v in subjs.items()
                    if isinstance(v, (int, float)) and float(v) < min_sub
                ]
                if len(low_subjs) >= int(r_si["threshold"]):
                    sample = ", ".join(f"{n} ({val:.1f})" for n, val in low_subjs[:3])
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="subjects_insufficient",
                        dimension="rendimiento",
                        severity="alta" if len(low_subjs) >= 3 else "media",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"{len(low_subjs)} asignatura(s) bajo {min_sub:.1f}: {sample}",
                        snapshot_id=snap["id"],
                        event_ref=f"subjs_low:{len(low_subjs)}:{period_norm}",
                        next_action="Acordar plan de estudio focalizado en asignaturas críticas.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

            # 3. Rendimiento: grade_drop between compatible cuts
            r_gd = rules.get("grade_drop")
            if r_gd and r_gd["enabled"] and row["grade"] is not None and skey in prev_map:
                drop = round(prev_map[skey] - float(row["grade"]), 2)
                if drop >= float(r_gd["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="grade_drop",
                        dimension="rendimiento",
                        severity="media",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"Baja de -{drop:.1f} pts ({prev_map[skey]:.1f} → {float(row['grade']):.1f})",
                        snapshot_id=snap["id"],
                        event_ref=f"drop:{prev_map[skey]:.1f}->{float(row['grade']):.1f}",
                        next_action="Indagar causa de baja reciente en ficha y conversar con el estudiante.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

            # 4 & 5. Asistencia: never evaluate missing/empty/ambiguous attendance as favorable
            if row["attendance"] is not None and prov.get("att") not in ("ambiguous", "empty_cell", "unmatched", "source_missing"):
                att = float(row["attendance"])
                r_ac = rules.get("attendance_critical")
                r_ap = rules.get("attendance_preventive")
                if r_ac and r_ac["enabled"] and att < float(r_ac["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="attendance_critical",
                        dimension="asistencia",
                        severity="alta",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"Asistencia oficial {att:.1f}% (< {float(r_ac['threshold']):.0f}%)",
                        snapshot_id=snap["id"],
                        event_ref=f"att_crit:{period_norm}",
                        next_action="Revisar licencias médicas/justificaciones y citar a apoderado por riesgo de asistencia.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1
                elif r_ap and r_ap["enabled"] and att < float(r_ap["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="attendance_preventive",
                        dimension="asistencia",
                        severity="media",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"Asistencia oficial {att:.1f}% (zona preventiva < {float(r_ap['threshold']):.0f}%)",
                        snapshot_id=snap["id"],
                        event_ref=f"att_prev:{period_norm}",
                        next_action="Monitorear inasistencias recientes y enviar recordatorio preventivo.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

            # 6. Puntualidad: tardies_high (only if verified source present)
            r_tar = rules.get("tardies_high")
            if r_tar and r_tar["enabled"] and row["tardies"] is not None and prov.get("tar") not in ("source_missing", "ambiguous"):
                t_cnt = int(row["tardies"])
                if t_cnt >= int(r_tar["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="tardies_high",
                        dimension="puntualidad",
                        severity="alta" if t_cnt >= int(r_tar["threshold"]) * 2 else "media",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"{t_cnt} atraso(s) registrado(s) en {period}",
                        snapshot_id=snap["id"],
                        event_ref=f"tardies:{t_cnt}:{period_norm}",
                        next_action="Acordar rutina de llegada puntual con familia/apoderado.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

            # 7. Convivencia: convivencia_neg (only if verified annotations source present)
            r_cov = rules.get("convivencia_neg")
            if r_cov and r_cov["enabled"] and row["negative"] is not None and prov.get("ann") not in ("source_missing", "ambiguous"):
                neg_cnt = int(row["negative"])
                if neg_cnt >= int(r_cov["threshold"]):
                    _upsert_alert_row(
                        conn,
                        course_id=course_id,
                        student_id=sid,
                        student_key=skey,
                        student_name=sname,
                        rule_key="convivencia_neg",
                        dimension="convivencia",
                        severity="alta" if neg_cnt >= int(r_cov["threshold"]) + 2 else "media",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"{neg_cnt} anotación(es) negativa(s) en {period}",
                        snapshot_id=snap["id"],
                        event_ref=f"neg:{neg_cnt}:{period_norm}",
                        next_action="Revisar bitácora en Ficha y programar entrevista formativa.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

        # 8. Compromisos vencidos
        r_comp = rules.get("commitment_overdue")
        if r_comp and r_comp["enabled"]:
            c_rows = conn.execute(
                "SELECT * FROM student_commitments WHERE status IN ('pending', 'in_progress', 'rescheduled')"
            ).fetchall()
            for cr in c_rows:
                due_iso = _to_iso_cmp(cr["due_date"])
                if due_iso and due_iso < today_iso:
                    _upsert_alert_row(
                        conn,
                        course_id=int(cr["course_id"] or course_id),
                        student_id=cr["student_id"],
                        student_key=cr["student_key"],
                        student_name=cr["student_name"],
                        rule_key="commitment_overdue",
                        dimension="compromisos",
                        severity="alta",
                        period=period,
                        period_norm=period_norm,
                        evidence=f"Compromiso vencido el {cr['due_date']}: {cr['action_text'][:80]}",
                        snapshot_id=snap["id"],
                        event_ref=f"comp_overdue:{cr['id']}:{cr['due_date']}",
                        next_action="Registrar resultado en Ficha o reprogramar compromiso.",
                        source_cutoff_iso=snap_cutoff_iso,
                        is_backfill_recalc=is_backfill_recalc,
                    )
                    created_or_updated += 1

    return {"evaluated": created_or_updated, "snapshot_id": snapshot_id}


def update_alert_status(
    data_dir: str,
    alert_id: int,
    action: str = "",
    *,
    reason: str = "",
    snooze_until: str = "",
    resolution_note: str = "",
) -> dict[str, Any]:
    db_path = ensure_initialized(data_dir)
    act = action.strip().lower()
    valid_map = {
        "review": "reviewed",
        "snooze": "snoozed",
        "dismiss": "dismissed",
        "close": "closed",
        "reopen": "open",
    }
    if act not in valid_map:
        raise ValueError(f"Acción de alerta inválida: {action}")
    if act == "dismiss" and not reason.strip():
        raise ValueError("Debes indicar un motivo al descartar una alerta.")
    if act == "snooze" and not _to_iso_cmp(snooze_until):
        raise ValueError("Debes indicar una fecha válida (DD-MM-AAAA) para posponer la alerta.")

    new_st = valid_map[act]
    now = _now_iso()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM student_alerts WHERE id = ?", (int(alert_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró la alerta #{alert_id}.")
        conn.execute(
            """
            UPDATE student_alerts
            SET status = ?,
                snooze_until = ?,
                dismiss_reason = ?,
                resolution_note = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                new_st,
                snooze_until.strip() if act == "snooze" else "",
                reason.strip() if act == "dismiss" else row["dismiss_reason"],
                resolution_note.strip() if resolution_note.strip() else row["resolution_note"],
                now,
                int(alert_id),
            ),
        )
        updated = conn.execute("SELECT * FROM student_alerts WHERE id = ?", (int(alert_id),)).fetchone()
        return dict(updated)


def _resolve_student_and_course(
    conn: sqlite3.Connection,
    *,
    student_key: str,
    student_name: str,
    course_name: str = "",
) -> tuple[int | None, int | None, str, str]:
    cid: int | None = None
    if course_name.strip():
        c = conn.execute(
            "SELECT id FROM courses WHERE course_norm = ? ORDER BY school_year DESC, id DESC LIMIT 1",
            (lirmi_exports.norm_text(course_name),),
        ).fetchone()
        if c:
            cid = int(c["id"])

    st_row = None
    if student_key.strip():
        sk = student_key.strip()
        if cid is not None:
            st_row = conn.execute(
                """
                SELECT st.* FROM students st
                LEFT JOIN enrollments e ON e.student_id = st.id AND e.course_id = ?
                WHERE (st.student_key = ? OR st.alias_key = ?)
                  AND (e.course_id = ? OR st.course_id = ? OR st.run_hash != '')
                ORDER BY CASE WHEN e.course_id = ? THEN 0 ELSE 1 END, st.id DESC LIMIT 1
                """,
                (cid, sk, sk, cid, cid, cid),
            ).fetchone()
        if not st_row:
            st_row = conn.execute(
                "SELECT * FROM students WHERE student_key = ? OR alias_key = ? ORDER BY id DESC LIMIT 1",
                (sk, sk),
            ).fetchone()
    if not st_row and student_name.strip():
        n_norm = lirmi_exports.norm_name(student_name)
        cands = conn.execute("SELECT * FROM students WHERE name_norm = ?", (n_norm,)).fetchall()
        if len(cands) == 1:
            st_row = cands[0]
        elif len(cands) > 1:
            if cid is not None:
                in_course = [
                    c
                    for c in cands
                    if conn.execute(
                        "SELECT 1 FROM enrollments WHERE student_id = ? AND course_id = ?",
                        (c["id"], cid),
                    ).fetchone()
                ]
                if len(in_course) == 1:
                    st_row = in_course[0]
                elif len(in_course) > 1:
                    raise ValueError(
                        f"Identidad ambigua para '{student_name}' en el curso seleccionado; abre su Ficha Integral o usa student_key explícito."
                    )
            else:
                raise ValueError(
                    f"Existen múltiples registros para '{student_name}'; especifica curso o student_key."
                )

    sid = int(st_row["id"]) if st_row else None
    skey = str(st_row["student_key"]) if st_row else (student_key.strip() or f"name:{lirmi_exports.norm_name(student_name)}")
    sname = str(st_row["canonical_name"]) if st_row else student_name.strip()

    if cid is None and sid is not None:
        e = conn.execute("SELECT course_id FROM enrollments WHERE student_id = ? ORDER BY last_seen_at DESC LIMIT 1", (sid,)).fetchone()
        if e:
            cid = int(e["course_id"])
    if cid is None:
        c2 = conn.execute("SELECT id FROM courses ORDER BY id DESC LIMIT 1").fetchone()
        cid = int(c2["id"]) if c2 else None
    return cid, sid, skey, sname


def save_student_interview(
    data_dir: str,
    *,
    student_key: str = "",
    student_name: str,
    course_name: str = "",
    interview_date: str,
    participants: str = "",
    responsible: str = "Docente jefe",
    topic: str,
    linked_event_ref: str = "",
    notes_local: str = "",
    status: str = "scheduled",
    next_review_date: str = "",
    interview_id: int | None = None,
) -> dict[str, Any]:
    if not topic.strip():
        raise ValueError("El tema o propósito de la entrevista es obligatorio.")
    if not _to_iso_cmp(interview_date):
        raise ValueError("La fecha de la entrevista debe tener formato DD-MM-AAAA.")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        cid, sid, skey, sname = _resolve_student_and_course(
            conn, student_key=student_key, student_name=student_name, course_name=course_name
        )
        if interview_id:
            conn.execute(
                """
                UPDATE student_interviews
                SET interview_date = ?, participants = ?, responsible = ?, topic = ?,
                    linked_event_ref = ?, notes_local = ?, status = ?, next_review_date = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    interview_date.strip(),
                    participants.strip(),
                    responsible.strip() or "Docente jefe",
                    topic.strip(),
                    linked_event_ref.strip(),
                    notes_local.strip(),
                    status.strip() or "scheduled",
                    next_review_date.strip(),
                    now,
                    int(interview_id),
                ),
            )
            iid = int(interview_id)
        else:
            cur = conn.execute(
                """
                INSERT INTO student_interviews(
                    course_id, student_id, student_key, student_name, interview_date, participants,
                    responsible, topic, linked_event_ref, notes_local, status, next_review_date,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    sid,
                    skey,
                    sname,
                    interview_date.strip(),
                    participants.strip(),
                    responsible.strip() or "Docente jefe",
                    topic.strip(),
                    linked_event_ref.strip(),
                    notes_local.strip(),
                    status.strip() or "scheduled",
                    next_review_date.strip(),
                    now,
                    now,
                ),
            )
            iid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM student_interviews WHERE id = ?", (iid,)).fetchone()
        return dict(row)


def save_student_commitment(
    data_dir: str,
    *,
    student_key: str = "",
    student_name: str,
    course_name: str = "",
    interview_id: int | None = None,
    alert_id: int | None = None,
    responsible: str = "Estudiante / Apoderado",
    action_text: str,
    due_date: str,
    next_review_date: str = "",
) -> dict[str, Any]:
    if not action_text.strip():
        raise ValueError("La descripción del compromiso es obligatoria.")
    if not _to_iso_cmp(due_date):
        raise ValueError("La fecha de vencimiento debe tener formato DD-MM-AAAA.")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        cid, sid, skey, sname = _resolve_student_and_course(
            conn, student_key=student_key, student_name=student_name, course_name=course_name
        )
        cur = conn.execute(
            """
            INSERT INTO student_commitments(
                course_id, student_id, student_key, student_name, interview_id, alert_id,
                responsible, action_text, due_date, status, next_review_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (
                cid,
                sid,
                skey,
                sname,
                interview_id,
                alert_id,
                responsible.strip() or "Estudiante / Apoderado",
                action_text.strip(),
                due_date.strip(),
                next_review_date.strip() or due_date.strip(),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM student_commitments WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return dict(row)


def update_commitment_outcome(
    data_dir: str,
    commitment_id: int,
    *,
    status: str,
    outcome_note: str = "",
    outcome_snapshot_id: int | None = None,
    next_review_date: str = "",
) -> dict[str, Any]:
    valid_statuses = ("pending", "in_progress", "fulfilled", "not_fulfilled", "rescheduled")
    st_clean = status.strip().lower()
    if st_clean not in valid_statuses:
        raise ValueError(f"Estado de compromiso inválido: {status}")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM student_commitments WHERE id = ?", (int(commitment_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró el compromiso #{commitment_id}.")
        conn.execute(
            """
            UPDATE student_commitments
            SET status = ?, outcome_note = ?, outcome_snapshot_id = COALESCE(?, outcome_snapshot_id),
                next_review_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                st_clean,
                outcome_note.strip(),
                outcome_snapshot_id,
                next_review_date.strip() if next_review_date.strip() else row["next_review_date"],
                now,
                int(commitment_id),
            ),
        )
        # Close overdue alert for this commitment if fulfilled
        if st_clean in ("fulfilled", "not_fulfilled"):
            conn.execute(
                """
                UPDATE student_alerts
                SET status = 'closed', resolution_note = ?, updated_at = ?
                WHERE student_key = ? AND rule_key = 'commitment_overdue' AND event_ref LIKE ?
                """,
                (f"Compromiso marcado como {st_clean}", now, row["student_key"], f"comp_overdue:{int(commitment_id)}:%"),
            )
        updated = conn.execute("SELECT * FROM student_commitments WHERE id = ?", (int(commitment_id),)).fetchone()
        return dict(updated)


def save_student_referral(
    data_dir: str,
    *,
    student_key: str = "",
    student_name: str,
    course_name: str = "",
    target_area: str,
    referral_date: str,
    reason_summary: str,
    linked_event_ref: str = "",
    next_review_date: str = "",
) -> dict[str, Any]:
    if not target_area.strip() or not reason_summary.strip():
        raise ValueError("El área de derivación y el motivo breve son obligatorios.")
    if not _to_iso_cmp(referral_date):
        raise ValueError("La fecha de derivación debe tener formato DD-MM-AAAA.")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        cid, sid, skey, sname = _resolve_student_and_course(
            conn, student_key=student_key, student_name=student_name, course_name=course_name
        )
        cur = conn.execute(
            """
            INSERT INTO student_referrals(
                course_id, student_id, student_key, student_name, target_area, referral_date,
                reason_summary, linked_event_ref, status, next_review_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (
                cid,
                sid,
                skey,
                sname,
                target_area.strip(),
                referral_date.strip(),
                reason_summary.strip(),
                linked_event_ref.strip(),
                next_review_date.strip(),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM student_referrals WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return dict(row)


def update_referral_status(
    data_dir: str,
    referral_id: int,
    *,
    status: str,
    outcome_note: str = "",
    next_review_date: str = "",
) -> dict[str, Any]:
    st_clean = status.strip().lower()
    if st_clean not in ("pending", "in_progress", "closed"):
        raise ValueError(f"Estado de derivación inválido: {status}")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM student_referrals WHERE id = ?", (int(referral_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró la derivación #{referral_id}.")
        conn.execute(
            """
            UPDATE student_referrals
            SET status = ?, outcome_note = ?, next_review_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                st_clean,
                outcome_note.strip() or row["outcome_note"],
                next_review_date.strip() or row["next_review_date"],
                now,
                int(referral_id),
            ),
        )
        updated = conn.execute("SELECT * FROM student_referrals WHERE id = ?", (int(referral_id),)).fetchone()
        return dict(updated)


def get_mi_jefatura_hoy(data_dir: str, course_name: str = "") -> dict[str, Any]:
    """Aggregate overdue items, upcoming agenda (7d), active local alerts, recent improvements & follow-ups."""
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return {
            "overdue": [],
            "agenda_upcoming": [],
            "alerts": [],
            "interviews": [],
            "commitments": [],
            "referrals": [],
            "recent_improvements": [],
            "recent_drops": [],
            "rules": DEFAULT_ALERT_RULES,
        }

    snaps = list_snapshots(data_dir, course_name=course_name, limit=4, include_revisions=False)
    if snaps:
        evaluate_snapshot_alerts(data_dir, snaps[0]["id"])

    today = datetime.now().date()
    today_iso = today.strftime("%Y-%m-%d")
    horizon_iso = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    with _connect(db_path) as conn:
        _seed_alert_rules(conn)
        course_filter_sql = ""
        params: list[Any] = []
        if course_name.strip():
            c_row = conn.execute(
                "SELECT id FROM courses WHERE course_norm = ? ORDER BY school_year DESC, id DESC LIMIT 1",
                (lirmi_exports.norm_text(course_name),),
            ).fetchone()
            if c_row:
                course_filter_sql = " WHERE course_id = ?"
                params = [int(c_row["id"])]

        alerts = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM student_alerts{course_filter_sql} ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'reviewed' THEN 1 WHEN 'snoozed' THEN 2 ELSE 3 END, CASE severity WHEN 'alta' THEN 0 ELSE 1 END, id DESC",
                params,
            ).fetchall()
        ]
        interviews = [
            dict(r)
            for r in conn.execute(f"SELECT * FROM student_interviews{course_filter_sql} ORDER BY id DESC", params).fetchall()
        ]
        commitments = [
            dict(r)
            for r in conn.execute(f"SELECT * FROM student_commitments{course_filter_sql} ORDER BY id DESC", params).fetchall()
        ]
        referrals = [
            dict(r)
            for r in conn.execute(f"SELECT * FROM student_referrals{course_filter_sql} ORDER BY id DESC", params).fetchall()
        ]
        course_goals = [
            dict(r)
            for r in conn.execute(f"SELECT * FROM course_goals{course_filter_sql} ORDER BY id DESC", params).fetchall()
        ]

    overdue: list[dict[str, Any]] = []
    agenda_upcoming: list[dict[str, Any]] = []

    for cm in commitments:
        if cm["status"] in ("fulfilled", "not_fulfilled"):
            continue
        due_iso = _to_iso_cmp(cm["due_date"])
        entry = {
            "item_type": "commitment",
            "id": cm["id"],
            "student_key": cm["student_key"],
            "student_name": cm["student_name"],
            "date": cm["due_date"],
            "date_iso": due_iso,
            "title": cm["action_text"],
            "responsible": cm["responsible"],
            "status": cm["status"],
        }
        if due_iso and due_iso < today_iso:
            overdue.append(entry)
        elif due_iso and due_iso <= horizon_iso:
            agenda_upcoming.append(entry)

    for iv in interviews:
        if iv["status"] == "cancelled":
            continue
        iv_iso = _to_iso_cmp(iv["interview_date"])
        rev_iso = _to_iso_cmp(iv["next_review_date"])
        if iv["status"] == "scheduled" and iv_iso:
            item = {
                "item_type": "interview",
                "id": iv["id"],
                "student_key": iv["student_key"],
                "student_name": iv["student_name"],
                "date": iv["interview_date"],
                "date_iso": iv_iso,
                "title": iv["topic"],
                "responsible": iv["responsible"],
                "status": iv["status"],
            }
            if iv_iso < today_iso:
                overdue.append(item)
            elif iv_iso <= horizon_iso:
                agenda_upcoming.append(item)
        elif rev_iso and today_iso <= rev_iso <= horizon_iso:
            agenda_upcoming.append(
                {
                    "item_type": "review",
                    "id": iv["id"],
                    "student_key": iv["student_key"],
                    "student_name": iv["student_name"],
                    "date": iv["next_review_date"],
                    "date_iso": rev_iso,
                    "title": f"Revisión entrevista: {iv['topic']}",
                    "responsible": iv["responsible"],
                    "status": "scheduled",
                }
            )

    for rf in referrals:
        if rf["status"] == "closed":
            continue
        rev_iso = _to_iso_cmp(rf["next_review_date"])
        if rev_iso:
            item = {
                "item_type": "referral",
                "id": rf["id"],
                "student_key": rf["student_key"],
                "student_name": rf["student_name"],
                "date": rf["next_review_date"],
                "date_iso": rev_iso,
                "title": f"Revisión derivación ({rf['target_area']}): {rf['reason_summary'][:60]}",
                "responsible": rf["target_area"],
                "status": rf["status"],
            }
            if rev_iso < today_iso:
                overdue.append(item)
            elif rev_iso <= horizon_iso:
                agenda_upcoming.append(item)

    for gl in course_goals:
        if gl["status"] in ("achieved", "closed"):
            continue
        rev_iso = _to_iso_cmp(gl["next_review_date"])
        if rev_iso:
            item = {
                "item_type": "goal",
                "id": gl["id"],
                "student_key": "",
                "student_name": "Meta grupal / Orientación",
                "date": gl["next_review_date"],
                "date_iso": rev_iso,
                "title": gl["title"],
                "responsible": "Curso",
                "status": gl["status"],
            }
            if rev_iso < today_iso:
                overdue.append(item)
            elif rev_iso <= horizon_iso:
                agenda_upcoming.append(item)

    overdue.sort(key=lambda x: x["date_iso"])
    agenda_upcoming.sort(key=lambda x: x["date_iso"])

    recent_improvements: list[dict[str, Any]] = []
    recent_drops: list[dict[str, Any]] = []
    if len(snaps) >= 2:
        newest = snaps[0]
        newest_fam = _period_family(newest["period"])
        prev_compat = next(
            (
                s
                for s in snaps[1:]
                if s["school_year"] == newest["school_year"]
                and _period_family(s["period"]) == newest_fam
                and not (s["period"] == newest["period"] and s["cutoff"] == newest["cutoff"])
            ),
            None,
        )
        comp = compare_snapshots(data_dir, prev_compat["id"], newest["id"]) if prev_compat else {}
        if comp.get("compatible"):
            for d in comp.get("student_deltas") or []:
                gd = d.get("grade_delta")
                ad = d.get("att_delta")
                if (gd is not None and gd >= 0.3) or (ad is not None and ad >= 2.0):
                    recent_improvements.append(d)
                elif (gd is not None and gd <= -0.3) or (ad is not None and ad <= -2.0):
                    recent_drops.append(d)
            recent_improvements.sort(key=lambda x: (x.get("grade_delta") or 0.0, x.get("att_delta") or 0.0), reverse=True)
            recent_drops.sort(key=lambda x: (x.get("grade_delta") or 0.0, x.get("att_delta") or 0.0))

    return {
        "overdue": overdue,
        "agenda_upcoming": agenda_upcoming,
        "alerts": alerts,
        "interviews": interviews,
        "commitments": commitments,
        "referrals": referrals,
        "recent_improvements": recent_improvements[:8],
        "recent_drops": recent_drops[:8],
        "rules": get_alert_rules(data_dir),
        "dimension_references": get_dimension_references(data_dir, course_name=course_name),
        "ambiguous_events": list_ambiguous_events(data_dir, course_name=course_name),
    }


def get_dimension_references(
    data_dir: str,
    *,
    course_name: str = "",
    school_year: int | None = None,
) -> dict[str, Any]:
    """Resolve the latest integral snapshot independently from the latest valid reference per dimension."""
    db_path = get_db_path(data_dir)
    empty = {
        "latest_integral": None,
        "dimensions": {"grades": None, "attendance": None, "annotations": None, "tardies": None},
    }
    if not db_path.is_file():
        return empty

    snaps = list_snapshots(data_dir, course_name=course_name, school_year=school_year, limit=80, include_revisions=False)
    if not snaps:
        return empty

    latest_integral = next((s for s in snaps if not s["is_partial"]), None)
    dim_map: dict[str, dict[str, Any] | None] = {
        "grades": None,
        "attendance": None,
        "annotations": None,
        "tardies": None,
    }
    dim_source_keys = {
        "grades": ("calificaciones",),
        "attendance": ("asistencia_estudiantes", "asistencia_cursos"),
        "annotations": ("registros_cursos",),
        "tardies": ("atrasos_estudiantes", "atrasos_cursos"),
    }

    with _connect(db_path) as conn:
        for s in snaps:
            src_by_key = {src["source_key"]: src for src in (s.get("sources") or [])}
            for dim, keys in dim_source_keys.items():
                if dim_map[dim] is not None:
                    continue
                matched_src = next(
                    (src_by_key[k] for k in keys if k in src_by_key and src_by_key[k]["status"] == "ok"),
                    None,
                )
                has_val = False
                if matched_src:
                    has_val = True
                elif dim == "grades" and s.get("classGrade") is not None:
                    has_val = True
                elif dim == "attendance" and s.get("classAttendance") is not None:
                    # Only if attendance provenance isn't source_missing
                    chk = conn.execute(
                        "SELECT 1 FROM snapshot_indicators WHERE snapshot_id = ? AND attendance IS NOT NULL LIMIT 1",
                        (s["id"],),
                    ).fetchone()
                    has_val = bool(chk)
                elif dim == "annotations" and (s.get("positive") is not None or s.get("negative") is not None):
                    has_val = True
                elif dim == "tardies":
                    chk_t = conn.execute(
                        "SELECT 1 FROM snapshot_indicators WHERE snapshot_id = ? AND tardies IS NOT NULL LIMIT 1",
                        (s["id"],),
                    ).fetchone()
                    has_val = bool(chk_t)

                if has_val:
                    dim_map[dim] = {
                        "snapshot_id": s["id"],
                        "cutoff": s["cutoff"],
                        "period": s["period"],
                        "source_label": s["source_label"],
                        "is_partial": s["is_partial"],
                    }

    return {"latest_integral": latest_integral, "dimensions": dim_map}


def list_ambiguous_events(
    data_dir: str,
    *,
    snapshot_id: int | None = None,
    course_name: str = "",
) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        sql = """
            SELECT ev.id, ev.snapshot_id, ev.student_id, ev.student_name, ev.run_hash,
                   ev.link_status, ev.candidate_ids_json, ev.event_kind, ev.event_date,
                   ev.category, ev.title, ev.detail, s.cutoff, s.period, c.course_name, c.id AS course_id
            FROM snapshot_events ev
            JOIN snapshots s ON s.id = ev.snapshot_id
            JOIN courses c ON c.id = s.course_id
            WHERE ev.link_status IN ('ambiguous', 'unlinked') AND s.is_latest_revision = 1
        """
        params: list[Any] = []
        if snapshot_id is not None:
            sql += " AND ev.snapshot_id = ?"
            params.append(int(snapshot_id))
        if course_name.strip():
            sql += " AND c.course_norm = ?"
            params.append(lirmi_exports.norm_text(course_name))
        sql += " ORDER BY ev.id DESC LIMIT 60"
        rows = conn.execute(sql, params).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            cand_ids = json.loads(r["candidate_ids_json"] or "[]")
            cands: list[dict[str, Any]] = []
            if cand_ids:
                placeholders = ",".join("?" for _ in cand_ids)
                st_cands = conn.execute(
                    f"""
                    SELECT st.id, st.student_key, st.canonical_name, e.n_lista
                    FROM students st
                    LEFT JOIN enrollments e ON e.student_id = st.id AND e.course_id = ?
                    WHERE st.id IN ({placeholders})
                    ORDER BY COALESCE(e.n_lista, 9999), st.id
                    """,
                    [r["course_id"], *cand_ids],
                ).fetchall()
                cands = [dict(c) for c in st_cands]
            else:
                st_all = conn.execute(
                    """
                    SELECT st.id, st.student_key, st.canonical_name, e.n_lista
                    FROM enrollments e JOIN students st ON st.id = e.student_id
                    WHERE e.course_id = ?
                    ORDER BY COALESCE(e.n_lista, 9999), st.canonical_name
                    """,
                    (r["course_id"],),
                ).fetchall()
                cands = [dict(c) for c in st_all]
            out.append(
                {
                    "id": r["id"],
                    "snapshot_id": r["snapshot_id"],
                    "course": r["course_name"],
                    "period": r["period"],
                    "cutoff": r["cutoff"],
                    "student_name": r["student_name"],
                    "link_status": r["link_status"],
                    "event_kind": r["event_kind"],
                    "event_date": r["event_date"],
                    "title": r["title"],
                    "detail": r["detail"],
                    "candidates": cands,
                }
            )
        return out


def rectify_event_link(
    data_dir: str,
    event_id: int,
    *,
    student_key: str = "",
    student_id: int | None = None,
    reason: str = "",
) -> dict[str, Any]:
    if not reason.strip():
        raise ValueError("Debes indicar un motivo verificable para rectificar el vínculo.")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        ev = conn.execute("SELECT * FROM snapshot_events WHERE id = ?", (int(event_id),)).fetchone()
        if not ev:
            raise ValueError(f"No se encontró el evento #{event_id}.")
        target = None
        if student_id is not None:
            target = conn.execute("SELECT * FROM students WHERE id = ?", (int(student_id),)).fetchone()
        elif student_key.strip():
            target = conn.execute(
                "SELECT * FROM students WHERE student_key = ? OR alias_key = ? ORDER BY id DESC LIMIT 1",
                (student_key.strip(), student_key.strip()),
            ).fetchone()
        if not target:
            raise ValueError("No se encontró el estudiante destino para rectificar el vínculo.")

        old_sid = ev["student_id"]
        new_sid = int(target["id"])
        conn.execute(
            """
            UPDATE snapshot_events
            SET student_id = ?, link_status = 'rectified', rectified_note = ?
            WHERE id = ?
            """,
            (new_sid, reason.strip(), int(event_id)),
        )
        conn.execute(
            """
            INSERT INTO snapshot_link_audit(event_id, old_student_id, new_student_id, reason, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (int(event_id), old_sid, new_sid, reason.strip(), now),
        )
        return {
            "event_id": int(event_id),
            "old_student_id": old_sid,
            "new_student_id": new_sid,
            "student_key": target["student_key"],
            "student_name": target["canonical_name"],
            "reason": reason.strip(),
        }


def get_storage_summary(data_dir: str, out_dir: str = "") -> dict[str, Any]:
    d_path = Path(data_dir)
    db_path = get_db_path(data_dir)
    bdir = get_backups_dir(data_dir)
    sync_dir = d_path / "cdp_latest_exports"
    db_bytes = db_path.stat().st_size if db_path.is_file() else 0
    dl_files = list(sync_dir.glob("*.xlsx")) if sync_dir.is_dir() else []
    dl_bytes = sum(p.stat().st_size for p in dl_files)
    bak_files = [p for p in bdir.iterdir() if p.is_file()] if bdir.is_dir() else []
    bak_bytes = sum(p.stat().st_size for p in bak_files)

    courses: list[dict[str, Any]] = []
    years: list[dict[str, Any]] = []
    if db_path.is_file():
        with _connect(db_path) as conn:
            c_rows = conn.execute(
                """
                SELECT c.id, c.course_name, c.school_year, c.archived,
                       (SELECT COUNT(*) FROM snapshots s WHERE s.course_id = c.id) AS snap_count,
                       (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id) AS enr_count
                FROM courses c
                ORDER BY c.school_year DESC, c.course_name ASC
                """
            ).fetchall()
            courses = [dict(r) for r in c_rows]
            y_rows = conn.execute(
                """
                SELECT c.school_year,
                       COUNT(DISTINCT c.id) AS course_count,
                       COUNT(s.id) AS snap_count,
                       MIN(c.archived) AS all_archived
                FROM courses c
                LEFT JOIN snapshots s ON s.course_id = c.id
                GROUP BY c.school_year
                ORDER BY c.school_year DESC
                """
            ).fetchall()
            years = [dict(r) for r in y_rows]

    exports: list[dict[str, Any]] = []
    if out_dir and os.path.isdir(out_dir):
        for root_p, _dirs, files in os.walk(out_dir):
            for fn in files:
                if fn.lower().endswith((".pptx", ".docx", ".pdf")):
                    fp = Path(root_p) / fn
                    exports.append(
                        {
                            "name": fn,
                            "path": str(fp),
                            "size_kb": round(fp.stat().st_size / 1024, 1),
                            "modified": datetime.fromtimestamp(fp.stat().st_mtime).strftime("%d-%m-%Y %H:%M"),
                        }
                    )
        exports.sort(key=lambda x: x["modified"], reverse=True)

    return {
        "db_kb": round(db_bytes / 1024, 1),
        "downloads_kb": round(dl_bytes / 1024, 1),
        "downloads_count": len(dl_files),
        "backups_kb": round(bak_bytes / 1024, 1),
        "backups_count": len(bak_files),
        "courses": courses,
        "years": years,
        "exports": exports[:40],
        "backups": [
            {
                "name": p.name,
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024, 1),
                "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d-%m-%Y %H:%M"),
            }
            for p in sorted(bak_files, key=lambda x: x.stat().st_mtime, reverse=True)[:30]
        ],
    }


def admin_manage_storage(
    data_dir: str,
    *,
    action: str,
    target_id: str = "",
    target_year: int | None = None,
    out_dir: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Safely inspect impact (dry_run) or archive/delete snapshots, courses, years, backups, or exports."""
    act = action.strip().lower()
    db_path = get_db_path(data_dir)
    preview = ""
    details_out: dict[str, Any] = {"action": act, "dry_run": dry_run}

    if act == "archive_year":
        yr = int(target_year or target_id)
        if not db_path.is_file():
            raise FileNotFoundError("No existe base de historial.")
        with _connect(db_path) as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM courses WHERE school_year = ?", (yr,)).fetchone()[0]
            preview = f"Se archivará(n) {cnt} curso(s) del año {yr} conservando cortes, fichas y documentos editados."
            if not dry_run:
                conn.execute("UPDATE courses SET archived = 1 WHERE school_year = ?", (yr,))
        return {**details_out, "message": preview}

    if act == "delete_snapshot":
        sid = int(target_id)
        if not db_path.is_file():
            raise FileNotFoundError("No existe base de historial.")
        with _connect(db_path) as conn:
            s = conn.execute("SELECT id, course_id, period_norm, cutoff, is_latest_revision FROM snapshots WHERE id = ?", (sid,)).fetchone()
            if not s:
                raise ValueError(f"No existe el corte #{sid}.")
            preview = f"Se eliminará el corte #{sid} ({s['cutoff']}); sus documentos PPTX y entrevistas locales se conservarán."
            if not dry_run:
                create_backup(data_dir, reason=f"pre_del_snap_{sid}")
                conn.execute("DELETE FROM snapshots WHERE id = ?", (sid,))
                if s["is_latest_revision"]:
                    latest_left = conn.execute(
                        "SELECT id FROM snapshots WHERE course_id = ? AND period_norm = ? AND cutoff = ? ORDER BY revision_no DESC, id DESC LIMIT 1",
                        (s["course_id"], s["period_norm"], s["cutoff"]),
                    ).fetchone()
                    if latest_left:
                        conn.execute("UPDATE snapshots SET is_latest_revision = 1 WHERE id = ?", (latest_left["id"],))
        return {**details_out, "message": preview}

    if act == "delete_course":
        cid = int(target_id)
        if not db_path.is_file():
            raise FileNotFoundError("No existe base de historial.")
        with _connect(db_path) as conn:
            c = conn.execute("SELECT course_name, school_year FROM courses WHERE id = ?", (cid,)).fetchone()
            if not c:
                raise ValueError(f"No existe el curso #{cid}.")
            scnt = conn.execute("SELECT COUNT(*) FROM snapshots WHERE course_id = ?", (cid,)).fetchone()[0]
            preview = f"Se creará respaldo SQLite y se eliminará '{c['course_name']}' ({c['school_year']}) con {scnt} corte(s). Documentos externos en Salidas no se borran."
            if not dry_run:
                create_backup(data_dir, reason=f"pre_del_course_{cid}")
                conn.execute("DELETE FROM courses WHERE id = ?", (cid,))
        return {**details_out, "message": preview}

    if act == "delete_year":
        yr = int(target_year or target_id)
        if not db_path.is_file():
            raise FileNotFoundError("No existe base de historial.")
        with _connect(db_path) as conn:
            ccnt = conn.execute("SELECT COUNT(*) FROM courses WHERE school_year = ?", (yr,)).fetchone()[0]
            preview = f"Se creará respaldo SQLite y se eliminarán {ccnt} curso(s) del año {yr} en SQLite. Documentos en Salidas se conservan."
            if not dry_run:
                create_backup(data_dir, reason=f"pre_del_year_{yr}")
                conn.execute("DELETE FROM courses WHERE school_year = ?", (yr,))
        return {**details_out, "message": preview}

    if act == "delete_backup":
        bp = Path(target_id).resolve()
        bdir = get_backups_dir(data_dir).resolve()
        if bdir not in bp.parents or not bp.is_file():
            raise ValueError("Solo se pueden eliminar respaldos dentro de la carpeta protegida de backups.")
        preview = f"Se eliminará el respaldo {bp.name} ({round(bp.stat().st_size / 1024, 1)} KB)."
        if not dry_run:
            bp.unlink()
        return {**details_out, "message": preview}

    if act == "delete_export":
        if not out_dir:
            raise ValueError("Debes indicar carpeta de salidas autorizada.")
        ep = Path(target_id).resolve()
        odir = Path(out_dir).resolve()
        if odir not in ep.parents or not ep.is_file():
            raise ValueError("Solo se pueden eliminar archivos dentro de tu carpeta de salidas configurada.")
        preview = f"Se eliminará el archivo exportado {ep.name}."
        if not dry_run:
            ep.unlink()
        return {**details_out, "message": preview}

    raise ValueError(f"Acción de administración desconocida: {action}")


# ---------------------------------------------------------------------------
# Phase 4 · Pedagogical Analytics, Attendance Simulator, Patterns, Recognitions & Goals
# ---------------------------------------------------------------------------


def _classify_grade_band(val: Any) -> dict[str, str]:
    """Continuous 4-band classifier over [1.0, 7.0] with zero gaps + text/icon accessibility."""
    if not isinstance(val, (int, float)):
        return {"band": "sin_dato", "icon": "—", "label": "Sin dato"}
    g = float(val)
    if g >= 6.0:
        return {"band": "destacado", "icon": "★", "label": "Destacado (6,0–7,0)"}
    if g >= 5.0:
        return {"band": "adecuado", "icon": "✓", "label": "Adecuado (5,0–5,9)"}
    if g >= 4.0:
        return {"band": "seguimiento", "icon": "◐", "label": "Seguimiento (4,0–4,9)"}
    return {"band": "insuficiente", "icon": "!", "label": "Insuficiente (1,0–3,9)"}


def _pick_target_snapshot(
    conn: sqlite3.Connection,
    *,
    snapshot_id: int | None = None,
    course_name: str = "",
) -> sqlite3.Row | None:
    if snapshot_id is not None:
        return conn.execute(
            """
            SELECT s.*, c.course_name, c.school_year
            FROM snapshots s JOIN courses c ON c.id = s.course_id
            WHERE s.id = ?
            """,
            (int(snapshot_id),),
        ).fetchone()
    if course_name.strip():
        return conn.execute(
            """
            SELECT s.*, c.course_name, c.school_year
            FROM snapshots s JOIN courses c ON c.id = s.course_id
            WHERE c.course_norm = ? AND s.is_latest_revision = 1
            ORDER BY s.cutoff_iso DESC, s.revision_no DESC, s.id DESC LIMIT 1
            """,
            (lirmi_exports.norm_text(course_name),),
        ).fetchone()
    return conn.execute(
        """
        SELECT s.*, c.course_name, c.school_year
        FROM snapshots s JOIN courses c ON c.id = s.course_id
        WHERE s.is_latest_revision = 1
        ORDER BY s.cutoff_iso DESC, s.revision_no DESC, s.id DESC LIMIT 1
        """
    ).fetchone()


def get_pedagogical_analytics(
    data_dir: str,
    *,
    snapshot_id: int | None = None,
    course_name: str = "",
) -> dict[str, Any]:
    """Build subject radar/heatmap, descriptive needs matrix (no global score), & verified temporal patterns."""
    db_path = get_db_path(data_dir)
    empty: dict[str, Any] = {
        "has_snapshot": False,
        "snapshot_id": None,
        "course": course_name,
        "period": "",
        "cutoff": "",
        "source_label": "",
        "official_class_grade": None,
        "computed_overall_mean": None,
        "valid_overall_count": 0,
        "total_enrolled": 0,
        "subjects_radar": [],
        "heatmap_rows": [],
        "needs_matrix": [],
        "attendance_patterns": {"has_verified_dates": False, "weekdays": [], "months": [], "streaks": []},
        "tardies_patterns": {
            "has_individual_dates": False,
            "message": "Sin fechas individuales verificadas de atrasos; no se infieren patrones temporales ni intenciones.",
        },
        "recognitions": [],
        "goals": [],
    }
    if not db_path.is_file():
        return empty

    with _connect(db_path) as conn:
        _seed_alert_rules(conn)
        snap = _pick_target_snapshot(conn, snapshot_id=snapshot_id, course_name=course_name)
        if not snap:
            return empty

        sid = int(snap["id"])
        cid = int(snap["course_id"])
        rows = conn.execute(
            """
            SELECT si.*, st.student_key
            FROM snapshot_indicators si JOIN students st ON st.id = si.student_id
            WHERE si.snapshot_id = ?
            ORDER BY COALESCE(si.n_lista, 9999), si.student_name ASC
            """,
            (sid,),
        ).fetchall()

        rules = {r["rule_key"]: dict(r) for r in conn.execute("SELECT * FROM alert_rules_config").fetchall()}
        grade_thr = float((rules.get("grade_low") or {}).get("threshold") or 4.0)
        subj_ins_min = float((rules.get("subjects_insufficient") or {}).get("secondary_threshold") or 4.0)
        subj_ins_cnt = int((rules.get("subjects_insufficient") or {}).get("threshold") or 2)
        att_crit = float((rules.get("attendance_critical") or {}).get("threshold") or 85.0)
        att_prev = float((rules.get("attendance_preventive") or {}).get("threshold") or 90.0)
        tar_thr = int((rules.get("tardies_high") or {}).get("threshold") or 5)
        neg_thr = int((rules.get("convivencia_neg") or {}).get("threshold") or 3)

        details_meta = json.loads(snap["details_meta_json"] or "{}")
        subj_order: list[str] = [s.replace("(**) ", "") for s in (details_meta.get("subjects") or [])]
        seen_subjs = set(subj_order)

        parsed_rows: list[tuple[sqlite3.Row, dict[str, Any], dict[str, Any]]] = []
        for r in rows:
            subjs_raw = json.loads(r["subjects_json"] or "{}")
            clean_subjs = {k.replace("(**) ", ""): v for k, v in subjs_raw.items()}
            for sname in clean_subjs.keys():
                if sname not in seen_subjs:
                    seen_subjs.add(sname)
                    subj_order.append(sname)
            prov = json.loads(r["provenance_json"] or "{}")
            parsed_rows.append((r, clean_subjs, prov))

        total_enrolled = len(parsed_rows)
        valid_overall = [float(r["grade"]) for r, _, _ in parsed_rows if isinstance(r["grade"], (int, float))]
        computed_overall = round(sum(valid_overall) / len(valid_overall), 2) if valid_overall else None

        subjects_radar: list[dict[str, Any]] = []
        for subj in subj_order:
            vals: list[float] = []
            bands = {"destacado": 0, "adecuado": 0, "seguimiento": 0, "insuficiente": 0, "sin_dato": 0}
            for _r, clean_subjs, _prov in parsed_rows:
                raw_v = clean_subjs.get(subj)
                cls_b = _classify_grade_band(raw_v)
                bands[cls_b["band"]] += 1
                if isinstance(raw_v, (int, float)):
                    vals.append(float(raw_v))
            vcnt = len(vals)
            mcnt = total_enrolled - vcnt
            subjects_radar.append(
                {
                    "subject": subj,
                    "mean": round(sum(vals) / vcnt, 2) if vcnt > 0 else None,
                    "valid_count": vcnt,
                    "missing_count": mcnt,
                    "total_enrolled": total_enrolled,
                    "coverage_pct": round(100.0 * vcnt / total_enrolled, 1) if total_enrolled > 0 else 0.0,
                    "bands": bands,
                    "source_label": snap["source_label"],
                    "cutoff": snap["cutoff"],
                }
            )

        heatmap_rows: list[dict[str, Any]] = []
        needs_matrix: list[dict[str, Any]] = []
        for r, clean_subjs, prov in parsed_rows:
            g_cls = _classify_grade_band(r["grade"])
            cells: dict[str, dict[str, Any]] = {}
            low_subjs: list[str] = []
            for subj in subj_order:
                v = clean_subjs.get(subj)
                b = _classify_grade_band(v)
                cells[subj] = {
                    "value": v if isinstance(v, (int, float)) else None,
                    "raw": "" if v is None else str(v),
                    **b,
                }
                if isinstance(v, (int, float)) and float(v) < subj_ins_min:
                    low_subjs.append(f"{subj} ({float(v):.1f})")

            heatmap_rows.append(
                {
                    "student_key": r["student_key"],
                    "name": r["student_name"],
                    "n_lista": r["n_lista"],
                    "grade": r["grade"],
                    "grade_band": g_cls,
                    "cells": cells,
                }
            )

            # 4 independent descriptive dimensions — NO global composite score or student label
            if r["grade"] is None and not clean_subjs:
                dim_acad = {"state": "pendiente", "icon": "?", "label": "Sin fuente / pendiente", "evidence": "Sin notas registradas en el corte."}
            elif (r["grade"] is not None and float(r["grade"]) < grade_thr) or len(low_subjs) >= subj_ins_cnt:
                ev_parts = []
                if r["grade"] is not None and float(r["grade"]) < grade_thr:
                    ev_parts.append(f"Prom. {float(r['grade']):.1f} (< {grade_thr:.1f})")
                if low_subjs:
                    ev_parts.append(f"Bajo {subj_ins_min:.1f}: {', '.join(low_subjs[:3])}")
                dim_acad = {"state": "apoyo", "icon": "!", "label": "Apoyo focalizado", "evidence": " · ".join(ev_parts)}
            elif (r["grade"] is not None and float(r["grade"]) < 5.0) or len(low_subjs) == 1:
                dim_acad = {
                    "state": "observacion",
                    "icon": "•",
                    "label": "En observación",
                    "evidence": f"Prom. {float(r['grade']):.1f}" if r["grade"] is not None else f"1 ramo bajo {subj_ins_min:.1f}",
                }
            else:
                dim_acad = {
                    "state": "ok",
                    "icon": "✓",
                    "label": "Dentro de parámetro",
                    "evidence": f"Prom. {float(r['grade']):.1f}" if r["grade"] is not None else "Notas dentro de rango esperado",
                }

            att_kind = prov.get("att", "")
            if r["attendance"] is None or att_kind in ("ambiguous", "empty_cell", "unmatched", "source_missing"):
                dim_att = {"state": "pendiente", "icon": "?", "label": "Fuente pendiente / ambigua", "evidence": f"Estado: {att_kind or 'sin registro'}"}
            else:
                att_v = float(r["attendance"])
                if att_v < att_crit:
                    dim_att = {"state": "apoyo", "icon": "!", "label": "Apoyo focalizado", "evidence": f"Asistencia oficial {att_v:.1f}% (< {att_crit:.0f}%)"}
                elif att_v < att_prev:
                    dim_att = {"state": "observacion", "icon": "•", "label": "En observación", "evidence": f"Asistencia oficial {att_v:.1f}% (< {att_prev:.0f}%)"}
                else:
                    dim_att = {"state": "ok", "icon": "✓", "label": "Dentro de parámetro", "evidence": f"Asistencia oficial {att_v:.1f}%"}

            tar_st = prov.get("tar", "")
            if r["tardies"] is None or tar_st in ("source_missing", "ambiguous", "unmatched"):
                dim_tar = {"state": "pendiente", "icon": "?", "label": "Fuente pendiente / ambigua", "evidence": f"Estado: {tar_st or 'sin fuente'}"}
            else:
                tv = int(r["tardies"])
                if tv >= tar_thr:
                    dim_tar = {"state": "apoyo", "icon": "!", "label": "Apoyo focalizado", "evidence": f"{tv} atraso(s) (>= {tar_thr})"}
                elif tv >= max(2, tar_thr // 2):
                    dim_tar = {"state": "observacion", "icon": "•", "label": "En observación", "evidence": f"{tv} atraso(s)"}
                else:
                    dim_tar = {"state": "ok", "icon": "✓", "label": "Dentro de parámetro", "evidence": f"{tv} atraso(s)"}

            ann_st = prov.get("ann", "")
            if r["negative"] is None or ann_st in ("source_missing", "ambiguous", "unmatched"):
                dim_conv = {"state": "pendiente", "icon": "?", "label": "Fuente pendiente / ambigua", "evidence": f"Estado: {ann_st or 'sin fuente'}"}
            else:
                nv = int(r["negative"])
                pv = int(r["positive"] or 0)
                if nv >= neg_thr:
                    dim_conv = {"state": "apoyo", "icon": "!", "label": "Apoyo focalizado", "evidence": f"{nv} negativa(s) / +{pv}"}
                elif nv >= 1:
                    dim_conv = {"state": "observacion", "icon": "•", "label": "En observación", "evidence": f"{nv} negativa(s) / +{pv}"}
                else:
                    dim_conv = {"state": "ok", "icon": "✓", "label": "Dentro de parámetro", "evidence": f"0 negativas / +{pv}"}

            needs_matrix.append(
                {
                    "student_key": r["student_key"],
                    "name": r["student_name"],
                    "n_lista": r["n_lista"],
                    "cutoff": snap["cutoff"],
                    "snapshot_id": sid,
                    "dimensions": {
                        "academico": dim_acad,
                        "asistencia": dim_att,
                        "puntualidad": dim_tar,
                        "convivencia": dim_conv,
                    },
                }
            )

        # Temporal patterns strictly from verified individual dates (without attributing intent)
        abs_events = conn.execute(
            """
            SELECT ev.student_id, ev.student_name, ev.event_date, ev.category, ev.title, ev.link_status, st.student_key
            FROM snapshot_events ev
            LEFT JOIN students st ON st.id = ev.student_id
            WHERE ev.snapshot_id = ? AND ev.event_kind = 'absence'
            """,
            (sid,),
        ).fetchall()

        weekday_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        wd_counts = [0] * 7
        month_counts: dict[str, int] = {}
        per_student_dates: dict[str, list[tuple[Any, str, str, str]]] = {}
        verified_dates_count = 0

        for ev in abs_events:
            d_iso = _to_iso_cmp(ev["event_date"])
            if not d_iso:
                continue
            try:
                dt_obj = datetime.strptime(d_iso, "%Y-%m-%d").date()
            except ValueError:
                continue
            verified_dates_count += 1
            wd_counts[dt_obj.weekday()] += 1
            ym = d_iso[:7]
            month_counts[ym] = month_counts.get(ym, 0) + 1
            if ev["student_key"] and ev["link_status"] in ("matched", "rectified"):
                per_student_dates.setdefault(ev["student_key"], []).append(
                    (dt_obj, ev["student_name"], ev["event_date"], ev["title"] or "Inasistencia")
                )

        streaks: list[dict[str, Any]] = []
        for skey, entries in per_student_dates.items():
            # Deduplicate same date while preserving chronological order
            by_dt: dict[Any, tuple[str, str, str]] = {}
            for dt_obj, sname, raw_d, motive in entries:
                by_dt.setdefault(dt_obj, (sname, raw_d, motive))
            sorted_dts = sorted(by_dt.keys())
            if len(sorted_dts) < 2:
                continue
            run: list[Any] = [sorted_dts[0]]
            for cur_dt in sorted_dts[1:]:
                prev_dt = run[-1]
                gap = (cur_dt - prev_dt).days
                is_consecutive_school_day = gap == 1 or (prev_dt.weekday() == 4 and cur_dt.weekday() == 0 and gap == 3)
                if is_consecutive_school_day:
                    run.append(cur_dt)
                else:
                    if len(run) >= 2:
                        streaks.append(
                            {
                                "student_key": skey,
                                "student_name": by_dt[run[0]][0],
                                "days": len(run),
                                "start_date": by_dt[run[0]][1],
                                "end_date": by_dt[run[-1]][1],
                                "motives": sorted({by_dt[x][2] for x in run}),
                            }
                        )
                    run = [cur_dt]
            if len(run) >= 2:
                streaks.append(
                    {
                        "student_key": skey,
                        "student_name": by_dt[run[0]][0],
                        "days": len(run),
                        "start_date": by_dt[run[0]][1],
                        "end_date": by_dt[run[-1]][1],
                        "motives": sorted({by_dt[x][2] for x in run}),
                    }
                )
        streaks.sort(key=lambda x: x["days"], reverse=True)

        tar_ev_cnt = conn.execute(
            "SELECT COUNT(*) FROM snapshot_events WHERE snapshot_id = ? AND event_kind = 'tardies' AND event_date != ''",
            (sid,),
        ).fetchone()[0]

    return {
        "has_snapshot": True,
        "snapshot_id": sid,
        "course_id": cid,
        "course": snap["course_name"],
        "period": snap["period"],
        "cutoff": snap["cutoff"],
        "source_label": snap["source_label"],
        "official_class_grade": snap["class_grade"],
        "computed_overall_mean": computed_overall,
        "valid_overall_count": len(valid_overall),
        "total_enrolled": total_enrolled,
        "subjects_radar": subjects_radar,
        "heatmap_rows": heatmap_rows,
        "needs_matrix": needs_matrix,
        "attendance_patterns": {
            "has_verified_dates": verified_dates_count > 0,
            "verified_events_count": verified_dates_count,
            "weekdays": [{"day": weekday_names[i], "count": wd_counts[i]} for i in range(5)],
            "months": [{"month": k, "count": v} for k, v in sorted(month_counts.items())],
            "streaks": streaks,
        },
        "tardies_patterns": {
            "has_individual_dates": bool(tar_ev_cnt > 0),
            "message": (
                "Fechas individuales verificadas de atrasos disponibles."
                if tar_ev_cnt > 0
                else "La exportación actual de atrasos solo contiene totales acumulados por estudiante sin fechas individuales; el análisis temporal se omite."
            ),
        },
        "recognitions": list_recognitions(data_dir, course_name=snap["course_name"]),
        "goals": list_course_goals(data_dir, course_name=snap["course_name"]),
    }


def _count_weekdays_between(start_iso: str, end_iso: str) -> int:
    """Count inferred school weekdays (Mon-Fri) strictly after start_iso up to end_iso, bounded >= 0."""
    if not start_iso or not end_iso or end_iso <= start_iso:
        return 0
    try:
        d1 = datetime.strptime(start_iso, "%Y-%m-%d").date()
        d2 = datetime.strptime(end_iso, "%Y-%m-%d").date()
    except ValueError:
        return 0
    cur = d1 + timedelta(days=1)
    cnt = 0
    while cur <= d2:
        if cur.weekday() < 5:
            cnt += 1
        cur += timedelta(days=1)
    return cnt


def simulate_attendance_projection(
    data_dir: str,
    *,
    snapshot_id: int | None = None,
    course_name: str = "",
    target_pct: float = 85.0,
    remaining_days: int | None = None,
    s2_end: str = "",
) -> dict[str, Any]:
    """Read-only attendance projection simulator starting from the snapshot cutoff date. Never modifies SQLite."""
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return {"has_snapshot": False, "rows": [], "disclaimer": "Sin historial cargado."}

    clean_target = max(1.0, min(100.0, float(target_pct or 85.0)))
    with _connect(db_path) as conn:
        snap = _pick_target_snapshot(conn, snapshot_id=snapshot_id, course_name=course_name)
        if not snap:
            return {"has_snapshot": False, "rows": [], "disclaimer": "Sin corte disponible."}

        cutoff_iso = str(snap["cutoff_iso"] or _to_iso_cmp(snap["cutoff"]))
        if remaining_days is not None:
            rem = max(0, int(remaining_days))
            rem_origin = "manual_docente"
        elif s2_end.strip():
            end_iso = _to_iso_cmp(s2_end.strip())
            rem = _count_weekdays_between(cutoff_iso, end_iso) if (cutoff_iso and end_iso) else 0
            rem_origin = "inferido_lun_vie"
        else:
            rem = 0
            rem_origin = "sin_calendario"

        inds = conn.execute(
            """
            SELECT si.*, st.student_key
            FROM snapshot_indicators si JOIN students st ON st.id = si.student_id
            WHERE si.snapshot_id = ?
            ORDER BY COALESCE(si.n_lista, 9999), si.student_name ASC
            """,
            (snap["id"],),
        ).fetchall()

        out_rows: list[dict[str, Any]] = []
        for r in inds:
            prov = json.loads(r["provenance_json"] or "{}")
            att_kind = prov.get("att", "")
            wd = r["working_days"]
            ad = r["attended_days"]
            origin = str(r["working_days_origin"] or prov.get("days_origin") or "missing")

            if (
                r["attendance"] is None
                or att_kind in ("ambiguous", "empty_cell", "unmatched", "source_missing")
                or wd is None
                or ad is None
                or int(wd) <= 0
            ):
                out_rows.append(
                    {
                        "student_key": r["student_key"],
                        "name": r["student_name"],
                        "official_attendance": r["attendance"],
                        "att_with_justified": r["attendance_with_justified"],
                        "working_days": wd,
                        "attended_days": ad,
                        "days_origin": origin,
                        "projected_total_days": None,
                        "max_reachable_pct": None,
                        "needed_days": None,
                        "sim_status": "sin_base",
                        "sim_label": "Sin base suficiente",
                    }
                )
                continue

            wd_i = max(0, int(wd))
            ad_i = max(0, int(ad))
            tot_proj = wd_i + rem
            if tot_proj <= 0:
                out_rows.append(
                    {
                        "student_key": r["student_key"],
                        "name": r["student_name"],
                        "official_attendance": r["attendance"],
                        "att_with_justified": r["attendance_with_justified"],
                        "working_days": wd_i,
                        "attended_days": ad_i,
                        "days_origin": origin,
                        "projected_total_days": None,
                        "max_reachable_pct": None,
                        "needed_days": None,
                        "sim_status": "sin_base",
                        "sim_label": "Sin base proyectable",
                    }
                )
                continue

            max_pct = round(min(100.0, 100.0 * (ad_i + rem) / tot_proj), 1)
            req_total = math.ceil((clean_target / 100.0) * tot_proj - 1e-9)
            needed = max(0, req_total - ad_i)
            if needed == 0:
                s_st, s_lbl = "asegurada", "Meta asegurada (0 días adicionales)"
            elif needed <= rem:
                s_st, s_lbl = "alcanzable", f"Requiere {needed} de {rem} días restantes"
            else:
                s_st, s_lbl = "inalcanzable", f"Meta inalcanzable en este corte ({needed} > {rem} rest.)"

            out_rows.append(
                {
                    "student_key": r["student_key"],
                    "name": r["student_name"],
                    "official_attendance": r["attendance"],
                    "att_with_justified": r["attendance_with_justified"],
                    "working_days": wd_i,
                    "attended_days": ad_i,
                    "days_origin": origin,
                    "projected_total_days": tot_proj,
                    "max_reachable_pct": max_pct,
                    "needed_days": needed,
                    "sim_status": s_st,
                    "sim_label": s_lbl,
                }
            )

    return {
        "has_snapshot": True,
        "snapshot_id": int(snap["id"]),
        "course": snap["course_name"],
        "cutoff": snap["cutoff"],
        "cutoff_iso": cutoff_iso,
        "s2_end": s2_end,
        "target_pct": clean_target,
        "remaining_days": rem,
        "remaining_origin": rem_origin,
        "disclaimer": (
            "Simulación proyectada referencial desde la fecha efectiva del corte. "
            "No modifica la asistencia oficial de Lirmi, no confunde justificaciones con asistencia oficial y no emite decisiones de promoción."
        ),
        "rows": out_rows,
    }


def list_recognitions(
    data_dir: str,
    *,
    course_name: str = "",
    snapshot_id: int | None = None,
) -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        sql = """
            SELECT r.*, s.cutoff, s.period, c.course_name
            FROM student_recognitions r
            JOIN snapshots s ON s.id = r.snapshot_id
            JOIN courses c ON c.id = r.course_id
        """
        clauses: list[str] = []
        params: list[Any] = []
        if course_name.strip():
            clauses.append("c.course_norm = ?")
            params.append(lirmi_exports.norm_text(course_name))
        if snapshot_id is not None:
            clauses.append("r.snapshot_id = ?")
            params.append(int(snapshot_id))
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY CASE r.status WHEN 'confirmed' THEN 0 WHEN 'suggested' THEN 1 ELSE 2 END, s.cutoff_iso DESC, r.id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def suggest_recognitions(
    data_dir: str,
    *,
    snapshot_id: int | None = None,
    baseline_snapshot_id: int | None = None,
    course_name: str = "",
) -> dict[str, Any]:
    """Suggest recognitions (including all ties); block progress/superacion if baseline snapshot is incompatible."""
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        snap = _pick_target_snapshot(conn, snapshot_id=snapshot_id, course_name=course_name)
        if not snap:
            raise ValueError("No hay corte disponible para calcular reconocimientos.")
        sid = int(snap["id"])
        cid = int(snap["course_id"])
        inds = conn.execute(
            """
            SELECT si.*, st.student_key
            FROM snapshot_indicators si JOIN students st ON st.id = si.student_id
            WHERE si.snapshot_id = ?
            ORDER BY COALESCE(si.n_lista, 9999), si.student_name ASC
            """,
            (sid,),
        ).fetchall()

        inserted = 0

        def _insert_recog(
            *,
            student_id: int | None,
            student_key: str,
            student_name: str,
            category: str,
            basis: str,
            metric_val: float | None,
            base_sid: int | None = None,
            tie_group: int = 0,
        ) -> None:
            nonlocal inserted
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO student_recognitions(
                    course_id, snapshot_id, baseline_snapshot_id, student_id, student_key, student_name,
                    category, basis_summary, metric_value, is_manual, tie_group, status, note, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 'suggested', '', ?, ?)
                """,
                (cid, sid, base_sid, student_id, student_key, student_name, category, basis, metric_val, tie_group, now, now),
            )
            if cur.rowcount > 0:
                inserted += 1

        # 1. Constancia (asistencia verificada >= 98%, preserving all ties in top/band)
        const_cands: list[tuple[sqlite3.Row, float]] = []
        for r in inds:
            prov = json.loads(r["provenance_json"] or "{}")
            if r["attendance"] is not None and prov.get("att") == "verified" and float(r["attendance"]) >= 98.0:
                const_cands.append((r, float(r["attendance"])))
        if const_cands:
            top_att = max(v for _, v in const_cands)
            tied = [(r, v) for r, v in const_cands if v == top_att]
            for r, v in tied:
                _insert_recog(
                    student_id=r["student_id"],
                    student_key=r["student_key"],
                    student_name=r["student_name"],
                    category="constancia",
                    basis=f"Asistencia oficial verificada de {v:.1f}% en {snap['cutoff']}",
                    metric_val=v,
                    tie_group=1 if len(tied) > 1 else 0,
                )

        # 2. Puntualidad (0 atrasos verificados, preserving all ties)
        punt_cands: list[sqlite3.Row] = []
        for r in inds:
            prov = json.loads(r["provenance_json"] or "{}")
            if r["tardies"] is not None and prov.get("tar") not in ("source_missing", "ambiguous", "unmatched", "") and int(r["tardies"]) == 0:
                punt_cands.append(r)
        for r in punt_cands:
            _insert_recog(
                student_id=r["student_id"],
                student_key=r["student_key"],
                student_name=r["student_name"],
                category="puntualidad",
                basis=f"0 atrasos registrados (fuente verificada al {snap['cutoff']})",
                metric_val=0.0,
                tie_group=1 if len(punt_cands) > 1 else 0,
            )

        # 3 & 4. Progreso & Superación: strictly require compatible baseline cut!
        resolved_base_id = baseline_snapshot_id
        if resolved_base_id is None:
            fam = _period_family(snap["period"])
            c_iso = str(snap["cutoff_iso"] or _to_iso_cmp(snap["cutoff"]))
            cand_prev = conn.execute(
                """
                SELECT id, period, period_norm, cutoff, cutoff_iso
                FROM snapshots
                WHERE course_id = ? AND is_latest_revision = 1 AND id != ?
                ORDER BY cutoff_iso DESC, revision_no DESC, id DESC
                """,
                (cid, sid),
            ).fetchall()
            for cp in cand_prev:
                if _period_family(cp["period"]) != fam:
                    continue
                if cp["period_norm"] == snap["period_norm"] and str(cp["cutoff"] or "").strip() == str(snap["cutoff"] or "").strip():
                    continue
                p_iso = str(cp["cutoff_iso"] or _to_iso_cmp(cp["cutoff"]))
                if (c_iso and p_iso and p_iso < c_iso) or (not c_iso and cp["id"] < sid):
                    resolved_base_id = int(cp["id"])
                    break

    progress_blocked = False
    progress_reason = ""
    if resolved_base_id is not None:
        comp = compare_snapshots(data_dir, int(resolved_base_id), sid)
        if not comp.get("compatible"):
            progress_blocked = True
            progress_reason = str(comp.get("reason") or "Cortes incompatibles para medir progreso.")
        else:
            deltas = comp.get("student_deltas") or []
            prov_map: dict[str, dict[str, Any]] = {}
            with _connect(db_path) as conn:
                for ir in conn.execute(
                    "SELECT st.student_key, si.student_id, si.provenance_json FROM snapshot_indicators si JOIN students st ON st.id = si.student_id WHERE si.snapshot_id = ?",
                    (sid,),
                ).fetchall():
                    prov_map[ir["student_key"]] = {"sid": ir["student_id"], "prov": json.loads(ir["provenance_json"] or "{}")}

                g_cands = [d for d in deltas if d.get("grade_delta") is not None and float(d["grade_delta"]) >= 0.3]
                if g_cands:
                    max_gd = max(float(d["grade_delta"]) for d in g_cands)
                    tied_g = [d for d in g_cands if round(float(d["grade_delta"]), 2) == round(max_gd, 2)]
                    for d in tied_g:
                        pm = prov_map.get(d["student_key"]) or {}
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO student_recognitions(
                                course_id, snapshot_id, baseline_snapshot_id, student_id, student_key, student_name,
                                category, basis_summary, metric_value, is_manual, tie_group, status, note, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, 'progreso', ?, ?, 0, ?, 'suggested', '', ?, ?)
                            """,
                            (
                                cid,
                                sid,
                                int(resolved_base_id),
                                pm.get("sid"),
                                d["student_key"],
                                d["name"],
                                f"Alza de +{float(d['grade_delta']):.2f} en promedio ({d['grade_a']} → {d['grade_b']}) entre cortes compatibles",
                                float(d["grade_delta"]),
                                1 if len(tied_g) > 1 else 0,
                                now,
                                now,
                            ),
                        )

                a_cands = [
                    d
                    for d in deltas
                    if d.get("att_delta") is not None
                    and float(d["att_delta"]) >= 3.0
                    and (prov_map.get(d["student_key"], {}).get("prov", {}).get("att") == "verified")
                ]
                if a_cands:
                    max_ad = max(float(d["att_delta"]) for d in a_cands)
                    tied_a = [d for d in a_cands if round(float(d["att_delta"]), 1) == round(max_ad, 1)]
                    for d in tied_a:
                        pm = prov_map.get(d["student_key"]) or {}
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO student_recognitions(
                                course_id, snapshot_id, baseline_snapshot_id, student_id, student_key, student_name,
                                category, basis_summary, metric_value, is_manual, tie_group, status, note, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, 'superacion', ?, ?, 0, ?, 'suggested', '', ?, ?)
                            """,
                            (
                                cid,
                                sid,
                                int(resolved_base_id),
                                pm.get("sid"),
                                d["student_key"],
                                d["name"],
                                f"Mejora de +{float(d['att_delta']):.1f}% en asistencia verificada ({d['att_a']}% → {d['att_b']}%) entre cortes compatibles",
                                float(d["att_delta"]),
                                1 if len(tied_a) > 1 else 0,
                                now,
                                now,
                            ),
                        )

    return {
        "snapshot_id": sid,
        "baseline_snapshot_id": resolved_base_id,
        "progress_blocked": progress_blocked,
        "progress_blocked_reason": progress_reason,
        "items": list_recognitions(data_dir, snapshot_id=sid),
    }


def save_student_recognition(
    data_dir: str,
    *,
    student_key: str = "",
    student_name: str,
    course_name: str = "",
    snapshot_id: int | None = None,
    category: str = "seleccion_docente",
    basis_summary: str,
    note: str = "",
) -> dict[str, Any]:
    if not basis_summary.strip():
        raise ValueError("El fundamento del reconocimiento es obligatorio.")
    cat = category.strip().lower() or "seleccion_docente"
    if cat not in ("superacion", "constancia", "puntualidad", "progreso", "seleccion_docente"):
        raise ValueError(f"Categoría de reconocimiento inválida: {category}")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        snap = _pick_target_snapshot(conn, snapshot_id=snapshot_id, course_name=course_name)
        if not snap:
            raise ValueError("No existe un corte guardado al cual vincular el reconocimiento.")
        cid, st_id, skey, sname = _resolve_student_and_course(
            conn, student_key=student_key, student_name=student_name, course_name=snap["course_name"]
        )
        sid = int(snap["id"])
        existing = conn.execute(
            "SELECT id FROM student_recognitions WHERE snapshot_id = ? AND student_key = ? AND category = ?",
            (sid, skey, cat),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE student_recognitions
                SET basis_summary = ?, is_manual = 1, status = 'confirmed', note = ?, updated_at = ?
                WHERE id = ?
                """,
                (basis_summary.strip(), note.strip(), now, existing["id"]),
            )
            rid = int(existing["id"])
        else:
            cur = conn.execute(
                """
                INSERT INTO student_recognitions(
                    course_id, snapshot_id, baseline_snapshot_id, student_id, student_key, student_name,
                    category, basis_summary, metric_value, is_manual, tie_group, status, note, created_at, updated_at
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, NULL, 1, 0, 'confirmed', ?, ?, ?)
                """,
                (cid or int(snap["course_id"]), sid, st_id, skey, sname, cat, basis_summary.strip(), note.strip(), now, now),
            )
            rid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM student_recognitions WHERE id = ?", (rid,)).fetchone()
        return dict(row)


def update_recognition_status(
    data_dir: str,
    recognition_id: int,
    *,
    status: str,
    note: str = "",
) -> dict[str, Any]:
    st_clean = status.strip().lower()
    if st_clean not in ("suggested", "confirmed", "dismissed"):
        raise ValueError(f"Estado de reconocimiento inválido: {status}")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM student_recognitions WHERE id = ?", (int(recognition_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró el reconocimiento #{recognition_id}.")
        conn.execute(
            "UPDATE student_recognitions SET status = ?, note = ?, updated_at = ? WHERE id = ?",
            (st_clean, note.strip() or row["note"], now, int(recognition_id)),
        )
        return dict(conn.execute("SELECT * FROM student_recognitions WHERE id = ?", (int(recognition_id),)).fetchone())


def list_course_goals(data_dir: str, *, course_name: str = "") -> list[dict[str, Any]]:
    db_path = get_db_path(data_dir)
    if not db_path.is_file():
        return []
    with _connect(db_path) as conn:
        sql = """
            SELECT g.*, c.course_name
            FROM course_goals g JOIN courses c ON c.id = g.course_id
        """
        params: list[Any] = []
        if course_name.strip():
            sql += " WHERE c.course_norm = ?"
            params.append(lirmi_exports.norm_text(course_name))
        sql += " ORDER BY CASE g.status WHEN 'active' THEN 0 WHEN 'in_review' THEN 1 ELSE 2 END, g.id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def save_course_goal(
    data_dir: str,
    *,
    title: str,
    course_name: str = "",
    category: str = "meta_colectiva",
    target_description: str = "",
    activity_plan: str = "",
    next_review_date: str = "",
    meeting_snapshot_id: int | None = None,
) -> dict[str, Any]:
    if not title.strip():
        raise ValueError("El título de la meta o actividad de orientación es obligatorio.")
    if next_review_date.strip() and not _to_iso_cmp(next_review_date):
        raise ValueError("La fecha de revisión debe tener formato DD-MM-AAAA.")
    cat = category.strip().lower() or "meta_colectiva"
    if cat not in ("meta_colectiva", "orientacion"):
        raise ValueError(f"Categoría de meta inválida: {category}")
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        cid: int | None = None
        if course_name.strip():
            c = conn.execute(
                "SELECT id FROM courses WHERE course_norm = ? ORDER BY school_year DESC, id DESC LIMIT 1",
                (lirmi_exports.norm_text(course_name),),
            ).fetchone()
            if c:
                cid = int(c["id"])
        if cid is None:
            c2 = conn.execute("SELECT id FROM courses ORDER BY school_year DESC, id DESC LIMIT 1").fetchone()
            if not c2:
                raise ValueError("No hay ningún curso registrado en SQLite aún para asociar la meta.")
            cid = int(c2["id"])
        cur = conn.execute(
            """
            INSERT INTO course_goals(
                course_id, title, category, target_description, activity_plan,
                next_review_date, meeting_snapshot_id, status, review_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', '', ?, ?)
            """,
            (
                cid,
                title.strip(),
                cat,
                target_description.strip(),
                activity_plan.strip(),
                next_review_date.strip(),
                meeting_snapshot_id,
                now,
                now,
            ),
        )
        return dict(conn.execute("SELECT * FROM course_goals WHERE id = ?", (int(cur.lastrowid),)).fetchone())


def update_course_goal(
    data_dir: str,
    goal_id: int,
    *,
    status: str = "",
    review_note: str = "",
    next_review_date: str = "",
) -> dict[str, Any]:
    db_path = ensure_initialized(data_dir)
    now = _now_iso()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM course_goals WHERE id = ?", (int(goal_id),)).fetchone()
        if not row:
            raise ValueError(f"No se encontró la meta grupal #{goal_id}.")
        st_clean = status.strip().lower() if status.strip() else row["status"]
        if st_clean not in ("active", "in_review", "achieved", "closed"):
            raise ValueError(f"Estado de meta inválido: {status}")
        if next_review_date.strip() and not _to_iso_cmp(next_review_date):
            raise ValueError("La fecha de revisión debe tener formato DD-MM-AAAA.")
        conn.execute(
            """
            UPDATE course_goals
            SET status = ?, review_note = ?, next_review_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                st_clean,
                review_note.strip() or row["review_note"],
                next_review_date.strip() or row["next_review_date"],
                now,
                int(goal_id),
            ),
        )
        return dict(conn.execute("SELECT * FROM course_goals WHERE id = ?", (int(goal_id),)).fetchone())
