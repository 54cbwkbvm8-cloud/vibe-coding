$ErrorActionPreference = 'Continue'
$Public = 'C:\Users\LOCAL_USER'
$PipeFile = Join-Path $Public 'naiwa-pipe.txt'
$StopFile = Join-Path $Public 'naiwa-stop.txt'
$UserName = 'NaiwaTmpUser'
# Random per run; never hard-coded or logged.
$bytes = New-Object byte[] 24
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$Password = -join ($bytes | ForEach-Object { $_.ToString('x2') })
$Script = Join-Path $Public 'cross-user-acl.ps1'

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

$source = @'
using System;
using System.Runtime.InteropServices;
public static class NetLogon {
    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool LogonUser(string user, string domain, string password, int logonType, int provider, out IntPtr token);
}
'@
Add-Type -TypeDefinition $source

function Test-Pipe([string]$pipeName) {
    try {
        $client = New-Object System.IO.Pipes.NamedPipeClientStream('.', $pipeName, [System.IO.Pipes.PipeDirection]::InOut)
        $client.Connect(2000)
        $client.Dispose()
        return 'CONNECTED'
    } catch {
        $inner = $_.Exception
        while ($inner.InnerException) { $inner = $inner.InnerException }
        $code = ('0x{0:X8}' -f $inner.HResult)
        return 'DENIED ' + $inner.GetType().Name + ' ' + $code
    }
}

& net.exe user $UserName $Password /add /expires:never /passwordchg:no 2>&1 | Out-Null
Write-Output "USER_CREATED=$($LASTEXITCODE -eq 0)"

foreach ($type in @(2, 3)) {
    $token = [IntPtr]::Zero
    $ok = [NetLogon]::LogonUser($UserName, '.', $Password, $type, 0, [ref]$token)
    if (-not $ok) {
        $code = [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()
        Write-Output "LOGON_$type=FAILED code=$code"
        continue
    }
    $identity = New-Object System.Security.Principal.WindowsIdentity($token)
    $context = $identity.Impersonate()
    try {
        $result = Test-Pipe $name
    } finally {
        $context.Undo()
        $identity.Dispose()
        [void][System.Runtime.InteropServices.Marshal]::Release($token)
    }
    if ($type -eq 2) { Write-Output "INTERACTIVE_USER=$result" } else { Write-Output "NETWORK_LOGON=$result" }
}

& net.exe user $UserName /delete 2>&1 | Out-Null
Write-Output "USER_DELETED=$($LASTEXITCODE -eq 0)"
Remove-Item $Script -Force -ErrorAction SilentlyContinue
Set-Content -Path $StopFile -Value 'stop' -Encoding ascii