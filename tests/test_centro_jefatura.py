"""Unit and smoke tests for Centro Jefatura (no real student data)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import local_web_server  # noqa: E402
import app_server  # noqa: E402
import lirmi_exports  # noqa: E402
import updater  # noqa: E402
import version  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
