param(
    [string]$DistPath = "dist",
    [string]$WorkPath = "build/pyinstaller",
    [string]$PythonPath = "",
    [string]$DotnetPath = "dotnet",
    [string]$PetAssetsPath = "",
    [string[]]$NuGetSource = @()
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

$venvPython = if ($PythonPath) {
    $PythonPath
} else {
    Join-Path $projectRoot ".venv\Scripts\python.exe"
}
if (-not (Test-Path $venvPython)) {
    throw "Missing .venv. Create the Windows virtual environment first."
}

$petRoot = Join-Path (Split-Path -Parent $projectRoot) "pet-src"
if (-not $PetAssetsPath) { $PetAssetsPath = $petRoot }
$petAssets = Get-Content -LiteralPath (Join-Path $PSScriptRoot "pet-assets.json") -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($asset in $petAssets.PSObject.Properties) {
    $source = Join-Path $PetAssetsPath $asset.Name
    if (-not (Test-Path -LiteralPath $source -PathType Leaf) -or
        (Get-FileHash -LiteralPath $source).Hash -ne $asset.Value) {
        throw "Missing or altered desktop pet asset: $($asset.Name)"
    }
}

$petProject = Join-Path $petRoot "源码\奶蛙桌宠.csproj"
$restoreArgs = @("restore", $petProject, "--locked-mode")
foreach ($source in $NuGetSource) { $restoreArgs += @("--source", $source) }
& $DotnetPath @restoreArgs
if ($LASTEXITCODE) { throw "Desktop pet restore failed with exit code $LASTEXITCODE" }
$petBuild = Join-Path $WorkPath "pet-build"
& $DotnetPath build $petProject --no-restore -c Release -o $petBuild
if ($LASTEXITCODE) { throw "Desktop pet build failed with exit code $LASTEXITCODE" }

$arguments = @(
    "-m",
    "PyInstaller",
    "build\ai_quiz_overlay.spec",
    "--noconfirm",
    "--clean",
    "--distpath",
    $DistPath,
    "--workpath",
    $WorkPath
)
& $venvPython @arguments

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$bundlePath = Join-Path $DistPath "奶蛙的荣光"
$petBundle = Join-Path $bundlePath "pet-src"
New-Item -Path $petBundle -ItemType Directory | Out-Null
$petExe = Join-Path $petBundle "奶蛙桌宠.exe"
Copy-Item -LiteralPath (Join-Path $petBuild "奶蛙桌宠.exe") -Destination $petExe
foreach ($asset in $petAssets.PSObject.Properties) {
    Copy-Item -LiteralPath (Join-Path $PetAssetsPath $asset.Name) -Destination $petBundle
}

$exe = Join-Path $bundlePath "奶蛙的荣光.exe"
Write-Output ("BuiltExe=" + $exe)
& (Join-Path $PSScriptRoot "check_pe_arch.ps1") -ExePath $exe
if ($LASTEXITCODE) { throw "Main executable is not AMD64 Windows GUI" }
& (Join-Path $PSScriptRoot "check_pe_arch.ps1") -ExePath $petExe
if ($LASTEXITCODE) { throw "Desktop pet executable is not AMD64 Windows GUI" }
& (Join-Path $PSScriptRoot "check_pe_arch.ps1") -ExePath (Join-Path $bundlePath "naiwa-attachment-worker.exe") -Console
if ($LASTEXITCODE) { throw "Attachment parser executable is not AMD64 Windows Console" }
& (Join-Path $PSScriptRoot "check_branding.ps1") -ExePath $exe
& (Join-Path $PSScriptRoot "check_bundle.ps1") -BundlePath $bundlePath -WorkPath $WorkPath
