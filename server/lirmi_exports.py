"""Read-only parser for official Lirmi exports (.xls, .xlsx, .csv) for Centro Jefatura."""

from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime
import os
import re
import unicodedata
from typing import Any

import openpyxl
import xlrd

SANTA_MARIA_2026_COURSES = [
    {"name": "Primer Nivel Transición A", "short": "NT1", "grupo_id": 250894},
    {"name": "Segundo Nivel Transición A", "short": "NT2", "grupo_id": 250895},
    {"name": "1° Básico A", "short": "1° Básico", "grupo_id": 250896},
    {"name": "2° Básico A", "short": "2° Básico", "grupo_id": 250897},
    {"name": "3° Básico A", "short": "3° Básico", "grupo_id": 250898},
    {"name": "4° Básico A", "short": "4° Básico", "grupo_id": 250899},
    {"name": "5° Básico A", "short": "5° Básico", "grupo_id": 250901},
    {"name": "6° Básico A", "short": "6° Básico", "grupo_id": 250892},
    {"name": "7° Básico A", "short": "7° Básico", "grupo_id": 250900},
    {"name": "8° Básico A", "short": "8° Básico", "grupo_id": 250893},
]

SUPPORTED_EXTS = (".xls", ".xlsx", ".csv")


def norm_text(val: Any) -> str:
    decomposed = unicodedata.normalize("NFKD", str(val or ""))
    clean = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    clean = re.sub(r"[^A-Za-z0-9%\s]", " ", clean).lower()
    return re.sub(r"\s+", " ", clean).strip()


def norm_name(val: Any) -> str:
    decomposed = unicodedata.normalize("NFKD", str(val or ""))
    clean = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    clean = re.sub(r"[^A-Za-z0-9\s]", " ", clean).upper()
    return re.sub(r"\s+", " ", clean).strip()


def name_token_key(val: Any) -> str:
    tokens = sorted(norm_name(val).split())
    return " ".join(tokens)


def _course_matches(candidate: Any, target: str) -> bool:
    c_norm = norm_text(candidate).replace("o ", " ").replace("º ", " ").replace("° ", " ")
    t_norm = norm_text(target).replace("o ", " ").replace("º ", " ").replace("° ", " ")
    if not c_norm or not t_norm:
        return False
    if c_norm == t_norm:
        return True
    c_compact = re.sub(r"\b(\d+)\s*[o°º]?\b", r"\1", norm_text(candidate))
    t_compact = re.sub(r"\b(\d+)\s*[o°º]?\b", r"\1", norm_text(target))
    if c_compact == t_compact:
        return True
    return c_compact in t_compact or t_compact in c_compact


def _parse_number(val: Any, min_v: float, max_v: float) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        num = float(val)
    else:
        raw = str(val).strip().replace("%", "").replace(",", ".")
        if not raw or raw in ("-", "—", "s/n", "S/N", "null", "N/A"):
            return None
        try:
            num = float(raw)
        except ValueError:
            return None
    if min_v <= num <= max_v:
        return round(num, 2)
    return None


def _parse_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(round(val))
    raw = str(val).strip()
    m = re.match(r"^(-?\d+)", raw)
    return int(m.group(1)) if m else None


def _read_table_rows(path: str) -> list[list[Any]]:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        wb = xlrd.open_workbook(path, ignore_workbook_corruption=True)
        sh = wb.sheet_by_index(0)
        return [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]
    if ext == ".xlsx":
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sh = wb.active
            return [list(row) for row in sh.iter_rows(values_only=True)]
        finally:
            wb.close()
    if ext == ".csv":
        for enc in ("utf-8-sig", "latin-1"):
            try:
                with open(path, encoding=enc, newline="") as f:
                    sample = f.read(2048)
                    f.seek(0)
                    delim = ";" if sample.count(";") >= sample.count(",") else ","
                    return [row for row in csv.reader(f, delimiter=delim)]
            except UnicodeDecodeError:
                continue
    return []


def _extract_top_meta(rows: list[list[Any]], limit_rows: int) -> dict[str, str]:
    meta: dict[str, str] = {}
    for row in rows[:limit_rows]:
        if len(row) < 2:
            continue
        k = norm_text(row[0]).rstrip(":")
        v = str(row[1] or "").strip()
        if not v:
            continue
        if k in ("curso", "nivel", "grupo") and "course" not in meta:
            meta["course"] = v
        elif k in ("periodo", "semestre", "periodo escolar") and "period" not in meta:
            meta["period"] = v
        elif k in ("fecha", "fecha corte", "fecha de corte", "corte") and "cutoff" not in meta:
            meta["cutoff"] = v
    return meta


def _find_header_row(rows: list[list[Any]]) -> tuple[int, list[str]] | None:
    for idx, row in enumerate(rows[:20]):
        norms = [norm_text(c) for c in row]
        non_empty = [c for c in norms if c]
        if len(non_empty) < 2:
            continue
        has_name = any(c in ("nombre", "estudiante", "alumno", "nombre completo", "estudiantes") or "nombre" in c for c in norms)
        has_tipo = any(c in ("tipo", "categoria", "clasificacion", "tipo anotacion", "tipo de anotacion") for c in norms)
        if has_name or has_tipo:
            return idx, norms
    return None


def _col_index(headers: list[str], exact: tuple[str, ...], contains: tuple[str, ...] = ()) -> int | None:
    for cand in exact:
        for i, h in enumerate(headers):
            if h == cand:
                return i
    for cand in contains:
        for i, h in enumerate(headers):
            if cand in h:
                return i
    return None


def _is_summary_row(name_raw: str) -> str | None:
    n = norm_text(name_raw)
    if not n:
        return None
    if any(tok in n for tok in ("promedio curso", "promedio general", "total curso", "asistencia curso", "resumen curso")):
        return n
    return None


def _is_withdrawn(row: list[Any], idx_estado: int | None, idx_retiro: int | None) -> bool:
    if idx_estado is not None and idx_estado < len(row):
        st = norm_text(row[idx_estado])
        if "retirad" in st or "traslad" in st:
            return True
    if idx_retiro is not None and idx_retiro < len(row):
        ret = str(row[idx_retiro] or "").strip()
        if ret and ret not in ("-", "—", "0", "no"):
            return True
    return False


def _parse_annotations_rows(rows: list[list[Any]], header_idx: int, headers: list[str]) -> tuple[int, int] | None:
    idx_tipo = _col_index(
        headers,
        ("tipo", "categoria", "clasificacion", "tipo anotacion", "tipo de anotacion"),
        ("tipo", "categoria", "clasificacion"),
    )
    if idx_tipo is None:
        return None
    pos = 0
    neg = 0
    for row in rows[header_idx + 1 :]:
        if idx_tipo >= len(row):
            continue
        val = norm_text(row[idx_tipo])
        if not val:
            continue
        if "positiv" in val:
            pos += 1
        elif "negativ" in val:
            neg += 1
    return pos, neg


