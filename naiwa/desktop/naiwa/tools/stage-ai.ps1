param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Output,
    [switch]$Acceptance,
    [switch]$WithAttachments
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
    $dataOptions=@()
    if ($WithAttachments) {
        $pricing=Join-Path $source 'ai_quiz_overlay/data/deepseek_pricing.json'
        $dataOptions=@('--add-data', "$($pricing):ai_quiz_overlay/data")
    }
    & $Python -m PyInstaller --noconfirm --onedir --console --noupx --name naiwa-ai --paths $source `
        --exclude-module PySide6 --exclude-module shiboken6 --distpath $dest --workpath $obj --specpath $obj @dataOptions $entry
    if ($LASTEXITCODE -ne 0) { throw "AI child freeze failed: $LASTEXITCODE" }
    if ($WithAttachments) {
        $parserEntry=Join-Path $source 'ai_quiz_overlay/services/attachment_worker_child.py'
        & $Python -m PyInstaller --noconfirm --onedir --console --noupx --name naiwa-attachment-worker --contents-directory _attachment_runtime --paths $source `
            --exclude-module PySide6 --exclude-module shiboken6 --distpath $dest --workpath $obj --specpath $obj $parserEntry
        if ($LASTEXITCODE -ne 0) { throw "Attachment worker freeze failed: $LASTEXITCODE" }
        $parser=Join-Path $dest 'naiwa-attachment-worker'
        $runtime=Join-Path $dest 'naiwa-ai'
        & robocopy.exe (Join-Path $parser '_attachment_runtime') (Join-Path $runtime '_attachment_runtime') /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw 'Attachment worker runtime copy failed' }
        Copy-Item -LiteralPath (Join-Path $parser 'naiwa-attachment-worker.exe') -Destination $runtime -Force
    }

} finally { $ErrorActionPreference = $previous }
$notices=Join-Path $dest 'naiwa-ai\THIRD_PARTY_NOTICES.txt'
& $Python (Join-Path $PSScriptRoot 'ai-notices.py') $notices
if($LASTEXITCODE -ne 0){throw 'Could not assemble third-party notices'}
