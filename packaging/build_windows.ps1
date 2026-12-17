param(
    [switch]$SkipUiBuild,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$Version = (python -c "import sys; sys.path.insert(0, 'server'); import version; print(version.APP_VERSION)").Trim()
Write-Host "Building Centro Jefatura v$Version..." -ForegroundColor Cyan

# Ensure PPTX generator runtime (node_modules + standalone node.exe) is staged
$SkillDir = Join-Path $RepoRoot "skills\lirmi-jefatura-ppt"
$npm = Get-Command npm -ErrorAction SilentlyContinue
if ($npm -and -not (Test-Path (Join-Path $SkillDir "node_modules\pptxgenjs"))) {
    Push-Location $SkillDir
    npm install --omit=dev --no-audit --no-fund
    Pop-Location
}

$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$DistNodeDir = Join-Path $RepoRoot "dist_node"
if ($NodeCmd -and (Test-Path $NodeCmd.Source)) {
    New-Item -ItemType Directory -Force -Path $DistNodeDir | Out-Null
    Copy-Item -LiteralPath $NodeCmd.Source -Destination (Join-Path $DistNodeDir "node.exe") -Force
}

if (-not $SkipUiBuild -and $npm) {
    $BuildUi = Join-Path $env:TEMP ("build-jefatura-ui-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $BuildUi | Out-Null
    try {
        npm install --prefix $BuildUi --no-save --no-package-lock @modelcontextprotocol/ext-apps esbuild
        if ($LASTEXITCODE -ne 0) { throw "npm install ui failed." }
        $esbuild = Join-Path $BuildUi "node_modules\.bin\esbuild.cmd"
        $bundleJs = Join-Path $BuildUi "bundle.js"
        $env:NODE_PATH = Join-Path $BuildUi "node_modules"
        & $esbuild (Join-Path $RepoRoot "ui\src\app.ts") --bundle --format=iife --minify --outfile=$bundleJs
        if ($LASTEXITCODE -ne 0) { throw "esbuild failed." }
        $tpl = Get-Content -LiteralPath (Join-Path $RepoRoot "ui\src\template.html") -Raw -Encoding UTF8
        $js = Get-Content -LiteralPath $bundleJs -Raw -Encoding UTF8
        [IO.File]::WriteAllText((Join-Path $RepoRoot "ui\app.html"), $tpl.Replace("/*__BUNDLE__*/", $js), [System.Text.UTF8Encoding]::new($false))
    } finally {
        Remove-Item -LiteralPath $BuildUi -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$VenvDir = if (Test-Path (Join-Path $RepoRoot ".venv")) { Join-Path $RepoRoot ".venv" } else { Join-Path $RepoRoot ".venv-build" }
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    $uv = Get-Command uv -ErrorAction SilentlyContinue
    if ($uv) {
        & $uv.Source venv $VenvDir
    } else {
        python -m venv $VenvDir
    }
}

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCmd) {
    & $uvCmd.Source pip install --python $VenvPy -r (Join-Path $RepoRoot "requirements.txt") pyinstaller
} else {
    & $VenvPy -m pip install --upgrade pip
    & $VenvPy -m pip install -r (Join-Path $RepoRoot "requirements.txt") pyinstaller
}

& $VenvPy -m PyInstaller --noconfirm --clean (Join-Path $RepoRoot "packaging\centro_jefatura.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$DistDir = Join-Path $RepoRoot "dist"
$AppBundle = Join-Path $DistDir "CentroJefatura"
$ZipName = "centro-jefatura-win64-app-v$Version.zip"
$ZipPath = Join-Path $DistDir $ZipName
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $AppBundle "*") -DestinationPath $ZipPath -CompressionLevel Optimal

$ZipHash = (Get-FileHash -Path $ZipPath -Algorithm SHA256).Hash.ToLower()
"$ZipHash  $ZipName" | Set-Content -Path "$ZipPath.sha256" -Encoding ASCII
Write-Host "Created update zip: $ZipPath ($ZipHash)" -ForegroundColor Green

if (-not $SkipInstaller) {
    $isccCandidates = @(
        (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) }

    if ($isccCandidates) {
        $iscc = $isccCandidates[0]
        & $iscc "/DAppVersion=$Version" (Join-Path $RepoRoot "packaging\centro_jefatura.iss")
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }
        $SetupName = "CentroJefatura-Setup-v$Version.exe"
        $SetupPath = Join-Path $DistDir $SetupName
        $SetupHash = (Get-FileHash -Path $SetupPath -Algorithm SHA256).Hash.ToLower()
        "$SetupHash  $SetupName" | Set-Content -Path "$SetupPath.sha256" -Encoding ASCII
        Write-Host "Created installer: $SetupPath ($SetupHash)" -ForegroundColor Green
    } else {
        Write-Warning "Inno Setup 6 (ISCC.exe) no encontrado; se omitió el .exe instalador."
    }
}
