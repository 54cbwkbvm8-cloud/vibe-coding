$ErrorActionPreference = 'SilentlyContinue'
Get-Process | Where-Object {
    $_.ProcessName -like '*PortableGit*' -or
    $_.ProcessName -like '*7z*' -or
    $_.ProcessName -like '*python*3.11*' -or
    $_.ProcessName -eq 'dotnet'
} | Select-Object ProcessName, Id, CPU | Format-Table -AutoSize | Out-String | Write-Output

$git = 'C:\Users\LOCAL_USER\tools\PortableGit'
if (Test-Path $git) {
    Write-Output ('GIT_FILES ' + (Get-ChildItem $git -Recurse -File -ErrorAction SilentlyContinue | Measure-Object).Count)
    Write-Output ('GIT_EXE ' + (Test-Path (Join-Path $git 'cmd\git.exe')))
}
$dn = 'C:\Users\LOCAL_USER\.dotnet'
if (Test-Path $dn) {
    Write-Output ('DOTNET_DIR ' + (Get-ChildItem $dn -ErrorAction SilentlyContinue | Measure-Object).Count)
    Write-Output ('DOTNET_EXE ' + (Test-Path (Join-Path $dn 'dotnet.exe')))
}
$py = 'C:\Users\LOCAL_USER\AppData\Local\Programs\Python\Python311\python.exe'
Write-Output ('PYTHON_EXE ' + (Test-Path $py))
Write-Output ('DL ' + ((Get-ChildItem 'C:\Users\LOCAL_USER\tools\_dl' -ErrorAction SilentlyContinue | Measure-Object).Count))