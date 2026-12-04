param(
    [Parameter(Mandatory)][string]$Workspace,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$LegacyPet,
    [Parameter(Mandatory)][string]$BundledPetExe,
    [switch]$BuildDiagnostics
)
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$source = Join-Path $project 'sidecars\python_fixture.py'
$work = Join-Path $Workspace 'pyinstaller'
$stage = Join-Path $Workspace 'stage\sidecars'
$pythonStage = Join-Path $stage 'python'
$petStage = Join-Path $stage 'pet'
New-Item -ItemType Directory -Force $work,$pythonStage,$petStage | Out-Null
Push-Location $work
try {
    # PyInstaller writes informational messages to stderr. Its own exit status is authoritative.
    $ErrorActionPreference = 'Continue'
    & $Python -m PyInstaller --noconfirm --onedir --console --name m1-python --distpath $work --workpath (Join-Path $work 'build') $source
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit $LASTEXITCODE" }
    if ($BuildDiagnostics) {
        $diagnostic = Join-Path $project 'tests\python_diagnostic_fixture.py'
        & $Python -m PyInstaller --noconfirm --onedir --console --name m1-python-diagnostic --distpath $work --workpath (Join-Path $work 'build') --paths (Split-Path $source -Parent) $diagnostic
        if ($LASTEXITCODE -ne 0) { throw "Diagnostic fixture build failed with exit $LASTEXITCODE" }
    }
} finally {
    $ErrorActionPreference = 'Stop'
    Pop-Location
}
Copy-Item (Join-Path $work 'm1-python\*') $pythonStage -Recurse -Force
# Use the same flat asset allowlist and expected hashes as the P7 packager.
$repo = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$manifest = Get-Content -LiteralPath (Join-Path $repo 'app\build\pet-assets.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Copy-Item -LiteralPath $BundledPetExe -Destination (Join-Path $petStage '奶蛙桌宠.exe') -Force
foreach ($asset in $manifest.PSObject.Properties) {
    $candidate = Join-Path $LegacyPet $asset.Name
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $candidate).Hash -ne $asset.Value) {
        throw "Unexpected desktop pet asset digest: $($asset.Name)"
    }
    Copy-Item -LiteralPath $candidate -Destination $petStage -Force
}
