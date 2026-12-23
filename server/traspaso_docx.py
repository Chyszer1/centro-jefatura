"""Institutional Word (.docx) course handover generator strictly from verified Lirmi data."""

from __future__ import annotations

import copy
import os
import re
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import app_paths
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

BAND_ADECUADO_MIN = 5.3
BAND_ELEMENTAL_MIN = 4.2

DEFAULT_TEMPLATE_NAME = "Traspaso-de-curso-Plantilla.docx"

SUBJECT_MATCHERS: list[tuple[str, tuple[str, ...]]] = [
    ("lenguaje", ("lenguaje", "comunicacion")),
    ("ingles", ("ingles", "idioma extranjero")),
    ("matematica", ("matematica", "matematicas")),
    ("ciencias_naturales", ("ciencias naturales", "c naturales", "c:naturales")),
    ("historia", ("historia", "geografia", "ciencias sociales")),
    ("tecnologia", ("tecnologia",)),
    ("musica", ("musica",)),
    ("artes_visuales", ("artes visuales", "a visuales", "artes")),
    ("educacion_fisica", ("educacion fisica", "ed fisica")),
    ("religion", ("religion",)),
    ("orientacion", ("orientacion",)),
]


def _norm(text: Any) -> str:
    raw = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    raw = re.sub(r"[^a-zA-Z0-9\s]", " ", raw).lower()
    return re.sub(r"\s+", " ", raw).strip()


def _canonical_subject_key(label: Any) -> str | None:
    n = _norm(label)
    if not n:
        return None
    for key, patterns in SUBJECT_MATCHERS:
        if any(p in n for p in patterns):
            return key
    return None


def _slugify(text: str) -> str:
    n = _norm(text).replace(" ", "_")
    return n or "curso"


def _fmt_num(val: Any, decimals: int = 1) -> str:
    return f"{float(val):.{decimals}f}".replace(".", ",")


def _fmt_int(val: Any) -> str:
    return f"{int(val):,}".replace(",", ".")


def _fmt_band(count: int, total: int) -> str:
    if total <= 0:
        return "0 (0,0%)"
    pct = 100.0 * count / total
    return f"{count} ({pct:.1f}%)".replace(".", ",")


def _extract_year(report: dict[str, Any], school_year: int | None = None) -> int:
    for candidate in (report.get("period"), report.get("cutoff")):
        m = re.search(r"(20\d{2})", str(candidate or ""))
        if m:
            return int(m.group(1))
    return int(school_year or datetime.now().year)


def _set_cell_text(
    cell: Any,
    text: str,
    *,
    size_pt: float = 10.5,
    bold: bool = False,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    font_name: str = "Times New Roman",
) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    lines = str(text).split("\n")
    for idx, ln in enumerate(lines):
        if idx > 0:
            p = cell.add_paragraph()
            p.alignment = align
        run = p.add_run(ln)
        run.font.name = font_name
        run.font.size = Pt(size_pt)
        run.bold = bold


def _find_table_by_header(doc: docx.Document, needle: str) -> Any | None:
    target = _norm(needle)
    for tbl in doc.tables:
        if not tbl.rows:
            continue
        head_txt = _norm(" ".join(c.text for c in tbl.rows[0].cells))
        if target in head_txt:
            return tbl
    return None


def resolve_default_template() -> Path:
    bundle = app_paths.get_bundle_dir()
    install = app_paths.get_install_dir()
    for cand in (
        bundle / "assets" / DEFAULT_TEMPLATE_NAME,
        install / "assets" / DEFAULT_TEMPLATE_NAME,
        Path(__file__).resolve().parent.parent / "assets" / DEFAULT_TEMPLATE_NAME,
    ):
        if cand.is_file():
            return cand
    raise FileNotFoundError(
        f"No se encontró la plantilla institucional '{DEFAULT_TEMPLATE_NAME}' en assets/."
    )


