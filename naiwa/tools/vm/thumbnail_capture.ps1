#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][int]$PetPid,
    [Parameter(Mandatory=$true)][string]$Out
)
$ErrorActionPreference='Continue'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class Dwm {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int left, top, right, bottom; }
    [StructLayout(LayoutKind.Sequential)]
    public struct PROPS {
        public int dwFlags;
        public RECT rcDestination;
        public RECT rcSource;
        public byte opacity;
        [MarshalAs(UnmanagedType.Bool)] public bool fVisible;
        [MarshalAs(UnmanagedType.Bool)] public bool fSourceClientAreaOnly;
    }
    [DllImport("dwmapi.dll")] public static extern int DwmRegisterThumbnail(IntPtr dest, IntPtr src, out IntPtr thumb);
    [DllImport("dwmapi.dll")] public static extern int DwmUpdateThumbnailProperties(IntPtr thumb, ref PROPS props);
    [DllImport("dwmapi.dll")] public static extern int DwmUnregisterThumbnail(IntPtr thumb);
    public const int DWM_TNP_RECTDESTINATION = 0x1;
    public const int DWM_TNP_OPACITY = 0x4;
    public const int DWM_TNP_VISIBLE = 0x8;
}
"@
$target = Get-Process -Id $PetPid -ErrorAction SilentlyContinue
if (-not $target) { Write-Output 'NO_PROCESS'; exit 1 }
$src = $target.MainWindowHandle
if ($src -eq [IntPtr]::Zero) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WEnum {
    public delegate bool Proc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] public static extern bool EnumWindows(Proc cb, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    public static IntPtr Find(uint target) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == target && IsWindowVisible(h)) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@
    $src = [WEnum]::Find([uint32]$PetPid)
}
Write-Output ("SRC=" + $src)
$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.StartPosition = 'Manual'
$form.Bounds = New-Object System.Drawing.Rectangle(300, 300, 220, 380)
$form.BackColor = [System.Drawing.Color]::Magenta
$form.TopMost = $true
$form.Show()
[System.Windows.Forms.Application]::DoEvents()
Start-Sleep -Milliseconds 500
$thumb = [IntPtr]::Zero
$hr = [Dwm]::DwmRegisterThumbnail($form.Handle, $src, [ref]$thumb)
Write-Output ("REGISTER hr=" + $hr + " thumb=" + $thumb)
if ($hr -eq 0) {
    $props = New-Object Dwm+PROPS
    $props.dwFlags = [Dwm]::DWM_TNP_RECTDESTINATION -bor [Dwm]::DWM_TNP_OPACITY -bor [Dwm]::DWM_TNP_VISIBLE
    $props.rcDestination = New-Object Dwm+RECT
    $props.rcDestination.left = 0; $props.rcDestination.top = 0
    $props.rcDestination.right = $form.Width; $props.rcDestination.bottom = $form.Height
    $props.opacity = 255; $props.fVisible = $true
    $upd = [Dwm]::DwmUpdateThumbnailProperties($thumb, [ref]$props)
    Write-Output ("UPDATE hr=" + $upd)
}
Start-Sleep -Milliseconds 800
$bmp = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($form.Location, [System.Drawing.Point]::Empty, $form.Size)
$g.Dispose()
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
Write-Output ("SAVED " + $Out)
if ($thumb -ne [IntPtr]::Zero) { [Dwm]::DwmUnregisterThumbnail($thumb) | Out-Null }
$form.Close()
