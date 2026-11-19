#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$OutDir
)
$ErrorActionPreference='Continue'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
$stdin = Join-Path $OutDir 'token.stdin'
[IO.File]::WriteAllText($stdin, $token + "`n", [Text.Encoding]::ASCII)
$pet = Start-Process -FilePath 'C:\Users\LOCAL_USER\work\merged\pet-src\奶蛙桌宠.exe' -ArgumentList @('--bridge','--bridge-token-stdin','--test-hooks') -WorkingDirectory 'C:\Users\LOCAL_USER\work\merged\pet-src' -PassThru -RedirectStandardInput $stdin
Start-Sleep -Seconds 8
& 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe' 'C:\Users\LOCAL_USER\work\merged\tools\vm\export_bubbles.py' --pid $pet.Id --token $token --out $OutDir 2>&1
Write-Output ("EXPORT_EXIT=" + $LASTEXITCODE)
Stop-Process -Id $pet.Id -Force -ErrorAction SilentlyContinue
if (Test-Path $stdin) { Remove-Item $stdin -Force -ErrorAction SilentlyContinue }
