<#
.SYNOPSIS
    Builds RunePilot.exe, RunePilotUpdater.exe, RunePilotSetup.exe, and verified release manifests on Windows.
#>
param(
    [string]$Version = "1.0.0",
    [string]$GitHubRepo = "paintballsavage12/runepilot",
    [string]$Channel = "stable"
)

$ErrorActionPreference = "Stop"

Write-Host "==> 1. Generating RunePilot brand assets & icons..." -ForegroundColor Cyan
python -c "from runepilot.assets import ensure_brand_assets; ensure_brand_assets()"

Write-Host "==> 2. Running automated test suite..." -ForegroundColor Cyan
$env:QT_QPA_PLATFORM = "offscreen"
pytest -q

Write-Host "==> 3. Building standalone Windows binaries via PyInstaller..." -ForegroundColor Cyan
pyinstaller --clean --noconfirm packaging\runepilot.spec

Write-Host "==> 4. Compiling single-download installer RunePilotSetup.exe via Inno Setup..." -ForegroundColor Cyan
$iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
if (-not $iscc) {
    $candidate = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if (Test-Path $candidate) {
        $isccPath = $candidate
    } else {
        throw "Inno Setup 6 (ISCC.exe) not found. Install Inno Setup 6 or run via GitHub Actions."
    }
} else {
    $isccPath = $iscc.Source
}
& $isccPath "/DAppVersion=$Version" packaging\installer.iss

Write-Host "==> 5. Generating authenticated release manifest, recovery package, and SHA-256 checksums..." -ForegroundColor Cyan
python packaging\generate_release_manifest.py `
    --dist-dir dist\RunePilot `
    --installer dist\installer\RunePilotSetup.exe `
    --output-dir dist\release `
    --version $Version `
    --repo $GitHubRepo `
    --channel $Channel

Copy-Item dist\installer\RunePilotSetup.exe dist\release\RunePilotSetup.exe -Force
Write-Host "==> Build complete! Artifacts ready in dist\release\" -ForegroundColor Green