# ---------------------------------------------------------------------------
# Dedicated Lirmi official Excel parsers
# ---------------------------------------------------------------------------


def parse_calificaciones_xlsx(path: str) -> dict[str, Any]:
    """Parse Lirmi's Registro_calificaciones_<curso>_{PRIMER,SEGUNDO,anual}.xlsx."""
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        sheet_name = "Calificaciones" if "Calificaciones" in wb.sheetnames else wb.sheetnames[0]
        ws = wb[sheet_name]

        course_name = ""
        period = ""
        cutoff = ""
        class_grade: float | None = None
        hdr_row_idx: int | None = None

        for r in range(1, min(30, ws.max_row + 1)):
            for c in range(1, min(8, ws.max_column)):
                key_raw = str(ws.cell(r, c).value or "").strip()
                if not key_raw:
                    continue
                val_raw = ws.cell(r, c + 1).value
                k_norm = norm_text(key_raw).rstrip(":")
                if k_norm == "curso" and val_raw and not course_name:
                    course_name = str(val_raw).strip()
                elif k_norm == "periodo" and val_raw and not period:
                    period = str(val_raw).strip()
                elif k_norm == "fecha" and val_raw and not cutoff:
                    cutoff = str(val_raw).strip()
                elif k_norm == "promedio curso" and val_raw is not None and class_grade is None:
                    class_grade = _parse_number(val_raw, 1.0, 7.0)

            row_norms = [norm_text(ws.cell(r, c).value) for c in range(1, min(8, ws.max_column + 1))]
            if ("n" in row_norms or "no" in row_norms or "n " in row_norms or str(ws.cell(r, 1).value or "").strip() in ("N°", "Nº", "N")) and any(
                "estudiante" in x or "nombre" in x for x in row_norms
            ):
                hdr_row_idx = r
                break

        if hdr_row_idx is None:
            raise ValueError("No se encontró la cabecera de estudiantes en la planilla de calificaciones.")

        # Collect subject titles from the 1 or 2 rows above hdr_row_idx (Annual has row 14=subject, row 15=semester/Promedios)
        merged_map: dict[int, str] = {}
        candidate_rows = [r for r in (hdr_row_idx - 2, hdr_row_idx - 1) if r >= 1]
        for sr in candidate_rows:
            for mrange in ws.merged_cells.ranges:
                if mrange.min_row <= sr <= mrange.max_row:
                    lbl = str(ws.cell(mrange.min_row, mrange.min_col).value or "").strip()
                    if lbl and not re.match(r"^(PRIMER|SEGUNDO|TERCER|PROMEDIOS)", lbl, re.I):
                        for col_i in range(mrange.min_col, mrange.max_col + 1):
                            merged_map.setdefault(col_i, lbl)
            for col_i in range(4, ws.max_column + 1):
                lbl = str(ws.cell(sr, col_i).value or "").strip()
                if lbl and not re.match(r"^(PRIMER|SEGUNDO|TERCER|PROMEDIOS)", lbl, re.I):
                    merged_map.setdefault(col_i, lbl)

        x_cols: list[tuple[int, str, str]] = []
        for col_i in range(4, ws.max_column + 1):
            h_val = str(ws.cell(hdr_row_idx, col_i).value or "").strip().upper()
            if h_val in ("X1", "X2", "X3", "XF", "PROM", "PROMEDIO") or re.match(r"^X\d+$", h_val):
                subj_lbl = merged_map.get(col_i, "")
                x_cols.append((col_i, h_val, subj_lbl))

        if not x_cols:
            raise ValueError("No se detectaron columnas de promedio (X1/X2/XF) en la planilla de calificaciones.")

        is_annual = any(h == "XF" for _, h, _ in x_cols) or "anual" in norm_text(period)

        overall_col: int | None = None
        overall_s1_col: int | None = None
        overall_s2_col: int | None = None
        subject_cols: list[tuple[int, str]] = []

        if is_annual:
            # In Annual Excel, last triplet belongs to "Promedio estudiante" (X1, X2, XF)
            # and each subject has X1, X2, XF (we pick XF for each subject!)
            prom_est_cols = [(c, h) for c, h, lbl in x_cols if "promedio estudiante" in norm_text(lbl)]
            if prom_est_cols:
                for c, h in prom_est_cols:
                    if h == "X1":
                        overall_s1_col = c
                    elif h == "X2":
                        overall_s2_col = c
                    elif h == "XF":
                        overall_col = c
            else:
                xf_all = [(c, lbl) for c, h, lbl in x_cols if h == "XF"]
                if xf_all:
                    overall_col = xf_all[-1][0]
                if len(x_cols) >= 3 and x_cols[-1][1] == "XF":
                    overall_s1_col = x_cols[-3][0]
                    overall_s2_col = x_cols[-2][0]

            # Note: In Annual Excel, sometimes the subject right before Orientación (Religión)
            # wasn't merged across X1..XF so lbl can be empty on X1/X2/XF; propagate merged subject or keep only XF
            seen_subj: set[str] = set()
            last_nonempty_lbl = ""
            for col_i, h_val, lbl in x_cols:
                if "promedio estudiante" in norm_text(lbl):
                    continue
                if overall_col is not None and col_i >= overall_col - 2 and not lbl:
                    continue
                if lbl:
                    last_nonempty_lbl = lbl
                if h_val == "XF":
                    eff_lbl = lbl or last_nonempty_lbl
                    if eff_lbl and eff_lbl not in seen_subj:
                        seen_subj.add(eff_lbl)
                        subject_cols.append((col_i, eff_lbl))
        else:
            for idx, (col_i, _, subj_lbl) in enumerate(x_cols):
                if idx == len(x_cols) - 1 and not subj_lbl:
                    overall_col = col_i
                elif subj_lbl:
                    subject_cols.append((col_i, subj_lbl))
            if overall_col is None:
                overall_col = x_cols[-1][0]

        if overall_col is None:
            overall_col = x_cols[-1][0]

        subjects_clean: list[str] = [lbl for _, lbl in subject_cols]
        students: list[dict[str, Any]] = []
        withdrawn: list[str] = []

        for r in range(hdr_row_idx + 1, ws.max_row + 1):
            n_val = ws.cell(r, 1).value
            if not isinstance(n_val, (int, float)):
                break
            cell_name = ws.cell(r, 3)
            raw_name = str(cell_name.value or "").strip()
            if not raw_name:
                continue

            is_strike = bool(cell_name.font and cell_name.font.strike)
            font_rgb = str(getattr(getattr(cell_name.font, "color", None), "rgb", "") or "").upper()
            if is_strike or (font_rgb.endswith("FF0000") and is_strike):
                withdrawn.append(raw_name)
                continue

            overall_grade = _parse_number(ws.cell(r, overall_col).value, 1.0, 7.0)
            s1_grade = _parse_number(ws.cell(r, overall_s1_col).value, 1.0, 7.0) if overall_s1_col else None
            s2_grade = _parse_number(ws.cell(r, overall_s2_col).value, 1.0, 7.0) if overall_s2_col else None

            subj_grades: dict[str, float | str | None] = {}
            for col_i, subj_lbl in subject_cols:
                raw_v = ws.cell(r, col_i).value
                num_v = _parse_number(raw_v, 1.0, 7.0)
                if num_v is not None:
                    subj_grades[subj_lbl] = num_v
                elif raw_v is not None and str(raw_v).strip() not in ("", "-", "—"):
                    subj_grades[subj_lbl] = str(raw_v).strip()
                else:
                    subj_grades[subj_lbl] = None

            students.append(
                {
                    "n_lista": int(n_val),
                    "name": raw_name,
                    "grade": overall_grade,
                    "grade_s1": s1_grade,
                    "grade_s2": s2_grade,
                    "subjects": subj_grades,
                }
            )

        return {
            "course_name": course_name,
            "period": period,
            "cutoff": cutoff,
            "is_annual": is_annual,
            "class_grade": class_grade,
            "subjects": subjects_clean,
            "students": students,
            "withdrawn": withdrawn,
        }
    finally:
        wb.close()


