#requires -Version 5.1
param(
    [string]$Color = '#2E5E4E',
    [int]$Seconds = 300
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.StartPosition = 'Manual'
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$w = [int]($screen.Width * 0.9)
$h = [int]($screen.Height * 0.9)
$form.Bounds = New-Object System.Drawing.Rectangle(([int](($screen.Width - $w) / 2)), ([int](($screen.Height - $h) / 2)), $w, $h)
$form.BackColor = [System.Drawing.ColorTranslator]::FromHtml($Color)
$form.ShowInTaskbar = $false
$form.TopMost = $false
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = [math]::Max(1000, $Seconds * 1000)
$timer.Add_Tick({ $form.Close() })
$timer.Start()
[System.Windows.Forms.Application]::Run($form)
