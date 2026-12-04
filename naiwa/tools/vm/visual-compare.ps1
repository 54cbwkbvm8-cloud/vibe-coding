$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Work = Join-Path $UserHome 'work\merged'
$Before = Join-Path $Work 'docs\baseline\p1\pet-self-test'
$After = Join-Path $Work 'docs\baseline\p2a\pet-self-test'
$Out = Join-Path $Work 'docs\baseline\p2a\visual'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$names = @('native-idle', 'native-drag', 'native-laugh', 'native-seq1', 'native-seq3')

function Composite([string]$Source, [string]$Target) {
    if (-not (Test-Path $Source)) { return }
    $image = [System.Drawing.Image]::FromFile($Source)
    try {
        $width = $image.Width + 80
        $height = $image.Height + 80
        $canvas = New-Object System.Drawing.Bitmap $width, $height
        $graphics = [System.Drawing.Graphics]::FromImage($canvas)
        try {
            $graphics.Clear([System.Drawing.Color]::FromArgb(240, 240, 240))
            $graphics.DrawImage($image, 40, 40, $image.Width, $image.Height)
        } finally {
            $graphics.Dispose()
        }
        $canvas.Save($Target, [System.Drawing.Imaging.ImageFormat]::Png)
        $canvas.Dispose()
    } finally {
        $image.Dispose()
    }
}

foreach ($name in $names) {
    $beforeFile = Join-Path $Before ($name + '.png')
    $afterFile = Join-Path $After ($name + '.png')
    Composite $beforeFile (Join-Path $Out ('before-' + $name + '.png'))
    Composite $afterFile (Join-Path $Out ('after-' + $name + '.png'))
    $hashBefore = if (Test-Path $beforeFile) { (Get-FileHash $beforeFile -Algorithm SHA256).Hash } else { 'MISSING' }
    $hashAfter = if (Test-Path $afterFile) { (Get-FileHash $afterFile -Algorithm SHA256).Hash } else { 'MISSING' }
    Write-Output "$name BEFORE=$hashBefore AFTER=$hashAfter SAME=$($hashBefore -eq $hashAfter)"
}

Get-ChildItem $Out -File | Select-Object Name, Length | Format-Table -AutoSize | Out-String | Write-Output