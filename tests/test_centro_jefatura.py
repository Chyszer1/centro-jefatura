"""Unit and smoke tests for Centro Jefatura (no real student data)."""

from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import history_db  # noqa: E402
import local_web_server  # noqa: E402
import app_server  # noqa: E402
import jefatura_cdp_sync  # noqa: E402
import lirmi_exports  # noqa: E402
import updater  # noqa: E402
import version  # noqa: E402


def _make_calif_xlsx(
    path: Path,
    *,
    course: str = "4° Básico A",
    period: str = "Primer semestre 2027",
    cutoff: str = "15-06-2027",
    x_tag: str = "X1",
    rows: list[tuple[int, str, str, float | None, bool]] | None = None,
    annual: bool = False,
) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Calificaciones"
    ws["A2"] = "Curso:"
    ws["B2"] = course
    ws["A3"] = "Período:"
    ws["B3"] = period
    ws["A4"] = "Fecha:"
    ws["B4"] = cutoff
    ws["A5"] = "Promedio curso:"
    ws["B5"] = 6.1

    if annual:
        ws["D6"] = "Lenguaje"
        ws["G6"] = "Promedio estudiante"
        ws.merge_cells("D6:F6")
        ws.merge_cells("G6:I6")
        ws["A7"], ws["B7"], ws["C7"] = "N°", "RUN", "Estudiante"
        ws["D7"], ws["E7"], ws["F7"] = "X1", "X2", "XF"
        ws["G7"], ws["H7"], ws["I7"] = "X1", "X2", "XF"
        for idx, (num, run, name, grade, withdrawn) in enumerate(
            rows or [(1, "20111222-3", "Araya Soto Camila", 6.3, False)], start=8
        ):
            ws.cell(idx, 1, num)
            ws.cell(idx, 2, run)
            c_name = ws.cell(idx, 3, name)
            if withdrawn:
                c_name.font = openpyxl.styles.Font(strike=True)
            ws.cell(idx, 4, 5.8)
            ws.cell(idx, 5, 6.2)
            ws.cell(idx, 6, grade)
            ws.cell(idx, 7, 5.9)
            ws.cell(idx, 8, 6.3)
            ws.cell(idx, 9, grade)
    else:
        ws["D6"] = "Lenguaje"
        ws["A7"], ws["B7"], ws["C7"], ws["D7"], ws["E7"] = "N°", "RUN", "Estudiante", x_tag, x_tag
        for idx, (num, run, name, grade, withdrawn) in enumerate(
            rows or [(1, "20111222-3", "Araya Soto Camila", 6.1, False)], start=8
        ):
            ws.cell(idx, 1, num)
            ws.cell(idx, 2, run)
            c_name = ws.cell(idx, 3, name)
            if withdrawn:
                c_name.font = openpyxl.styles.Font(strike=True)
            ws.cell(idx, 4, grade)
            ws.cell(idx, 5, grade)
    wb.save(path)


def _make_att_students_xlsx(
    path: Path,
    rows: list[tuple[str, float | str | None, str]],
    include_run: bool = False,
) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    if include_run:
        ws.append(["Estudiante", "RUN", "Estado", "Porcentaje asistencia"])
        for name, pct, run in rows:
            ws.append([name, run, "Activo", pct])
    else:
        ws.append(["Estudiante", "Estado", "Porcentaje asistencia"])
        for name, pct, _ in rows:
            ws.append([name, "Activo", pct])
    wb.save(path)