def _resolve_teacher_fallback(data_dir: str | None, course_name: str) -> str:
    if not data_dir:
        return ""
    cal_path = Path(data_dir) / "cdp_latest_exports" / "calificaciones.xlsx"
    if not cal_path.is_file():
        return ""
    try:
        import lirmi_exports

        parsed = lirmi_exports.parse_calificaciones_xlsx(str(cal_path))
        if _norm(parsed.get("course_name")) == _norm(course_name):
            return str(parsed.get("teacher_name") or "").strip()
    except Exception:
        return ""
    return ""


def generate_traspaso_docx(
    *,
    report: dict[str, Any],
    details: dict[str, Any] | None,
    out_dir: str,
    template_path: str = "",
    teacher_name: str = "",
    school_year: int | None = None,
    confirmed_recognitions: list[dict[str, Any]] | None = None,
    course_goals: list[dict[str, Any]] | None = None,
    data_dir: str | None = None,
    create_subfolder: bool = True,
) -> dict[str, Any]:
    """Fill the institutional Traspaso DOCX strictly with verified synced Lirmi data."""
    tpl_file = Path(template_path.strip()) if template_path and template_path.strip() else resolve_default_template()
    if not tpl_file.is_file():
        raise FileNotFoundError(f"La plantilla DOCX indicada no existe: {tpl_file}")

    course = str(report.get("course") or "").strip()
    if not course:
        raise ValueError("El reporte activo no indica el nombre del curso.")
    year = _extract_year(report, school_year)
    cutoff = str(report.get("cutoff") or "").strip()

    det = details or {}
    sds = list(det.get("students_detail") or [])
    active_count = len(sds) if sds else len(report.get("students") or [])

    resolved_teacher = (
        teacher_name.strip()
        or str(det.get("teacher_name") or "").strip()
        or _resolve_teacher_fallback(data_dir, course)
    )

    doc = docx.Document(str(tpl_file))

    filled_sections: list[str] = []
    blank_sections: list[str] = []

    # Title, Teacher header, Section VII year, and signature
    for idx, p in enumerate(doc.paragraphs):
        raw_t = p.text or ""
        if idx == 0 or "TRASPASO DE CURSO" in raw_t.upper():
            if "____" in raw_t:
                txt_new = f"TRASPASO DE CURSO {course.upper()} ({year})"
            else:
                txt_new = f"TRASPASO DE CURSO {course.upper()} ({year})"
            p.text = ""
            r = p.add_run(txt_new)
            r.font.name = "Times New Roman"
            r.font.size = Pt(24)
            r.bold = True
        elif idx == 1 or _norm(raw_t).startswith("profesor a jefe"):
            if resolved_teacher:
                p.text = ""
                r = p.add_run(f"Profesor(a) Jefe:\t{resolved_teacher}")
                r.font.name = "Times New Roman"
                r.font.size = Pt(14)
                r.bold = True
        elif _norm(raw_t).startswith("vii") and "____" in raw_t:
            if p.runs:
                p.runs[0].text = raw_t.replace("____", str(year))
        elif _norm(raw_t).startswith("profesor jefe"):
            if resolved_teacher:
                p.text = ""
                r = p.add_run(f"PROFESOR JEFE:  {resolved_teacher}          _________________________")
                r.font.name = "Times New Roman"
                r.font.size = Pt(11)
                r.bold = True

    # I. MATRICULA
    t0 = _find_table_by_header(doc, "I. MATRICULA")
    if t0 and len(t0.rows) >= 5:
        _set_cell_text(t0.rows[1].cells[3], str(active_count), size_pt=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        withdrawn_names = [str(x).strip() for x in (det.get("withdrawn_names") or []) if str(x).strip()]
        if withdrawn_names:
            ret_txt = (
                f"{len(withdrawn_names)} estudiante(s) retirado(s) (Libro de Calificaciones Lirmi):\n"
                + "\n".join(f"• {n}" for n in withdrawn_names)
            )
            _set_cell_text(t0.rows[3].cells[2], ret_txt, size_pt=10, align=WD_ALIGN_PARAGRAPH.LEFT)

        att_sum = det.get("attendance_summary") or {}
        pct_off = att_sum.get("pct_official") if att_sum.get("pct_official") is not None else report.get("classAttendance")
        att_parts: list[str] = []
        if pct_off is not None:
            line1 = f"{_fmt_num(pct_off)}% oficial Lirmi"
            tot_att = att_sum.get("total_attended_days")
            tot_st = att_sum.get("total_student_days")
            if tot_att is not None and tot_st:
                line1 += f" ({_fmt_int(tot_att)} / {_fmt_int(tot_st)} días-est.)"
            att_parts.append(line1)
            pct_med = att_sum.get("pct_with_medical")
            pct_jus = att_sum.get("pct_with_justified")
            if pct_med is not None and pct_jus is not None:
                att_parts.append(f"Con licencias médicas: {_fmt_num(pct_med)}% · Con total justificados: {_fmt_num(pct_jus)}%")
        if att_parts:
            _set_cell_text(t0.rows[4].cells[2], "\n".join(att_parts), size_pt=10, bold=True)
        filled_sections.append("I. Matrícula (final, retirados si hay y asistencia; inicial/incorporaciones en blanco sin fechas)")

    # II, III, IV, V stay blank unless verified Lirmi source exists (currently none in sync)
    blank_sections.extend(
        [
            "II. Estudiantes repitentes (sin situación final confirmada en Lirmi)",
            "III. Estudiantes no lectores o en proceso",
            "IV. Nómina estudiantes PIE",
            "V. Ritmo de trabajo",
        ]
    )

    # VI. EVOLUCION DEL CURSO A LO LARGO DEL ANO
    t5 = _find_table_by_header(doc, "VI. EVOLUCION")
    if t5 and len(t5.rows) >= 3:
        pos_bullets: list[str] = []
        neg_bullets: list[str] = []
        cutoff_lbl = f" (al {cutoff})" if cutoff else ""

        class_grade = report.get("classGrade")
        grades_valid = [float(s["grade"]) for s in sds if isinstance(s.get("grade"), (int, float))]
        if class_grade is not None:
            ade_cnt = sum(1 for g in grades_valid if g >= BAND_ADECUADO_MIN)
            extra = f" ({ade_cnt} de {len(grades_valid)} estudiantes con promedio ≥ 5,3)" if grades_valid else ""
            pos_bullets.append(f"• Promedio general oficial Lirmi{cutoff_lbl}: {_fmt_num(class_grade)}{extra}.")

        # Subject extremes from numeric subjects
        subj_means: list[tuple[str, float, int, int]] = []
        for s_lbl in det.get("subjects") or []:
            vals = [float(st["subjects"][s_lbl]) for st in sds if isinstance((st.get("subjects") or {}).get(s_lbl), (int, float))]
            if vals:
                mean_v = sum(vals) / len(vals)
                low_v = sum(1 for v in vals if v < BAND_ELEMENTAL_MIN)
                mid_v = sum(1 for v in vals if BAND_ELEMENTAL_MIN <= v < BAND_ADECUADO_MIN)
                subj_means.append((str(s_lbl), mean_v, low_v, mid_v))

        high_subjs = [(n, m) for n, m, _, _ in subj_means if m >= 6.0]
        if high_subjs:
            pos_bullets.append(
                "• Asignaturas con promedio curso ≥ 6,0: " + ", ".join(f"{n} ({_fmt_num(m)})" for n, m in sorted(high_subjs, key=lambda x: -x[1])) + "."
            )
        low_subjs = sorted([(n, m, lo, mi) for n, m, lo, mi in subj_means if m < 5.3], key=lambda x: x[1])[:3]
        if low_subjs:
            neg_bullets.append(
                "• Asignaturas más descendidas: "
                + "; ".join(f"{n} ({_fmt_num(m)}; {lo} bajo 4,2 y {mi} en 4,2–5,2)" for n, m, lo, mi in low_subjs)
                + "."
            )

        att_sum = det.get("attendance_summary") or {}
        if att_sum:
            if att_sum.get("pct_with_medical") is not None and att_sum.get("pct_with_justified") is not None:
                pos_bullets.append(
                    f"• Recuperación por justificaciones: con {att_sum.get('total_medical_leaves', 0)} días de licencia médica sube a {_fmt_num(att_sum['pct_with_medical'])}% y con {att_sum.get('total_justified', 0)} justificados totales a {_fmt_num(att_sum['pct_with_justified'])}%."
                )
            if att_sum.get("pct_official") is not None:
                neg_bullets.append(
                    f"• Asistencia oficial acumulada: {_fmt_num(att_sum['pct_official'])}% ({att_sum.get('total_unjustified', 0)} inasistencias sin justificar de {att_sum.get('total_absences', 0)} totales)."
                )
        elif report.get("classAttendance") is not None:
            neg_bullets.append(f"• Asistencia oficial registrada: {_fmt_num(report['classAttendance'])}%.")

        risks = det.get("risk_students") or []
        if risks:
            neg_bullets.append(f"• Alerta temprana Lirmi de repitencia/asistencia: {len(risks)} estudiante(s) en nómina de riesgo.")

        tard_sum = det.get("tardies_summary") or {}
        if tard_sum and tard_sum.get("total_tardies") is not None:
            neg_bullets.append(
                f"• Puntualidad: {tard_sum.get('total_tardies')} atrasos ({tard_sum.get('students_tardy') or '—'}; tiempo acumulado: {tard_sum.get('accumulated_time') or '—'})."
            )

        if report.get("positive") is not None:
            pos_bullets.append(f"• Convivencia positiva: {report.get('positive')} anotaciones positivas registradas en Lirmi.")
        if report.get("negative") is not None:
            anns = det.get("annotations_records") or []
            cats = Counter(a.get("category") or "" for a in anns if a.get("kind") == "negative" and a.get("category"))
            cat_str = ", ".join(f"{cnt} {cat}" for cat, cnt in cats.most_common(4))
            iv_cnt = sum(1 for a in anns if a.get("kind") == "interviews")
            neg_bullets.append(
                f"• Convivencia negativa: {report.get('negative')} anotaciones negativas"
                + (f" ({cat_str})" if cat_str else "")
                + (f" y {iv_cnt} entrevistas registradas." if iv_cnt else ".")
            )

        if pos_bullets or neg_bullets:
            if pos_bullets:
                _set_cell_text(t5.rows[2].cells[0], "\n".join(pos_bullets), size_pt=10)
            if neg_bullets:
                _set_cell_text(t5.rows[2].cells[1], "\n".join(neg_bullets), size_pt=10)
            filled_sections.append("VI. Evolución del curso (síntesis cuantitativa verificada)")

    # VII. PLAN DE FORMACION DE CONVIVENCIA ESCOLAR (only fill if teacher saved course_goals)
    t6 = _find_table_by_header(doc, "DIA")
    active_goals = [g for g in (course_goals or []) if str(g.get("status") or "") != "closed"]
    if t6 and len(t6.rows) > 3 and active_goals:
        for gi, g in enumerate(active_goals[: len(t6.rows) - 3]):
            row = t6.rows[3 + gi]
            _set_cell_text(row.cells[0], str(g.get("title") or ""), size_pt=9.5, bold=True)
            _set_cell_text(row.cells[1], str(g.get("target_description") or ""), size_pt=9.5)
            _set_cell_text(row.cells[2], str(g.get("activity_plan") or ""), size_pt=9.5)
            if g.get("next_review_date"):
                _set_cell_text(row.cells[5], str(g.get("next_review_date")), size_pt=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
        filled_sections.append(f"VII. Plan de Convivencia ({len(active_goals)} meta(s) registrada(s) en Centro Jefatura)")
    else:
        blank_sections.append("VII. Tabla Plan de Formación / DIA (sin metas registradas)")

    # VIII. ESTUDIANTES DESTACADOS
    t7 = _find_table_by_header(doc, "ESTUDIANTES DESTACADOS")
    dest_map: dict[str, list[str]] = {}
    for rc in confirmed_recognitions or []:
        if str(rc.get("status") or "") == "confirmed" and str(rc.get("student_name") or "").strip():
            dest_map.setdefault(str(rc["student_name"]).strip(), []).append(
                f"{str(rc.get('category') or 'Reconocimiento').replace('_', ' ').title()}: {str(rc.get('basis_summary') or '').strip()}"
            )

    if sds:
        # Preserve top academic ties (>= 6.5 or top 3 distinct grades) and constant attendance (>= 98%)
        valid_grades = sorted({float(s["grade"]) for s in sds if isinstance(s.get("grade"), (int, float))}, reverse=True)
        grade_cutoff = min(valid_grades[:3]) if len(valid_grades) >= 3 else (min(valid_grades) if valid_grades else None)
        if grade_cutoff is not None:
            for s in sorted(sds, key=lambda x: (-float(x["grade"]) if isinstance(x.get("grade"), (int, float)) else 0.0, str(x.get("name") or ""))):
                g_val = s.get("grade")
                if isinstance(g_val, (int, float)) and float(g_val) >= grade_cutoff and float(g_val) >= 6.0:
                    nm = str(s.get("name") or "").strip()
                    if nm:
                        dest_map.setdefault(nm, []).append(f"Rendimiento académico destacado (promedio anual {_fmt_num(g_val)})")
        for s in sorted(sds, key=lambda x: (-float(x["attendance"]) if isinstance(x.get("attendance"), (int, float)) else 0.0, str(x.get("name") or ""))):
            a_val = s.get("attendance")
            prov_kind = str(s.get("att_status_kind") or "verified")
            if isinstance(a_val, (int, float)) and float(a_val) >= 98.0 and prov_kind not in ("ambiguous", "source_missing", "empty_cell"):
                nm = str(s.get("name") or "").strip()
                if nm:
                    dest_map.setdefault(nm, []).append(f"Constancia en asistencia oficial ({_fmt_num(a_val, 0)}%)")
    elif report.get("students"):
        # Manual/report-only fallback: still preserve top ties >= 6.0 without inventing
        valid_grades = sorted({float(s["grade"]) for s in report["students"] if isinstance(s.get("grade"), (int, float))}, reverse=True)
        grade_cutoff = min(valid_grades[:3]) if len(valid_grades) >= 3 else (min(valid_grades) if valid_grades else None)
        if grade_cutoff is not None:
            for s in report["students"]:
                g_val = s.get("grade")
                if isinstance(g_val, (int, float)) and float(g_val) >= grade_cutoff and float(g_val) >= 6.0:
                    dest_map.setdefault(str(s["name"]).strip(), []).append(f"Rendimiento académico destacado ({_fmt_num(g_val)})")

    if t7 and dest_map:
        items = list(dest_map.items())
        while len(t7.rows) < 2 + len(items):
            t7._tbl.append(copy.deepcopy(t7.rows[-1]._tr))
        for idx, (st_name, mot_list) in enumerate(items):
            row = t7.rows[2 + idx]
            _set_cell_text(row.cells[0], st_name, size_pt=10, bold=True)
            _set_cell_text(row.cells[1], "; ".join(dict.fromkeys(mot_list)), size_pt=10)
        filled_sections.append(f"VIII. Estudiantes destacados ({len(items)} con empates preservados)")
    else:
        blank_sections.append("VIII. Estudiantes destacados")

    blank_sections.append("IX. Apoyo de especialistas / atención psicológica")

    # X. RENDIMIENTO ACADEMICO DEL CURSO
    t9 = _find_table_by_header(doc, "X. RENDIMIENTO")
    if t9 and len(t9.rows) >= 3:
        if len(t9.rows[1].cells) >= 6:
            _set_cell_text(t9.rows[1].cells[5], f"PROMEDIO ANUAL\n{year}", size_pt=10.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

        subj_by_canon: dict[str, list[Any]] = {}
        for s_lbl in det.get("subjects") or []:
            ck = _canonical_subject_key(s_lbl)
            if not ck:
                continue
            vals = [(st.get("subjects") or {}).get(s_lbl) for st in sds]
            subj_by_canon[ck] = [v for v in vals if v is not None and str(v).strip() != ""]

        filled_subjs = 0
        for row in t9.rows[2:]:
            row_lbl = _norm(row.cells[0].text)
            if not row_lbl:
                continue
            if "promedio final" in row_lbl:
                ov_nums = [float(s["grade"]) for s in sds if isinstance(s.get("grade"), (int, float))]
                if not ov_nums and report.get("students"):
                    ov_nums = [float(s["grade"]) for s in report["students"] if isinstance(s.get("grade"), (int, float))]
                ov_n = len(ov_nums)
                if ov_n > 0:
                    _set_cell_text(row.cells[1], _fmt_band(sum(1 for g in ov_nums if g >= BAND_ADECUADO_MIN), ov_n), size_pt=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                    _set_cell_text(row.cells[2], _fmt_band(sum(1 for g in ov_nums if BAND_ELEMENTAL_MIN <= g < BAND_ADECUADO_MIN), ov_n), size_pt=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                    _set_cell_text(row.cells[3], _fmt_band(sum(1 for g in ov_nums if g < BAND_ELEMENTAL_MIN), ov_n), size_pt=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                if report.get("classGrade") is not None:
                    _set_cell_text(row.cells[5], _fmt_num(report["classGrade"]), size_pt=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                continue

            ck = _canonical_subject_key(row_lbl)
            if not ck or ck not in subj_by_canon:
                continue
            raw_vals = subj_by_canon[ck]
            nums = [float(v) for v in raw_vals if isinstance(v, (int, float))]
            if nums:
                n_tot = len(nums)
                ade = sum(1 for v in nums if v >= BAND_ADECUADO_MIN)
                ele = sum(1 for v in nums if BAND_ELEMENTAL_MIN <= v < BAND_ADECUADO_MIN)
                ins = sum(1 for v in nums if v < BAND_ELEMENTAL_MIN)
                mean_v = sum(nums) / n_tot
                _set_cell_text(row.cells[1], _fmt_band(ade, n_tot), size_pt=10, align=WD_ALIGN_PARAGRAPH.CENTER)
                _set_cell_text(row.cells[2], _fmt_band(ele, n_tot), size_pt=10, align=WD_ALIGN_PARAGRAPH.CENTER)
                _set_cell_text(row.cells[3], _fmt_band(ins, n_tot), size_pt=10, align=WD_ALIGN_PARAGRAPH.CENTER)
                _set_cell_text(row.cells[5], _fmt_num(mean_v), size_pt=10.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                filled_subjs += 1
            else:
                concepts = Counter(str(v).strip().upper() for v in raw_vals if str(v).strip())
                if concepts:
                    order = [k for k in ("MB", "B", "S", "I") if k in concepts] + [k for k in concepts if k not in ("MB", "B", "S", "I")]
                    txt_c = "Conceptos:\n" + " · ".join(f"{k}={concepts[k]}" for k in order)
                    _set_cell_text(row.cells[5], txt_c, size_pt=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
                    filled_subjs += 1

        filled_sections.append(f"X. Rendimiento académico ({filled_subjs} asignatura(s) con datos + promedio final; año anterior en blanco)")

    blank_sections.extend(
        [
            "XI. Concursos y salidas pedagógicas",
            "XII. Directiva de apoderados",
            "XIII. Directiva de estudiantes",
            "XIV. Medios de comunicación",
            "XV. Situaciones especiales de apoderados",
        ]
    )

    os.makedirs(out_dir, exist_ok=True)
    slug = _slugify(course)[:32]
    fname = f"Traspaso_de_Curso_{slug}_{year}.docx"
    target_dir = out_dir
    if create_subfolder or os.path.exists(os.path.join(out_dir, fname)):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_dir = os.path.join(out_dir, f"{slug}_{stamp}")
        os.makedirs(target_dir, exist_ok=True)

    out_path = os.path.join(target_dir, fname)
    doc.save(out_path)

    return {
        "output_path": out_path,
        "filename": fname,
        "uri": "file:///" + out_path.replace("\\", "/"),
        "size_kb": round(os.path.getsize(out_path) / 1024, 1),
        "target_dir": target_dir,
        "teacher_name": resolved_teacher,
        "filled_sections": filled_sections,
        "blank_sections": blank_sections,
    }
