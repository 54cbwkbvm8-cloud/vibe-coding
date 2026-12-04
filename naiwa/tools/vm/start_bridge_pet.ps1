#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [int]$Seconds = 300
)
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
$tokenFile = Join-Path $OutDir 'token.txt'
Set-Content -Path $tokenFile -Value $token -Encoding ascii
$stdin = Join-Path $OutDir 'token.stdin'
[IO.File]::WriteAllText($stdin, $token + "`n", [Text.Encoding]::ASCII)
$pet = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin') -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $stdin
Write-Output ("PET_PID=" + $pet.Id)
Start-Sleep -Seconds $Seconds
Stop-Process -Id $pet.Id -Force -ErrorAction SilentlyContinue
if (Test-Path $stdin) { Remove-Item $stdin -Force -ErrorAction SilentlyContinue }
