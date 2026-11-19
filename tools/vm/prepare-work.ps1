#requires -Version 5.1
$ErrorActionPreference = 'Stop'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$LocalAppData = $env:LOCALAPPDATA
if (-not $LocalAppData) { $LocalAppData = Join-Path $UserHome 'AppData\Local' }

$Src  = '\\Mac\Home\Documents\naiwarongheban\merged'
$Work = Join-Path $UserHome 'work\merged'
New-Item -ItemType Directory -Force -Path $Work | Out-Null

# 代码复制到虚拟机本地磁盘（虚拟环境不放在共享目录）
robocopy (Join-Path $Src 'app') (Join-Path $Work 'app') /MIR /XD .venv __pycache__ .git /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy (Join-Path $Src 'pet-src') (Join-Path $Work 'pet-src') /MIR /XD .git __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy (Join-Path $Src 'protocol') (Join-Path $Work 'protocol') /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $Work 'tools') | Out-Null
Copy-Item (Join-Path $Src 'tools\bridge_demo.py') (Join-Path $Work 'tools\bridge_demo.py') -Force
Copy-Item (Join-Path $Src 'requirements-hashes.txt') (Join-Path $Work 'requirements-hashes.txt') -Force
New-Item -ItemType Directory -Force -Path (Join-Path $Work 'docs\baseline') | Out-Null

# 解出桌宠大素材
$Zip = Join-Path $Src 'vendor\naiwa-release\naiwa-pet-v2.5.1-portable.zip'
$Assets = Join-Path $Work '_assets'
if (-not (Test-Path (Join-Path $Assets '素材.nwp'))) {
    Write-Output 'EXTRACT assets'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($Zip, $Assets)
}
foreach ($f in @('素材.nwp', 'idle_gif.nwp', 'drag.nwp', 'dance.mp3')) {
    Copy-Item (Join-Path $Assets $f) (Join-Path $Work "pet-src\$f") -Force
}
Write-Output ('ASSETS ' + ((Get-ChildItem (Join-Path $Work 'pet-src') -Filter '*.nwp' | Measure-Object).Count) + ' nwp files')

# Python 虚拟环境
$Py = Join-Path $LocalAppData 'Programs\Python\Python311\python.exe'
$Venv = Join-Path $Work 'app\.venv'
if (-not (Test-Path (Join-Path $Venv 'Scripts\python.exe'))) {
    Write-Output 'CREATE venv'
    & $Py -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
}
$VenvPy = Join-Path $Venv 'Scripts\python.exe'
& $VenvPy -m pip install --upgrade pip --disable-pip-version-check --quiet
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed' }
Write-Output 'INSTALL requirements.lock'
$WheelHouse = '\\Mac\Home\Documents\naiwarongheban\merged\vendor\wheels'
if (Test-Path $WheelHouse) {
    Write-Output "OFFLINE $WheelHouse"
    & $VenvPy -m pip install --no-index --find-links $WheelHouse --require-hashes --only-binary=:all: --disable-pip-version-check -r (Join-Path $Work 'requirements-hashes.txt')
} else {
    & $VenvPy -m pip install --require-hashes --only-binary=:all: --disable-pip-version-check -r (Join-Path $Work 'requirements-hashes.txt')
}
if ($LASTEXITCODE -ne 0) { throw 'requirements install failed' }

Write-Output ('PYTHON ' + (& $VenvPy --version))
Write-Output ('PACKAGES ' + ((& $VenvPy -m pip list --format=freeze | Measure-Object).Count))
Write-Output 'DONE'