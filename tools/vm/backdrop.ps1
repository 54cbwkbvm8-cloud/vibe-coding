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
$form.Bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$form.BackColor = [System.Drawing.ColorTranslator]::FromHtml($Color)
$form.ShowInTaskbar = $false
$form.TopMost = $false
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = [math]::Max(1000, $Seconds * 1000)
$timer.Add_Tick({ $form.Close() })
$timer.Start()
[System.Windows.Forms.Application]::Run($form)
