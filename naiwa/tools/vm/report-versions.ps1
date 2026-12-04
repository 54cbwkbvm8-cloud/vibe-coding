$ErrorActionPreference = 'Continue'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$LocalAppData = $env:LOCALAPPDATA
if (-not $LocalAppData) { $LocalAppData = Join-Path $UserHome 'AppData\Local' }

$Out = Join-Path $UserHome 'work\merged\docs\baseline'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$Lines = New-Object System.Collections.Generic.List[string]

$Git = Join-Path $UserHome 'tools\PortableGit\cmd\git.exe'
$Dotnet = Join-Path $UserHome '.dotnet\dotnet.exe'
$Py = Join-Path $LocalAppData 'Programs\Python\Python311\python.exe'

$Lines.Add('HOST ' + [Environment]::MachineName)
$Lines.Add('OS ' + (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + [Environment]::OSVersion.Version)
$Lines.Add('ARCH ' + $env:PROCESSOR_ARCHITECTURE)
$Lines.Add('USER ' + $env:USERNAME)

if (Test-Path $Git) {
    $Lines.Add('GIT ' + (& $Git --version))
    $Lines.Add('GIT_PATH ' + $Git)
} else { $Lines.Add('GIT missing') }

if (Test-Path $Dotnet) {
    $Lines.Add('DOTNET_PATH ' + $Dotnet)
    $Lines.Add('DOTNET_VERSION ' + (& $Dotnet --version))
    foreach ($sdk in (& $Dotnet --list-sdks)) { $Lines.Add('SDK ' + $sdk) }
} else { $Lines.Add('DOTNET missing') }

if (Test-Path $Py) {
    $Lines.Add('PYTHON_PATH ' + $Py)
    $Lines.Add('PYTHON ' + (& $Py --version))
    $Lines.Add('PYTHON_ARCH ' + (& $Py -c "import struct,sys;print(struct.calcsize('P')*8);print(sys.version)"))
} else { $Lines.Add('PYTHON missing') }

$VenvPy = Join-Path $UserHome 'work\merged\app\.venv\Scripts\python.exe'
if (Test-Path $VenvPy) {
    $Lines.Add('VENV ' + (& $VenvPy --version))
    $Lines.Add('VENV_PACKAGES ' + ((& $VenvPy -m pip list --format=freeze | Measure-Object).Count))
}

$Text = ($Lines -join [Environment]::NewLine)
Write-Output $Text
Set-Content -Path (Join-Path $Out 'tool-versions.txt') -Value $Text -Encoding UTF8