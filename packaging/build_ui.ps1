$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npm) {
    throw "npm no encontrado en PATH; no se puede compilar ui/app.html."
}

$BuildUi = Join-Path $env:TEMP ("build-jefatura-ui-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $BuildUi | Out-Null
try {
    npm install --prefix $BuildUi --no-save --no-package-lock @modelcontextprotocol/ext-apps esbuild | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "npm install ui failed." }
    $esbuild = Join-Path $BuildUi "node_modules\.bin\esbuild.cmd"
    $bundleJs = Join-Path $BuildUi "bundle.js"
    $env:NODE_PATH = Join-Path $BuildUi "node_modules"
    & $esbuild (Join-Path $RepoRoot "ui\src\app.ts") --bundle --format=iife --minify --outfile=$bundleJs
    if ($LASTEXITCODE -ne 0) { throw "esbuild failed." }
    $tpl = Get-Content -LiteralPath (Join-Path $RepoRoot "ui\src\template.html") -Raw -Encoding UTF8
    $js = Get-Content -LiteralPath $bundleJs -Raw -Encoding UTF8
    $outPath = Join-Path $RepoRoot "ui\app.html"
    [IO.File]::WriteAllText($outPath, $tpl.Replace("/*__BUNDLE__*/", $js), [System.Text.UTF8Encoding]::new($false))
    Write-Host "UI compilada correctamente en $outPath" -ForegroundColor Green
} finally {
    Remove-Item -LiteralPath $BuildUi -Recurse -Force -ErrorAction SilentlyContinue
}
