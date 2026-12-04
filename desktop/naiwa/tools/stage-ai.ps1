param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Output,
    [switch]$Acceptance
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path (Split-Path -Parent (Split-Path -Parent $root)) 'app\src'
$entry = if ($Acceptance) {
    Join-Path $root 'tests\python_ai_http_fixture.py'
} else {
    Join-Path $root 'sidecars\python_ai.py'
}
$mode = if ($Acceptance) {'acceptance'} else {'production'}
$obj = Join-Path $Output "obj-$mode"
$dest = Join-Path $Output $mode
New-Item -ItemType Directory -Path $obj,$dest -Force | Out-Null
& $Python -c "import sysconfig, sys; sys.exit(0 if sysconfig.get_platform() == 'win-amd64' else 1)"
if ($LASTEXITCODE -ne 0) { throw 'AI child must use AMD64 Python' }
$previous = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    & $Python -m PyInstaller --noconfirm --onedir --console --noupx --name naiwa-ai --paths $source `
        --exclude-module PySide6 --exclude-module shiboken6 --distpath $dest --workpath $obj --specpath $obj $entry
    if ($LASTEXITCODE -ne 0) { throw "AI child freeze failed: $LASTEXITCODE" }
} finally { $ErrorActionPreference = $previous }
$notices=Join-Path $dest 'naiwa-ai\THIRD_PARTY_NOTICES.txt'
& $Python (Join-Path $PSScriptRoot 'ai-notices.py') $notices
if($LASTEXITCODE -ne 0){throw 'Could not assemble third-party notices'}