def parse_asistencia_cursos_xlsx(path: str, course_name: str) -> float | None:
    """Parse Ranking_de_asistencia_general.xlsx and return class attendance % for course_name."""
    rows = _read_table_rows(path)
    if not rows:
        return None
    hdr = _find_header_row(rows)
    if hdr:
        h_idx, headers = hdr
    else:
        h_idx, headers = 0, [norm_text(c) for c in rows[0]]
    idx_curso = _col_index(headers, ("curso", "nombre", "grupo"), ("curso",)) or 0
    idx_att = _col_index(headers, ("porcentaje asistencia", "asistencia", "% asistencia"), ("asistencia", "porcentaje")) or 1
    for row in rows[h_idx + 1 :]:
        if idx_curso < len(row) and _course_matches(row[idx_curso], course_name):
            if idx_att < len(row):
                return _parse_number(row[idx_att], 0.0, 100.0)
    return None


def parse_asistencia_estudiantes_xlsx(path: str) -> dict[str, dict[str, Any]]:
    """Parse Ranking_de_asistencia_estudiantes.xlsx keyed by normalized name."""
    rows = _read_table_rows(path)
    out: dict[str, dict[str, Any]] = {}
    if not rows:
        return out
    hdr = _find_header_row(rows)
    if hdr:
        h_idx, headers = hdr
    else:
        h_idx, headers = 0, [norm_text(c) for c in rows[0]]
    idx_name = _col_index(headers, ("estudiante", "nombre", "alumno"), ("estudiante", "nombre")) or 0
    idx_att = _col_index(headers, ("porcentaje asistencia", "asistencia", "% asistencia"), ("asistencia", "porcentaje")) or 2
    idx_tipo = _col_index(headers, ("tipo asistencia", "estado"), ("tipo",))
    for row in rows[h_idx + 1 :]:
        if idx_name >= len(row):
            continue
        raw_name = str(row[idx_name] or "").strip()
        if not raw_name:
            continue
        pct = _parse_number(row[idx_att], 0.0, 100.0) if idx_att < len(row) else None
        status = str(row[idx_tipo] or "").strip() if (idx_tipo is not None and idx_tipo < len(row)) else ""
        entry = {"name": raw_name, "attendance": pct, "status": status}
        out[norm_name(raw_name)] = entry
        out[name_token_key(raw_name)] = entry
    return out


