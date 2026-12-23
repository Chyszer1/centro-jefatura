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
import docx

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
import traspaso_docx  # noqa: E402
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

        # Ensure arguments containing spaces (like AppData\Local\Centro Jefatura\data) stay properly quoted
        arg_line = updater._format_ps_arg_line(["--data-dir", r"C:\Users\Demo\AppData\Local\Centro Jefatura\data"])
        self.assertEqual(arg_line, '--data-dir "C:\\Users\\Demo\\AppData\\Local\\Centro Jefatura\\data"')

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
                        self.assertIn("btnToggleAnonymous", body)
                        self.assertIn("chkAnonymousExport", body)
                        self.assertIn("panelStorageAdmin", body)
                        self.assertIn("privacyMode", body)
                        self.assertIn("unoverridable_critical", body)
                        self.assertIn("data-rectify-go", body)
                        self.assertIn("btnRunAttSim", body)
                        self.assertIn("btnSuggestRecognitions", body)
                        self.assertIn("btnSaveRecognition", body)
                        self.assertIn("btnSaveCourseGoal", body)
                        self.assertIn("inpCfgS2End", body)
                        self.assertIn("panelAttSimulator", body)
                        self.assertIn("btnGenTraspasoDocx", body)
                        self.assertIn("panelTraspasoDocx", body)
                        self.assertIn("inpTraspasoTemplate", body)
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

    def test_phase31_hash_collisions_and_same_cut_revisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base_rep = {
                "course": "6° Básico A",
                "period": "Primer semestre 2027",
                "cutoff": "05-04-2027",
                "classGrade": 5.0,
                "classAttendance": 90.0,
                "positive": 1,
                "negative": 1,
                "students": [
                    {"name": "Araya Soto Camila", "grade": 5.0, "attendance": 90.0},
                    {"name": "Bustos Mora Diego", "grade": 5.0, "attendance": 90.0},
                ],
            }
            det1 = {
                "start_date": "04-03-2027",
                "students_detail": [
                    {"student_key": "runh:aaa", "name": "Araya Soto Camila", "grade": 5.0, "attendance": 90.0, "subjects": {"Lenguaje": 4.0, "Matemática": 6.0}},
                    {"student_key": "runh:bbb", "name": "Bustos Mora Diego", "grade": 5.0, "attendance": 90.0, "subjects": {"Lenguaje": 5.0, "Matemática": 5.0}},
                ],
                "annotations_records": [
                    {"student": "Araya Soto Camila", "date": "01-04-2027", "kind": "negative", "motivo": "Atraso clase", "detail": "Original"}
                ],
                "attendance_summary": {
                    "absence_records": [{"student": "Araya Soto Camila", "date": "01-04-2027", "motivo": "Sin justificar"}]
                },
            }
            h_base = history_db.compute_snapshot_hash(base_rep, det1)

            # 1) Swap subjects (4.0/6.0 -> 6.0/4.0) keeping average 5.0
            det_swap = json.loads(json.dumps(det1))
            det_swap["students_detail"][0]["subjects"] = {"Lenguaje": 6.0, "Matemática": 4.0}
            self.assertNotEqual(h_base, history_db.compute_snapshot_hash(base_rep, det_swap))

            # 2) Move absence date 01-04 -> 02-04 keeping count=1
            det_abs = json.loads(json.dumps(det1))
            det_abs["attendance_summary"]["absence_records"][0]["date"] = "02-04-2027"
            self.assertNotEqual(h_base, history_db.compute_snapshot_hash(base_rep, det_abs))

            # 3) Change annotation detail keeping same category
            det_ann = json.loads(json.dumps(det1))
            det_ann["annotations_records"][0]["detail"] = "Corregido por docente"
            self.assertNotEqual(h_base, history_db.compute_snapshot_hash(base_rep, det_ann))

            # 4) Reordering rows without changing data MUST yield identical hash
            rep_reord = json.loads(json.dumps(base_rep))
            rep_reord["students"] = list(reversed(rep_reord["students"]))
            det_reord = json.loads(json.dumps(det1))
            det_reord["students_detail"] = list(reversed(det_reord["students_detail"]))
            self.assertEqual(h_base, history_db.compute_snapshot_hash(rep_reord, det_reord))

            # 5) Ingesting rev1 then corrected rev2 keeps rev1 immutable, marks rev2 latest, and blocks comparing rev1 vs rev2 as temporal evolution
            r1 = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=base_rep, details=det1, sync_meta=None, source_label="Cut orig")
            r_dup = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep_reord, details=det_reord, sync_meta=None, source_label="Reordered")
            self.assertTrue(r_dup["deduplicated"])
            r2 = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=base_rep, details=det_swap, sync_meta=None, source_label="Cut corr")
            self.assertFalse(r2["deduplicated"])
            snaps = history_db.list_snapshots(tmp)
            self.assertEqual(len(snaps), 2)
            by_id = {s["id"]: s for s in snaps}
            self.assertEqual(by_id[r2["snapshot_id"]]["revision_of_snapshot_id"], r1["snapshot_id"])
            self.assertEqual(by_id[r2["snapshot_id"]]["revision_no"], 2)
            self.assertTrue(by_id[r2["snapshot_id"]]["is_latest_revision"])
            self.assertFalse(by_id[r1["snapshot_id"]]["is_latest_revision"])
            comp = history_db.compare_snapshots(tmp, r1["snapshot_id"], r2["snapshot_id"])
            self.assertFalse(comp["compatible"])
            self.assertTrue(comp.get("is_same_cutoff_revision"))

    def test_phase31_out_of_order_chronology_and_partial_dimension_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            def _cut(cutoff: str, grade: float, is_partial: bool = False, att: float | None = 90.0):
                rep = {
                    "course": "6° Básico A",
                    "period": "Segundo semestre 2027",
                    "cutoff": cutoff,
                    "classGrade": grade,
                    "classAttendance": att,
                    "positive": 1,
                    "negative": 0,
                    "students": [{"name": "Araya Soto Camila", "grade": grade, "attendance": att}],
                }
                det = {
                    "start_date": "27-07-2027",
                    "reconciliation": {
                        "sources": [
                            {"key": "calificaciones", "label": "Calificaciones", "status": "ok", "rows_read": 1, "unique_students": 1, "matched": 1},
                            {"key": "asistencia_estudiantes", "label": "Asistencia", "status": ("missing" if att is None else "ok"), "rows_read": (0 if att is None else 1), "unique_students": (0 if att is None else 1), "matched": (0 if att is None else 1)},
                        ]
                    },
                    "students_detail": [
                        {
                            "student_key": "runh:aaa",
                            "name": "Araya Soto Camila",
                            "grade": grade,
                            "attendance": att,
                            "att_status_kind": "source_missing" if att is None else "verified",
                            "subjects": {"Lenguaje": grade},
                        }
                    ],
                }
                return rep, det

            # Import November first (5.0), then September (5.9), then October (5.6)
            rep_nov, det_nov = _cut("15-11-2027", 5.0)
            sid_nov = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep_nov, details=det_nov, sync_meta=None, source_label="Nov")["snapshot_id"]

            rep_sep, det_sep = _cut("15-09-2027", 5.9)
            sid_sep = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep_sep, details=det_sep, sync_meta=None, source_label="Sep")["snapshot_id"]

            # On November vs September, delta is -0.9 (grade_drop alert triggers on Nov). Teacher dismisses it.
            hoy_mid = history_db.get_mi_jefatura_hoy(tmp, course_name="6° Básico A")
            drop_nov = next(a for a in hoy_mid["alerts"] if a["rule_key"] == "grade_drop")
            history_db.update_alert_status(tmp, drop_nov["id"], "dismiss", reason="Evaluado con apoderado")

            # Now import October (15-10-2027, grade 5.6): November's prior chronological cut must become October (not September), AND dismissed alert must NOT auto-reopen
            rep_oct, det_oct = _cut("15-10-2027", 5.6)
            sid_oct = history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep_oct, details=det_oct, sync_meta=None, source_label="Oct")["snapshot_id"]

            snaps = history_db.list_snapshots(tmp)
            self.assertEqual([s["cutoff"] for s in snaps], ["15-11-2027", "15-10-2027", "15-09-2027"])
            hoy_after = history_db.get_mi_jefatura_hoy(tmp, course_name="6° Básico A")
            self.assertIn("5.6", next(a for a in hoy_after["alerts"] if a["id"] == drop_nov["id"])["evidence"])
            self.assertEqual(next(a for a in hoy_after["alerts"] if a["id"] == drop_nov["id"])["status"], "dismissed")

            # Partial cut in December without attendance keeps November as latest_integral and attendance dimension reference
            rep_dec, det_dec = _cut("01-12-2027", 5.4, is_partial=True, att=None)
            history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep_dec, details=det_dec, sync_meta={"is_partial": True}, source_label="Dec parcial")
            refs = history_db.get_dimension_references(tmp, course_name="6° Básico A", school_year=2027)
            self.assertEqual(refs["latest_integral"]["id"], sid_nov)
            self.assertEqual(refs["dimensions"]["attendance"]["snapshot_id"], sid_nov)

    def test_phase31_homonym_events_isolation_and_course_year_dossier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = {
                "course": "6° Básico A",
                "period": "Primer semestre 2027",
                "cutoff": "10-05-2027",
                "classGrade": 5.8,
                "classAttendance": 91.0,
                "positive": 0,
                "negative": 1,
                "students": [
                    {"name": "Perez Soto Juan", "grade": 6.2, "attendance": 95.0},
                    {"name": "Perez Soto Juan", "grade": 5.4, "attendance": 87.0},
                ],
            }
            det = {
                "start_date": "04-03-2027",
                "students_detail": [
                    {"student_key": "name:PEREZ SOTO JUAN", "name": "Perez Soto Juan", "n_lista": 1, "grade": 6.2, "attendance": 95.0, "subjects": {"Lenguaje": 6.2}},
                    {"student_key": "name:PEREZ SOTO JUAN#2", "name": "Perez Soto Juan", "n_lista": 2, "grade": 5.4, "attendance": 87.0, "subjects": {"Lenguaje": 5.4}},
                ],
                "annotations_records": [
                    {"student": "Perez Soto Juan", "date": "05-05-2027", "kind": "negative", "motivo": "Sin RUN", "detail": "Registro sin RUN"}
                ],
            }
            history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027, report=rep, details=det, sync_meta=None, source_label="Homónimos")
            amb_events = history_db.list_ambiguous_events(tmp)
            self.assertEqual(len(amb_events), 1)
            self.assertEqual(amb_events[0]["link_status"], "ambiguous")

            # Neither homonym receives the ambiguous event automatically
            d1 = history_db.get_student_dossier(tmp, student_key="name:PEREZ SOTO JUAN", course_name="6° Básico A", school_year=2027)
            d2 = history_db.get_student_dossier(tmp, student_key="name:PEREZ SOTO JUAN#2", course_name="6° Básico A", school_year=2027)
            self.assertEqual(len(d1["timeline"]), 0)
            self.assertEqual(len(d2["timeline"]), 0)

            # Rectify link manually with trace -> appears ONLY in target dossier
            history_db.rectify_event_link(tmp, amb_events[0]["id"], student_key="name:PEREZ SOTO JUAN#2", reason="Verificado en libro clases")
            d1_after = history_db.get_student_dossier(tmp, student_key="name:PEREZ SOTO JUAN", course_name="6° Básico A", school_year=2027)
            d2_after = history_db.get_student_dossier(tmp, student_key="name:PEREZ SOTO JUAN#2", course_name="6° Básico A", school_year=2027)
            self.assertEqual(len(d1_after["timeline"]), 0)
            self.assertEqual(len(d2_after["timeline"]), 1)

            # Same name in different course/year without verified RUN must stay strictly isolated
            rep_other = json.loads(json.dumps(rep))
            rep_other["course"] = "7° Básico B"
            rep_other["period"] = "Primer semestre 2028"
            rep_other["cutoff"] = "10-05-2028"
            rep_other["students"] = [{"name": "Perez Soto Juan", "grade": 4.5, "attendance": 80.0}]
            det_other = {
                "start_date": "04-03-2028",
                "students_detail": [{"student_key": "name:PEREZ SOTO JUAN", "name": "Perez Soto Juan", "grade": 4.5, "attendance": 80.0, "subjects": {}}],
            }
            history_db.ingest_snapshot(tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2028, report=rep_other, details=det_other, sync_meta=None, source_label="Otro año")
            d_2027 = history_db.get_student_dossier(tmp, student_key="name:PEREZ SOTO JUAN", course_name="6° Básico A", school_year=2027)
            self.assertEqual(len(d_2027["history"]), 1)
            self.assertEqual(d_2027["history"][0]["course"], "6° Básico A")

    def test_phase31_critical_course_mismatch_block_and_anonymous_pptx(self) -> None:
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
                parsed = lirmi_exports.build_jefatura_bundle(
                    course="4° Básico A",
                    period="Segundo semestre 2027",
                    start_date="27-07-2027",
                    cutoff="10-12-2027",
                    calificaciones_path=str(calif_p),
                )
                app_server._save_state(parsed["report"], is_demo=False, source_label="Mismatch", details=parsed["details"])
                # Even allow_critical=True must reject course/period mismatch!
                with self.assertRaises(ValueError):
                    app_server.generate_jefatura_ppts(out_dir=tmp, allow_critical=True)
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set

        node_exe = app_paths.find_node()
        if node_exe:
            script = app_paths.get_bundle_dir() / "skills" / "lirmi-jefatura-ppt" / "scripts" / "generar.cjs"
            with tempfile.TemporaryDirectory() as tmp2:
                in_json = Path(tmp2) / "in.json"
                in_json.write_text(
                    json.dumps(
                        {
                            "course": "6° Básico A",
                            "period": "Segundo semestre 2027",
                            "cutoff": "16-12-2027",
                            "classGrade": 6.1,
                            "classAttendance": 92.0,
                            "positive": 10,
                            "negative": 2,
                            "students": [{"name": "Nombre Secreto Unico 99", "grade": 6.5, "attendance": 96.0}],
                        }
                    ),
                    encoding="utf-8",
                )
                out_dir = Path(tmp2) / "anon"
                proc = subprocess.run([node_exe, str(script), str(in_json), str(out_dir), "--anonymous"], capture_output=True, text=True, check=True)
                files = [Path(x.strip()) for x in proc.stdout.splitlines() if x.strip()]
                self.assertEqual(len(files), 1)
                with zipfile.ZipFile(files[0], "r") as zf:
                    all_xml = "\n".join(zf.read(n).decode("utf-8", errors="ignore") for n in zf.namelist() if n.endswith(".xml"))
                    self.assertNotIn("Nombre Secreto Unico 99", all_xml)

    def test_phase31_v2_to_v3_migration_backup_and_storage_admin(self) -> None:
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            db_path = history_db.get_db_path(tmp)
            # Construct a realistic SQLite v2 DB manually (without v3 columns)
            conn = sqlite3.connect(str(db_path))
            try:
                for ver, desc, stmts in history_db.MIGRATIONS:
                    if ver <= 2:
                        for sql in stmts:
                            conn.execute(sql)
                        conn.execute(
                            "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                            (ver, "2026-10-01 10:00:00", desc),
                        )
                conn.execute(
                    "INSERT INTO courses(school_name, institution_id, course_name, course_norm, school_year, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    ("Colegio Santa María", 21069, "6° Básico A", "6° basico a", 2026, "2026-10-01 10:00:00"),
                )
                conn.execute(
                    "INSERT INTO snapshots(course_id, period, period_norm, cutoff, start_date, extracted_at, content_hash, is_partial, source_label, student_count, report_json, details_meta_json, sync_meta_json) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?, ?)",
                    (1, "Segundo semestre 2026", "segundo semestre 2026", "15-10-2026", "27-07-2026", "2026-10-15 10:00:00", "legacyhash", "Import v2", "{}", "{}", "{}"),
                )
                conn.commit()
            finally:
                conn.close()

            # Trigger automatic migration to v3 -> must create pre_migration ZIP backup + set hash_version=1 & cutoff_iso
            history_db.ensure_initialized(tmp)
            zips = list(history_db.get_backups_dir(tmp).glob("pre_migration_*.zip"))
            self.assertGreaterEqual(len(zips), 1)
            snaps = history_db.list_snapshots(tmp)
            self.assertEqual(len(snaps), 1)
            self.assertEqual(snaps[0]["cutoff_iso"], "2026-10-15")
            self.assertEqual(snaps[0]["hash_version"], 1)

            # Storage admin preview & execution preserves external docente files when cleaning snapshots/courses
            out_dir = Path(tmp) / "salidas"
            out_dir.mkdir()
            doc_file = out_dir / "mi_borrador_docente.docx"
            doc_file.write_bytes(b"docente")

            dry = history_db.admin_manage_storage(tmp, action="archive_year", target_year=2026, dry_run=True)
            self.assertIn("2026", dry["message"])
            history_db.admin_manage_storage(tmp, action="archive_year", target_year=2026, dry_run=False)
            summary = history_db.get_storage_summary(tmp, out_dir=str(out_dir))
            self.assertEqual(summary["years"][0]["all_archived"], 1)

            history_db.admin_manage_storage(tmp, action="delete_snapshot", target_id=str(snaps[0]["id"]), dry_run=False)
            self.assertEqual(len(history_db.list_snapshots(tmp)), 0)
            self.assertTrue(doc_file.is_file())

    def test_phase4_pedagogical_radar_matrix_patterns_and_working_days_origin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calif_p = Path(tmp) / "calif.xlsx"
            att_p = Path(tmp) / "att.xlsx"
            inas_p = Path(tmp) / "inas.xlsx"
            _make_calif_xlsx(
                calif_p,
                course="6° Básico A",
                period="Primer semestre 2027",
                cutoff="20-05-2027",
                x_tag="X1",
                rows=[
                    (1, "20111111-1", "Araya Soto Camila", 5.9, False),
                    (2, "20222222-2", "Bustos Mora Diego", 3.9, False),
                    (3, "20333333-3", "Campos Ruiz Elena", 6.0, False),
                    (4, "20444444-4", "Diaz Vega Lucas", None, False),
                ],
            )
            _make_att_students_xlsx(
                att_p,
                [
                    ("Araya Soto Camila", 80, "20111111-1"),
                    ("Bustos Mora Diego", 90, "20222222-2"),
                    ("Campos Ruiz Elena", 100, "20333333-3"),
                    ("Diaz Vega Lucas", "", "20444444-4"),
                ],
                include_run=True,
            )
            # Inasistencias workbook with Fri 14-05-2027 + Mon 17-05-2027 streak (2 abs for Camila out of 10 DT -> 80%)
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["Curso", "RUN", "Apellido paterno", "Apellido materno", "Nombres", "Fecha de inasistencia", "Motivo justificación", "Justificado por"])
            ws.append(["6° Básico A", "20111111-1", "Araya", "Soto", "Camila", "14-05-2027", "Sin justificar", ""])
            ws.append(["6° Básico A", "20111111-1", "Araya", "Soto", "Camila", "17-05-2027", "Licencia médica", "Apoderado"])
            ws.append(["6° Básico A", "20222222-2", "Bustos", "Mora", "Diego", "12-05-2027", "Sin justificar", ""])
            wb.save(inas_p)

            bundle = lirmi_exports.build_jefatura_bundle(
                course="6° Básico A",
                period="Primer semestre 2027",
                start_date="04-03-2027",
                cutoff="20-05-2027",
                calificaciones_path=str(calif_p),
                asistencia_estudiantes_path=str(att_p),
                detalle_inasistencias_path=str(inas_p),
            )
            # Verify working_days_origin persisted in bundle without altering official attendance
            self.assertEqual(bundle["details"]["attendance_summary"]["working_days_origin"], "reconstructed_from_pct_and_absences")
            by_name = {s["name"]: s for s in bundle["details"]["students_detail"]}
            self.assertEqual(by_name["Araya Soto Camila"]["working_days_origin"], "reconstructed_from_pct_and_absences")
            self.assertEqual(by_name["Araya Soto Camila"]["attendance"], 80.0)
            self.assertEqual(by_name["Diaz Vega Lucas"]["working_days_origin"], "missing")

            # Add one empty subject column across all students -> radar must report mean=None
            for sd in bundle["details"]["students_detail"]:
                sd["subjects"]["Artes"] = None
            bundle["details"]["subjects"].append("Artes")

            ing = history_db.ingest_snapshot(
                tmp,
                school_name="Colegio Santa María",
                institution_id=21069,
                school_year=2027,
                report=bundle["report"],
                details=bundle["details"],
                sync_meta=None,
                source_label="Corte Phase 4",
            )
            analytics = history_db.get_pedagogical_analytics(tmp, snapshot_id=ing["snapshot_id"])
            self.assertTrue(analytics["has_snapshot"])
            self.assertEqual(analytics["valid_overall_count"], 3)
            self.assertAlmostEqual(analytics["computed_overall_mean"], round((5.9 + 3.9 + 6.0) / 3, 2), places=2)

            radar_by_sub = {r["subject"]: r for r in analytics["subjects_radar"]}
            leng = radar_by_sub["Lenguaje"]
            self.assertEqual(leng["valid_count"], 3)
            self.assertEqual(leng["missing_count"], 1)
            self.assertEqual(leng["bands"], {"destacado": 1, "adecuado": 1, "seguimiento": 0, "insuficiente": 1, "sin_dato": 1})
            self.assertIsNone(radar_by_sub["Artes"]["mean"])

            # Needs matrix: no global score, missing attendance never marked 'ok'
            mat_by_name = {m["name"]: m for m in analytics["needs_matrix"]}
            self.assertNotIn("score", mat_by_name["Diaz Vega Lucas"])
            self.assertEqual(mat_by_name["Diaz Vega Lucas"]["dimensions"]["asistencia"]["state"], "pendiente")
            self.assertEqual(mat_by_name["Bustos Mora Diego"]["dimensions"]["academico"]["state"], "apoyo")

            # Temporal patterns: Mon/Fri absences + Fri->Mon consecutive streak detected; tardies omitted explicitly
            pats = analytics["attendance_patterns"]
            self.assertTrue(pats["has_verified_dates"])
            self.assertEqual(pats["verified_events_count"], 3)
            self.assertTrue(any("Araya" in st["student_name"] and st["days"] == 2 for st in pats["streaks"]))
            self.assertFalse(analytics["tardies_patterns"]["has_individual_dates"])

    def test_phase4_attendance_simulator_recognitions_goals_and_v3_to_v4_migration(self) -> None:
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            # First test clean SQLite v3 -> v4 migration with pre_migration ZIP backup
            db_path = history_db.get_db_path(tmp)
            conn = sqlite3.connect(str(db_path))
            try:
                for ver, desc, stmts in history_db.MIGRATIONS:
                    if ver <= 3:
                        for sql in stmts:
                            conn.execute(sql)
                        conn.execute(
                            "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                            (ver, "2027-08-01 10:00:00", desc),
                        )
                conn.execute(
                    "INSERT INTO courses(school_name, institution_id, course_name, course_norm, school_year, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    ("Colegio Santa María", 21069, "6° Básico A", "6° basico a", 2027, "2027-08-01 10:00:00"),
                )
                conn.execute(
                    "INSERT INTO students(student_key, run_hash, canonical_name, name_norm, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    ("runh:aaa", "runh:aaa", "Araya Soto Camila", "ARAYA SOTO CAMILA", "2027-08-01 10:00:00", "2027-08-01 10:00:00"),
                )
                conn.execute(
                    "INSERT INTO enrollments(course_id, student_id, n_lista, status, first_seen_at, last_seen_at) VALUES (1, 1, 1, 'active', '2027-08-01', '2027-08-01')"
                )
                conn.execute(
                    "INSERT INTO snapshots(course_id, period, period_norm, cutoff, cutoff_iso, start_date, extracted_at, content_hash, hash_version, is_latest_revision, is_partial, source_label, student_count, report_json, details_meta_json, sync_meta_json) VALUES (1, 'Primer semestre 2027', 'primer semestre 2027', '03-07-2027', '2027-07-03', '04-03-2027', '2027-07-03', 'h1', 2, 1, 0, 'S1 Final', 1, '{}', '{}', '{}')"
                )
                conn.execute(
                    "INSERT INTO snapshot_indicators(snapshot_id, student_id, student_name, grade, attendance, working_days, attended_days, subjects_json, provenance_json) VALUES (1, 1, 'Araya Soto Camila', 5.2, 80.0, 20, 16, '{}', '{\"att\":\"verified\"}')"
                )
                conn.commit()
            finally:
                conn.close()

            history_db.ensure_initialized(tmp)
            zips = list(history_db.get_backups_dir(tmp).glob("pre_migration_*.zip"))
            self.assertGreaterEqual(len(zips), 1)

            # Simulator on S1 (effective cutoff 03-07-2027) -> bounded >= 0, does NOT modify SQLite attendance
            sim_0 = history_db.simulate_attendance_projection(tmp, snapshot_id=1, target_pct=85.0, remaining_days=0)
            self.assertEqual(sim_0["cutoff"], "03-07-2027")
            self.assertEqual(sim_0["rows"][0]["sim_status"], "inalcanzable")
            self.assertEqual(sim_0["rows"][0]["days_origin"], "reconstructed_from_pct_and_absences")
            self.assertEqual(sim_0["rows"][0]["official_attendance"], 80.0)

            sim_past = history_db.simulate_attendance_projection(tmp, snapshot_id=1, target_pct=85.0, remaining_days=-5)
            self.assertEqual(sim_past["remaining_days"], 0)

            # Seed two compatible S2 cuts with ties + missing attendance student
            def _s2_cut(cutoff: str, grades_att: list[tuple[str, str, float, float | None, int | None, int | None, str, int | None]]):
                rep = {
                    "course": "6° Básico A",
                    "period": "Segundo semestre 2027",
                    "cutoff": cutoff,
                    "classGrade": 6.0,
                    "classAttendance": 90.0,
                    "positive": 2,
                    "negative": 0,
                    "students": [{"name": n, "grade": g, "attendance": a} for _, n, g, a, _, _, _, _ in grades_att],
                }
                det = {
                    "start_date": "27-07-2027",
                    "students_detail": [
                        {
                            "student_key": sk,
                            "run_hash": sk,
                            "name": n,
                            "grade": g,
                            "attendance": a,
                            "att_status_kind": att_st,
                            "working_days": wd,
                            "attended_days": ad,
                            "working_days_origin": "reconstructed_from_pct_and_absences" if wd else "missing",
                            "tardies": tar,
                            "tardies_status": "verified" if tar is not None else "source_missing",
                            "subjects": {"Lenguaje": g},
                        }
                        for sk, n, g, a, wd, ad, att_st, tar in grades_att
                    ],
                }
                return history_db.ingest_snapshot(
                    tmp, school_name="Colegio Santa María", institution_id=21069, school_year=2027,
                    report=rep, details=det, sync_meta=None, source_label=f"Corte {cutoff}"
                )["snapshot_id"]

            sid_s2_a = _s2_cut("15-08-2027", [
                ("runh:aaa", "Araya Soto Camila", 5.0, 82.0, 20, 16, "verified", 2),
                ("runh:bbb", "Bustos Mora Diego", 5.1, 100.0, 20, 20, "verified", 0),
                ("runh:ccc", "Campos Ruiz Elena", 6.0, 100.0, 20, 20, "verified", 0),
                ("runh:ddd", "Diaz Vega Lucas", 5.5, None, None, None, "source_missing", None),
            ])
            sid_s2_b = _s2_cut("15-10-2027", [
                ("runh:aaa", "Araya Soto Camila", 5.6, 88.0, 50, 44, "verified", 2),
                ("runh:bbb", "Bustos Mora Diego", 5.7, 100.0, 50, 50, "verified", 0),
                ("runh:ccc", "Campos Ruiz Elena", 6.2, 99.0, 50, 49, "verified", 0),
                ("runh:ddd", "Diaz Vega Lucas", 5.5, None, None, None, "source_missing", None),
            ])

            # Simulator with 5 remaining days -> Camila needs ceil(0.85*55 - 44)=3 -> achievable; Diego needs 0 -> asegurada; Lucas -> sin_base
            sim_b = history_db.simulate_attendance_projection(tmp, snapshot_id=sid_s2_b, target_pct=85.0, remaining_days=5)
            by_sim = {r["name"]: r for r in sim_b["rows"]}
            self.assertEqual(by_sim["Araya Soto Camila"]["needed_days"], 3)
            self.assertEqual(by_sim["Araya Soto Camila"]["sim_status"], "alcanzable")
            self.assertEqual(by_sim["Bustos Mora Diego"]["needed_days"], 0)
            self.assertEqual(by_sim["Bustos Mora Diego"]["sim_status"], "asegurada")
            self.assertEqual(by_sim["Diaz Vega Lucas"]["sim_status"], "sin_base")

            # Recognitions with incompatible baseline (S1 snap=1 vs S2 sid_s2_b) MUST block progreso/superacion!
            rec_incomp = history_db.suggest_recognitions(tmp, snapshot_id=sid_s2_b, baseline_snapshot_id=1)
            self.assertTrue(rec_incomp["progress_blocked"])
            self.assertFalse(any(it["category"] in ("progreso", "superacion") for it in rec_incomp["items"]))

            # Compatible baseline (sid_s2_a -> sid_s2_b): Camila & Diego both tied at +0.6 grade_delta -> BOTH included in progreso!
            rec_comp = history_db.suggest_recognitions(tmp, snapshot_id=sid_s2_b, baseline_snapshot_id=sid_s2_a)
            self.assertFalse(rec_comp["progress_blocked"])
            prog_names = {it["student_name"] for it in rec_comp["items"] if it["category"] == "progreso"}
            self.assertEqual(prog_names, {"Araya Soto Camila", "Bustos Mora Diego"})
            punt_names = {it["student_name"] for it in rec_comp["items"] if it["category"] == "puntualidad"}
            self.assertEqual(punt_names, {"Bustos Mora Diego", "Campos Ruiz Elena"})

            # Manual selection & confirm/dismiss
            manual = history_db.save_student_recognition(
                tmp, student_key="runh:ddd", student_name="Diaz Vega Lucas", course_name="6° Básico A",
                snapshot_id=sid_s2_b, basis_summary="Compañerismo destacado en trabajo grupal.",
            )
            self.assertEqual(manual["status"], "confirmed")

            # Collective goal with next_review_date appears in Mi Jefatura Hoy agenda
            today = datetime.date.today()
            due_soon = (today + datetime.timedelta(days=2)).strftime("%d-%m-%Y")
            gl = history_db.save_course_goal(
                tmp, title="Campaña asistencia puntual", course_name="6° Básico A",
                category="meta_colectiva", next_review_date=due_soon,
            )
            hoy = history_db.get_mi_jefatura_hoy(tmp, course_name="6° Básico A")
            self.assertTrue(any(it["item_type"] == "goal" and it["id"] == gl["id"] for it in hoy["agenda_upcoming"]))
            history_db.update_course_goal(tmp, gl["id"], status="achieved", review_note="Meta lograda en reunión.")

            # Idempotent repeat of ensure_initialized + v4 backup & restore
            history_db.ensure_initialized(tmp)
            history_db.ensure_initialized(tmp)
            bak = history_db.create_backup(tmp, reason="manual_v4_test")
            res_res = history_db.restore_backup(tmp, bak["path"])
            self.assertGreaterEqual(res_res["snapshots_count"], 3)
            self.assertTrue(any(g["status"] == "achieved" for g in history_db.list_course_goals(tmp, course_name="6° Básico A")))

        # Also test direct v2 -> v4 migration
        with tempfile.TemporaryDirectory() as tmp2:
            db2 = history_db.get_db_path(tmp2)
            c2 = sqlite3.connect(str(db2))
            try:
                for ver, desc, stmts in history_db.MIGRATIONS:
                    if ver <= 2:
                        for sql in stmts:
                            c2.execute(sql)
                        c2.execute(
                            "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                            (ver, "2027-05-01 10:00:00", desc),
                        )
                c2.commit()
            finally:
                c2.close()
            history_db.ensure_initialized(tmp2)
            c2 = sqlite3.connect(str(db2))
            try:
                ver_row = c2.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
                self.assertEqual(ver_row[0], history_db.SCHEMA_VERSION)
                tbls = {r[0] for r in c2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                self.assertIn("student_recognitions", tbls)
                self.assertIn("course_goals", tbls)
            finally:
                c2.close()

    def test_traspaso_docx_generation_strict_non_invention_and_sections(self) -> None:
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
                app_server.save_school_config(
                    school_year=2027,
                    s1_start="04-03-2027",
                    s1_end="03-07-2027",
                    s2_start="27-07-2027",
                    s2_end="18-12-2027",
                )

                out_dir = Path(tmp) / "salidas"
                rep = {
                    "course": "6° Básico A",
                    "period": "Año completo 2027",
                    "cutoff": "18-12-2027",
                    "classGrade": 5.7,
                    "classAttendance": 89.0,
                    "positive": 12,
                    "negative": 4,
                    "students": [
                        {"name": "Araya Soto Camila", "grade": 6.7, "attendance": 99.0},
                        {"name": "Bustos Mora Diego", "grade": 5.0, "attendance": 88.0},
                        {"name": "Campos Ruiz Elena", "grade": 6.5, "attendance": 98.0},
                        {"name": "Diaz Vega Lucas", "grade": 4.0, "attendance": 82.0},
                    ],
                }
                det = {
                    "start_date": "04-03-2027",
                    "cutoff": "18-12-2027",
                    "teacher_name": "Docente Prueba Demo",
                    "withdrawn_count": 1,
                    "withdrawn_names": ["Retirado Demo Uno"],
                    "subjects": ["Lenguaje y Comunicación", "Matemática", "(**)Religión (Católica)"],
                    "attendance_summary": {
                        "pct_official": 89.0,
                        "pct_with_medical": 92.5,
                        "pct_with_justified": 93.6,
                        "total_attended_days": 340,
                        "total_student_days": 382,
                        "total_medical_leaves": 14,
                        "total_justified": 18,
                        "total_unjustified": 24,
                        "total_absences": 42,
                    },
                    "students_detail": [
                        {
                            "n_lista": 1,
                            "student_key": "runh:aaa",
                            "name": "Araya Soto Camila",
                            "grade": 6.7,
                            "attendance": 99.0,
                            "att_status_kind": "verified",
                            "subjects": {"Lenguaje y Comunicación": 6.8, "Matemática": 6.6, "(**)Religión (Católica)": "MB"},
                        },
                        {
                            "n_lista": 2,
                            "student_key": "runh:bbb",
                            "name": "Bustos Mora Diego",
                            "grade": 5.0,
                            "attendance": 88.0,
                            "att_status_kind": "verified",
                            "subjects": {"Lenguaje y Comunicación": 5.0, "Matemática": 4.9, "(**)Religión (Católica)": "B"},
                        },
                        {
                            "n_lista": 3,
                            "student_key": "runh:ccc",
                            "name": "Campos Ruiz Elena",
                            "grade": 6.5,
                            "attendance": 98.0,
                            "att_status_kind": "verified",
                            "subjects": {"Lenguaje y Comunicación": 6.4, "Matemática": 6.6, "(**)Religión (Católica)": "MB"},
                        },
                        {
                            "n_lista": 4,
                            "student_key": "runh:ddd",
                            "name": "Diaz Vega Lucas",
                            "grade": 4.0,
                            "attendance": 82.0,
                            "att_status_kind": "verified",
                            "subjects": {"Lenguaje y Comunicación": 3.9, "Matemática": 4.1, "(**)Religión (Católica)": "S"},
                        },
                    ],
                }
                app_server._save_state(rep, is_demo=False, source_label="Lirmi CDP demo", details=det)
                app_server._ingest_current_to_history(report=rep, details=det, sync_meta=None, source_label="Lirmi CDP demo")
                app_server.save_course_goal(title="Meta lectura 2027", course_name="6° Básico A", target_description="Aumentar comprensión")

                res = app_server.generate_traspaso_docx(out_dir=str(out_dir)).structuredContent
                tr_res = res["traspaso_result"]
                out_docx = Path(tr_res["output_path"])
                self.assertTrue(out_docx.is_file())
                self.assertTrue(any(f["filename"] == out_docx.name and "Word" in f["audience"] for f in res["existing_files"]))

                d = docx.Document(str(out_docx))
                self.assertIn("6° BÁSICO A (2027)", d.paragraphs[0].text)
                self.assertIn("Docente Prueba Demo", d.paragraphs[1].text)
                # Section I: Final=4, withdrawn preserved, Initial/Incorp strictly blank
                t0 = d.tables[0]
                self.assertEqual(t0.rows[1].cells[3].text.strip(), "4")
                self.assertEqual(t0.rows[1].cells[1].text.strip(), "")
                self.assertEqual(t0.rows[3].cells[0].text.strip(), "")
                self.assertIn("Retirado Demo Uno", t0.rows[3].cells[2].text)
                # Sections II..V & IX..XV strictly blank
                self.assertEqual(d.tables[1].rows[2].cells[0].text.strip(), "")
                self.assertEqual(d.tables[3].rows[1].cells[0].text.strip(), "")
                self.assertEqual(d.tables[8].rows[2].cells[0].text.strip(), "")
                # Section VIII: tied top & constant attendance present
                dest_names = [r.cells[0].text.strip() for r in d.tables[7].rows[2:] if r.cells[0].text.strip()]
                self.assertIn("Araya Soto Camila", dest_names)
                self.assertIn("Campos Ruiz Elena", dest_names)
                # Section X: Lenguaje (2 adec >=5.3, 1 elem 4.2-5.2, 1 insuf <4.2) + Religion concepts + Promedio Final
                t9 = d.tables[9]
                self.assertEqual(t9.rows[2].cells[1].text.strip(), "2 (50,0%)")
                self.assertEqual(t9.rows[2].cells[2].text.strip(), "1 (25,0%)")
                self.assertEqual(t9.rows[2].cells[3].text.strip(), "1 (25,0%)")
                self.assertEqual(t9.rows[2].cells[4].text.strip(), "")
                self.assertIn("MB=2", t9.rows[11].cells[5].text)
                self.assertEqual(t9.rows[13].cells[5].text.strip(), "5,7")
            finally:
                app_server.DATA_DIR = old_data
                app_server.STATE_FILE = old_state
                app_server.DETAILS_FILE = old_det
                app_server.SETTINGS_FILE = old_set


if __name__ == "__main__":
    unittest.main()
