"""GitHub Releases self-updater with SHA-256 verification, data backup, and rollback."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import app_paths
import version

SEMVER_RE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
ALLOWED_UPDATE_HOSTS = (
    "github.com",
    "api.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
)


def parse_semver(raw: str) -> tuple[int, int, int]:
    m = SEMVER_RE.search(str(raw or ""))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _resolve_repo(data_dir: Path | str) -> str:
    settings_path = Path(data_dir) / "settings.json"
    if settings_path.is_file():
        try:
            data = json.loads(settings_path.read_text(encoding="utf-8"))
            custom = str(data.get("updates_repo") or "").strip()
            if custom and "/" in custom:
                return custom
        except Exception:
            pass
    return version.get_github_repo()


def _is_approved_url(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if os.environ.get("CENTRO_JEFATURA_UPDATE_MANIFEST_URL"):
        return parsed.scheme in ("http", "https", "file")
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in ALLOWED_UPDATE_HOSTS)


def _fetch_bytes(url: str, timeout: int = 30) -> bytes:
    if not _is_approved_url(url):
        raise ValueError(f"URL de actualización no autorizada: {url}")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"CentroJefatura/{version.APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _parse_sha256_text(text: str, asset_name: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        m = re.match(r"^([a-fA-F0-9]{64})(?:\s+\*?(.+))?$", clean)
        if m:
            digest = m.group(1).lower()
            fname = (m.group(2) or "").strip()
            if not fname or fname == asset_name or fname.endswith("/" + asset_name):
                return digest
    return ""


def _latest_rollback_backup(data_dir: Path | str) -> dict[str, Any] | None:
    backups_dir = app_paths.get_backups_dir(data_dir)
    candidates = sorted(
        [p for p in backups_dir.glob("app-prev-*") if p.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for cand in candidates:
        meta_file = cand / "rollback_meta.json"
        if meta_file.is_file():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8-sig"))
                return {"path": str(cand), "version": meta.get("version", cand.name.replace("app-prev-", ""))}
            except Exception:
                pass
        return {"path": str(cand), "version": cand.name.replace("app-prev-", "")}
    return None


def get_last_update_status(data_dir: Path | str) -> dict[str, Any] | None:
    status_file = app_paths.get_backups_dir(data_dir) / "last_update_status.json"
    if not status_file.is_file():
        return None
    try:
        return json.loads(status_file.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def can_self_update() -> bool:
    return bool(getattr(sys, "frozen", False)) or os.environ.get("CENTRO_JEFATURA_ALLOW_DEV_UPDATE") == "1"


def check_updates(data_dir: Path | str) -> dict[str, Any]:
    repo = _resolve_repo(data_dir)
    manifest_override = os.environ.get("CENTRO_JEFATURA_UPDATE_MANIFEST_URL")
    api_url = manifest_override or f"https://api.github.com/repos/{repo}/releases/latest"

    rollback = _latest_rollback_backup(data_dir)
    last_status = get_last_update_status(data_dir)

    try:
        raw = _fetch_bytes(api_url, timeout=15)
        rel = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {
                "ok": True,
                "repo": repo,
                "current_version": version.APP_VERSION,
                "latest_version": version.APP_VERSION,
                "update_available": False,
                "self_update_supported": can_self_update(),
                "has_rollback": bool(rollback),
                "rollback_version": rollback["version"] if rollback else "",
                "last_update_status": last_status,
                "html_url": f"https://github.com/{repo}/releases",
                "message": "Aún no hay versiones publicadas en GitHub Releases.",
            }
        raise ValueError(f"GitHub respondió HTTP {exc.code} al consultar actualizaciones.") from exc
    except Exception as exc:
        raise ValueError(f"No se pudo consultar actualizaciones: {exc}") from exc

    tag = str(rel.get("tag_name") or "").strip()
    latest_ver = tag.lstrip("v") or version.APP_VERSION
    assets = rel.get("assets") or []

    zip_asset = None
    exe_asset = None
    sha_sums_asset = None
    sha_for_zip_asset = None
    for a in assets:
        name = str(a.get("name") or "")
        low = name.lower()
        if low.endswith(".zip") and ("app" in low or "centro-jefatura" in low or not zip_asset):
            zip_asset = a
        elif low.endswith(".exe") and ("setup" in low or "instalador" in low or not exe_asset):
            exe_asset = a
        elif low == "sha256sums.txt":
            sha_sums_asset = a
        elif low.endswith(".zip.sha256"):
            sha_for_zip_asset = a

    chosen = zip_asset or exe_asset
    sha_asset = sha_for_zip_asset or sha_sums_asset
    sha256 = ""
    if chosen:
        digest_raw = str(chosen.get("digest") or "")
        if digest_raw.startswith("sha256:"):
            sha256 = digest_raw.split(":", 1)[1].strip().lower()
        elif re.fullmatch(r"[a-fA-F0-9]{64}", str(chosen.get("sha256") or "")):
            sha256 = str(chosen["sha256"]).lower()
        if not sha256 and sha_asset and sha_asset.get("browser_download_url"):
            try:
                sha_txt = _fetch_bytes(str(sha_asset["browser_download_url"]), timeout=15).decode("utf-8", "replace")
                sha256 = _parse_sha256_text(sha_txt, str(chosen.get("name") or ""))
            except Exception:
                sha256 = ""

    available = parse_semver(latest_ver) > parse_semver(version.APP_VERSION)
    return {
        "ok": True,
        "repo": repo,
        "current_version": version.APP_VERSION,
        "latest_version": latest_ver,
        "tag_name": tag,
        "update_available": available,
        "release_notes": str(rel.get("body") or "")[:1200],
        "published_at": str(rel.get("published_at") or ""),
        "html_url": str(rel.get("html_url") or f"https://github.com/{repo}/releases"),
        "asset_name": str(chosen.get("name") or "") if chosen else "",
        "asset_url": str(chosen.get("browser_download_url") or "") if chosen else "",
        "exe_url": str(exe_asset.get("browser_download_url") or "") if exe_asset else "",
        "sha256": sha256,
        "self_update_supported": can_self_update() and bool(zip_asset),
        "has_rollback": bool(rollback),
        "rollback_version": rollback["version"] if rollback else "",
        "last_update_status": last_status,
        "message": (
            f"Nueva versión disponible: {latest_ver}"
            if available
            else f"Ya tienes la última versión ({version.APP_VERSION})."
        ),
    }


def backup_data_dir(data_dir: Path | str, label: str) -> Path:
    src = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(src)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backups_dir / f"data-{label}-{stamp}"
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in ("backups", "chrome_lirmi_profile", "cdp_latest_exports"):
            continue
        if item.is_file():
            shutil.copy2(item, dest / item.name)
    existing = sorted([p for p in backups_dir.glob("data-*") if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)
    for old in existing[5:]:
        shutil.rmtree(old, ignore_errors=True)
    return dest


def verify_sha256(file_path: Path, expected_sha256: str) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    actual = h.hexdigest().lower()
    if expected_sha256 and actual != expected_sha256.lower():
        raise ValueError(f"Fallo de integridad SHA-256: esperado {expected_sha256}, recibido {actual}.")
    return actual


def _validate_zip_package(zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        if not names:
            raise ValueError("El paquete de actualización está vacío.")
        for n in names:
            norm = n.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/"):
                raise ValueError(f"Entrada insegura en paquete de actualización: {n}")
        has_entry = any(
            n.lower().endswith(("centrojefatura.exe", "launcher.py", "server/local_web_server.py"))
            for n in names
        )
        if not has_entry:
            raise ValueError("El paquete ZIP no contiene un ejecutable o servidor válido de Centro Jefatura.")


def _format_ps_arg_line(launch_args: list[str]) -> str:
    """Format process arguments as a single properly quoted Windows command-line string for Start-Process."""
    return subprocess.list2cmdline([str(a) for a in launch_args])


def _spawn_swap_script(
    script_path: Path,
    app_dir: Path,
    staging_extract_dir: Path,
    backup_app_dir: Path,
    status_file: Path,
    data_dir: Path,
    target_version: str,
    old_pid: int,
    launch_exe: str,
    launch_args: list[str],
    is_rollback: bool = False,
) -> None:
    arg_line_ps = _format_ps_arg_line(launch_args).replace("'", "''")
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$logFile = '{str(script_path.with_suffix(".log")).replace("'", "''")}'
function Log([string]$msg) {{
    Add-Content -LiteralPath $logFile -Value ("$(Get-Date -Format 's') " + $msg) -Encoding UTF8
}}
$oldPid = {old_pid}
$appDir = '{str(app_dir).replace("'", "''")}'
$newDir = '{str(staging_extract_dir).replace("'", "''")}'
$backupDir = '{str(backup_app_dir).replace("'", "''")}'
$statusFile = '{str(status_file).replace("'", "''")}'
$dataDir = '{str(data_dir).replace("'", "''")}'
$launchExe = '{launch_exe.replace("'", "''")}'
$launchArgLine = '{arg_line_ps}'
$isRollback = ${str(is_rollback).lower()}

Log "Starting swap oldPid=$oldPid isRollback=$isRollback appDir=$appDir newDir=$newDir"
for ($i = 0; $i -lt 60; $i++) {{
    if (-not (Get-Process -Id $oldPid -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 250
}}
Start-Sleep -Milliseconds 800

function Copy-Tree([string]$src, [string]$dst) {{
    New-Item -ItemType Directory -Path $dst -Force | Out-Null
    for ($attempt = 0; $attempt -lt 15; $attempt++) {{
        try {{
            Get-ChildItem -LiteralPath $dst -Force | ForEach-Object {{
                Remove-Item -LiteralPath $_.FullName -Recurse -Force
            }}
            break
        }} catch {{
            if ($attempt -eq 14) {{ throw }}
            Start-Sleep -Milliseconds 300
        }}
    }}
    Copy-Item -Path (Join-Path $src '*') -Destination $dst -Recurse -Force
}}

function Write-Utf8NoBom([string]$path, [string]$text) {{
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}}

try {{
    if (-not $isRollback) {{
        Copy-Tree $appDir $backupDir
        $metaJson = @{{ version = '{version.APP_VERSION}'; created_at = (Get-Date).ToString('s') }} | ConvertTo-Json
        Write-Utf8NoBom (Join-Path $backupDir 'rollback_meta.json') $metaJson
        Log "Backed up previous app to $backupDir"
    }}
    Copy-Tree $newDir $appDir
    Log "Copied new app into $appDir"

    $launchedProc = $null
    if (-not [string]::IsNullOrWhiteSpace($launchArgLine)) {{
        $launchedProc = Start-Process -FilePath $launchExe -ArgumentList $launchArgLine -WorkingDirectory $appDir -WindowStyle Hidden -PassThru
    }} else {{
        $launchedProc = Start-Process -FilePath $launchExe -WorkingDirectory $appDir -WindowStyle Hidden -PassThru
    }}
    Log "Launched $launchExe"

    $healthy = $false
    $runtimeFile = Join-Path $dataDir 'centro_jefatura_runtime.json'
    for ($j = 0; $j -lt 60; $j++) {{
        Start-Sleep -Milliseconds 250
        if (Test-Path -LiteralPath $runtimeFile) {{
            try {{
                $rt = Get-Content -LiteralPath $runtimeFile -Raw | ConvertFrom-Json
                if ($rt.port) {{
                    $resp = Invoke-WebRequest -Uri ("http://127.0.0.1:" + $rt.port + "/api/health") -UseBasicParsing -TimeoutSec 2
                    if ($resp.StatusCode -eq 200) {{
                        $healthy = $true
                        break
                    }}
                }}
            }} catch {{}}
        }}
    }}

    if (-not $healthy) {{
        throw "La nueva versión no respondió a /api/health."
    }}
    Log "Health check OK"

    $actionName = if ($isRollback) {{ 'rollback' }} else {{ 'update' }}
    $okJson = @{{
        ok = $true
        action = $actionName
        version = '{target_version}'
        timestamp = (Get-Date).ToString('s')
    }} | ConvertTo-Json
    Write-Utf8NoBom $statusFile $okJson
}} catch {{
    $errMsg = $_.Exception.Message
    Log "ERROR: $errMsg"
    if (-not $isRollback -and (Test-Path -LiteralPath $backupDir)) {{
        try {{
            if ($launchedProc -and -not $launchedProc.HasExited) {{
                Stop-Process -Id $launchedProc.Id -Force -ErrorAction SilentlyContinue
                Start-Sleep -Milliseconds 500
            }}
            Copy-Tree $backupDir $appDir
            if (-not [string]::IsNullOrWhiteSpace($launchArgLine)) {{
                Start-Process -FilePath $launchExe -ArgumentList $launchArgLine -WorkingDirectory $appDir -WindowStyle Hidden | Out-Null
            }} else {{
                Start-Process -FilePath $launchExe -WorkingDirectory $appDir -WindowStyle Hidden | Out-Null
            }}
            Log "Rollback launched"
        }} catch {{
            Log ("Rollback error: " + $_.Exception.Message)
        }}
    }}
    $actionName = if ($isRollback) {{ 'rollback' }} else {{ 'update' }}
    $errJson = @{{
        ok = $false
        action = $actionName
        version = '{target_version}'
        rolled_back = (-not $isRollback)
        error = $errMsg
        timestamp = (Get-Date).ToString('s')
    }} | ConvertTo-Json
    Write-Utf8NoBom $statusFile $errJson
}}
"""
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script_path.write_text(ps_script, encoding="utf-8")

    ps_exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
    subprocess.Popen(
        [str(ps_exe), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
        cwd=str(script_path.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creationflags,
    )


def _launch_command_for_app(app_dir: Path, data_dir: Path) -> tuple[str, list[str]]:
    if getattr(sys, "frozen", False):
        exe_name = Path(sys.executable).name
        target = app_dir / exe_name
        if not target.is_file():
            target = app_dir / "CentroJefatura.exe"
        return (str(target), ["--data-dir", str(data_dir)])
    launcher_py = app_dir / "launcher.py"
    if launcher_py.is_file():
        return (sys.executable, [str(launcher_py), "--data-dir", str(data_dir)])
    return (sys.executable, [str(app_dir / "server" / "local_web_server.py"), "--data-dir", str(data_dir)])


def apply_update(data_dir: Path | str, shutdown_cb: Any = None) -> dict[str, Any]:
    info = check_updates(data_dir)
    if not info.get("update_available"):
        return {"ok": False, "message": info.get("message") or "No hay actualizaciones disponibles."}
    if not can_self_update():
        return {
            "ok": False,
            "mode": "manual_release",
            "html_url": info.get("html_url"),
            "exe_url": info.get("exe_url"),
            "message": "En modo plugin/desarrollo puedes descargar el instalador .exe o actualizar con git pull.",
        }
    asset_url = info.get("asset_url") or ""
    expected_sha = info.get("sha256") or ""
    if not asset_url or not str(info.get("asset_name", "")).lower().endswith(".zip"):
        return {
            "ok": False,
            "mode": "manual_release",
            "html_url": info.get("html_url"),
            "exe_url": info.get("exe_url"),
            "message": "El release no incluye paquete .zip de auto-actualización. Usa el instalador en GitHub Releases.",
        }
    if not expected_sha:
        raise ValueError("El release no incluye hash SHA-256 verificable; actualización cancelada por seguridad.")

    data_path = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(data_path)
    staging = backups_dir / "staging"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    pkg_path = staging / info["asset_name"]
    pkg_bytes = _fetch_bytes(asset_url, timeout=120)
    pkg_path.write_bytes(pkg_bytes)
    verify_sha256(pkg_path, expected_sha)
    _validate_zip_package(pkg_path)

    extract_dir = staging / "extracted"
    with zipfile.ZipFile(pkg_path, "r") as zf:
        zf.extractall(extract_dir)
    top_items = list(extract_dir.iterdir())
    if len(top_items) == 1 and top_items[0].is_dir():
        extract_dir = top_items[0]

    backup_data_dir(data_path, f"pre-{info['latest_version']}")
    app_dir = app_paths.get_install_dir()
    backup_app_dir = backups_dir / f"app-prev-{version.APP_VERSION}"
    status_file = backups_dir / "last_update_status.json"
    if status_file.is_file():
        status_file.unlink(missing_ok=True)
    launch_exe, launch_args = _launch_command_for_app(app_dir, data_path)

    _spawn_swap_script(
        script_path=staging / "apply_update.ps1",
        app_dir=app_dir,
        staging_extract_dir=extract_dir,
        backup_app_dir=backup_app_dir,
        status_file=status_file,
        data_dir=data_path,
        target_version=info["latest_version"],
        old_pid=os.getpid(),
        launch_exe=launch_exe,
        launch_args=launch_args,
        is_rollback=False,
    )
    if callable(shutdown_cb):
        shutdown_cb()

    return {
        "ok": True,
        "restarting": True,
        "target_version": info["latest_version"],
        "message": f"Actualización a {info['latest_version']} verificada (SHA-256). Reiniciando Centro Jefatura...",
    }


def rollback_update(data_dir: Path | str, shutdown_cb: Any = None) -> dict[str, Any]:
    if not can_self_update():
        raise ValueError("El rollback automático solo aplica en la versión instalada (.exe).")
    rb = _latest_rollback_backup(data_dir)
    if not rb:
        raise ValueError("No hay una versión anterior respaldada para restaurar.")

    data_path = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(data_path)
    staging = backups_dir / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    app_dir = app_paths.get_install_dir()
    status_file = backups_dir / "last_update_status.json"
    launch_exe, launch_args = _launch_command_for_app(app_dir, data_path)

    _spawn_swap_script(
        script_path=staging / "apply_rollback.ps1",
        app_dir=app_dir,
        staging_extract_dir=Path(rb["path"]),
        backup_app_dir=Path(rb["path"]),
        status_file=status_file,
        data_dir=data_path,
        target_version=rb["version"],
        old_pid=os.getpid(),
        launch_exe=launch_exe,
        launch_args=launch_args,
        is_rollback=True,
    )
    if callable(shutdown_cb):
        shutdown_cb()

    return {
        "ok": True,
        "restarting": True,
        "target_version": rb["version"],
        "message": f"Restaurando versión anterior ({rb['version']}) sin modificar datos...",
    }