def parse_detalle_inasistencias_xlsx(path: str, course_name: str = "") -> dict[str, Any]:
    """Parse Lirmi's Detalle_inasistencias.xlsx (one row per student absence day)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        header_raw = next(rows_iter, ())
        headers = [norm_text(c) for c in header_raw]
        i_cur = _col_index(headers, ("curso",), ("curso",))
        i_pat = _col_index(headers, ("apellido paterno",), ("paterno",))
        i_mat = _col_index(headers, ("apellido materno",), ("materno",))
        i_nom = _col_index(headers, ("nombres", "nombre"), ("nombre",))
        i_fec = _col_index(headers, ("fecha de inasistencia", "fecha"), ("fecha",))
        i_mot = _col_index(headers, ("motivo justificacion", "motivo"), ("motivo",))
        i_jus = _col_index(headers, ("justificado por",), ("justificado",))

        by_student: dict[str, dict[str, int]] = {}
        motives_counter: Counter[str] = Counter()
        records: list[dict[str, str]] = []

        for r in rows_iter:
            if not r or not any(r):
                continue
            if course_name and i_cur is not None and i_cur < len(r) and not _course_matches(r[i_cur], course_name):
                continue
            pat = str(r[i_pat] or "").strip() if (i_pat is not None and i_pat < len(r)) else ""
            mat = str(r[i_mat] or "").strip() if (i_mat is not None and i_mat < len(r)) else ""
            nom = str(r[i_nom] or "").strip() if (i_nom is not None and i_nom < len(r)) else ""
            full_name = " ".join(p for p in (pat, mat, nom) if p).strip()
            if not full_name:
                continue

            fec = str(r[i_fec] or "").strip() if (i_fec is not None and i_fec < len(r)) else ""
            mot = str(r[i_mot] or "").strip() if (i_mot is not None and i_mot < len(r)) else ""
            jus_by = str(r[i_jus] or "").strip() if (i_jus is not None and i_jus < len(r)) else ""

            mot_norm = norm_text(mot)
            is_just = bool(mot)
            is_med_lic = "licencia" in mot_norm
            is_med_cita = "cita" in mot_norm or "control medico" in mot_norm

            motives_counter[mot or "Sin justificar"] += 1

            for k in (norm_name(full_name), name_token_key(full_name)):
                bucket = by_student.setdefault(
                    k,
                    {
                        "absences": 0,
                        "medical_leaves": 0,
                        "medical_appts": 0,
                        "justified_other": 0,
                        "justified_total": 0,
                        "unjustified": 0,
                    },
                )
                bucket["absences"] += 1
                if is_just:
                    bucket["justified_total"] += 1
                    if is_med_lic:
                        bucket["medical_leaves"] += 1
                    elif is_med_cita:
                        bucket["medical_appts"] += 1
                    else:
                        bucket["justified_other"] += 1
                else:
                    bucket["unjustified"] += 1

            records.append(
                {
                    "student": full_name,
                    "date": fec,
                    "motivo": mot or "Sin justificar",
                    "justified_by": jus_by,
                    "is_justified": "1" if is_just else "0",
                    "is_medical_leave": "1" if is_med_lic else "0",
                }
            )

        records.sort(key=lambda x: x.get("date", ""), reverse=True)
        return {
            "by_student": by_student,
            "motives_breakdown": [{"motivo": m, "count": c} for m, c in motives_counter.most_common()],
            "records": records,
        }
    finally:
        wb.close()


def _infer_working_days(
    students_att_abs: list[tuple[float | None, int]],
) -> int | None:
    """Infer exact class working days (D.T.) via majority vote from (official_pct, total_absences)."""
    votes: Counter[int] = Counter()
    for pct, inas in students_att_abs:
        if pct is None or inas <= 0 or pct <= 0 or pct >= 100:
            continue
        for dt in range(inas + 1, 240):
            if round(100.0 * (dt - inas) / dt) == round(pct):
                votes[dt] += 1
    if not votes:
        return None
    return votes.most_common(1)[0][0]


def _resolve_student_dt(pct: float | None, inas: int, class_dt: int | None) -> int | None:
    if class_dt is None:
        return None
    if pct is None:
        return class_dt if inas <= class_dt else inas
    if inas == 0:
        return class_dt
    if inas < class_dt and abs(round(100.0 * (class_dt - inas) / class_dt) - round(pct)) <= 1:
        # Exact match with class_dt is preferred
        if round(100.0 * (class_dt - inas) / class_dt) == round(pct):
            return class_dt
    # Late enrollee or shorter enrollment window
    candidates = [
        dt
        for dt in range(max(1, inas), class_dt + 1)
        if round(100.0 * (dt - inas) / dt) == round(pct)
    ]
    if candidates:
        return max(candidates)
    return max(class_dt, inas)


def parse_registros_cursos_xlsx(path: str, course_name: str) -> dict[str, Any]:
    """Parse Registros_-_Cursos.xlsx (Hoja 1 totals + Hoja 2 per-student & incident records)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        course_totals = {"total": 0, "positive": 0, "negative": 0, "observations": 0, "interviews": 0}
        found_hoja1 = False
        if "Hoja 1" in wb.sheetnames:
            ws1 = wb["Hoja 1"]
            rows1 = [list(r) for r in ws1.iter_rows(values_only=True)]
            hdr1 = None
            for i, r in enumerate(rows1[:15]):
                norms = [norm_text(c) for c in r]
                if "curso" in norms and "positivas" in norms:
                    hdr1 = (i, norms)
                    break
            if hdr1:
                h_idx, h_norms = hdr1
                i_cur = h_norms.index("curso")
                i_tot = _col_index(h_norms, ("total registros", "total"), ("total",))
                i_pos = _col_index(h_norms, ("positivas",), ("positiv",))
                i_neg = _col_index(h_norms, ("negativas",), ("negativ",))
                i_obs = _col_index(h_norms, ("observaciones",), ("observacion",))
                i_ent = _col_index(h_norms, ("entrevistas",), ("entrevista",))
                for r in rows1[h_idx + 1 :]:
                    if i_cur < len(r) and _course_matches(r[i_cur], course_name):
                        found_hoja1 = True
                        course_totals = {
                            "total": (_parse_int(r[i_tot]) if i_tot is not None and i_tot < len(r) else 0) or 0,
                            "positive": (_parse_int(r[i_pos]) if i_pos is not None and i_pos < len(r) else 0) or 0,
                            "negative": (_parse_int(r[i_neg]) if i_neg is not None and i_neg < len(r) else 0) or 0,
                            "observations": (_parse_int(r[i_obs]) if i_obs is not None and i_obs < len(r) else 0) or 0,
                            "interviews": (_parse_int(r[i_ent]) if i_ent is not None and i_ent < len(r) else 0) or 0,
                        }
                        break

        by_student: dict[str, dict[str, int]] = {}
        records: list[dict[str, str]] = []

        detail_sheet = "Hoja 2" if "Hoja 2" in wb.sheetnames else (wb.sheetnames[1] if len(wb.sheetnames) > 1 else None)
        if detail_sheet:
            ws2 = wb[detail_sheet]
            rows_iter = ws2.iter_rows(values_only=True)
            header = [norm_text(c) for c in next(rows_iter, ())]
            i_cur = _col_index(header, ("curso",), ("curso",))
            i_nom = _col_index(header, ("nombre estudiante", "nombre"), ("nombre estudiante",))
            i_pat = _col_index(header, ("apellido paterno",), ("paterno",))
            i_mat = _col_index(header, ("apellido materno",), ("materno",))
            i_aut = _col_index(header, ("autor",), ("autor",))
            i_fec = _col_index(header, ("fecha",), ("fecha",))
            i_asi = _col_index(header, ("asignatura",), ("asignatura",))
            i_tip = _col_index(header, ("tipo de registro", "tipo"), ("tipo",))
            i_mot = _col_index(header, ("motivo",), ("motivo",))
            i_cat = _col_index(header, ("categoria",), ("categoria",))
            i_det = _col_index(header, ("detalle",), ("detalle",))
            i_acu = _col_index(header, ("acuerdos",), ("acuerdo",))

            for r in rows_iter:
                if i_cur is None or i_cur >= len(r) or not _course_matches(r[i_cur], course_name):
                    continue
                n_est = str(r[i_nom] or "").strip() if (i_nom is not None and i_nom < len(r)) else ""
                a_pat = str(r[i_pat] or "").strip() if (i_pat is not None and i_pat < len(r)) else ""
                a_mat = str(r[i_mat] or "").strip() if (i_mat is not None and i_mat < len(r)) else ""
                full_name = " ".join(part for part in (a_pat, a_mat, n_est) if part).strip() or "Registro general del curso"

                tipo_raw = str(r[i_tip] or "").strip() if (i_tip is not None and i_tip < len(r)) else ""
                tipo_norm = norm_text(tipo_raw)
                if "positiv" in tipo_norm:
                    kind = "positive"
                elif "negativ" in tipo_norm:
                    kind = "negative"
                elif "entrevista" in tipo_norm:
                    kind = "interviews"
                else:
                    kind = "observations"

                if full_name != "Registro general del curso":
                    for k in (norm_name(full_name), name_token_key(full_name)):
                        bucket = by_student.setdefault(
                            k, {"total": 0, "positive": 0, "negative": 0, "observations": 0, "interviews": 0}
                        )
                        bucket["total"] += 1
                        bucket[kind] += 1

                fecha_raw = str(r[i_fec] or "").strip() if (i_fec is not None and i_fec < len(r)) else ""
                records.append(
                    {
                        "student": full_name,
                        "date": fecha_raw,
                        "subject": str(r[i_asi] or "").strip() if (i_asi is not None and i_asi < len(r)) else "",
                        "type": tipo_raw or kind,
                        "kind": kind,
                        "motivo": str(r[i_mot] or "").strip() if (i_mot is not None and i_mot < len(r)) else "",
                        "category": str(r[i_cat] or "").strip() if (i_cat is not None and i_cat < len(r)) else "",
                        "author": str(r[i_aut] or "").strip() if (i_aut is not None and i_aut < len(r)) else "",
                        "detail": str(r[i_det] or "").strip() if (i_det is not None and i_det < len(r)) else "",
                        "agreements": str(r[i_acu] or "").strip() if (i_acu is not None and i_acu < len(r)) else "",
                    }
                )

            if not found_hoja1 and records:
                course_totals = {
                    "total": len(records),
                    "positive": sum(1 for x in records if x["kind"] == "positive"),
                    "negative": sum(1 for x in records if x["kind"] == "negative"),
                    "observations": sum(1 for x in records if x["kind"] == "observations"),
                    "interviews": sum(1 for x in records if x["kind"] == "interviews"),
                }

        def _date_sort_key(rec: dict[str, str]) -> tuple[int, int, int]:
            m = re.match(r"^(\d{2})[-/](\d{2})[-/](\d{4})", rec.get("date", ""))
            if m:
                return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
            return (0, 0, 0)

        records.sort(key=_date_sort_key, reverse=True)
        return {
            "course_totals": course_totals,
            "by_student": by_student,
            "records": records,
        }
    finally:
        wb.close()


