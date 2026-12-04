$ErrorActionPreference = 'Continue'
$Public = 'C:\Users\LOCAL_USER'
$PipeFile = Join-Path $Public 'naiwa-pipe.txt'
$StopFile = Join-Path $Public 'naiwa-stop.txt'
$ResultFile = Join-Path $Public 'naiwa-host-result.txt'
Remove-Item $PipeFile, $StopFile, $ResultFile -Force -ErrorAction SilentlyContinue

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
$Pet = Join-Path $UserHome 'work\merged\pet-src\奶蛙桌宠.exe'
$proc = Start-Process -FilePath $Pet -ArgumentList '--bridge' -WorkingDirectory (Split-Path $Pet) -PassThru

$name = $null
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    $candidate = Get-ChildItem '\\.\pipe\' -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^NaiwaGlory\.PetBridge\.v1\.[0-9a-f]{8}$' } |
        Select-Object -First 1
    if ($candidate) { $name = $candidate.Name; break }
}

$lines = New-Object System.Collections.Generic.List[string]
if (-not $name) {
    $lines.Add('PIPE=missing')
} else {
    $lines.Add("PIPE=$name")
    Set-Content -Path $PipeFile -Value $name -Encoding ascii
    try {
        $local = New-Object System.IO.Pipes.NamedPipeClientStream('.', $name, [System.IO.Pipes.PipeDirection]::InOut)
        $local.Connect(2000)
        $lines.Add('LOCAL=CONNECTED')
        $local.Dispose()
    } catch {
        $lines.Add('LOCAL=FAILED ' + $_.Exception.GetType().Name)
    }
    try {
        $remote = New-Object System.IO.Pipes.NamedPipeClientStream('127.0.0.1', $name, [System.IO.Pipes.PipeDirection]::InOut)
        $remote.Connect(3000)
        $lines.Add('NETWORK=CONNECTED')
        $remote.Dispose()
    } catch {
        $lines.Add('NETWORK=DENIED ' + $_.Exception.GetType().Name)
    }
}
Set-Content -Path $ResultFile -Value $lines -Encoding utf8

for ($i = 0; $i -lt 120; $i++) {
    if (Test-Path $StopFile) { break }
    Start-Sleep -Seconds 1
}
Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
Add-Content -Path $ResultFile -Value 'STOPPED' -Encoding utf8