param(
    [Parameter(Mandatory)][string]$Workspace,
    [Parameter(Mandatory)][string]$Source,
    [ValidateSet('acceptance','production','soak')][string]$Mode='production',
    [ValidateSet('m3','m4-tray')][string]$StageName='m3',
    [string]$Export,
    [switch]$Checks
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$m1=Join-Path $Workspace 'm1'
$m2=Join-Path $Workspace 'm2-final'
$m3=Join-Path $Workspace $StageName
$snapshot=Join-Path $m3 "source-$Mode"
$project=Join-Path $snapshot 'desktop\naiwa'
$env:APPDATA=Join-Path $m3 'isolation\Roaming'
$env:LOCALAPPDATA=Join-Path $m3 'isolation\Local'
New-Item -ItemType Directory -Path $snapshot,$env:APPDATA,$env:LOCALAPPDATA -Force | Out-Null
foreach($folder in @('desktop\naiwa','app\src','app\tests')){
    & robocopy.exe (Join-Path $Source $folder) (Join-Path $snapshot $folder) /E /XD node_modules dist target __pycache__ gen /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
    if($LASTEXITCODE -ge 8){throw "Source copy failed"}
}
if ($Mode -eq 'soak') {
    $app=Join-Path $project 'src\pages\app.tsx'
    $sourceText=[IO.File]::ReadAllText($app)
    $gallery="const Gallery = galleryEnabled ? lazy(() => import('./gallery')) : null"
    $windowStart='      {window && resizeDirections.map'
    if (!$sourceText.Contains($gallery) -or !$sourceText.Contains($windowStart)) { throw 'Soak renderer anchors changed' }
    $sourceText=$sourceText.Replace($gallery, $gallery + [Environment]::NewLine + "const NativeSoak = lazy(() => import('../acceptance/native-soak'))")
    $guard="      {native && aiStatus?.model === 'naiwa-m3-loopback-fixture' && <Suspense><NativeSoak setDraft={setDraft} /></Suspense>}"
    $sourceText=$sourceText.Replace($windowStart, $guard + [Environment]::NewLine + $windowStart)
    [IO.File]::WriteAllText($app,$sourceText,[Text.UTF8Encoding]::new($false))
    $acceptance=Join-Path $project 'src\acceptance'
    New-Item -ItemType Directory -Force $acceptance | Out-Null
    Copy-Item -LiteralPath (Join-Path $Source 'tools\vm\m3_native_soak_actor.tsx') -Destination (Join-Path $acceptance 'native-soak.tsx') -Force
}
$node=Join-Path $m1 'toolchain\node\node-v24.22.3-win-arm64'
$env:PATH="$node;$env:PATH"
Push-Location $project
try {
    & npm.cmd ci --no-audit --no-fund
    if($LASTEXITCODE -ne 0){throw 'Locked frontend dependencies failed to install'}
} finally { Pop-Location }
$build=Join-Path $project 'tools\build-windows.ps1'
$env:VITE_M3_PREVIEW=if ($Mode -ne 'production') {'1'} else {''}
& $build -Workspace $m1 -CompileOnly
if($LASTEXITCODE -ne 0){throw 'Windows AMD64 build failed'}
$exe=Join-Path $m1 'target\x86_64-pc-windows-msvc\release\naiwa-modern.exe'
$runtime=if ($Mode -eq 'soak') {'acceptance'} else {$Mode}
$receipt=Get-Content -LiteralPath (Join-Path $m2 "$runtime-receipt.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$stage=Join-Path $m3 "build-$Mode\奶蛙-M3-Windows-x64"
New-Item -ItemType Directory -Force -Path $stage | Out-Null
& robocopy.exe (Join-Path $receipt.bundle 'sidecars') (Join-Path $stage 'sidecars') /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if($LASTEXITCODE -ge 8){throw 'Sidecar copy failed'}
if ($Mode -eq 'soak') {
    $python=Join-Path $Workspace 'p7-release\build-venv\Scripts\python.exe'
    & (Join-Path $project 'tools\stage-ai.ps1') -Python $python -Output (Join-Path $m3 'soak-runtime') -Acceptance
    if ($LASTEXITCODE -ne 0) { throw 'Loopback-only soak fixture failed' }
    $worker=Join-Path $m3 'soak-runtime\acceptance\naiwa-ai'
    & robocopy.exe $worker (Join-Path $stage 'sidecars\python') /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'Loopback-only soak fixture copy failed' }
}
Copy-Item -LiteralPath $exe -Destination $stage -Force
$sha=(Get-FileHash -LiteralPath $exe).Hash.ToLowerInvariant()
@{bundle=$stage;image_sha256=$sha} | ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $m3 "$Mode-receipt.json") -Encoding UTF8
if ($Export) { Copy-Item -LiteralPath $exe -Destination $Export -Force }
"WINDOWS_AMD64_BUILD=$Mode SHA256=$sha"
if ($Checks) {
    $base=Join-Path $Workspace 'm12-candidate'
    $previous=Get-Content -LiteralPath (Join-Path $base 'verified-bundle.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $env:NAIWA_M1_PYTHON_FIXTURE=Join-Path $previous.bundle 'sidecars\python\m1-python.exe'
    $env:NAIWA_M1_PYTHON_DIAGNOSTIC=[IO.File]::ReadAllText((Join-Path $base 'python-diagnostic-path.txt'))
    $env:NAIWA_M1_PET_FIXTURE=Join-Path $previous.bundle 'sidecars\pet\奶蛙桌宠.exe'
    $env:NAIWA_PET_TEST_PROFILE=Join-Path $m3 'rust-pet-profile'
    & $build -Workspace $m1 -Checks
    if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
}
exit 0