def parse_atrasos_cursos_xlsx(path: str, course_name: str) -> dict[str, Any] | None:
    """Parse Reporte-General-Atrasos-Cursos.xlsx for course_name."""
    rows = _read_table_rows(path)
    if not rows:
        return None
    hdr = None
    for idx, row in enumerate(rows[:25]):
        norms = [norm_text(c) for c in row]
        if "curso" in norms and any("atraso" in x for x in norms):
            hdr = (idx, norms)
            break
    if not hdr:
        return None
    h_idx, headers = hdr
    i_cur = _col_index(headers, ("curso",), ("curso",)) or 0
    i_tot = _col_index(headers, ("total de atrasos", "total atrasos"), ("total",))
    i_est = _col_index(headers, ("n estudiantes atrasados", "estudiantes atrasados"), ("estudiantes",))
    i_jus = _col_index(headers, ("atrasos justificados", "justificados"), ("justificad",))
    i_tie = _col_index(headers, ("tiempo acumulado",), ("tiempo",))
    for row in rows[h_idx + 1 :]:
        if i_cur < len(row) and _course_matches(row[i_cur], course_name):
            return {
                "total_tardies": (_parse_int(row[i_tot]) if i_tot is not None and i_tot < len(row) else 0) or 0,
                "students_tardy": str(row[i_est] or "").strip() if (i_est is not None and i_est < len(row)) else "",
                "justified": str(row[i_jus] or "").strip() if (i_jus is not None and i_jus < len(row)) else "",
                "accumulated_time": str(row[i_tie] or "").strip() if (i_tie is not None and i_tie < len(row)) else "",
            }
    return None


def parse_atrasos_estudiantes_xlsx(path: str) -> dict[str, Any]:
    """Parse reporte-general-atrasos-estudiantes.xlsx."""
    rows = _read_table_rows(path)
    summary: dict[str, str] = {}
    by_student: dict[str, dict[str, Any]] = {}
    if not rows:
        return {"summary": summary, "by_student": by_student}

    hdr = None
    for idx, row in enumerate(rows[:25]):
        r0 = norm_text(row[0]) if row else ""
        if r0 == "total atrasos" and len(row) > 1:
            summary["total_label"] = str(row[1] or "").strip()
        elif r0 == "promedio de atrasos por dia" and len(row) > 1:
            summary["daily_avg_label"] = str(row[1] or "").strip()
        norms = [norm_text(c) for c in row]
        if any(x in ("estudiante", "nombre", "alumno") for x in norms) and any("atraso" in x for x in norms):
            hdr = (idx, norms)
            break

    if not hdr:
        return {"summary": summary, "by_student": by_student}
    h_idx, headers = hdr
    i_est = _col_index(headers, ("estudiante", "nombre", "alumno"), ("estudiante", "nombre")) or 0
    i_tot = _col_index(headers, ("total de atrasos", "total atrasos"), ("total",))
    i_jus = _col_index(headers, ("atrasos justificados", "justificados"), ("justificad",))
    i_tie = _col_index(headers, ("tiempo acumulado",), ("tiempo",))

    for row in rows[h_idx + 1 :]:
        if i_est >= len(row):
            continue
        raw_name = str(row[i_est] or "").strip()
        if not raw_name:
            continue
        tot = (_parse_int(row[i_tot]) if i_tot is not None and i_tot < len(row) else 0) or 0
        jus_raw = str(row[i_jus] or "").strip() if (i_jus is not None and i_jus < len(row)) else "0"
        jus_num = _parse_int(jus_raw) or 0
        t_str = str(row[i_tie] or "").strip() if (i_tie is not None and i_tie < len(row)) else "0 minutos"
        entry = {
            "name": raw_name,
            "tardies": tot,
            "justified": jus_num,
            "justified_label": jus_raw,
            "accumulated_time": t_str,
        }
        by_student[norm_name(raw_name)] = entry
        by_student[name_token_key(raw_name)] = entry
    return {"summary": summary, "by_student": by_student}


def parse_riesgo_repitencia_xlsx(path: str) -> dict[str, Any]:
    """Parse Estudiantes-en-riesgo-de-repitencia.xlsx."""
    rows = _read_table_rows(path)
    items: list[dict[str, Any]] = []
    by_student: dict[str, dict[str, Any]] = {}
    if not rows:
        return {"items": items, "by_student": by_student}

    hdr = _find_header_row(rows)
    if hdr:
        h_idx, headers = hdr
    else:
        h_idx, headers = 0, [norm_text(c) for c in rows[0]]
    i_est = _col_index(headers, ("estudiante", "nombre", "alumno"), ("estudiante", "nombre")) or 0
    i_ins = _col_index(headers, ("asignaturas insuficientes",), ("insuficiente",))
    i_att = _col_index(headers, ("% de asistencia", "asistencia"), ("asistencia",))
    i_pro = _col_index(headers, ("promedio general", "promedio"), ("promedio",))
    i_ale = _col_index(headers, ("alerta",), ("alerta",))
    for row in rows[h_idx + 1 :]:
        if i_est >= len(row):
            continue
        raw_name = str(row[i_est] or "").strip()
        if not raw_name:
            continue
        ins_raw = str(row[i_ins] or "-").strip() if (i_ins is not None and i_ins < len(row)) else "-"
        att_val = _parse_number(row[i_att], 0.0, 100.0) if (i_att is not None and i_att < len(row)) else None
        if att_val is None and len(row) > 3:
            att_val = _parse_number(row[3], 0.0, 100.0)
        avg_val = _parse_number(row[i_pro], 1.0, 7.0) if (i_pro is not None and i_pro < len(row)) else None
        if avg_val is None and len(row) > 4:
            avg_val = _parse_number(row[4], 1.0, 7.0)
        alert_str = str(row[i_ale] or "").strip() if (i_ale is not None and i_ale < len(row)) else ""
        item = {
            "name": raw_name,
            "insufficient_subjects": ins_raw,
            "attendance": att_val,
            "average": avg_val,
            "alert": alert_str,
        }
        items.append(item)
        by_student[norm_name(raw_name)] = item
        by_student[name_token_key(raw_name)] = item
    return {"items": items, "by_student": by_student}


