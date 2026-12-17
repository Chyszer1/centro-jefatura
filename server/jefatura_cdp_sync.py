"""Fast read-only Lirmi CDP downloader & Chrome launcher for Centro Jefatura."""

from __future__ import annotations

import asyncio
import concurrent.futures
from datetime import datetime
import itertools
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

import requests
import websockets

import lirmi_exports

CDP_PORT = 9334
SHARED_CDP_PORT = 9333
LEGACY_CDP_PORT = 9222

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def _cdp_is_up(cdp_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{cdp_url}/json/version", timeout=1.2) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return isinstance(data, dict) and bool(data.get("Browser") or data.get("webSocketDebuggerUrl"))
    except Exception:
        return False


def _cdp_has_lirmi_tab(cdp_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{cdp_url}/json/list", timeout=1.2) as resp:
            pages = json.loads(resp.read().decode("utf-8"))
            return any("lirmi.com" in (p.get("url") or "") for p in pages if p.get("type") == "page")
    except Exception:
        return False


def _read_devtools_port(profile_dir: Path) -> int | None:
    port_file = profile_dir / "DevToolsActivePort"
    try:
        first = port_file.read_text(encoding="utf-8").splitlines()[0].strip()
        p = int(first)
        return p if 1 <= p <= 65535 else None
    except Exception:
        return None


def _resolve_cdp_url(data_dir: str | None = None, preferred_url: str | None = None) -> str | None:
    """Find an active Chrome/Edge CDP endpoint (Jefatura 9334 or shared Centro Lirmi 9333)."""
    ports: list[int] = []
    if data_dir:
        p_local = _read_devtools_port(Path(data_dir) / "chrome_lirmi_profile")
        if p_local:
            ports.append(p_local)
    shared_profile = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "fernando-education" / "chrome_lirmi_profile"
    p_shared = _read_devtools_port(shared_profile)
    for p in (p_shared, CDP_PORT, SHARED_CDP_PORT, LEGACY_CDP_PORT):
        if p and p not in ports:
            ports.append(p)

    candidates: list[str] = []
    if preferred_url and preferred_url not in candidates:
        candidates.append(preferred_url)
    for p in ports:
        for host in ("127.0.0.1", "[::1]"):
            u = f"http://{host}:{p}"
            if u not in candidates:
                candidates.append(u)

    up_urls = [u for u in candidates if _cdp_is_up(u)]
    if not up_urls:
        return None
    for u in up_urls:
        if _cdp_has_lirmi_tab(u):
            return u
    return up_urls[0]


def _find_browser_exe() -> str | None:
    for p in CHROME_CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def launch_lirmi_browser(data_dir: str, cdp_url: str | None = None) -> dict[str, Any]:
    """Launch a dedicated persistent Chrome/Edge window on port 9334 pointed at reflexion.lirmi.com."""
    existing = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
    if existing:
        return {
            "status": "ALREADY_RUNNING",
            "cdp_url": existing,
            "message": "Chrome Lirmi ya está abierto. Si aún no ingresas, inicia sesión ahí y luego presiona 'Sincronizar rápido'.",
        }

    exe = _find_browser_exe()
    if not exe:
        return {
            "status": "NO_BROWSER",
            "message": "No se encontró Google Chrome ni Microsoft Edge en las rutas estándar de Windows.",
        }

    profile_dir = os.path.join(data_dir, "chrome_lirmi_profile")
    os.makedirs(profile_dir, exist_ok=True)

    creationflags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [
            exe,
            f"--remote-debugging-port={CDP_PORT}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "https://reflexion.lirmi.com/",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
    )

    for _ in range(28):
        time.sleep(0.25)
        resolved = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
        if resolved:
            return {
                "status": "LAUNCHED",
                "cdp_url": resolved,
                "message": "Se abrió Chrome Lirmi. Inicia sesión manualmente (si te la pide) y luego presiona 'Sincronizar rápido'.",
            }

    return {
        "status": "TIMEOUT",
        "message": "Se lanzó Chrome Lirmi, pero el puerto local tardó en responder. Espera unos segundos e intenta sincronizar.",
    }


def _to_iso_date(date_str: str, fallback: str) -> str:
    raw = (date_str or "").strip()
    if not raw:
        return fallback
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if m:
        return raw
    m = re.match(r"^(\d{2})[-/](\d{2})[-/](\d{4})$", raw)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return fallback


def _resolve_course_id(course_name: str, cursos_detected: list[dict[str, Any]]) -> tuple[str, int]:
    target = lirmi_exports.norm_text(course_name)
    for c in cursos_detected:
        if lirmi_exports._course_matches(c.get("name", ""), course_name):
            return c["name"], int(c["id"])
    for c in lirmi_exports.SANTA_MARIA_2026_COURSES:
        if lirmi_exports._course_matches(c["name"], course_name) or lirmi_exports._course_matches(c["short"], course_name):
            return c["name"], int(c["grupo_id"])
    if "6" in target:
        return "6° Básico A", 250892
    return (course_name or "6° Básico A", 250892)


async def _cdp_inspect_and_cookies(cdp_url: str, curso_id: int) -> dict[str, Any]:
    with urllib.request.urlopen(f"{cdp_url}/json/list", timeout=4) as resp:
        pages = json.loads(resp.read().decode("utf-8"))

    page = next((p for p in pages if p.get("type") == "page" and "reflexion.lirmi.com" in p.get("url", "")), None)
    if page is None:
        page = next((p for p in pages if p.get("type") == "page" and "lirmi.com" in p.get("url", "")), None)
    if page is None:
        page = next((p for p in pages if p.get("type") == "page"), None)
    if page is None:
        return {"status": "NO_PAGE", "message": "No hay pestañas abiertas en Chrome Lirmi."}

    async with websockets.connect(page["webSocketDebuggerUrl"], max_size=20_000_000) as sock:
        ids = itertools.count(1)

        async def call(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
            i = next(ids)
            await sock.send(json.dumps({"id": i, "method": method, "params": params or {}}))
            while True:
                msg = json.loads(await sock.recv())
                if msg.get("id") == i:
                    return msg

        await call("Page.enable")
        await call("Runtime.enable")
        await call("Network.enable")

        async def eval_js(expr: str) -> Any:
            res = await call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
            return res.get("result", {}).get("result", {}).get("value")

        async def ensure_origin_cookie(url_check: str, domain_frag: str, cookies_cur: list[dict[str, Any]]) -> list[dict[str, Any]]:
            if any(domain_frag in (c.get("domain") or "") for c in cookies_cur):
                return cookies_cur
            await call("Page.navigate", {"url": url_check})
            for _ in range(18):
                await asyncio.sleep(0.3)
                u = await eval_js("window.location.href") or ""
                r = await eval_js("document.readyState")
                if "login.lirmi.com" in u:
                    raise PermissionError("AUTH_REQUIRED")
                if domain_frag in u and r == "complete":
                    await asyncio.sleep(0.4)
                    break
            resp = await call("Network.getAllCookies")
            return resp.get("result", {}).get("cookies", [])

        cur_url = await eval_js("window.location.href") or ""
        if "login.lirmi.com" in cur_url:
            return {
                "status": "AUTH_REQUIRED",
                "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a presionar 'Sincronizar rápido'.",
            }

        target_url = f"https://reflexion.lirmi.com/calificaciones/cursos?curso_id={curso_id}"
        if "reflexion.lirmi.com" not in cur_url:
            await call("Page.navigate", {"url": target_url})
            for _ in range(28):
                await asyncio.sleep(0.35)
                cur_url = await eval_js("window.location.href") or ""
                ready = await eval_js("document.readyState")
                if "login.lirmi.com" in cur_url:
                    return {
                        "status": "AUTH_REQUIRED",
                        "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a presionar 'Sincronizar rápido'.",
                    }
                if "reflexion.lirmi.com" in cur_url and ready == "complete":
                    await asyncio.sleep(0.6)
                    break

        inspect_expr = """
        (() => {
          const href = window.location.href || '';
          const html = document.documentElement?.innerHTML || '';
          let institucionId = null;
          const mInst = html.match(/institucion_id[=:"']+(\\d{3,8})/);
          if (mInst) institucionId = Number(mInst[1]);
          if (!institucionId) {
            const img = document.querySelector('img[src*="instituciones"], img[src*="colegio"]');
            const m2 = img?.getAttribute('src')?.match(/(\\d{4,6})/);
            if (m2) institucionId = Number(m2[1]);
          }
          const cursos = [];
          document.querySelectorAll('select option').forEach(opt => {
            const val = Number(opt.value);
            const txt = (opt.textContent || '').trim();
            if (Number.isInteger(val) && val > 1000 && /(básico|medio|transición|kinder)/i.test(txt)) {
              cursos.push({ id: val, name: txt });
            }
          });
          return { url: href, institucionId, cursos };
        })()
        """
        meta = await eval_js(inspect_expr) or {}
        if "login.lirmi.com" in (meta.get("url") or ""):
            return {
                "status": "AUTH_REQUIRED",
                "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a presionar 'Sincronizar rápido'.",
            }

        cookies_resp = await call("Network.getAllCookies")
        cookies = cookies_resp.get("result", {}).get("cookies", [])
        try:
            cookies = await ensure_origin_cookie("https://libro.lirmi.com/", "libro.lirmi.com", cookies)
            cookies = await ensure_origin_cookie("https://asistencia.lirmi.com/", "asistencia.lirmi.com", cookies)
        except PermissionError:
            return {
                "status": "AUTH_REQUIRED",
                "message": "Inicia sesión manualmente en Chrome Lirmi y vuelve a intentar.",
            }

        return {
            "status": "READY",
            "institucion_id": int(meta.get("institucionId") or 21069),
            "cursos_detected": meta.get("cursos") or [],
            "cookies": cookies,
        }


def sync_jefatura_fast_cdp(
    data_dir: str,
    course: str = "6° Básico A",
    period: str = "Segundo semestre 2026",
    start_date: str = "",
    cutoff: str = "",
    cdp_url: str | None = None,
) -> dict[str, Any]:
    """Download all official Jefatura Excel reports in parallel via authenticated CDP cookies."""
    t0 = time.perf_counter()
    active_cdp = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
    if not active_cdp:
        return {
            "status": "NO_CDP",
            "message": "Chrome Lirmi no está abierto. Presiona 'Abrir Chrome Lirmi', inicia sesión y vuelve a sincronizar.",
        }

    resolved_course, grupo_id = _resolve_course_id(course, [])
    info = asyncio.run(_cdp_inspect_and_cookies(active_cdp, grupo_id))
    if info.get("status") != "READY":
        return info

    if info.get("cursos_detected"):
        resolved_course, grupo_id = _resolve_course_id(course, info["cursos_detected"])

    inst_id = int(info.get("institucion_id") or 21069)
    p_low = lirmi_exports.norm_text(period)
    if any(k in p_low for k in ("anual", "completo", "todos")):
        periodo_id: int | None = None
    elif "primer" in p_low:
        periodo_id = 1
    else:
        periodo_id = 2

    today_dmY = datetime.now().strftime("%d-%m-%Y")
    today_iso = datetime.now().strftime("%Y-%m-%d")
    resolved_cutoff_dmY = cutoff.strip() or (f"03-07-{today_iso[:4]}" if periodo_id == 1 else today_dmY)
    end_iso = _to_iso_date(resolved_cutoff_dmY, today_iso)
    year = end_iso[:4]
    default_start_iso = f"{year}-07-27" if periodo_id == 2 else f"{year}-03-04"
    start_iso = _to_iso_date(start_date, default_start_iso)

    session = requests.Session()
    for ck in info["cookies"]:
        dom = ck.get("domain", "")
        if "lirmi.com" in dom:
            session.cookies.set(ck["name"], ck["value"], domain=dom, path=ck.get("path", "/"))

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome Safari/537.36",
        "Referer": "https://reflexion.lirmi.com/",
    }

    sync_dir = os.path.join(data_dir, "cdp_latest_exports")
    os.makedirs(sync_dir, exist_ok=True)
    for old_f in Path(sync_dir).glob("*.xlsx"):
        old_f.unlink(missing_ok=True)

    calif_url = f"https://libro.lirmi.com/docs/excel-reportes-calificaciones-cursos/view?curso_id={grupo_id}"
    if periodo_id is not None:
        calif_url += f"&periodo_id={periodo_id}"

    targets = [
        ("calificaciones", "calificaciones.xlsx", calif_url),
        (
            "asistencia_cursos",
            "asistencia_cursos.xlsx",
            f"https://reflexion.lirmi.com/impresion/panel-asistencia/excel/cursos?fecha_inicio={start_iso}&fecha_termino={end_iso}&curso_aula_id={grupo_id}&profesor_jefe_id=&tipo_asistencia=&tipo_ensenanza_id=&orden=porcentaje&tipo_orden=desc",
        ),
        (
            "asistencia_estudiantes",
            "asistencia_estudiantes.xlsx",
            f"https://reflexion.lirmi.com/impresion/panel-asistencia/excel/estudiantes?fecha_inicio={start_iso}&fecha_termino={end_iso}&curso_aula_id={grupo_id}&profesor_jefe_id=&tipo_asistencia=&tipo_ensenanza_id=&orden=porcentaje&tipo_orden=desc",
        ),
        (
            "detalle_inasistencias",
            "detalle_inasistencias.xlsx",
            f"https://asistencia.lirmi.com/impresion/justificacion-inasistencias?fecha_inicio={start_iso}&fecha_termino={end_iso}&cursos_ids[]={grupo_id}",
        ),
        (
            "registros_cursos",
            "registros_cursos.xlsx",
            f"https://reflexion.lirmi.com/impresion/registros-anotaciones/excel/cursos?institucion_id={inst_id}&fecha_inicio={start_iso}&fecha_termino={end_iso}",
        ),
        (
            "atrasos_cursos",
            "atrasos_cursos.xlsx",
            f"https://reflexion.lirmi.com/impresion/registros-atrasos-excel/cursos?institucion_id={inst_id}&fecha_inicio={start_iso}&fecha_termino={end_iso}",
        ),
        (
            "atrasos_estudiantes",
            "atrasos_estudiantes.xlsx",
            f"https://reflexion.lirmi.com/impresion/registros-atrasos-excel/estudiantes?institucion_id={inst_id}&fecha_inicio={start_iso}&fecha_termino={end_iso}&curso_aula_id={grupo_id}",
        ),
        (
            "riesgo_repitencia",
            "riesgo_repitencia.xlsx",
            f"https://reflexion.lirmi.com/impresion/docs/alerta-temprana-repitencia/download/excel?institucion_id={inst_id}&cursos_aulas_ids={grupo_id}&niveles_ids=1%2C2&reglas_ids=regla_desempeno.1%2Cregla_desempeno.2%2Cregla_desempeno.3%2Cregla_asistencia.1",
        ),
    ]

    def download_one(item: tuple[str, str, str]) -> tuple[str, str, str | None]:
        key, fname, url = item
        try:
            r = session.get(url, headers=headers, timeout=60, allow_redirects=True)
        except Exception as exc:
            return (key, "ERR", str(exc))
        if "login.lirmi.com" in r.url or b"<html" in r.content[:250].lower():
            return (key, "AUTH_REQUIRED", None)
        if r.status_code != 200 or len(r.content) < 500:
            return (key, "SKIP", f"HTTP {r.status_code} ({len(r.content)} bytes)")
        out_path = os.path.join(sync_dir, fname)
        with open(out_path, "wb") as f:
            f.write(r.content)
        return (key, "OK", out_path)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(download_one, targets))

    downloaded: dict[str, str | None] = {k: (p if st == "OK" else None) for k, st, p in results}
    auth_errors = [k for k, st, _ in results if st == "AUTH_REQUIRED"]
    if auth_errors and not any(downloaded.values()):
        return {
            "status": "AUTH_REQUIRED",
            "message": "La sesión de Lirmi expiró. Inicia sesión manualmente en Chrome Lirmi y vuelve a sincronizar.",
        }

    if not downloaded.get("calificaciones") and not downloaded.get("asistencia_estudiantes"):
        return {
            "status": "NO_DATA",
            "message": f"No se pudieron descargar los reportes de Lirmi para {resolved_course}. Verifica que la sesión esté activa.",
        }

    bundle = lirmi_exports.build_jefatura_bundle(
        course=resolved_course,
        period=period,
        start_date=f"{start_iso[8:10]}-{start_iso[5:7]}-{start_iso[0:4]}",
        cutoff=resolved_cutoff_dmY,
        calificaciones_path=downloaded.get("calificaciones"),
        asistencia_cursos_path=downloaded.get("asistencia_cursos"),
        asistencia_estudiantes_path=downloaded.get("asistencia_estudiantes"),
        detalle_inasistencias_path=downloaded.get("detalle_inasistencias"),
        registros_cursos_path=downloaded.get("registros_cursos"),
        atrasos_cursos_path=downloaded.get("atrasos_cursos"),
        atrasos_estudiantes_path=downloaded.get("atrasos_estudiantes"),
        riesgo_repitencia_path=downloaded.get("riesgo_repitencia"),
    )

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "status": "OK",
        "elapsed_s": elapsed,
        "course": resolved_course,
        "grupo_id": grupo_id,
        "institucion_id": inst_id,
        "start_iso": start_iso,
        "end_iso": end_iso,
        "report": bundle["report"],
        "details": bundle["details"],
        "sources_detected": {
            "folder": sync_dir,
            "files_scanned": sum(1 for v in downloaded.values() if v),
            "grades_file": os.path.basename(downloaded["calificaciones"]) if downloaded.get("calificaciones") else None,
            "attendance_file": os.path.basename(downloaded["asistencia_estudiantes"] or downloaded["asistencia_cursos"]) if (downloaded.get("asistencia_estudiantes") or downloaded.get("asistencia_cursos")) else None,
            "absences_file": os.path.basename(downloaded["detalle_inasistencias"]) if downloaded.get("detalle_inasistencias") else None,
            "annotations_file": os.path.basename(downloaded["registros_cursos"]) if downloaded.get("registros_cursos") else None,
            "tardies_file": os.path.basename(downloaded["atrasos_estudiantes"] or downloaded["atrasos_cursos"]) if (downloaded.get("atrasos_estudiantes") or downloaded.get("atrasos_cursos")) else None,
            "risk_file": os.path.basename(downloaded["riesgo_repitencia"]) if downloaded.get("riesgo_repitencia") else None,
        },
        "warnings": bundle["warnings"],
    }
