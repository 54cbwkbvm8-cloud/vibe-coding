#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$PetRoot,
    [int]$Count = 10,
    [Parameter(Mandatory=$true)][string]$LogDir,
    [string]$Samples = 'C:\Users\LOCAL_USER\work\merged\protocol\samples'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$exe = Join-Path $PetRoot '奶蛙桌宠.exe'
$fail = 0
for ($i = 1; $i -le $Count; $i++) {
    $out = Join-Path $LogDir ("run-{0:D2}" -f $i)
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $p = Start-Process -FilePath $exe -ArgumentList @('--bridge-self-test', $Samples, $out) -WorkingDirectory $PetRoot -Wait -PassThru
    $txt = Join-Path $out 'bridge-self-test.txt'
    $pass = 0; $bad = 0; $result = 'MISSING'
    if (Test-Path $txt) {
        $text = Get-Content $txt -Raw
        $pass = ([regex]::Matches($text, '(?m)^PASS:')).Count
        $bad = ([regex]::Matches($text, '(?m)^FAIL:')).Count
        $m = [regex]::Match($text, '(?m)^RESULT: (\w+)')
        if ($m.Success) { $result = $m.Groups[1].Value }
    }
    if ($p.ExitCode -ne 0 -or $result -ne 'PASS' -or $bad -gt 0) {
        $fail++
        Write-Output ("RUN {0} FAIL exit={1} pass={2} fail={3} result={4}" -f $i, $p.ExitCode, $pass, $bad, $result)
    } else {
        Write-Output ("RUN {0} PASS pass={1}" -f $i, $pass)
    }
}
Write-Output ("TOTAL {0} FAIL {1}" -f $Count, $fail)
if ($fail -eq 0) { exit 0 } else { exit 1 }