def _lookup_student(mapping: dict[str, Any], name: str) -> Any:
    return mapping.get(norm_name(name)) or mapping.get(name_token_key(name))


def build_jefatura_bundle(
    *,
    course: str,
    period: str,
    start_date: str,
    cutoff: str,
    calificaciones_path: str | None = None,
    asistencia_cursos_path: str | None = None,
    asistencia_estudiantes_path: str | None = None,
    detalle_inasistencias_path: str | None = None,
    registros_cursos_path: str | None = None,
    atrasos_cursos_path: str | None = None,
    atrasos_estudiantes_path: str | None = None,
    riesgo_repitencia_path: str | None = None,
) -> dict[str, Any]:
    """Reconcile all official Lirmi Excel exports into report (PPTX-safe) + rich details."""
    warnings: list[str] = []

    calif = parse_calificaciones_xlsx(calificaciones_path) if (calificaciones_path and os.path.isfile(calificaciones_path)) else None
    if not calif:
        warnings.append("No se pudo leer la planilla de calificaciones del curso.")

    resolved_course = course.strip() or (calif["course_name"] if calif else "") or "6° Básico A"
    resolved_period = period.strip() or (calif["period"] if calif else "") or "Segundo semestre 2026"
    resolved_cutoff = cutoff.strip() or (calif["cutoff"] if calif else "") or datetime.now().strftime("%d-%m-%Y")

    class_grade = calif["class_grade"] if calif else None

    class_att = (
        parse_asistencia_cursos_xlsx(asistencia_cursos_path, resolved_course)
        if (asistencia_cursos_path and os.path.isfile(asistencia_cursos_path))
        else None
    )
    if class_att is None:
        warnings.append("No se obtuvo el porcentaje oficial de asistencia acumulada del curso.")

    att_students = (
        parse_asistencia_estudiantes_xlsx(asistencia_estudiantes_path)
        if (asistencia_estudiantes_path and os.path.isfile(asistencia_estudiantes_path))
        else {}
    )
    if not att_students:
        warnings.append("No se obtuvo la planilla de asistencia por estudiante.")

    inas_detail = (
        parse_detalle_inasistencias_xlsx(detalle_inasistencias_path, resolved_course)
        if (detalle_inasistencias_path and os.path.isfile(detalle_inasistencias_path))
        else None
    )

    reg = (
        parse_registros_cursos_xlsx(registros_cursos_path, resolved_course)
        if (registros_cursos_path and os.path.isfile(registros_cursos_path))
        else None
    )
    if not reg:
        warnings.append("No se obtuvo la planilla de registros y anotaciones.")

    atr_curso = (
        parse_atrasos_cursos_xlsx(atrasos_cursos_path, resolved_course)
        if (atrasos_cursos_path and os.path.isfile(atrasos_cursos_path))
        else None
    )
    atr_est = (
        parse_atrasos_estudiantes_xlsx(atrasos_estudiantes_path)
        if (atrasos_estudiantes_path and os.path.isfile(atrasos_estudiantes_path))
        else {"summary": {}, "by_student": {}}
    )
    riesgo = (
        parse_riesgo_repitencia_xlsx(riesgo_repitencia_path)
        if (riesgo_repitencia_path and os.path.isfile(riesgo_repitencia_path))
        else {"items": [], "by_student": {}}
    )

    base_students = calif["students"] if calif else []
    if not base_students and att_students:
        seen_names: set[str] = set()
        for entry in att_students.values():
            nk = norm_name(entry["name"])
            if nk in seen_names or entry["attendance"] is None:
                continue
            seen_names.add(nk)
            base_students.append({"n_lista": len(base_students) + 1, "name": entry["name"], "grade": None, "subjects": {}})

    # Infer working days (D.T.) if we have Detalle_inasistencias + student attendance %
    class_dt: int | None = None
    if inas_detail and base_students:
        pairs: list[tuple[float | None, int]] = []
        for st in base_students:
            att_info = _lookup_student(att_students, st["name"]) or {}
            abs_info = _lookup_student(inas_detail["by_student"], st["name"]) or {}
            pairs.append((att_info.get("attendance"), abs_info.get("absences", 0)))
        class_dt = _infer_working_days(pairs)

    students_ppt: list[dict[str, Any]] = []
    students_detail: list[dict[str, Any]] = []

    sum_dt = 0
    sum_att_days = 0
    sum_abs = 0
    sum_med_leaves = 0
    sum_med_appts = 0
    sum_just_total = 0
    sum_unjust = 0

    for st in base_students:
        sname = st["name"]
        att_info = _lookup_student(att_students, sname) or {}
        att_val = att_info.get("attendance")
        att_status = att_info.get("status", "")

        abs_info = (_lookup_student(inas_detail["by_student"], sname) if inas_detail else None) or {
            "absences": 0,
            "medical_leaves": 0,
            "medical_appts": 0,
            "justified_other": 0,
            "justified_total": 0,
            "unjustified": 0,
        }
        inas_n = abs_info["absences"]
        dt_st = _resolve_student_dt(att_val, inas_n, class_dt) if inas_detail else None
        att_days = max(0, dt_st - inas_n) if dt_st is not None else None

        att_with_med: float | None = None
        att_with_just: float | None = None
        if dt_st and dt_st > 0 and att_days is not None:
            med_recovered = min(dt_st, att_days + abs_info["medical_leaves"])
            just_recovered = min(dt_st, att_days + abs_info["justified_total"])
            att_with_med = round(100.0 * med_recovered / dt_st, 1)
            att_with_just = round(100.0 * just_recovered / dt_st, 1)
            sum_dt += dt_st
            sum_att_days += att_days
            sum_abs += inas_n
            sum_med_leaves += abs_info["medical_leaves"]
            sum_med_appts += abs_info["medical_appts"]
            sum_just_total += abs_info["justified_total"]
            sum_unjust += abs_info["unjustified"]

        ann_counts = (_lookup_student(reg["by_student"], sname) if reg else None) or {
            "total": 0,
            "positive": 0,
            "negative": 0,
            "observations": 0,
            "interviews": 0,
        }
        tardy_info = _lookup_student(atr_est["by_student"], sname) or {
            "tardies": 0,
            "justified": 0,
            "justified_label": "0",
            "accumulated_time": "0 minutos",
        }
        risk_info = _lookup_student(riesgo["by_student"], sname)

        students_ppt.append(
            {
                "name": sname,
                "grade": st["grade"],
                "attendance": att_val,
            }
        )
        students_detail.append(
            {
                "n_lista": st.get("n_lista"),
                "name": sname,
                "grade": st["grade"],
                "grade_s1": st.get("grade_s1"),
                "grade_s2": st.get("grade_s2"),
                "attendance": att_val,
                "attendance_status": att_status,
                "working_days": dt_st,
                "attended_days": att_days,
                "absences": inas_n,
                "medical_leaves": abs_info["medical_leaves"],
                "medical_appts": abs_info["medical_appts"],
                "justified_days": abs_info["justified_total"],
                "unjustified_days": abs_info["unjustified"],
                "attendance_with_medical": att_with_med,
                "attendance_with_justified": att_with_just,
                "subjects": st.get("subjects", {}),
                "positive": ann_counts["positive"],
                "negative": ann_counts["negative"],
                "observations": ann_counts["observations"],
                "interviews": ann_counts["interviews"],
                "annotations_total": ann_counts["total"],
                "tardies": tardy_info["tardies"],
                "tardies_justified": tardy_info["justified"],
                "tardies_time": tardy_info["accumulated_time"],
                "risk_alert": risk_info["alert"] if risk_info else "",
                "risk_insufficient": risk_info["insufficient_subjects"] if risk_info else "",
            }
        )

    course_totals = reg["course_totals"] if reg else {"total": None, "positive": None, "negative": None, "observations": None, "interviews": None}
    report = {
        "course": resolved_course[:135],
        "period": resolved_period[:135],
        "cutoff": resolved_cutoff[:135],
        "classGrade": class_grade,
        "classAttendance": class_att,
        "positive": course_totals["positive"],
        "negative": course_totals["negative"],
        "students": students_ppt,
    }

    tardies_summary = {
        "total_tardies": atr_curso["total_tardies"] if atr_curso else sum(x["tardies"] for x in students_detail),
        "students_tardy": atr_curso["students_tardy"] if atr_curso else "",
        "justified": atr_curso["justified"] if atr_curso else "",
        "accumulated_time": atr_curso["accumulated_time"] if atr_curso else "",
        "daily_avg_label": atr_est["summary"].get("daily_avg_label", ""),
    }

    attendance_summary: dict[str, Any] | None = None
    if inas_detail and sum_dt > 0:
        calc_official = round(100.0 * sum_att_days / sum_dt, 1)
        pct_official = class_att if class_att is not None else calc_official
        pct_with_med = round(min(100.0, 100.0 * (sum_att_days + sum_med_leaves) / sum_dt), 1)
        pct_with_just = round(min(100.0, 100.0 * (sum_att_days + sum_just_total) / sum_dt), 1)
        attendance_summary = {
            "class_working_days": class_dt,
            "total_student_days": sum_dt,
            "total_attended_days": sum_att_days,
            "total_absences": sum_abs,
            "total_medical_leaves": sum_med_leaves,
            "total_medical_appts": sum_med_appts,
            "total_justified": sum_just_total,
            "total_unjustified": sum_unjust,
            "pct_official": pct_official,
            "pct_calculated_official": calc_official,
            "pct_with_medical": pct_with_med,
            "pct_with_justified": pct_with_just,
            "gain_medical": round(pct_with_med - pct_official, 1),
            "gain_justified": round(pct_with_just - pct_official, 1),
            "motives_breakdown": inas_detail["motives_breakdown"],
            "absence_records": inas_detail["records"],
        }

    details = {
        "start_date": start_date,
        "cutoff": resolved_cutoff,
        "is_annual": bool(calif and calif.get("is_annual")),
        "withdrawn_count": len(calif["withdrawn"]) if calif else 0,
        "withdrawn_names": calif["withdrawn"] if calif else [],
        "subjects": calif["subjects"] if calif else [],
        "annotations_summary": course_totals,
        "annotations_records": reg["records"] if reg else [],
        "tardies_summary": tardies_summary,
        "attendance_summary": attendance_summary,
        "risk_students": riesgo["items"],
        "students_detail": students_detail,
        "warnings": warnings,
    }
    return {"report": report, "details": details, "warnings": warnings}


