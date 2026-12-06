param(
    [Parameter(Mandatory)][ValidateSet('Start','Status','Stop','Collect')][string]$Action,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$RunId,
    [ValidateSet('pulse','smoke','legacy','legacy-basic','windows','interaction','navigation','exit-a','exit-b','exit-c','exit-crash','exit-stream','exit-stream-held','ai-probe','ai-soak','ai-production','m3-probe','m3-soak','m3-production','m3-visual','m3-dom-soak','m3-windows','m3-focus-preview','m4-tray-recovery','m4-production','m41-tray-recovery','m41-production','m41-workspace','m41-workspace-soak','m41-picker','m5-navigation-audit')][string]$Suite='pulse',
    [string]$Workspace=(Join-Path $env:USERPROFILE 'work\codex-naiwa'),
    [string]$Destination,
    [switch]$Candidate,
    [switch]$Mirror
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$base=Join-Path $Workspace 'm12-acceptance'
$runs=Join-Path $base 'runs'
$staged=Join-Path $base ('source\'+$RunId)
$run=Join-Path $runs $RunId
$py=Join-Path $Workspace 'p7-release\build-venv\Scripts\python.exe'
$runner=Join-Path $staged 'tools\vm\guest_acceptance.py'
$env:PYTHONPATH=Join-Path $Workspace 'm1\native-test-deps'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
if ($Action -eq 'Collect') {
    if (!$Destination -or !(Test-Path -LiteralPath (Join-Path $run 'result.json'))) {
        throw 'Collection requires a destination and a terminal result'
    }
    $target=Join-Path $Destination $RunId
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    foreach ($record in @('result.json','status.json','events.jsonl')) {
        $item=Join-Path $run $record
        if (Test-Path -LiteralPath $item) { Copy-Item -LiteralPath $item -Destination $target }
    }
    return
}
if ($Action -ne 'Start') {
    if (!(Test-Path -LiteralPath $runner)) {
        @{id=$RunId;state='not_registered'} | ConvertTo-Json -Compress
        return
    }
    $out=Join-Path $staged 'launcher.out'
    if ($Action -eq 'Status' -and !(Test-Path -LiteralPath $run) -and (Test-Path -LiteralPath $out)) {
        $sent=Get-Content -LiteralPath $out -TotalCount 1
        if ($sent -match '"state": "launch_refused"') { $sent; return }
    }
    & $py $runner ($Action.ToLowerInvariant()) $runs $RunId
    exit $LASTEXITCODE
}
if (Test-Path -LiteralPath $staged) {
    @{id=$RunId;state='launch_refused';reason='existing_source_reservation'} | ConvertTo-Json -Compress
    exit 2
}
$source=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
New-Item -ItemType Directory -Path $runs,(Split-Path $staged -Parent) -Force | Out-Null
New-Item -ItemType Directory -Path $staged -ErrorAction Stop | Out-Null
$files=@(
    'tools\vm\guest_acceptance.py','tools\vm\guest_windows.py',
    'tools\vm\native_test_session.py','tools\vm\release_smoke.py',
    'desktop\naiwa\tools\native-smoke.py','desktop\naiwa\tools\native-perf.py',
    'desktop\naiwa\tools\native-stability.py',
    'desktop\naiwa\tools\native-ai.py','desktop\naiwa\tools\native-workspace.py',
    'desktop\naiwa\tools\native-navigation-audit.py',
    'desktop\naiwa\tools\m4-production-worker.py','app\tests\ai_http_fixture.py'
)
foreach ($name in $files) {
    $copy=Join-Path $staged $name
    New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $source $name) -Destination $copy
}
$options=@($runner,'run',$runs,$RunId,'--suite',$Suite)
if ($Mirror) {
    $options+=@('--mirror',(Join-Path $source 'vendor\m12\mirrored'))
}
if ($Suite -notin @('pulse','legacy','legacy-basic')) {
    if ($Suite -in @('ai-probe','ai-soak','ai-production','m3-probe','m3-soak','m3-production','m3-visual','m3-dom-soak','m3-windows','m3-focus-preview','m4-tray-recovery','m4-production','m41-tray-recovery','m41-production','m41-workspace','m41-workspace-soak','m41-picker','m5-navigation-audit')) {
        $mode=if ($Suite -in @('m41-workspace','m41-workspace-soak','m41-tray-recovery','m5-navigation-audit')) {'workspace'} elseif ($Suite -in @('ai-production','m3-production','m3-windows','m3-focus-preview','m4-production','m41-production','m41-picker')) {'production'} elseif ($Suite -eq 'm3-dom-soak') {'soak'} else {'acceptance'}
        $stageRoot=if ($Suite.StartsWith('m41-') -or $Suite -eq 'm5-navigation-audit') {'m4.1'} elseif ($Suite -eq 'm4-tray-recovery') {'m4-tray'} elseif ($Suite -eq 'm4-production') {'m4'} elseif ($Suite.StartsWith('m3-')) {'m3'} else {'m2-final'}
        $record=Get-Content -LiteralPath (Join-Path $Workspace "$stageRoot\$mode-receipt.json") -Raw -Encoding UTF8 | ConvertFrom-Json
        $options+=@('--modern',$record.bundle,'--image-sha256',$record.image_sha256)
    } elseif ($Candidate) {
        $record=Get-Content -LiteralPath (Join-Path $Workspace 'm12-candidate\verified-bundle.json') -Raw | ConvertFrom-Json
        $options+=@('--modern',$record.bundle,'--image-sha256',$record.image_sha256)
    } else {
        $modern=(Get-Content -LiteralPath (Join-Path $Workspace 'm1\verified-m11-location.txt') -Raw).Trim()
        $options+=@('--modern',$modern)
    }
}
if ($Suite -eq 'exit-stream-held') {
    $diagnostic=Get-Content -LiteralPath (Join-Path $Workspace 'm12-candidate\python-held-diagnostic-path.txt') -Raw -Encoding UTF8
    $options+=@('--diagnostic-worker',$diagnostic.Trim())
}
if ($Suite -in @('legacy','legacy-basic')) {
    $legacy=@(Get-ChildItem -LiteralPath (Join-Path $Workspace 'm11-legacy\source\app\dist') -Recurse -File -Filter '奶蛙的荣光.exe')
    if ($legacy.Count -ne 1) { throw 'Expected one isolated legacy bundle' }
    $options+=@('--legacy',$legacy[0].Directory.FullName)
}
$quoted=$options | ForEach-Object {
    if ($_ -match '["\r\n]') { throw 'Invalid local launcher argument' }
    '"' + $_ + '"'
}
$launch=Start-Process -FilePath $py -ArgumentList $quoted -WindowStyle Hidden -PassThru `
    -WorkingDirectory $staged -RedirectStandardOutput (Join-Path $staged 'launcher.out') `
    -RedirectStandardError (Join-Path $staged 'launcher.err')
@{id=$RunId;state='dispatched';pid=$launch.Id} | ConvertTo-Json -Compress
