# Brings the Reclaimed Unreal Editor window to the foreground (the editor throttles to ~3 fps in the background).
Add-Type @"
using System; using System.Runtime.InteropServices;
public class Fg { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
[DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }
"@
$h = (Get-Process UnrealEditor | Where-Object MainWindowTitle -like 'Reclaimed*').MainWindowHandle
[Fg]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [Fg]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)  # ALT tap unlocks SetForegroundWindow
[Fg]::ShowWindow($h, 9) | Out-Null
[Fg]::SetForegroundWindow($h)
