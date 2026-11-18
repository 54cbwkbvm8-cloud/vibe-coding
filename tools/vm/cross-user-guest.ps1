$ErrorActionPreference = 'Continue'
$Public = 'C:\Users\LOCAL_USER'
$PipeFile = Join-Path $Public 'naiwa-pipe.txt'
$StopFile = Join-Path $Public 'naiwa-stop.txt'
$GuestOut = Join-Path $Public 'naiwa-guest-result.txt'
$Client = Join-Path $Public 'naiwa-crossuser-client.ps1'
$UserName = 'NaiwaTmpUser'
# Random per run; never hard-coded or logged.
$bytes = New-Object byte[] 24
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$Password = -join ($bytes | ForEach-Object { $_.ToString('x2') })

Remove-Item $GuestOut, $Client -Force -ErrorAction SilentlyContinue

for ($i = 0; $i -lt 30; $i++) {
    if (Test-Path $PipeFile) { break }
    Start-Sleep -Milliseconds 500
}

if (-not (Test-Path $PipeFile)) {
    Write-Output 'PIPE=missing'
    exit 1
}
$name = (Get-Content $PipeFile -Raw).Trim()
Write-Output "PIPE=$name"

$clientBody = @'
param([string]$PipeName, [string]$Out)
try {
    $c = New-Object System.IO.Pipes.NamedPipeClientStream('.', $PipeName, [System.IO.Pipes.PipeDirection]::InOut)
    $c.Connect(2500)
    Set-Content -Path $Out -Value 'CONNECTED' -Encoding utf8
    $c.Dispose()
} catch {
    Set-Content -Path $Out -Value ('DENIED ' + $_.Exception.GetType().Name) -Encoding utf8
}
'@
Set-Content -Path $Client -Value $clientBody -Encoding utf8

& net.exe user $UserName $Password /add /expires:never /passwordchg:no 2>&1 | Write-Output
$created = $LASTEXITCODE -eq 0
Write-Output "USER_CREATED=$created"

if ($created) {
    $secure = ConvertTo-SecureString $Password -AsPlainText -Force
    $cred = New-Object System.Management.Automation.PSCredential($UserName, $secure)
    try {
        Start-Process -FilePath 'powershell.exe' `
            -Credential $cred `
            -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $Client, '-PipeName', $name, '-Out', $GuestOut) `
            -Wait -WindowStyle Hidden
    } catch {
        Write-Output ('RUN_FAILED ' + $_.Exception.GetType().Name)
    }
    Start-Sleep -Milliseconds 500
    if (Test-Path $GuestOut) {
        Write-Output ('GUEST=' + (Get-Content $GuestOut -Raw).Trim())
    } else {
        Write-Output 'GUEST=no-result'
    }
    & net.exe user $UserName /delete 2>&1 | Write-Output
    Write-Output "USER_DELETED=$($LASTEXITCODE -eq 0)"
}

Remove-Item $Client -Force -ErrorAction SilentlyContinue
Set-Content -Path $StopFile -Value 'stop' -Encoding ascii