# ---------------------------------------------------------------------------
# Generic folder sync (preserved for manual export folders)
# ---------------------------------------------------------------------------


def sync_from_folder(
    folder_path: str,
    course: str = "",
    period: str = "",
    cutoff: str = "",
) -> dict[str, Any]:
    """Parse official Lirmi exports in folder_path into a Jefatura report dict + diagnostics."""
    clean_dir = os.path.abspath(folder_path.strip())
    if not clean_dir or not os.path.isdir(clean_dir):
        raise FileNotFoundError(f"No existe la carpeta de exportaciones: {folder_path}")

    files = sorted(
        os.path.join(clean_dir, name)
        for name in os.listdir(clean_dir)
        if os.path.isfile(os.path.join(clean_dir, name)) and name.lower().endswith(SUPPORTED_EXTS)
    )
    if not files:
        raise FileNotFoundError(f"No se encontraron archivos .xls, .xlsx o .csv en: {clean_dir}")

    detected: dict[str, str | None] = {
        "calificaciones": None,
        "asistencia_cursos": None,
        "asistencia_estudiantes": None,
        "detalle_inasistencias": None,
        "registros_cursos": None,
        "atrasos_cursos": None,
        "atrasos_estudiantes": None,
        "riesgo_repitencia": None,
    }
    for fpath in files:
        low = os.path.basename(fpath).lower()
        if not low.endswith(".xlsx"):
            continue
        if "calificaciones" in low and detected["calificaciones"] is None:
            detected["calificaciones"] = fpath
        elif "asistencia_general" in low and detected["asistencia_cursos"] is None:
            detected["asistencia_cursos"] = fpath
        elif "asistencia_estudiantes" in low and detected["asistencia_estudiantes"] is None:
            detected["asistencia_estudiantes"] = fpath
        elif "inasistencia" in low and detected["detalle_inasistencias"] is None:
            detected["detalle_inasistencias"] = fpath
        elif "registros" in low and "cursos" in low and detected["registros_cursos"] is None:
            detected["registros_cursos"] = fpath
        elif "atrasos" in low and "cursos" in low and detected["atrasos_cursos"] is None:
            detected["atrasos_cursos"] = fpath
        elif "atrasos" in low and "estudiantes" in low and detected["atrasos_estudiantes"] is None:
            detected["atrasos_estudiantes"] = fpath
        elif "repitencia" in low and detected["riesgo_repitencia"] is None:
            detected["riesgo_repitencia"] = fpath

    if detected["calificaciones"] or detected["registros_cursos"] or detected["atrasos_estudiantes"] or detected["detalle_inasistencias"]:
        bundle = build_jefatura_bundle(
            course=course,
            period=period,
            start_date="",
            cutoff=cutoff,
            calificaciones_path=detected["calificaciones"],
            asistencia_cursos_path=detected["asistencia_cursos"],
            asistencia_estudiantes_path=detected["asistencia_estudiantes"],
            detalle_inasistencias_path=detected["detalle_inasistencias"],
            registros_cursos_path=detected["registros_cursos"],
            atrasos_cursos_path=detected["atrasos_cursos"],
            atrasos_estudiantes_path=detected["atrasos_estudiantes"],
            riesgo_repitencia_path=detected["riesgo_repitencia"],
        )
        return {
            "report": bundle["report"],
            "details": bundle["details"],
            "sources_detected": {
                "folder": clean_dir,
                "files_scanned": len(files),
                "grades_file": os.path.basename(detected["calificaciones"]) if detected["calificaciones"] else None,
                "attendance_file": os.path.basename(detected["asistencia_estudiantes"] or detected["asistencia_cursos"]) if (detected["asistencia_estudiantes"] or detected["asistencia_cursos"]) else None,
                "annotations_file": os.path.basename(detected["registros_cursos"]) if detected["registros_cursos"] else None,
                "absences_file": os.path.basename(detected["detalle_inasistencias"]) if detected["detalle_inasistencias"] else None,
            },
            "warnings": bundle["warnings"],
        }

    # Legacy generic tabular fallback
    students_map: dict[str, dict[str, Any]] = {}
    class_grade: float | None = None
    class_att: float | None = None
    pos_count: int | None = None
    neg_count: int | None = None
    meta_found: dict[str, str] = {}

    grades_file: str | None = None
    att_file: str | None = None
    annot_file: str | None = None

    for fpath in files:
        fname = os.path.basename(fpath)
        rows = _read_table_rows(fpath)
        if not rows:
            continue
        hdr = _find_header_row(rows)
        if not hdr:
            continue
        h_idx, headers = hdr
        for k, v in _extract_top_meta(rows, h_idx).items():
            meta_found.setdefault(k, v)

        idx_name = _col_index(headers, ("nombre completo", "estudiante", "alumno", "nombre"), ("nombre", "estudiante", "alumno"))
        idx_estado = _col_index(headers, ("estado", "situacion"), ("estado",))
        idx_retiro = _col_index(headers, ("fecha retiro", "retiro", "retirado"), ("retiro",))
        idx_grade = _col_index(headers, ("promedio general", "promedio final", "prom final", "xf", "nota final", "promedio"), ("promedio", "nota final", "xf"))
        idx_att = _col_index(headers, ("% asistencia", "asistencia %", "asistencia acumulada", "porcentaje asistencia", "asistencia"), ("asistencia",))
        idx_tipo = _col_index(headers, ("tipo", "categoria", "clasificacion", "tipo anotacion", "tipo de anotacion"), ("tipo", "categoria", "clasificacion"))

        if idx_tipo is not None and idx_grade is None and idx_att is None and annot_file is None:
            counts = _parse_annotations_rows(rows, h_idx, headers)
            if counts is not None:
                pos_count, neg_count = counts
                annot_file = fname
                continue

        if idx_name is None:
            continue

        parsed_any_grade = False
        parsed_any_att = False
        for row in rows[h_idx + 1 :]:
            if idx_name >= len(row):
                continue
            raw_name = str(row[idx_name] or "").strip()
            if not raw_name:
                continue

            if _is_summary_row(raw_name):
                if idx_grade is not None and idx_grade < len(row) and class_grade is None:
                    g_val = _parse_number(row[idx_grade], 1.0, 7.0)
                    if g_val is not None:
                        class_grade = g_val
                if idx_att is not None and idx_att < len(row) and class_att is None:
                    a_val = _parse_number(row[idx_att], 0.0, 100.0)
                    if a_val is not None:
                        class_att = a_val
                continue

            if _is_withdrawn(row, idx_estado, idx_retiro):
                continue

            key = norm_name(raw_name)
            if not key:
                continue
            entry = students_map.setdefault(key, {"name": raw_name, "grade": None, "attendance": None})
            if any(ord(c) > 127 for c in raw_name) and not any(ord(c) > 127 for c in entry["name"]):
                entry["name"] = raw_name

            if idx_grade is not None and idx_grade < len(row):
                g_val = _parse_number(row[idx_grade], 1.0, 7.0)
                if g_val is not None:
                    entry["grade"] = g_val
                    parsed_any_grade = True

            if idx_att is not None and idx_att < len(row):
                a_val = _parse_number(row[idx_att], 0.0, 100.0)
                if a_val is not None:
                    entry["attendance"] = a_val
                    parsed_any_att = True

        if parsed_any_grade and grades_file is None:
            grades_file = fname
        if parsed_any_att and att_file is None:
            att_file = fname

    warnings: list[str] = []
    if not grades_file:
        warnings.append("No se detectó planilla de promedios generales por estudiante en la carpeta.")
    if not att_file:
        warnings.append("No se detectó planilla de asistencia acumulada en la carpeta.")
    if not annot_file:
        warnings.append("No se detectó planilla de anotaciones (positivas/negativas) en la carpeta.")
    if class_grade is None:
        warnings.append("No había fila oficial de promedio general del curso; quedó en null para ingreso/verificación manual.")
    if class_att is None:
        warnings.append("No había fila oficial de asistencia del curso; quedó en null para ingreso/verificación manual.")

    resolved_course = course.strip() or meta_found.get("course") or "Curso por confirmar"
    resolved_period = period.strip() or meta_found.get("period") or "Segundo semestre 2026"
    resolved_cutoff = cutoff.strip() or meta_found.get("cutoff") or datetime.now().strftime("%d-%m-%Y")

    students_list = sorted(students_map.values(), key=lambda s: norm_name(s["name"]))
    report = {
        "course": resolved_course[:135],
        "period": resolved_period[:135],
        "cutoff": resolved_cutoff[:135],
        "classGrade": class_grade,
        "classAttendance": class_att,
        "positive": pos_count,
        "negative": neg_count,
        "students": students_list,
    }

    return {
        "report": report,
        "details": None,
        "sources_detected": {
            "folder": clean_dir,
            "files_scanned": len(files),
            "grades_file": grades_file,
            "attendance_file": att_file,
            "annotations_file": annot_file,
        },
        "warnings": warnings,
    }