class TestCentroJefatura(unittest.TestCase):
    def test_version_and_paths(self) -> None:
        self.assertEqual(version.APP_SLUG, "centro-jefatura")
        self.assertTrue((app_paths.get_bundle_dir() / "ui" / "app.html").is_file())
        self.assertTrue((app_paths.get_bundle_dir() / "skills" / "lirmi-jefatura-ppt" / "scripts" / "generar.cjs").is_file())

    def test_validate_and_top10_ties(self) -> None:
        students = [{"name": f"Demo {i:02d}", "grade": round(7.0 - (i * 0.1 if i < 9 else 0.9), 1), "attendance": 95} for i in range(12)]
        rep = {
            "course": "6° Básico A",
            "period": "Segundo semestre 2026",
            "cutoff": "16-12-2026",
            "classGrade": 6.0,
            "classAttendance": 95,
            "positive": 10,
            "negative": 2,
            "students": students,
        }
        validated = app_server.validate_report(rep)
        stats = app_server.compute_stats(validated)
        self.assertEqual(stats["total_students"], 12)
        self.assertEqual(len(stats["top_grade"]), 12)
        self.assertEqual(stats["grade_ties_past_10"], 2)

    def test_infer_working_days(self) -> None:
        dt = lirmi_exports._infer_working_days([(88, 11), (96, 4), (66, 32), (81, 18), (78, 21)])
        self.assertEqual(dt, 94)

    def test_updater_semver_and_sha256(self) -> None:
        self.assertTrue(updater.parse_semver("v1.0.2") > updater.parse_semver("1.0.1"))
        self.assertFalse(updater.parse_semver("1.0.1") > updater.parse_semver("1.0.1"))
        digest = "a" * 64
        parsed = updater._parse_sha256_text(f"{digest}  centro-jefatura-win64-app-v1.0.2.zip\n", "centro-jefatura-win64-app-v1.0.2.zip")
        self.assertEqual(parsed, digest)

        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "release.json"
            sha_file = Path(tmp) / "SHA256SUMS.txt"
            sha_file.write_text(f"{digest}  centro-jefatura-win64-app-v9.9.9.zip\n", encoding="utf-8")
            manifest.write_text(
                json.dumps(
                    {
                        "tag_name": "v9.9.9",
                        "html_url": "https://github.com/Chyszer1/centro-jefatura/releases/tag/v9.9.9",
                        "assets": [
                            {
                                "name": "centro-jefatura-win64-app-v9.9.9.zip",
                                "browser_download_url": "https://github.com/Chyszer1/centro-jefatura/releases/download/v9.9.9/centro-jefatura-win64-app-v9.9.9.zip",
                            },
                            {
                                "name": "SHA256SUMS.txt",
                                "browser_download_url": sha_file.as_uri(),
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            old_env = os.environ.get("CENTRO_JEFATURA_UPDATE_MANIFEST_URL")
            try:
                os.environ["CENTRO_JEFATURA_UPDATE_MANIFEST_URL"] = manifest.as_uri()
                res = updater.check_updates(tmp)
                self.assertTrue(res["update_available"])
                self.assertEqual(res["latest_version"], "9.9.9")
                self.assertEqual(res["sha256"], digest)
            finally:
                if old_env is None:
                    os.environ.pop("CENTRO_JEFATURA_UPDATE_MANIFEST_URL", None)
                else:
                    os.environ["CENTRO_JEFATURA_UPDATE_MANIFEST_URL"] = old_env

    def test_standalone_server_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_data = app_server.DATA_DIR
            old_state = app_server.STATE_FILE
            old_det = app_server.DETAILS_FILE
            old_set = app_server.SETTINGS_FILE
            try:
                app_server.DATA_DIR = tmp
                app_server.STATE_FILE = os.path.join(tmp, "current_report.json")
                app_server.DETAILS_FILE = os.path.join(tmp, "current_details.json")
                app_server.SETTINGS_FILE = os.path.join(tmp, "settings.json")
                local_web_server.DATA_DIR = Path(tmp)
                state = {
                    "pid": os.getpid(),
                    "port": 0,
                    "token": "unit-test-token",
                    "logger": local_web_server.setup_logger(Path(tmp) / "web.log"),
                    "tool_lock": threading.Lock(),
                }
                srv = local_web_server.bind_server(state, 8880, 8895)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    p = state["port"]
                    with urllib.request.urlopen(f"http://127.0.0.1:{p}/api/health", timeout=2) as r:
                        h = json.loads(r.read().decode("utf-8"))
                        self.assertTrue(h["ok"])
                        self.assertEqual(h["app"], "centro-jefatura")
                    with urllib.request.urlopen(f"http://127.0.0.1:{p}/app.html", timeout=2) as r:
                        body = r.read().decode("utf-8")
                        self.assertIn("Centro Jefatura", body)
                        self.assertIn("btnOpenConfigModal", body)
                        self.assertIn("btnConfirmGeneratePpts", body)
                        self.assertIn("btnToggleProjector", body)
                        self.assertIn("btnOpenClearModal", body)
                        self.assertIn("btnCompareSnapshots", body)
                        self.assertIn("btnBackupHistoryDb", body)
                        self.assertIn("Mi Jefatura Hoy", body)
                        self.assertIn("btnSaveAlertRules", body)
                        self.assertIn("btnDossierNewInterview", body)
                        self.assertIn("btnDossierNewCommitment", body)
                        self.assertIn("btnDossierNewReferral", body)
                finally:
                    srv.shutdown()
                    srv.server_close()
                    for h in list(state["logger"].handlers):
                        h.close()
                        state["logger"].removeHandler(h)
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set

    def test_missing_source_vs_zero_vs_empty_attendance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calif_p = Path(tmp) / "calif.xlsx"
            att_p = Path(tmp) / "att_est.xlsx"
            _make_calif_xlsx(
                calif_p,
                course="4° Básico A",
                period="Segundo semestre 2027",
                x_tag="X2",
                rows=[
                    (1, "20111222-3", "Araya Soto Camila", 6.2, False),
                    (2, "20222333-4", "Bustos Mora Diego", 5.1, False),
                    (3, "20333444-5", "Campos Ruiz Elena", 4.8, False),
                    (4, "20444555-6", "Retirado Uno", 5.0, True),
                ],
            )
            _make_att_students_xlsx(
                att_p,
                [
                    ("Araya Soto Camila", 0, ""),
                    ("Bustos Mora Diego", "", ""),
                ],
            )
            bundle = lirmi_exports.build_jefatura_bundle(
                course="4° Básico A",
                period="Segundo semestre 2027",
                start_date="27-07-2027",
                cutoff="15-10-2027",
                calificaciones_path=str(calif_p),
                asistencia_estudiantes_path=str(att_p),
            )
            rep = bundle["report"]
            det = bundle["details"]
            self.assertEqual(len(rep["students"]), 3)
            self.assertIsNone(rep["positive"])
            self.assertIsNone(rep["negative"])
            self.assertIsNone(det["tardies_summary"])

            by_name = {s["name"]: s for s in det["students_detail"]}
            self.assertEqual(by_name["Araya Soto Camila"]["attendance"], 0.0)
            self.assertEqual(by_name["Araya Soto Camila"]["att_status_kind"], "verified")
            self.assertIsNone(by_name["Bustos Mora Diego"]["attendance"])
            self.assertEqual(by_name["Bustos Mora Diego"]["att_status_kind"], "empty_cell")
            self.assertIsNone(by_name["Campos Ruiz Elena"]["attendance"])
            self.assertEqual(by_name["Campos Ruiz Elena"]["att_status_kind"], "unmatched")
            # Missing annotations/tardies/absences sheets must yield None, not 0
            self.assertIsNone(by_name["Araya Soto Camila"]["tardies"])
            self.assertIsNone(by_name["Araya Soto Camila"]["positive"])
            self.assertIsNone(by_name["Araya Soto Camila"]["absences"])

    def test_homonyms_isolation_and_run_disambiguation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calif_p = Path(tmp) / "calif.xlsx"
            att_no_run = Path(tmp) / "att_no_run.xlsx"
            att_with_run = Path(tmp) / "att_with_run.xlsx"
            _make_calif_xlsx(
                calif_p,
                course="5° Básico A",
                period="Primer semestre 2027",
                x_tag="X1",
                rows=[
                    (1, "21111111-1", "Perez Soto Juan", 6.4, False),
                    (2, "22222222-2", "Perez Soto Juan", 5.2, False),
                ],
            )
            _make_att_students_xlsx(
                att_no_run,
                [("Perez Soto Juan", 95, ""), ("Perez Soto Juan", 72, "")],
                include_run=False,
            )
            b_amb = lirmi_exports.build_jefatura_bundle(
                course="5° Básico A",
                period="Primer semestre 2027",
                start_date="04-03-2027",
                cutoff="03-07-2027",
                calificaciones_path=str(calif_p),
                asistencia_estudiantes_path=str(att_no_run),
            )
            for s in b_amb["details"]["students_detail"]:
                self.assertEqual(s["att_status_kind"], "ambiguous")
                self.assertIsNone(s["attendance"])
            self.assertIn("Perez Soto Juan", b_amb["details"]["reconciliation"]["ambiguities"])

            _make_att_students_xlsx(
                att_with_run,
                [("Perez Soto Juan", 95, "21111111-1"), ("Perez Soto Juan", 72, "22222222-2")],
                include_run=True,
            )
            b_ok = lirmi_exports.build_jefatura_bundle(
                course="5° Básico A",
                period="Primer semestre 2027",
                start_date="04-03-2027",
                cutoff="03-07-2027",
                calificaciones_path=str(calif_p),
                asistencia_estudiantes_path=str(att_with_run),
            )
            vals = [s["attendance"] for s in b_ok["details"]["students_detail"]]
            self.assertEqual(vals, [95.0, 72.0])

    def test_x1_x2_xf_verification_and_period_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calif_annual = Path(tmp) / "calif_annual.xlsx"
            calif_s2 = Path(tmp) / "calif_s2.xlsx"
            _make_calif_xlsx(calif_annual, course="7° Básico A", period="Año completo 2027", annual=True)
            b_ann = lirmi_exports.build_jefatura_bundle(
                course="7° Básico A",
                period="Año completo 2027",
                start_date="04-03-2027",
                cutoff="15-12-2027",
                calificaciones_path=str(calif_annual),
            )
            self.assertTrue(b_ann["details"]["is_annual"])
            self.assertTrue(b_ann["details"]["reconciliation"]["period_verified"])
            self.assertEqual(b_ann["details"]["students_detail"][0]["grade_s1"], 5.9)
            self.assertEqual(b_ann["details"]["students_detail"][0]["grade_s2"], 6.3)

            _make_calif_xlsx(calif_s2, course="7° Básico A", period="Segundo semestre 2027", x_tag="X2")
            b_mis = lirmi_exports.build_jefatura_bundle(
                course="7° Básico A",
                period="Primer semestre 2027",
                start_date="04-03-2027",
                cutoff="03-07-2027",
                calificaciones_path=str(calif_s2),
            )
            self.assertFalse(b_mis["details"]["reconciliation"]["period_verified"])

    def test_course_resolution_and_date_validation_without_silent_fallback(self) -> None:
        self.assertIsNone(jefatura_cdp_sync._resolve_course_id("", []))
        res_empty = jefatura_cdp_sync.sync_jefatura_fast_cdp(tempfile.gettempdir(), course="")
        self.assertEqual(res_empty["status"], "COURSE_NOT_RESOLVED")

        res_bad_dates = jefatura_cdp_sync.sync_jefatura_fast_cdp(
            tempfile.gettempdir(),
            course="6° Básico A",
            period="Segundo semestre 2027",
            start_date="20-08-2027",
            cutoff="01-08-2027",
        )
        self.assertEqual(res_bad_dates["status"], "INVALID_DATE_RANGE")

    def test_draft_preserves_warnings_backup_restore_and_critical_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_data, old_state, old_det, old_set = (
                app_server.DATA_DIR,
                app_server.STATE_FILE,
                app_server.DETAILS_FILE,
                app_server.SETTINGS_FILE,
            )
            try:
                app_server.DATA_DIR = tmp
                app_server.STATE_FILE = os.path.join(tmp, "current_report.json")
                app_server.DETAILS_FILE = os.path.join(tmp, "current_details.json")
                app_server.SETTINGS_FILE = os.path.join(tmp, "settings.json")

                calif_p = Path(tmp) / "calif.xlsx"
                _make_calif_xlsx(calif_p, course="3° Básico A", period="Segundo semestre 2027", x_tag="X2")
                # Force a course mismatch critical warning
                parsed = lirmi_exports.build_jefatura_bundle(
                    course="4° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="10-12-2027",
                    calificaciones_path=str(calif_p),
                )
                app_server._save_state(
                    parsed["report"],
                    is_demo=False,
                    source_label="Lirmi CDP rápido (1.1s)",
                    sync_meta={"warnings": parsed["warnings"], "sources_detected": {"folder": tmp, "files_scanned": 1, "grades_file": "calif.xlsx", "attendance_file": None, "annotations_file": None}},
                    details=parsed["details"],
                )

                edited = json.loads(json.dumps(parsed["report"]))
                edited["students"].append({"name": "Nuevo Alumno Demo", "grade": 5.5, "attendance": 90})
                draft_res = app_server.save_jefatura_draft(edited).structuredContent
                self.assertTrue(draft_res["has_manual_edits"])
                self.assertTrue(draft_res["details_stale"])
                self.assertGreater(len(draft_res["sync_meta"]["warnings"]), 0)
                self.assertTrue(draft_res["export_readiness"]["has_critical"])

                with self.assertRaises(ValueError):
                    app_server.generate_jefatura_ppts(out_dir=tmp, allow_critical=False)

                restored = app_server.restore_official_report().structuredContent
                self.assertFalse(restored["has_manual_edits"])
                self.assertFalse(restored["details_stale"])
                self.assertEqual(len(restored["report"]["students"]), 1)

                # Save a second report, confirm backup can restore first
                rep2 = json.loads(json.dumps(parsed["report"]))
                rep2["course"] = "8° Básico A"
                app_server.load_jefatura_json(data=rep2)
                snap_res = app_server.restore_last_valid_snapshot().structuredContent
                self.assertEqual(snap_res["report"]["course"], "4° Básico A")

                # Scoped clear ("downloads") keeps active session intact
                dl_dir = Path(tmp) / "cdp_latest_exports"
                dl_dir.mkdir()
                (dl_dir / "temp.xlsx").write_bytes(b"test")
                after_dl = app_server.clear_jefatura_data(scope="downloads").structuredContent
                self.assertTrue(after_dl["has_data"])
                self.assertEqual(after_dl["downloads_count"], 0)
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set

    def test_generar_cjs_pptx_ties_null_and_long_names(self) -> None:
        node_exe = app_paths.find_node()
        if not node_exe:
            self.skipTest("Node.js not available")
        script = app_paths.get_bundle_dir() / "skills" / "lirmi-jefatura-ppt" / "scripts" / "generar.cjs"
        students = [
            {
                "name": "Estudiante Ficticio Con Nombre Muy Extenso Para Comprobar Ajuste Automatico 01",
                "grade": 7.0 if i == 0 else (6.0 if i >= 9 else round(6.9 - i * 0.1, 1)),
                "attendance": 0 if i == 11 else (None if i == 10 else 95),
            }
            for i in range(12)
        ]
        payload = {
            "course": "6° Básico A",
            "period": "Segundo semestre 2027",
            "cutoff": "16-12-2027",
            "classGrade": 6.1,
            "classAttendance": None,
            "positive": 15,
            "negative": 4,
            "students": students,
        }
        with tempfile.TemporaryDirectory() as tmp:
            in_json = Path(tmp) / "in.json"
            out_dir = Path(tmp) / "out"
            in_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run([node_exe, str(script), str(in_json), str(out_dir)], capture_output=True, text=True, check=True)
            files = [Path(line.strip()) for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual(len(files), 2)
            for p in files:
                self.assertTrue(p.is_file())
                with zipfile.ZipFile(p, "r") as zf:
                    slide_xmls = [n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                    all_text = "\n".join(zf.read(n).decode("utf-8", errors="ignore") for n in slide_xmls)
                    self.assertIn("Sin dato", all_text)
                    self.assertIn("Estudiante Ficticio Con Nombre Muy Extenso", all_text)

    def test_sqlite_migration_dedup_compare_dossier_and_backup_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_data, old_state, old_det, old_set = (
                app_server.DATA_DIR,
                app_server.STATE_FILE,
                app_server.DETAILS_FILE,
                app_server.SETTINGS_FILE,
            )
            try:
                app_server.DATA_DIR = tmp
                app_server.STATE_FILE = os.path.join(tmp, "current_report.json")
                app_server.DETAILS_FILE = os.path.join(tmp, "current_details.json")
                app_server.SETTINGS_FILE = os.path.join(tmp, "settings.json")

                # Seed legacy v1 state before SQLite exists -> verifies backup + migration without inventing dates
                calif_a = Path(tmp) / "calif_a.xlsx"
                att_a = Path(tmp) / "att_a.xlsx"
                _make_calif_xlsx(
                    calif_a,
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    cutoff="01-08-2027",
                    x_tag="X2",
                    rows=[
                        (1, "20111111-1", "Araya Soto Camila", 5.8, False),
                        (2, "20222222-2", "Salinas Vera Tomas", 5.2, False),
                    ],
                )
                _make_att_students_xlsx(
                    att_a,
                    [("Araya Soto Camila", 92, "20111111-1"), ("Salinas Vera Tomas", 86, "20222222-2")],
                    include_run=True,
                )
                b_a = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="01-08-2027",
                    calificaciones_path=str(calif_a),
                    asistencia_estudiantes_path=str(att_a),
                )
                app_server._save_state(
                    b_a["report"],
                    is_demo=False,
                    source_label="Corte inicial",
                    details=b_a["details"],
                )

                dash1 = app_server._dashboard_payload()
                self.assertEqual(len(dash1["history_snapshots"]), 1)
                self.assertTrue(any(p.name.startswith("pre_migration_") for p in history_db.get_backups_dir(tmp).glob("*.zip")))
                sid_a = dash1["history_snapshots"][0]["id"]

                # Re-ingesting identical cut must deduplicate without creating a second snapshot
                dup_res = history_db.ingest_snapshot(
                    tmp,
                    school_name="Colegio Santa María",
                    institution_id=21069,
                    school_year=2027,
                    report=b_a["report"],
                    details=b_a["details"],
                    sync_meta=None,
                    source_label="Reimportado",
                )
                self.assertTrue(dup_res["deduplicated"])
                self.assertEqual(dup_res["snapshot_id"], sid_a)
                self.assertEqual(len(history_db.list_snapshots(tmp)), 1)

                # Ingest second cut with new cutoff, grade progression, 1 entered and 1 exited student
                calif_b = Path(tmp) / "calif_b.xlsx"
                att_b = Path(tmp) / "att_b.xlsx"
                _make_calif_xlsx(
                    calif_b,
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    cutoff="15-09-2027",
                    x_tag="X2",
                    rows=[
                        (1, "20111111-1", "Araya Soto Camila", 6.4, False),
                        (3, "20333333-3", "Zuniga Paz Luciana", 6.0, False),
                    ],
                )
                _make_att_students_xlsx(
                    att_b,
                    [("Araya Soto Camila", 95, "20111111-1"), ("Zuniga Paz Luciana", 98, "20333333-3")],
                    include_run=True,
                )
                b_b = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="15-09-2027",
                    calificaciones_path=str(calif_b),
                    asistencia_estudiantes_path=str(att_b),
                )
                res_b = history_db.ingest_snapshot(
                    tmp,
                    school_name="Colegio Santa María",
                    institution_id=21069,
                    school_year=2027,
                    report=b_b["report"],
                    details=b_b["details"],
                    sync_meta=None,
                    source_label="Segundo corte",
                )
                sid_b = res_b["snapshot_id"]
                self.assertFalse(res_b["deduplicated"])
                self.assertEqual(len(history_db.list_snapshots(tmp)), 2)

                # Mark meeting reference & compare snapshots
                ref = app_server.mark_meeting_reference(sid_b, True, "Reunión Septiembre").structuredContent["meeting_ref_result"]
                self.assertTrue(ref["is_meeting_ref"])

                comp = app_server.compare_history_snapshots(sid_a, sid_b).structuredContent
                self.assertTrue(comp["compatible"])
                self.assertEqual(comp["population"]["compared"], 1)
                self.assertEqual(len(comp["population"]["entered"]), 1)
                self.assertEqual(len(comp["population"]["exited"]), 1)
                self.assertAlmostEqual(comp["student_deltas"][0]["grade_delta"], 0.6, places=2)
                self.assertAlmostEqual(comp["student_deltas"][0]["att_delta"], 3.0, places=1)

                # Incompatible comparison (different period) must explain reason
                calif_s1 = Path(tmp) / "calif_s1.xlsx"
                _make_calif_xlsx(
                    calif_s1,
                    course="6° Básico A",
                    period="Primer semestre 2027",
                    cutoff="03-07-2027",
                    x_tag="X1",
                    rows=[(1, "20111111-1", "Araya Soto Camila", 6.1, False)],
                )
                b_s1 = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Primer semestre 2027",
                    start_date="04-03-2027",
                    cutoff="03-07-2027",
                    calificaciones_path=str(calif_s1),
                )
                sid_s1 = history_db.ingest_snapshot(
                    tmp,
                    school_name="Colegio Santa María",
                    institution_id=21069,
                    school_year=2027,
                    report=b_s1["report"],
                    details=b_s1["details"],
                    sync_meta=None,
                    source_label="Corte S1",
                )["snapshot_id"]

                incomp = app_server.compare_history_snapshots(sid_s1, sid_b).structuredContent
                self.assertFalse(incomp["compatible"])
                self.assertIn("no comparables", incomp["reason"].lower())

                # Backup before extra snapshot, then add cut & restore backup
                bak = app_server.backup_history_db("pre_restore_test").structuredContent["backup_created"]
                calif_c = Path(tmp) / "calif_c.xlsx"
                _make_calif_xlsx(calif_c, course="6° Básico A", period="Segundo semestre 2027", cutoff="20-10-2027", x_tag="X2")
                b_c = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="20-10-2027",
                    calificaciones_path=str(calif_c),
                )
                history_db.ingest_snapshot(
                    tmp,
                    school_name="Colegio Santa María",
                    institution_id=21069,
                    school_year=2027,
                    report=b_c["report"],
                    details=b_c["details"],
                    sync_meta=None,
                    source_label="Extra cut",
                )
                self.assertEqual(len(history_db.list_snapshots(tmp)), 4)

                app_server.restore_history_db(bak["path"])
                self.assertEqual(len(history_db.list_snapshots(tmp)), 3)

                # Student dossier across cuts & global search
                hits = app_server.search_history_students("Araya").structuredContent["items"]
                self.assertEqual(len(hits), 1)
                dossier_res = app_server.get_student_dossier(student_key=hits[0]["student_key"]).structuredContent
                self.assertTrue(dossier_res["found"])
                dossier = dossier_res["dossier"]
                self.assertGreaterEqual(len(dossier["history"]), 2)
                self.assertGreaterEqual(len(dossier["subjects_evolution"]), 1)
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set

    def test_phase3_alerts_dossier_interview_commitment_agenda_and_outcome(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_data, old_state, old_det, old_set = (
                app_server.DATA_DIR,
                app_server.STATE_FILE,
                app_server.DETAILS_FILE,
                app_server.SETTINGS_FILE,
            )
            try:
                app_server.DATA_DIR = tmp
                app_server.STATE_FILE = os.path.join(tmp, "current_report.json")
                app_server.DETAILS_FILE = os.path.join(tmp, "current_details.json")
                app_server.SETTINGS_FILE = os.path.join(tmp, "settings.json")

                calif_1 = Path(tmp) / "calif_1.xlsx"
                att_1 = Path(tmp) / "att_1.xlsx"
                _make_calif_xlsx(
                    calif_1,
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    cutoff="01-08-2027",
                    x_tag="X2",
                    rows=[
                        (1, "20111111-1", "Araya Soto Camila", 3.9, False),
                        (2, "20222222-2", "Bustos Mora Diego", 6.0, False),
                    ],
                )
                _make_att_students_xlsx(
                    att_1,
                    [("Araya Soto Camila", 79, "20111111-1"), ("Bustos Mora Diego", "", "20222222-2")],
                    include_run=True,
                )
                b1 = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="01-08-2027",
                    calificaciones_path=str(calif_1),
                    asistencia_estudiantes_path=str(att_1),
                )
                # Inject synthetic tardies, annotations & event timeline row for Camila; leave Diego attendance empty
                b1["report"]["positive"] = 2
                b1["report"]["negative"] = 4
                b1["details"]["tardies_summary"] = {"total": 6, "hours": 0, "minutes": 30}
                for sd in b1["details"]["students_detail"]:
                    if "Araya" in sd["name"]:
                        sd["tardies"] = 6
                        sd["tardies_status"] = "verified"
                        sd["negative"] = 4
                        sd["positive"] = 1
                        sd["annotations_status"] = "verified"
                b1["details"]["annotations_records"] = [
                    {
                        "student": "Araya Soto Camila",
                        "run": "20111111-1",
                        "kind": "negative",
                        "category": "Negativa",
                        "date": "30-07-2027",
                        "title": "Anotación demo",
                        "subject": "Matemática",
                        "author": "Docente Demo",
                        "detail": "Falta material en aula.",
                        "agreements": "",
                    }
                ]
                app_server._save_state(b1["report"], is_demo=False, source_label="Corte 1", details=b1["details"])
                sid1 = app_server._ingest_current_to_history(
                    report=b1["report"], details=b1["details"], sync_meta=None, source_label="Corte 1"
                )["snapshot_id"]
                self.assertIsNotNone(sid1)
                dash1 = app_server._dashboard_payload()
                alerts1 = dash1["active_jefatura"]["alerts"]
                camila_rules = {a["rule_key"] for a in alerts1 if "Araya" in a["student_name"]}
                self.assertIn("grade_low", camila_rules)
                self.assertIn("attendance_critical", camila_rules)
                self.assertIn("tardies_high", camila_rules)
                self.assertIn("convivencia_neg", camila_rules)
                # Missing attendance/tardies/convivencia for Diego must never produce a spurious alert
                diego_rules = {a["rule_key"] for a in alerts1 if "Bustos" in a["student_name"]}
                self.assertNotIn("attendance_critical", diego_rules)
                self.assertNotIn("attendance_preventive", diego_rules)
                self.assertNotIn("tardies_high", diego_rules)
                self.assertNotIn("convivencia_neg", diego_rules)

                # Re-syncing identical snapshot keeps alert count untouched (no duplicates)
                history_db.ingest_snapshot(
                    tmp,
                    school_name="Colegio Santa María",
                    institution_id=21069,
                    school_year=2027,
                    report=b1["report"],
                    details=b1["details"],
                    sync_meta=None,
                    source_label="Corte 1",
                )
                dash1_dup = app_server._dashboard_payload()
                self.assertEqual(len(dash1_dup["active_jefatura"]["alerts"]), len(alerts1))

                # Dismiss requires explicit reason; then dismiss and reopen works
                target_alert = next(a for a in alerts1 if a["rule_key"] == "tardies_high")
                with self.assertRaises(ValueError):
                    app_server.update_alert_status(target_alert["id"], "dismiss", reason="")
                app_server.update_alert_status(target_alert["id"], "dismiss", reason="Justificado por traslado")
                app_server.update_alert_status(target_alert["id"], "reopen")

                # Open dossier -> prepare interview linked to event_ref -> assign past-due + upcoming commitments
                hits = app_server.search_history_students("Araya").structuredContent["items"]
                sk = hits[0]["student_key"]
                dos1 = app_server.get_student_dossier(student_key=sk).structuredContent["dossier"]
                ev_ref = dos1["timeline"][0]["event_ref"]
                self.assertTrue(ev_ref)

                today = datetime.date.today()
                overdue_date = (today - datetime.timedelta(days=2)).strftime("%d-%m-%Y")
                upcoming_date = (today + datetime.timedelta(days=3)).strftime("%d-%m-%Y")

                iv_res = app_server.save_student_interview(
                    student_name="Araya Soto Camila",
                    student_key=sk,
                    course_name="6° Básico A",
                    interview_date=upcoming_date,
                    topic="Revisión rendimiento y asistencia",
                    linked_event_ref=ev_ref,
                    notes_local="Citar con cuaderno de seguimiento.",
                ).structuredContent
                self.assertGreaterEqual(len(iv_res["active_jefatura"]["agenda_upcoming"]), 1)

                grade_alert = next(a for a in alerts1 if a["rule_key"] == "grade_low")
                cm_res = app_server.save_student_commitment(
                    student_name="Araya Soto Camila",
                    student_key=sk,
                    course_name="6° Básico A",
                    alert_id=grade_alert["id"],
                    action_text="Entregar guías atrasadas en fecha acordada",
                    due_date=overdue_date,
                ).structuredContent
                commit_id = cm_res["saved_commitment"]["id"]

                # Re-evaluating rules triggers commitment_overdue + overdue shows in Mi Jefatura Hoy
                rules = cm_res["active_jefatura"]["rules"]
                re_eval = app_server.save_alert_rules(rules).structuredContent["active_jefatura"]
                self.assertTrue(any(a["rule_key"] == "commitment_overdue" for a in re_eval["alerts"]))
                self.assertTrue(any(it["item_type"] == "commitment" for it in re_eval["overdue"]))

                # Next cut: Camila improves -> record commitment outcome linking outcome_snapshot_id while preserving evidence
                calif_2 = Path(tmp) / "calif_2.xlsx"
                att_2 = Path(tmp) / "att_2.xlsx"
                _make_calif_xlsx(
                    calif_2,
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    cutoff="01-09-2027",
                    x_tag="X2",
                    rows=[
                        (1, "20111111-1", "Araya Soto Camila", 5.6, False),
                        (2, "20222222-2", "Bustos Mora Diego", 6.1, False),
                    ],
                )
                _make_att_students_xlsx(
                    att_2,
                    [("Araya Soto Camila", 88, "20111111-1"), ("Bustos Mora Diego", 94, "20222222-2")],
                    include_run=True,
                )
                b2 = lirmi_exports.build_jefatura_bundle(
                    course="6° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="01-09-2027",
                    calificaciones_path=str(calif_2),
                    asistencia_estudiantes_path=str(att_2),
                )
                app_server._save_state(b2["report"], is_demo=False, source_label="Corte 2", details=b2["details"])
                sid2 = app_server._ingest_current_to_history(
                    report=b2["report"], details=b2["details"], sync_meta=None, source_label="Corte 2"
                )["snapshot_id"]
                self.assertIsNotNone(sid2)
                self.assertNotEqual(sid2, sid1)

                out_dash = app_server.update_commitment_outcome(
                    commit_id,
                    status="fulfilled",
                    outcome_note="Presenta trabajos y sube promedio en corte siguiente.",
                ).structuredContent
                self.assertEqual(out_dash["updated_commitment"]["outcome_snapshot_id"], sid2)
                self.assertTrue(any("Araya" in x["name"] for x in out_dash["active_jefatura"]["recent_improvements"]))

                dos2 = app_server.get_student_dossier(student_key=sk).structuredContent["dossier"]
                self.assertEqual(dos2["commitments"][0]["status"], "fulfilled")
                self.assertEqual(dos2["commitments"][0]["outcome_snapshot_id"], sid2)
                self.assertEqual(len(dos2["interviews"]), 1)
                self.assertGreaterEqual(len(dos2["timeline"]), 1)
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set


if __name__ == "__main__":
    unittest.main()
