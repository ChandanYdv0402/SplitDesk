// SplitDesk - independent virtual desktops for each display on Windows
// (like macOS "Displays have separate Spaces").
//
// Build:  build.bat   (uses the C# compiler that ships with Windows / .NET Framework 4.x)
//
// How it works: every display keeps its own "current desktop" number. Switching a display
// hides (SW_HIDE) the windows that are on that display and shows the windows that belong to
// the target desktop of that display. Other displays are not touched. A recovery file lists
// every hidden window so they can always be brought back, even after a crash.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

// Version and product information: VersionInfo.cs (generated from version.txt / product.txt).

namespace SplitDesk
{
    // ------------------------------------------------------------------ Win32
    static class Native
    {
        public const int SW_HIDE = 0;
        public const int SW_SHOWNA = 8;
        public const int GWL_STYLE = -16;
        public const int GWL_EXSTYLE = -20;
        public const long WS_CHILD = 0x40000000L;
        public const long WS_CAPTION = 0x00C00000L;
        public const long WS_EX_TOOLWINDOW = 0x00000080L;
        public const long WS_EX_APPWINDOW = 0x00040000L;
        public const long WS_EX_NOACTIVATE = 0x08000000L;
        public const long WS_EX_TOPMOST = 0x00000008L;
        public const long WS_EX_TRANSPARENT = 0x00000020L;
        public const uint GW_OWNER = 4;
        public const uint GA_ROOTOWNER = 3;
        public const uint MONITOR_DEFAULTTONEAREST = 2;
        public const int WM_HOTKEY = 0x0312;
        public const int WM_QUERYENDSESSION = 0x0011;
        public const uint MOD_ALT = 0x1;
        public const uint MOD_CONTROL = 0x2;
        public const uint MOD_SHIFT = 0x4;
        public const uint MOD_WIN = 0x8;
        public const uint MOD_NOREPEAT = 0x4000;
        public const uint VK_LEFT = 0x25;
        public const uint VK_RIGHT = 0x27;
        public const int DWMWA_CLOAKED = 14;
        public const int DWMWA_WINDOW_CORNER_PREFERENCE = 33;

        [StructLayout(LayoutKind.Sequential)]
        public struct RECT
        {
            public int Left;
            public int Top;
            public int Right;
            public int Bottom;
            public int Width { get { return Right - Left; } }
            public int Height { get { return Bottom - Top; } }
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct POINT
        {
            public int X;
            public int Y;
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        public struct MONITORINFOEX
        {
            public int cbSize;
            public RECT rcMonitor;
            public RECT rcWork;
            public uint dwFlags;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)]
            public string szDevice;
        }

        public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
        public delegate bool MonitorEnumProc(IntPtr hMonitor, IntPtr hdc, ref RECT rect, IntPtr data);

        [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc callback, IntPtr lParam);
        [DllImport("user32.dll")] public static extern bool EnumDisplayMonitors(IntPtr hdc, IntPtr clip, MonitorEnumProc callback, IntPtr data);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool GetMonitorInfo(IntPtr hMonitor, ref MONITORINFOEX info);
        [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr hWnd, uint flags);
        [DllImport("user32.dll")] public static extern IntPtr MonitorFromPoint(POINT pt, uint flags);
        [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT pt);
        [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool IsHungAppWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr hWnd, uint cmd);
        [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr hWnd, uint flags);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindow(string className, string windowName);
        [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] static extern IntPtr GetWindowLongPtr64(IntPtr hWnd, int index);
        [DllImport("user32.dll", EntryPoint = "GetWindowLongW")] static extern int GetWindowLong32(IntPtr hWnd, int index);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder text, int max);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int max);
        [DllImport("user32.dll")] public static extern int GetWindowTextLength(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
        [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
        [DllImport("user32.dll")] public static extern bool RegisterHotKey(IntPtr hWnd, int id, uint modifiers, uint vk);
        [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr hWnd, int id);
        [DllImport("user32.dll")] public static extern bool DestroyIcon(IntPtr hIcon);
        [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
        [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr hWnd, int attribute, out int value, int size);
        [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr hWnd, int attribute, ref int value, int size);

        public static long GetWindowLong(IntPtr hWnd, int index)
        {
            if (IntPtr.Size == 8)
            {
                return GetWindowLongPtr64(hWnd, index).ToInt64();
            }
            return GetWindowLong32(hWnd, index);
        }

        public static string ClassOf(IntPtr hWnd)
        {
            var sb = new StringBuilder(256);
            GetClassName(hWnd, sb, sb.Capacity);
            return sb.ToString();
        }

        public static string TitleOf(IntPtr hWnd)
        {
            int length = GetWindowTextLength(hWnd);
            if (length <= 0)
            {
                return "";
            }
            var sb = new StringBuilder(length + 1);
            GetWindowText(hWnd, sb, sb.Capacity);
            return sb.ToString();
        }

        public static uint PidOf(IntPtr hWnd)
        {
            uint pid;
            GetWindowThreadProcessId(hWnd, out pid);
            return pid;
        }

        public static bool IsCloaked(IntPtr hWnd)
        {
            int cloaked;
            try
            {
                if (DwmGetWindowAttribute(hWnd, DWMWA_CLOAKED, out cloaked, 4) == 0)
                {
                    return cloaked != 0;
                }
            }
            catch (Exception)
            {
            }
            return false;
        }
    }

    // ------------------------------------------------------------------ Settings
    class Settings
    {
        public static readonly string Dir = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "SplitDesk");
        public static readonly string FilePath = Path.Combine(Dir, "settings.ini");

        public int Desktops = 4;
        public uint SwitchMods = Native.MOD_CONTROL | Native.MOD_ALT;
        public uint MoveMods = Native.MOD_CONTROL | Native.MOD_ALT | Native.MOD_SHIFT;
        public string SwitchModsText = "Ctrl+Alt";
        public string MoveModsText = "Ctrl+Alt+Shift";
        public uint PinVk = 'P';
        public string PinKeyText = "P";
        public bool UseCursorDisplay = true;
        public bool ShowOverlay = true;
        public bool WrapAround = true;
        public bool FollowMovedWindow = false;
        public bool Animate = true;
        public int AnimationMs = 450;
        public int OverviewMs = 420;
        public int SettleMs = 45;

        const string DefaultText =
@"; SplitDesk settings. Edit, save, then choose ""Reload settings"" in the tray menu.

; Number of independent desktops on EACH display (1-9)
Desktops=4

; Modifier keys for switching:  <SwitchModifiers>+1..9  and  <SwitchModifiers>+Left/Right
; Any combination of Ctrl, Alt, Shift, Win  (for example Ctrl+Win or Alt+Shift).
; Note: on keyboards with an AltGr key, Ctrl+Alt+number may clash with typing symbols.
SwitchModifiers=Ctrl+Alt

; Modifier keys for sending the active window to another desktop of its display
MoveModifiers=Ctrl+Alt+Shift

; Key pressed with SwitchModifiers to pin/unpin the active window (shown on every desktop of its display)
PinKey=P

; Which display a switch hotkey acts on:
;   cursor = the display under the mouse pointer
;   focus  = the display of the active window
TargetDisplay=cursor

; Show the on-screen ""Desktop N"" indicator when switching
ShowOverlay=true

; Next/previous wraps from the last desktop to the first and back
WrapAround=true

; When sending a window to another desktop, also switch that display to it
FollowMovedWindow=false

; Animations like macOS (spring easing): desktop slide length, overview open length (ms),
; and how long to let apps repaint before the slide starts
Animate=true
AnimationMs=450
OverviewMs=420
SettleMs=45
";

        public static Settings Load()
        {
            var settings = new Settings();
            try
            {
                Directory.CreateDirectory(Dir);
                if (!File.Exists(FilePath))
                {
                    File.WriteAllText(FilePath, DefaultText);
                }
                foreach (string raw in File.ReadAllLines(FilePath))
                {
                    string line = raw.Trim();
                    if (line.Length == 0 || line.StartsWith(";") || line.StartsWith("#"))
                    {
                        continue;
                    }
                    int eq = line.IndexOf('=');
                    if (eq < 0)
                    {
                        continue;
                    }
                    string key = line.Substring(0, eq).Trim().ToLowerInvariant();
                    string value = line.Substring(eq + 1).Trim();
                    settings.Apply(key, value);
                }
            }
            catch (Exception ex)
            {
                Program.Log("Settings: " + ex);
            }
            return settings;
        }

        void Apply(string key, string value)
        {
            uint mods;
            switch (key)
            {
                case "desktops":
                    int n;
                    if (int.TryParse(value, out n))
                    {
                        Desktops = Math.Max(1, Math.Min(9, n));
                    }
                    break;
                case "switchmodifiers":
                    if (TryParseMods(value, out mods))
                    {
                        SwitchMods = mods;
                        SwitchModsText = value;
                    }
                    break;
                case "movemodifiers":
                    if (TryParseMods(value, out mods))
                    {
                        MoveMods = mods;
                        MoveModsText = value;
                    }
                    break;
                case "pinkey":
                    uint vk;
                    if (TryParseKey(value, out vk))
                    {
                        PinVk = vk;
                        PinKeyText = value.ToUpperInvariant();
                    }
                    break;
                case "targetdisplay":
                    UseCursorDisplay = !value.Equals("focus", StringComparison.OrdinalIgnoreCase);
                    break;
                case "showoverlay":
                    ShowOverlay = ParseBool(value, ShowOverlay);
                    break;
                case "wraparound":
                    WrapAround = ParseBool(value, WrapAround);
                    break;
                case "followmovedwindow":
                    FollowMovedWindow = ParseBool(value, FollowMovedWindow);
                    break;
                case "animate":
                    Animate = ParseBool(value, Animate);
                    break;
                case "animationms":
                    int ms;
                    if (int.TryParse(value, out ms))
                    {
                        AnimationMs = Math.Max(80, Math.Min(1500, ms));
                    }
                    break;
                case "settlems":
                    int settle;
                    if (int.TryParse(value, out settle))
                    {
                        SettleMs = Math.Max(0, Math.Min(1000, settle));
                    }
                    break;
                case "overviewms":
                    int overviewMs;
                    if (int.TryParse(value, out overviewMs))
                    {
                        OverviewMs = Math.Max(80, Math.Min(1500, overviewMs));
                    }
                    break;
            }
        }

        // Writes one "Key=Value" line into settings.ini (replacing it if present).
        public static void SaveValue(string key, string value)
        {
            try
            {
                Directory.CreateDirectory(Dir);
                List<string> lines = File.Exists(FilePath) ? File.ReadAllLines(FilePath).ToList() : new List<string>();
                bool found = false;
                for (int i = 0; i < lines.Count; i++)
                {
                    string t = lines[i].Trim();
                    if (t.StartsWith(key + "=", StringComparison.OrdinalIgnoreCase))
                    {
                        lines[i] = key + "=" + value;
                        found = true;
                    }
                }
                if (!found)
                {
                    lines.Add(key + "=" + value);
                }
                File.WriteAllLines(FilePath, lines);
            }
            catch (Exception ex)
            {
                Program.Log("SaveValue: " + ex.Message);
            }
        }

        static bool ParseBool(string value, bool fallback)
        {
            string v = value.ToLowerInvariant();
            if (v == "true" || v == "1" || v == "yes" || v == "on")
            {
                return true;
            }
            if (v == "false" || v == "0" || v == "no" || v == "off")
            {
                return false;
            }
            return fallback;
        }

        static bool TryParseMods(string text, out uint mods)
        {
            mods = 0;
            foreach (string part in text.Split('+'))
            {
                string p = part.Trim().ToLowerInvariant();
                if (p == "ctrl" || p == "control")
                {
                    mods |= Native.MOD_CONTROL;
                }
                else if (p == "alt")
                {
                    mods |= Native.MOD_ALT;
                }
                else if (p == "shift")
                {
                    mods |= Native.MOD_SHIFT;
                }
                else if (p == "win" || p == "windows")
                {
                    mods |= Native.MOD_WIN;
                }
                else if (p.Length > 0)
                {
                    return false;
                }
            }
            return mods != 0;
        }

        static bool TryParseKey(string text, out uint vk)
        {
            vk = 0;
            string t = text.Trim().ToUpperInvariant();
            if (t.Length == 1 && char.IsLetterOrDigit(t[0]))
            {
                vk = t[0];
                return true;
            }
            int f;
            if (t.StartsWith("F") && int.TryParse(t.Substring(1), out f) && f >= 1 && f <= 24)
            {
                vk = (uint)(0x70 + f - 1);
                return true;
            }
            return false;
        }
    }

    // ------------------------------------------------------------------ Model
    class Display
    {
        public IntPtr Handle;
        public string Device;
        public Native.RECT Bounds;
        public Native.RECT Work;
        public int Number;
    }

    class HiddenWindow
    {
        public IntPtr Hwnd;
        public uint Pid;
        public string ClassName;
        public string Device;
        public int Desktop;
        public int Order;
        public bool WasForeground;
    }

    // ------------------------------------------------------------------ Core logic
    class DeskManager
    {
        public readonly Dictionary<string, int> Current = new Dictionary<string, int>();
        public readonly List<HiddenWindow> Hidden = new List<HiddenWindow>();
        public readonly HashSet<IntPtr> Pinned = new HashSet<IntPtr>();
        public Settings Settings;
        public string RecoveryPath;

        // Self-test only: when set, ONLY windows accepted by this filter are managed.
        public Func<IntPtr, bool> TestFilter;

        readonly uint ownPid = (uint)Process.GetCurrentProcess().Id;

        static readonly HashSet<string> ShellClasses = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
            "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow",
            "TopLevelWindowForOverflowXamlIsland", "NotifyIconOverflowWindow",
            "#32768", "tooltips_class32", "ForegroundStaging", "MultitaskingViewFrame",
            "TaskListThumbnailWnd", "ApplicationManager_ImmersiveShellWindow",
            "EdgeUiInputTopWndClass", "Shell_InputSwitchTopLevelWindow", "SysShadow",
            "Windows.Internal.Shell.TabProxyWindow", "ThumbnailDeviceHelperWnd"
        };

        public DeskManager(Settings settings, string recoveryPath)
        {
            Settings = settings;
            RecoveryPath = recoveryPath;
        }

        // ---- displays
        public List<Display> GetDisplays()
        {
            var list = new List<Display>();
            Native.EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero,
                (IntPtr hMon, IntPtr hdc, ref Native.RECT rect, IntPtr data) =>
                {
                    Display d = InfoOf(hMon);
                    if (d != null)
                    {
                        list.Add(d);
                    }
                    return true;
                },
                IntPtr.Zero);
            list = list.OrderBy(d => d.Bounds.Left).ThenBy(d => d.Bounds.Top).ToList();
            for (int i = 0; i < list.Count; i++)
            {
                list[i].Number = i + 1;
            }
            return list;
        }

        static Display InfoOf(IntPtr hMon)
        {
            if (hMon == IntPtr.Zero)
            {
                return null;
            }
            var info = new Native.MONITORINFOEX();
            info.cbSize = Marshal.SizeOf(typeof(Native.MONITORINFOEX));
            if (!Native.GetMonitorInfo(hMon, ref info))
            {
                return null;
            }
            var d = new Display();
            d.Handle = hMon;
            d.Device = info.szDevice;
            d.Bounds = info.rcMonitor;
            d.Work = info.rcWork;
            return d;
        }

        public Display FindDisplay(string device)
        {
            return GetDisplays().FirstOrDefault(d => d.Device == device);
        }

        public string DeviceOfWindow(IntPtr hWnd)
        {
            Display d = InfoOf(Native.MonitorFromWindow(hWnd, Native.MONITOR_DEFAULTTONEAREST));
            return d == null ? null : d.Device;
        }

        public string DeviceAtCursor()
        {
            Native.POINT pt;
            Native.GetCursorPos(out pt);
            Display d = InfoOf(Native.MonitorFromPoint(pt, Native.MONITOR_DEFAULTTONEAREST));
            return d == null ? null : d.Device;
        }

        public string TargetDevice()
        {
            if (!Settings.UseCursorDisplay)
            {
                IntPtr fg = ActiveRootWindow();
                if (fg != IntPtr.Zero)
                {
                    return DeviceOfWindow(fg);
                }
            }
            return DeviceAtCursor();
        }

        public int GetCurrent(string device)
        {
            int value;
            if (device == null)
            {
                return 0;
            }
            if (!Current.TryGetValue(device, out value))
            {
                value = 0;
                Current[device] = 0;
            }
            return value;
        }

        // ---- which windows we manage
        public bool IsManageable(IntPtr hWnd)
        {
            if (hWnd == IntPtr.Zero || !Native.IsWindowVisible(hWnd))
            {
                return false;
            }
            if (TestFilter != null)
            {
                if (!TestFilter(hWnd))
                {
                    return false;
                }
            }
            else if (Native.PidOf(hWnd) == ownPid)
            {
                return false;
            }

            long style = Native.GetWindowLong(hWnd, Native.GWL_STYLE);
            long exStyle = Native.GetWindowLong(hWnd, Native.GWL_EXSTYLE);
            if ((style & Native.WS_CHILD) != 0)
            {
                return false;
            }
            bool appWindow = (exStyle & Native.WS_EX_APPWINDOW) != 0;
            bool toolWindow = (exStyle & Native.WS_EX_TOOLWINDOW) != 0;
            if ((exStyle & Native.WS_EX_NOACTIVATE) != 0 && !appWindow)
            {
                return false;
            }
            if (Native.IsCloaked(hWnd))
            {
                return false; // e.g. on another native Windows virtual desktop
            }
            if (ShellClasses.Contains(Native.ClassOf(hWnd)))
            {
                return false;
            }
            Native.RECT r;
            if (!Native.GetWindowRect(hWnd, out r) || r.Width <= 0 || r.Height <= 0)
            {
                return false;
            }

            IntPtr owner = Native.GetWindow(hWnd, Native.GW_OWNER);
            if (owner == IntPtr.Zero)
            {
                if (toolWindow && !appWindow)
                {
                    return false;
                }
                if (!appWindow && Native.GetWindowTextLength(hWnd) == 0)
                {
                    return false;
                }
                return true;
            }
            // Owned windows (dialogs, palettes) travel with their app if they have a title bar.
            return (style & Native.WS_CAPTION) == Native.WS_CAPTION;
        }

        public IntPtr ActiveRootWindow()
        {
            IntPtr fg = Native.GetForegroundWindow();
            if (fg == IntPtr.Zero)
            {
                return IntPtr.Zero;
            }
            IntPtr root = Native.GetAncestor(fg, Native.GA_ROOTOWNER);
            if (root != IntPtr.Zero && IsManageable(root))
            {
                return root;
            }
            return IsManageable(fg) ? fg : IntPtr.Zero;
        }

        public List<IntPtr> VisibleWindowsOn(string device)
        {
            var result = new List<IntPtr>();
            Native.EnumWindows((h, l) =>
            {
                if (IsManageable(h) && DeviceOfWindow(h) == device)
                {
                    result.Add(h); // EnumWindows returns top-most first
                }
                return true;
            }, IntPtr.Zero);
            return result;
        }

        bool HideAndTrack(IntPtr hWnd, string device, int desktop, int order, bool wasForeground)
        {
            if (Native.IsHungAppWindow(hWnd))
            {
                return false;
            }
            Native.ShowWindow(hWnd, Native.SW_HIDE);
            if (Native.IsWindowVisible(hWnd))
            {
                return false; // could not hide (for example an app running as administrator)
            }
            var w = new HiddenWindow();
            w.Hwnd = hWnd;
            w.Pid = Native.PidOf(hWnd);
            w.ClassName = Native.ClassOf(hWnd);
            w.Device = device;
            w.Desktop = desktop;
            w.Order = order;
            w.WasForeground = wasForeground;
            Hidden.Add(w);
            return true;
        }

        bool StillSameWindow(HiddenWindow w)
        {
            return Native.IsWindow(w.Hwnd)
                && Native.PidOf(w.Hwnd) == w.Pid
                && Native.ClassOf(w.Hwnd) == w.ClassName;
        }

        // ---- operations
        public bool Switch(string device, int target)
        {
            if (device == null)
            {
                return false;
            }
            Reconcile();
            bool foregroundHidden;
            bool changed;
            IntPtr focus = SwitchWindows(device, target, out foregroundHidden, out changed);
            if (changed)
            {
                FocusAfterSwitch(focus, foregroundHidden);
            }
            return changed;
        }

        // Hides this display's windows and shows the target desktop's windows. Does not touch the
        // keyboard focus, so it can run on a worker thread while the slide animation plays.
        public IntPtr SwitchWindows(string device, int target, out bool foregroundHidden, out bool changed)
        {
            foregroundHidden = false;
            changed = false;
            int current = GetCurrent(device);
            if (device == null || target < 0 || target >= Settings.Desktops || target == current)
            {
                return IntPtr.Zero;
            }

            IntPtr foreground = Native.GetForegroundWindow();
            IntPtr foregroundRoot = Native.GetAncestor(foreground, Native.GA_ROOTOWNER);

            int order = 0;
            foreach (IntPtr h in VisibleWindowsOn(device))
            {
                if (Pinned.Contains(h))
                {
                    continue;
                }
                bool isFg = h == foreground || h == foregroundRoot;
                if (HideAndTrack(h, device, current, order, isFg))
                {
                    order++;
                    if (isFg)
                    {
                        foregroundHidden = true;
                    }
                }
            }

            List<HiddenWindow> toShow = Hidden
                .Where(x => x.Device == device && x.Desktop == target)
                .OrderByDescending(x => x.Order)
                .ToList();
            foreach (HiddenWindow w in toShow)
            {
                Hidden.Remove(w);
                if (StillSameWindow(w))
                {
                    Native.ShowWindow(w.Hwnd, Native.SW_SHOWNA); // keeps minimized/maximized state
                }
            }
            Current[device] = target;
            changed = true;
            SaveRecovery();

            HiddenWindow focus = toShow.FirstOrDefault(x => x.WasForeground && Native.IsWindow(x.Hwnd) && !Native.IsIconic(x.Hwnd));
            if (focus == null)
            {
                focus = toShow
                    .Where(x => Native.IsWindow(x.Hwnd) && !Native.IsIconic(x.Hwnd))
                    .OrderBy(x => x.Order)
                    .FirstOrDefault();
            }
            return focus == null ? IntPtr.Zero : focus.Hwnd;
        }

        public void FocusAfterSwitch(IntPtr focus, bool foregroundHidden)
        {
            if (focus != IntPtr.Zero)
            {
                Native.SetForegroundWindow(focus);
            }
            else if (foregroundHidden)
            {
                IntPtr desktopWindow = Native.FindWindow("Progman", null);
                if (desktopWindow != IntPtr.Zero)
                {
                    Native.SetForegroundWindow(desktopWindow);
                }
            }
        }

        // Sends a window (with its owned dialogs) to another desktop of the display it is on.
        // Returns the display device, or null if nothing was moved.
        public string MoveWindow(IntPtr hWnd, int target)
        {
            if (hWnd == IntPtr.Zero || !IsManageable(hWnd))
            {
                return null;
            }
            Reconcile();
            string device = DeviceOfWindow(hWnd);
            int current = GetCurrent(device);
            if (target < 0 || target >= Settings.Desktops || target == current)
            {
                return null;
            }

            List<IntPtr> group = VisibleWindowsOn(device)
                .Where(w => w == hWnd || Native.GetAncestor(w, Native.GA_ROOTOWNER) == hWnd)
                .ToList();
            if (group.Count == 0)
            {
                group.Add(hWnd);
            }

            // Place the moved window on top of the target desktop's stack.
            foreach (HiddenWindow existing in Hidden.Where(x => x.Device == device && x.Desktop == target))
            {
                existing.WasForeground = false;
            }
            int top = Hidden
                .Where(x => x.Device == device && x.Desktop == target)
                .Select(x => x.Order)
                .DefaultIfEmpty(0)
                .Min();
            int order = top - group.Count - 1;
            bool any = false;
            foreach (IntPtr w in group)
            {
                Pinned.Remove(w);
                if (HideAndTrack(w, device, target, order, w == hWnd))
                {
                    any = true;
                }
                order++;
            }
            SaveRecovery();
            if (!any)
            {
                return null;
            }
            if (Settings.FollowMovedWindow)
            {
                Switch(device, target);
            }
            return device;
        }

        public bool TogglePin(IntPtr hWnd)
        {
            if (Pinned.Contains(hWnd))
            {
                Pinned.Remove(hWnd);
                return false;
            }
            Pinned.Add(hWnd);
            return true;
        }

        // New position of desktop 'index' after moving desktop 'from' to position 'to'.
        public static int MapReorder(int index, int from, int to)
        {
            if (index == from)
            {
                return to;
            }
            if (from < to && index > from && index <= to)
            {
                return index - 1;
            }
            if (from > to && index >= to && index < from)
            {
                return index + 1;
            }
            return index;
        }

        // Rearranges the desktops of one display; windows stay with their desktop.
        public void ReorderDesktops(string device, int from, int to)
        {
            if (from == to || from < 0 || to < 0 || from >= Settings.Desktops || to >= Settings.Desktops)
            {
                return;
            }
            foreach (HiddenWindow w in Hidden.Where(x => x.Device == device))
            {
                w.Desktop = MapReorder(w.Desktop, from, to);
            }
            Current[device] = MapReorder(GetCurrent(device), from, to);
            SaveRecovery();
        }

        // Cleans up the bookkeeping: closed windows, windows an app showed again by itself,
        // and windows that belonged to a display that has been disconnected.
        public void Reconcile()
        {
            var devices = new HashSet<string>(GetDisplays().Select(d => d.Device));
            foreach (HiddenWindow w in Hidden.ToList())
            {
                if (!StillSameWindow(w))
                {
                    Hidden.Remove(w);
                }
                else if (Native.IsWindowVisible(w.Hwnd))
                {
                    Hidden.Remove(w); // the app re-showed it; it now lives on the visible desktop
                }
                else if (!devices.Contains(w.Device))
                {
                    Hidden.Remove(w);
                    Native.ShowWindow(w.Hwnd, Native.SW_SHOWNA);
                }
            }
            foreach (string key in Current.Keys.ToList())
            {
                if (!devices.Contains(key))
                {
                    Current.Remove(key);
                }
            }
            Pinned.RemoveWhere(h => !Native.IsWindow(h));
            SaveRecovery();
        }

        public int RestoreAll()
        {
            int count = 0;
            foreach (HiddenWindow w in Hidden.OrderByDescending(x => x.Order))
            {
                if (StillSameWindow(w) && !Native.IsWindowVisible(w.Hwnd))
                {
                    Native.ShowWindow(w.Hwnd, Native.SW_SHOWNA);
                    count++;
                }
            }
            Hidden.Clear();
            Current.Clear();
            SaveRecovery();
            return count;
        }

        public void SaveRecovery()
        {
            try
            {
                if (Hidden.Count == 0)
                {
                    if (File.Exists(RecoveryPath))
                    {
                        File.Delete(RecoveryPath);
                    }
                    return;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(RecoveryPath));
                File.WriteAllLines(RecoveryPath, Hidden.Select(w =>
                    w.Hwnd.ToInt64() + "|" + w.Pid + "|" + w.ClassName));
            }
            catch (Exception ex)
            {
                Program.Log("SaveRecovery: " + ex.Message);
            }
        }

        // Shows windows left hidden by a previous SplitDesk session that did not exit cleanly.
        public int RecoverFromFile()
        {
            int count = 0;
            try
            {
                if (!File.Exists(RecoveryPath))
                {
                    return 0;
                }
                foreach (string line in File.ReadAllLines(RecoveryPath))
                {
                    string[] parts = line.Split(new[] { '|' }, 3);
                    long handle;
                    uint pid;
                    if (parts.Length < 3 || !long.TryParse(parts[0], out handle) || !uint.TryParse(parts[1], out pid))
                    {
                        continue;
                    }
                    var h = new IntPtr(handle);
                    if (Native.IsWindow(h) && Native.PidOf(h) == pid && Native.ClassOf(h) == parts[2]
                        && !Native.IsWindowVisible(h))
                    {
                        Native.ShowWindow(h, Native.SW_SHOWNA);
                        count++;
                    }
                }
                File.Delete(RecoveryPath);
            }
            catch (Exception ex)
            {
                Program.Log("RecoverFromFile: " + ex.Message);
            }
            return count;
        }
    }

    // ------------------------------------------------------------------ On-screen indicator
    class Overlay : Form
    {
        string caption = "";
        string mainText = "";
        int dotCount;
        int activeDot;
        float scale = 1f;
        int ticks;
        readonly System.Windows.Forms.Timer timer;

        public Overlay()
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            TopMost = true;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Color.FromArgb(30, 30, 30);
            DoubleBuffered = true;
            Text = "SplitDesk";
            timer = new System.Windows.Forms.Timer();
            timer.Interval = 30;
            timer.Tick += OnTick;
        }

        protected override bool ShowWithoutActivation
        {
            get { return true; }
        }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= (int)(Native.WS_EX_TOOLWINDOW | Native.WS_EX_NOACTIVATE
                    | Native.WS_EX_TRANSPARENT | Native.WS_EX_TOPMOST);
                return cp;
            }
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            try
            {
                int round = 2;
                Native.DwmSetWindowAttribute(Handle, Native.DWMWA_WINDOW_CORNER_PREFERENCE, ref round, 4);
            }
            catch (Exception)
            {
            }
        }

        public void ShowOn(Display display, string captionText, string main, int dots, int active)
        {
            if (display == null)
            {
                return;
            }
            using (Graphics g = CreateGraphics())
            {
                scale = g.DpiX / 96f;
            }
            caption = captionText;
            mainText = main;
            dotCount = dots;
            activeDot = active;
            int width = (int)(300 * scale);
            int height = (int)((dots > 0 ? 130 : 100) * scale);
            Native.RECT work = display.Work;
            Bounds = new Rectangle(
                work.Left + (work.Width - width) / 2,
                work.Top + (int)(work.Height * 0.72) - height / 2,
                width,
                height);
            ticks = 0;
            Opacity = 0.94;
            if (!Visible)
            {
                Show();
            }
            Invalidate();
            timer.Start();
        }

        void OnTick(object sender, EventArgs e)
        {
            ticks++;
            if (ticks < 28)
            {
                return;
            }
            double next = Opacity - 0.09;
            if (next <= 0.05)
            {
                timer.Stop();
                Hide();
                return;
            }
            Opacity = next;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            g.Clear(BackColor);
            float s = scale;
            var center = new StringFormat();
            center.Alignment = StringAlignment.Center;
            center.LineAlignment = StringAlignment.Center;
            using (var captionFont = new Font("Segoe UI", 14 * s, FontStyle.Regular, GraphicsUnit.Pixel))
            using (var mainFont = new Font("Segoe UI Semibold", 30 * s, FontStyle.Regular, GraphicsUnit.Pixel))
            using (var captionBrush = new SolidBrush(Color.FromArgb(170, 170, 170)))
            using (var dimBrush = new SolidBrush(Color.FromArgb(85, 85, 85)))
            {
                g.DrawString(caption, captionFont, captionBrush, new RectangleF(0, 10 * s, Width, 24 * s), center);
                g.DrawString(mainText, mainFont, Brushes.White, new RectangleF(0, 34 * s, Width, 46 * s), center);
                if (dotCount > 0)
                {
                    float d = 10 * s;
                    float gap = 10 * s;
                    float total = dotCount * d + (dotCount - 1) * gap;
                    float x = (Width - total) / 2f;
                    float y = Height - 30 * s;
                    for (int i = 0; i < dotCount; i++)
                    {
                        g.FillEllipse(i == activeDot ? Brushes.White : dimBrush, x + i * (d + gap), y, d, d);
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ Hotkey sink
    class HotkeyWindow : NativeWindow
    {
        readonly TrayApp app;

        public HotkeyWindow(TrayApp owner)
        {
            app = owner;
            var cp = new CreateParams();
            cp.Caption = "SplitDesk.Hotkeys";
            CreateHandle(cp); // hidden top-level window, also receives WM_QUERYENDSESSION
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == Native.WM_HOTKEY)
            {
                app.OnHotkey(m.WParam.ToInt32());
            }
            else if (m.Msg == Native.WM_QUERYENDSESSION)
            {
                // Show everything before sign-out/shutdown so "save changes?" prompts are visible.
                app.EmergencyRestore();
            }
            base.WndProc(ref m);
        }
    }

    // ------------------------------------------------------------------ Tray application
    class TrayApp : ApplicationContext
    {
        const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
        const int IdPin = 301;
        const int IdOverview = 205;
        const int IdDown = 206;

        Settings settings;
        readonly DeskManager manager;
        readonly NotifyIcon tray;
        readonly ContextMenuStrip menu;
        readonly HotkeyWindow hotkeys;
        readonly Overlay overlay;
        readonly SlideOverlay slide;
        readonly ThumbCache thumbs = new ThumbCache();
        readonly List<Overview> overviews = new List<Overview>();
        bool closingOverviews;
        bool busy;
        readonly Queue<int> pendingHotkeys = new Queue<int>();
        readonly System.Windows.Forms.Timer displayTimer;
        readonly List<int> registered = new List<int>();
        List<string> failedHotkeys = new List<string>();
        IntPtr currentIconHandle = IntPtr.Zero;
        bool exiting;

        public TrayApp()
        {
            settings = Settings.Load();
            manager = new DeskManager(settings, Path.Combine(Settings.Dir, "hidden-windows.txt"));
            int recovered = manager.RecoverFromFile();

            overlay = new Overlay();
            slide = new SlideOverlay();
            hotkeys = new HotkeyWindow(this);

            menu = new ContextMenuStrip();
            menu.Opening += (s, e) =>
            {
                RebuildMenu();
                e.Cancel = false;
            };
            tray = new NotifyIcon();
            tray.ContextMenuStrip = menu;
            tray.MouseUp += (s, e) =>
            {
                if (e.Button == MouseButtons.Left)
                {
                    ShowTrayMenu();
                }
            };
            RebuildMenu();

            displayTimer = new System.Windows.Forms.Timer();
            displayTimer.Interval = 3000; // wait for displays to settle (sleep/resume, docking)
            displayTimer.Tick += (s, e) =>
            {
                displayTimer.Stop();
                manager.Reconcile();
                UpdateTray();
                WarmCaches();
            };
            SystemEvents.DisplaySettingsChanged += OnDisplaySettingsChanged;
            Application.ApplicationExit += (s, e) => Shutdown();

            RegisterHotkeys();
            UpdateTray();
            tray.Visible = true;
            Gfx.RunLater(1500, WarmCaches);
            ListenForExitSignal();

            string message = settings.SwitchModsText + "+1.." + Math.Min(9, settings.Desktops)
                + " switches the display under the mouse. Right-click this icon for options.";
            if (recovered > 0)
            {
                message += "\nRestored " + recovered + " window(s) left hidden by a previous session.";
            }
            if (failedHotkeys.Count > 0)
            {
                message += "\nThese hotkeys are taken by another app: " + string.Join(", ", failedHotkeys);
            }
            if (!Program.AutoStarted || recovered > 0 || failedHotkeys.Count > 0)
            {
                tray.ShowBalloonTip(5000, "SplitDesk is running", message,
                    failedHotkeys.Count > 0 ? ToolTipIcon.Warning : ToolTipIcon.Info);
            }
        }

        // The installer / "SplitDesk.exe --exit" signal this event to close SplitDesk cleanly.
        void ListenForExitSignal()
        {
            SynchronizationContext ui = SynchronizationContext.Current;
            var exitEvent = new EventWaitHandle(false, EventResetMode.AutoReset, Program.ExitEventName);
            var listener = new Thread(() =>
            {
                exitEvent.WaitOne();
                if (ui != null)
                {
                    ui.Post(_ => Shutdown(), null);
                }
            });
            listener.IsBackground = true;
            listener.Start();
        }

        void SetUpTouchpad()
        {
            if (!TouchpadGestures.HasPrecisionTouchpad())
            {
                MessageBox.Show("This PC does not have a precision touchpad, so there are no swipe gestures to set up.\n\n"
                    + "You can still use the keyboard shortcuts (tray menu > Hotkeys).", ProductInfo.Name);
                return;
            }
            if (settings.SwitchMods != (Native.MOD_CONTROL | Native.MOD_ALT))
            {
                MessageBox.Show("Automatic setup works with the default Ctrl+Alt shortcuts.\n\n"
                    + "In Settings > Touchpad > Advanced gestures, choose \"Custom shortcut\" for the 3/4-finger swipes and record "
                    + settings.SwitchModsText + " + arrow keys (swipe left = Right arrow, right = Left arrow, up = Up, down = Down).",
                    ProductInfo.Name);
                TouchpadGestures.OpenSettingsPage();
                return;
            }
            TouchpadGestures.Apply();
            MessageBox.Show("Touchpad swipes (3 and 4 fingers) now control SplitDesk:\n\n"
                + "  Swipe left / right - next / previous desktop on the display under the mouse\n"
                + "  Swipe up - overview of all displays\n"
                + "  Swipe down - close the overview (or show the desktop)\n\n"
                + "If the swipes do not respond yet, sign out of Windows and back in.\n"
                + "Uninstalling SplitDesk puts your previous gestures back.", ProductInfo.Name,
                MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        void ShowAbout()
        {
            MessageBox.Show(ProductInfo.Name + " " + ProductInfo.Version + "\n"
                + "Separate virtual desktops for each display, with macOS-style gestures.\n\n"
                + ProductInfo.Copyright
                + (string.IsNullOrEmpty(ProductInfo.Website) ? "" : "\n" + ProductInfo.Website)
                + "\n\nSettings: " + Settings.FilePath, "About " + ProductInfo.Name,
                MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        void ShowTrayMenu()
        {
            var method = typeof(NotifyIcon).GetMethod("ShowContextMenu",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
            if (method != null)
            {
                method.Invoke(tray, null);
            }
        }

        void OnDisplaySettingsChanged(object sender, EventArgs e)
        {
            displayTimer.Stop();
            displayTimer.Start();
        }

        // ---- hotkeys
        void RegisterHotkeys()
        {
            UnregisterHotkeys();
            failedHotkeys = new List<string>();
            int n = Math.Min(9, settings.Desktops);
            for (int i = 1; i <= n; i++)
            {
                Register(i, settings.SwitchMods, (uint)('0' + i), settings.SwitchModsText + "+" + i);
                Register(100 + i, settings.MoveMods, (uint)('0' + i), settings.MoveModsText + "+" + i);
            }
            Register(201, settings.SwitchMods, Native.VK_LEFT, settings.SwitchModsText + "+Left");
            Register(202, settings.SwitchMods, Native.VK_RIGHT, settings.SwitchModsText + "+Right");
            Register(203, settings.MoveMods, Native.VK_LEFT, settings.MoveModsText + "+Left");
            Register(204, settings.MoveMods, Native.VK_RIGHT, settings.MoveModsText + "+Right");
            Register(IdOverview, settings.SwitchMods, 0x26, settings.SwitchModsText + "+Up");
            Register(IdDown, settings.SwitchMods, 0x28, settings.SwitchModsText + "+Down");
            Register(IdPin, settings.SwitchMods, settings.PinVk, settings.SwitchModsText + "+" + settings.PinKeyText);
        }

        void Register(int id, uint mods, uint vk, string name)
        {
            if (Native.RegisterHotKey(hotkeys.Handle, id, mods | Native.MOD_NOREPEAT, vk))
            {
                registered.Add(id);
            }
            else
            {
                failedHotkeys.Add(name);
            }
        }

        void UnregisterHotkeys()
        {
            foreach (int id in registered)
            {
                Native.UnregisterHotKey(hotkeys.Handle, id);
            }
            registered.Clear();
        }

        int Step(int current, int delta)
        {
            int next = current + delta;
            if (settings.WrapAround)
            {
                return (next + settings.Desktops) % settings.Desktops;
            }
            return Math.Max(0, Math.Min(settings.Desktops - 1, next));
        }

        public void OnHotkey(int id)
        {
            if (busy)
            {
                if (pendingHotkeys.Count < 2)
                {
                    pendingHotkeys.Enqueue(id);
                }
                return;
            }
            try
            {
                if (id == IdOverview)
                {
                    ToggleOverview();
                    return;
                }
                if (id == IdDown)
                {
                    if (overviews.Count > 0)
                    {
                        CloseAllOverviews();
                    }
                    else
                    {
                        Gfx.ShowDesktopWhenReleased();
                    }
                    return;
                }
                CloseAllOverviews();
                if (id >= 1 && id <= 9)
                {
                    SwitchDisplay(manager.TargetDevice(), id - 1, 0);
                }
                else if (id == 201 || id == 202)
                {
                    string device = manager.TargetDevice();
                    SwitchDisplay(device, Step(manager.GetCurrent(device), id == 201 ? -1 : 1), id == 201 ? -1 : 1);
                }
                else if ((id >= 101 && id <= 109) || id == 203 || id == 204)
                {
                    IntPtr window = manager.ActiveRootWindow();
                    if (window == IntPtr.Zero)
                    {
                        ShowMessage(manager.DeviceAtCursor(), "Send window", "No window active");
                        return;
                    }
                    string device = manager.DeviceOfWindow(window);
                    int target = id <= 109 ? id - 101 : Step(manager.GetCurrent(device), id == 203 ? -1 : 1);
                    string moved = SlideOverlay.SendWindow(manager, manager.FindDisplay(device), window, target);
                    if (moved != null && !settings.FollowMovedWindow)
                    {
                        Display d = manager.FindDisplay(moved);
                        ShowOverlay(d, "Window sent  \u00B7  Display " + (d == null ? 0 : d.Number),
                            "\u2192 Desktop " + (target + 1), target);
                    }
                    else if (moved != null)
                    {
                        ShowState(moved);
                    }
                }
                else if (id == IdPin)
                {
                    IntPtr window = manager.ActiveRootWindow();
                    if (window == IntPtr.Zero)
                    {
                        ShowMessage(manager.DeviceAtCursor(), "Pin window", "No window active");
                        return;
                    }
                    bool pinned = manager.TogglePin(window);
                    Display d = manager.FindDisplay(manager.DeviceOfWindow(window));
                    ShowMessage(d == null ? null : d.Device,
                        pinned ? "On every desktop of Display " + d.Number : "Back to normal",
                        pinned ? "Pinned" : "Unpinned");
                }
                UpdateTray();
            }
            catch (Exception ex)
            {
                Program.Log("Hotkey " + id + ": " + ex);
            }
        }

        void SwitchDisplay(string device, int target, int direction)
        {
            Display display = manager.FindDisplay(device);
            if (display == null || busy)
            {
                return;
            }
            manager.Reconcile();
            int current = manager.GetCurrent(device);
            if (target < 0 || target >= settings.Desktops || target == current)
            {
                return;
            }
            if (direction == 0)
            {
                direction = target > current ? 1 : -1;
            }

            busy = true;
            bool animated = false;
            try
            {
                Rectangle area = Gfx.ToRectangle(display.Work);
                bool started = false;
                if (settings.Animate)
                {
                    try
                    {
                        started = slide.BeginFromScreen(area);
                    }
                    catch (Exception ex)
                    {
                        Program.Log("Slide begin: " + ex.Message);
                    }
                }

                if (!started)
                {
                    try
                    {
                        thumbs.StoreSmall(device, current, ScreenGrab.CaptureScaled(area, 640));
                    }
                    catch (Exception ex)
                    {
                        Program.Log("Capture: " + ex.Message);
                    }
                    manager.Switch(device, target);
                }
                else
                {
                    IntPtr focus = IntPtr.Zero;
                    bool foregroundHidden = false;
                    bool targetEmpty = !manager.Hidden.Any(w => w.Device == device && w.Desktop == target);
                    try
                    {
                        IntPtr wallpaperDc = targetEmpty ? Wallpaper.BaseFor(display).Dc : IntPtr.Zero;
                        slide.SlideWhileSwitching(
                            SlideOverlay.SnapshotKey(device, target, area),
                            wallpaperDc,
                            () =>
                            {
                                bool hidden;
                                bool changed;
                                focus = manager.SwitchWindows(device, target, out hidden, out changed);
                                foregroundHidden = hidden;
                            },
                            direction, settings.AnimationMs, settings.SettleMs);
                        animated = true;
                    }
                    catch (Exception ex)
                    {
                        Program.Log("Slide: " + ex.Message);
                        if (manager.GetCurrent(device) != target)
                        {
                            manager.Switch(device, target);
                        }
                    }
                    manager.FocusAfterSwitch(focus, foregroundHidden);
                    try
                    {
                        thumbs.StoreSmall(device, current, slide.SnapshotBefore(640));
                        slide.KeepBefore(SlideOverlay.SnapshotKey(device, current, area));
                    }
                    catch (Exception ex)
                    {
                        Program.Log("Snapshot: " + ex.Message);
                    }
                    finally
                    {
                        slide.End();
                    }
                }
            }
            finally
            {
                busy = false;
            }
            if (!animated)
            {
                ShowState(device);
            }
            UpdateTray();
            RunPendingHotkeys();
        }

        void WarmCaches()
        {
            try
            {
                Wallpaper.Warm(manager.GetDisplays());
                IntPtr slideHandle = slide.Handle;
            }
            catch (Exception ex)
            {
                Program.Log("Warm caches: " + ex.Message);
            }
        }

        void RunPendingHotkeys()
        {
            if (pendingHotkeys.Count > 0)
            {
                int next = pendingHotkeys.Dequeue();
                Gfx.RunLater(1, () => OnHotkey(next));
            }
        }

        // ---- Mission Control-style overview: opens on every display at once, each showing its own desktops
        void ToggleOverview()
        {
            if (overviews.Count > 0)
            {
                CloseAllOverviews();
                return;
            }
            manager.Reconcile();
            string focusDevice = manager.DeviceAtCursor();
            List<Display> displays = manager.GetDisplays();

            // The background is the cached blurred wallpaper, so nothing has to be photographed now -
            // except a desktop tile we have never seen (the current tiles are refreshed after opening).
            foreach (Display display in displays)
            {
                int current = manager.GetCurrent(display.Device);
                if (thumbs.Get(display.Device, current) == null)
                {
                    thumbs.StoreSmall(display.Device, current, ScreenGrab.CaptureScaled(Gfx.ToRectangle(display.Work), 640));
                }
            }

            Overview focusOverview = null;
            foreach (Display display in displays)
            {
                string device = display.Device;
                Overview opened = new Overview(manager, display, thumbs,
                    () => settings.Desktops,
                    index => Gfx.RunLater(15, () => SwitchDisplay(device, index, 0)),
                    () => AddDesktopFromOverview());
                opened.JoinGroup(() => CloseAllOverviews(), IsOverviewWindow);
                opened.FormClosed += (s, e) =>
                {
                    overviews.Remove(opened);
                    opened.Dispose();
                    UpdateTray();
                };
                overviews.Add(opened);
                if (device == focusDevice || focusOverview == null)
                {
                    focusOverview = opened;
                }
            }
            bool animate = settings.Animate;
            foreach (Overview opened in overviews.ToList())
            {
                opened.PrepareOpening(animate);
            }
            foreach (Overview opened in overviews.ToList())
            {
                opened.ShowLayers();
            }
            if (animate)
            {
                try
                {
                    Gfx.Flush();
                    Overview.AnimateGroup(overviews.ToList(), true, settings.OverviewMs);
                }
                catch (Exception ex)
                {
                    Program.Log("Overview open animation: " + ex.Message);
                }
            }
            if (focusOverview != null)
            {
                focusOverview.TakeFocus();
            }
            // Overviews are invisible to screen capture, so this photographs the real desktops.
            foreach (Display display in displays)
            {
                thumbs.StoreSmall(display.Device, manager.GetCurrent(display.Device),
                    ScreenGrab.CaptureScaled(Gfx.ToRectangle(display.Work), 640));
            }
            foreach (Overview opened in overviews.ToList())
            {
                opened.Invalidate();
            }
        }

        bool IsOverviewWindow(IntPtr hwnd)
        {
            return overviews.Any(o => !o.IsDisposed && o.Owns(hwnd));
        }

        void CloseAllOverviews()
        {
            CloseAllOverviews(settings.Animate && !exiting);
        }

        void CloseAllOverviews(bool animate)
        {
            if (closingOverviews || overviews.Count == 0)
            {
                return;
            }
            closingOverviews = true;
            try
            {
                List<Overview> open = overviews.Where(o => !o.IsDisposed).ToList();
                if (animate && open.Count > 0)
                {
                    try
                    {
                        Overview.AnimateGroup(open, false, settings.OverviewMs * 3 / 4);
                    }
                    catch (Exception ex)
                    {
                        Program.Log("Overview close animation: " + ex.Message);
                    }
                }
                foreach (Overview opened in open)
                {
                    if (!opened.IsDisposed)
                    {
                        opened.CloseOverview();
                    }
                }
                overviews.Clear();
            }
            finally
            {
                closingOverviews = false;
            }
        }

        bool AddDesktopFromOverview()
        {
            if (!AddDesktop())
            {
                return false;
            }
            foreach (Overview opened in overviews.ToList())
            {
                opened.RefreshLayout();
            }
            return true;
        }

        bool AddDesktop()
        {
            if (settings.Desktops >= 9)
            {
                return false;
            }
            settings.Desktops++;
            Settings.SaveValue("Desktops", settings.Desktops.ToString());
            RegisterHotkeys();
            UpdateTray();
            return true;
        }

        void ShowState(string device)
        {
            Display d = manager.FindDisplay(device);
            if (d == null)
            {
                return;
            }
            int current = manager.GetCurrent(device);
            ShowOverlay(d, "Display " + d.Number, "Desktop " + (current + 1), current);
        }

        void ShowOverlay(Display d, string caption, string main, int activeDot)
        {
            if (settings.ShowOverlay && d != null)
            {
                overlay.ShowOn(d, caption, main, settings.Desktops, activeDot);
            }
        }

        void ShowMessage(string device, string caption, string main)
        {
            Display d = device == null ? null : manager.FindDisplay(device);
            if (settings.ShowOverlay && d != null)
            {
                overlay.ShowOn(d, caption, main, 0, -1);
            }
        }

        // ---- tray icon
        void UpdateTray()
        {
            List<Display> displays = manager.GetDisplays();
            string tip = "SplitDesk";
            foreach (Display d in displays)
            {
                tip += "\nDisplay " + d.Number + ": Desktop " + (manager.GetCurrent(d.Device) + 1);
            }
            if (tip.Length > 63)
            {
                tip = tip.Substring(0, 63);
            }
            tray.Text = tip;

            string label = string.Concat(displays.Take(3).Select(d => (manager.GetCurrent(d.Device) + 1).ToString()));
            IntPtr newIcon = DrawIcon(label.Length == 0 ? "1" : label);
            tray.Icon = Icon.FromHandle(newIcon);
            if (currentIconHandle != IntPtr.Zero)
            {
                Native.DestroyIcon(currentIconHandle);
            }
            currentIconHandle = newIcon;
        }

        internal static IntPtr DrawIcon(string label)
        {
            int size = Math.Max(16, SystemInformation.SmallIconSize.Width);
            using (var bmp = new Bitmap(size, size))
            using (Graphics g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                g.Clear(Color.Transparent);
                int cells = label.Length;
                float cellWidth = size / (float)cells;
                float fontPx = cells == 1 ? size * 0.78f : (cells == 2 ? size * 0.66f : size * 0.5f);
                var center = new StringFormat();
                center.Alignment = StringAlignment.Center;
                center.LineAlignment = StringAlignment.Center;
                using (var font = new Font("Segoe UI", fontPx, FontStyle.Bold, GraphicsUnit.Pixel))
                using (var fill = new SolidBrush(Color.FromArgb(0, 120, 212)))
                {
                    for (int i = 0; i < cells; i++)
                    {
                        float pad = cells == 1 ? 0 : 0.5f;
                        var cell = new RectangleF(i * cellWidth + pad, 1, cellWidth - 2 * pad, size - 2);
                        using (GraphicsPath path = RoundedRect(cell, size * 0.18f))
                        {
                            g.FillPath(fill, path);
                        }
                        g.DrawString(label[i].ToString(), font, Brushes.White,
                            new RectangleF(cell.X, cell.Y + size * 0.03f, cell.Width, cell.Height), center);
                    }
                }
                return bmp.GetHicon();
            }
        }

        static GraphicsPath RoundedRect(RectangleF r, float radius)
        {
            var path = new GraphicsPath();
            float d = Math.Min(radius * 2, Math.Min(r.Width, r.Height));
            path.AddArc(r.X, r.Y, d, d, 180, 90);
            path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }

        // ---- menu
        void RebuildMenu()
        {
            menu.Items.Clear();
            var header = new ToolStripMenuItem(ProductInfo.Name + " " + ProductInfo.Version + " \u2013 separate desktops per display");
            header.Enabled = false;
            menu.Items.Add(header);
            menu.Items.Add(new ToolStripSeparator());

            foreach (Display display in manager.GetDisplays())
            {
                string device = display.Device;
                int current = manager.GetCurrent(device);
                var item = new ToolStripMenuItem("Display " + display.Number + "   (" + display.Bounds.Width + "\u00D7"
                    + display.Bounds.Height + ")   \u2013   Desktop " + (current + 1));
                for (int i = 0; i < settings.Desktops; i++)
                {
                    int index = i;
                    int count = manager.Hidden.Count(x => x.Device == device && x.Desktop == index);
                    string label = "Desktop " + (i + 1);
                    if (i == current)
                    {
                        label += "   (current)";
                    }
                    else if (count > 0)
                    {
                        label += "   \u2013 " + count + (count == 1 ? " window" : " windows");
                    }
                    var sub = new ToolStripMenuItem(label);
                    sub.Checked = i == current;
                    sub.Click += (s, e) => SwitchDisplay(device, index, 0);
                    item.DropDownItems.Add(sub);
                }
                menu.Items.Add(item);
            }

            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Show all hidden windows", null, (s, e) =>
            {
                int n = manager.RestoreAll();
                UpdateTray();
                tray.ShowBalloonTip(2500, "SplitDesk", n + " window(s) shown. Every display is back on Desktop 1.", ToolTipIcon.Info);
            });
            menu.Items.Add("Hotkeys\u2026", null, (s, e) => ShowHelp());
            if (TouchpadGestures.HasPrecisionTouchpad())
            {
                var touchpad = new ToolStripMenuItem(TouchpadGestures.IsApplied()
                    ? "Touchpad swipes: on (set up again\u2026)" : "Set up touchpad swipes\u2026");
                touchpad.Click += (s, e) => SetUpTouchpad();
                menu.Items.Add(touchpad);
            }

            var startup = new ToolStripMenuItem("Start with Windows");
            startup.Checked = IsStartupEnabled();
            startup.Click += (s, e) => SetStartup(!IsStartupEnabled());
            menu.Items.Add(startup);

            menu.Items.Add("Edit settings\u2026", null, (s, e) =>
            {
                try
                {
                    Process.Start("notepad.exe", "\"" + Settings.FilePath + "\"");
                }
                catch (Exception ex)
                {
                    MessageBox.Show(ex.Message, "SplitDesk");
                }
            });
            menu.Items.Add("Reload settings", null, (s, e) => ReloadSettings());
            menu.Items.Add("About " + ProductInfo.Name, null, (s, e) => ShowAbout());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit (shows all windows)", null, (s, e) => Shutdown());
        }

        void ReloadSettings()
        {
            Settings fresh = Settings.Load();
            if (fresh.Desktops < settings.Desktops)
            {
                manager.RestoreAll();
            }
            settings = fresh;
            manager.Settings = fresh;
            RegisterHotkeys();
            UpdateTray();
            string message = "Settings reloaded.";
            if (failedHotkeys.Count > 0)
            {
                message += " Taken by another app: " + string.Join(", ", failedHotkeys);
            }
            tray.ShowBalloonTip(3000, "SplitDesk", message, failedHotkeys.Count > 0 ? ToolTipIcon.Warning : ToolTipIcon.Info);
        }

        void ShowHelp()
        {
            int n = Math.Min(9, settings.Desktops);
            string sw = settings.SwitchModsText;
            string mv = settings.MoveModsText;
            string text =
                "Each display has its own " + settings.Desktops + " desktops. Switching one display does not touch the others.\n\n"
                + sw + " + 1\u2026" + n + "\tSwitch the display " + (settings.UseCursorDisplay ? "under the mouse" : "of the active window") + " to desktop N\n"
                + sw + " + \u2190 / \u2192\tPrevious / next desktop on that display\n"
                + mv + " + 1\u2026" + n + "\tSend the active window to desktop N of its display\n"
                + mv + " + \u2190 / \u2192\tSend the active window to the previous / next desktop\n"
                + sw + " + \u2191\tOverview of that display (like Mission Control): click a desktop to go there,\n"
                + "\tclick a window to focus it, drag a window onto a desktop to move it, + adds a desktop\n"
                + sw + " + \u2193\tClose the overview (otherwise: show desktop)\n"
                + sw + " + " + settings.PinKeyText + "\tPin / unpin the active window (shown on every desktop of its display)\n\n"
                + "Touchpad: swipe left/right switches the display under the mouse, swipe up opens the overview.\n\n"
                + "New windows open on the current desktop of the display they appear on. Move a window to another display "
                + "(drag it, or Win+Shift+\u2190/\u2192) and it joins that display's current desktop.\n\n"
                + "Exiting SplitDesk shows every hidden window again. If SplitDesk is ever killed, starting it again "
                + "(or running SplitDesk.exe --restore) brings hidden windows back.\n\n"
                + "Settings file: " + Settings.FilePath;
            if (failedHotkeys.Count > 0)
            {
                text += "\n\nNot available (used by another app): " + string.Join(", ", failedHotkeys);
            }
            MessageBox.Show(text, "SplitDesk hotkeys", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        static bool IsStartupEnabled()
        {
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(RunKey))
            {
                return key != null && key.GetValue("SplitDesk") != null;
            }
        }

        static void SetStartup(bool enable)
        {
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(RunKey))
            {
                if (enable)
                {
                    // When started through the PowerShell launcher (Smart App Control blocks unsigned
                    // exes), the launcher tells us the command line to register.
                    string command = Environment.GetEnvironmentVariable("SPLITDESK_LAUNCH_CMD");
                    if (string.IsNullOrEmpty(command))
                    {
                        command = "\"" + Application.ExecutablePath + "\" --autostart";
                    }
                    key.SetValue("SplitDesk", command);
                }
                else
                {
                    key.DeleteValue("SplitDesk", false);
                }
            }
        }

        // ---- shutdown
        public void EmergencyRestore()
        {
            try
            {
                manager.RestoreAll();
            }
            catch (Exception ex)
            {
                Program.Log("EmergencyRestore: " + ex);
            }
        }

        void Shutdown()
        {
            if (exiting)
            {
                return;
            }
            exiting = true;
            CloseAllOverviews();
            EmergencyRestore();
            UnregisterHotkeys();
            SystemEvents.DisplaySettingsChanged -= OnDisplaySettingsChanged;
            tray.Visible = false;
            tray.Dispose();
            overlay.Close();
            slide.Close();
            hotkeys.DestroyHandle();
            if (currentIconHandle != IntPtr.Zero)
            {
                Native.DestroyIcon(currentIconHandle);
                currentIconHandle = IntPtr.Zero;
            }
            ExitThread();
        }
    }

    // ------------------------------------------------------------------ Self-test (uses only its own test windows)
    static class SelfTest
    {
        static StringBuilder log;
        static int failures;

        static void Check(bool condition, string what)
        {
            log.AppendLine((condition ? "PASS  " : "FAIL  ") + what);
            if (!condition)
            {
                failures++;
            }
        }

        static bool Vis(Form f)
        {
            return Native.IsWindowVisible(f.Handle);
        }

        public static int Run(string logPath)
        {
            log = new StringBuilder();
            failures = 0;
            var forms = new List<Form>();
            try
            {
                var settings = new Settings();
                string recovery = Path.Combine(Path.GetTempPath(), "splitdesk-selftest-hidden.txt");
                if (File.Exists(recovery))
                {
                    File.Delete(recovery);
                }
                var mgr = new DeskManager(settings, recovery);
                var handles = new HashSet<IntPtr>();
                mgr.TestFilter = h => handles.Contains(h);

                List<Display> displays = mgr.GetDisplays();
                foreach (Display d in displays)
                {
                    log.AppendLine("Display " + d.Number + ": " + d.Device + "  " + d.Bounds.Width + "x" + d.Bounds.Height
                        + " at (" + d.Bounds.Left + "," + d.Bounds.Top + ")");
                }
                Display primary = displays.FirstOrDefault(d => d.Device == Screen.PrimaryScreen.DeviceName) ?? displays[0];
                string dev = primary.Device;

                Func<string, Form> make = title =>
                {
                    var f = new Form();
                    f.Text = title;
                    f.StartPosition = FormStartPosition.Manual;
                    f.Bounds = new Rectangle(primary.Work.Left + 60 + forms.Count * 40, primary.Work.Top + 60 + forms.Count * 40, 380, 200);
                    f.Show();
                    Application.DoEvents();
                    forms.Add(f);
                    handles.Add(f.Handle);
                    return f;
                };

                Form a = make("SplitDesk self-test A");
                Form b = make("SplitDesk self-test B");
                Form c = make("SplitDesk self-test C");

                Check(mgr.DeviceOfWindow(a.Handle) == dev, "test window is detected on the primary display");
                Check(mgr.IsManageable(a.Handle), "normal app window is manageable");
                Check(mgr.VisibleWindowsOn(dev).Count == 3, "3 test windows found on the display");

                mgr.Switch(dev, 1);
                Application.DoEvents();
                Check(!Vis(a) && !Vis(b) && !Vis(c), "switch to Desktop 2 hides Desktop 1 windows");
                Check(mgr.GetCurrent(dev) == 1, "display now on Desktop 2");
                Check(File.Exists(recovery) && File.ReadAllLines(recovery).Length == 3, "crash-recovery file lists the 3 hidden windows");
                foreach (Display other in displays.Where(x => x.Device != dev))
                {
                    Check(mgr.GetCurrent(other.Device) == 0, "other display (" + other.Device + ") is still on Desktop 1");
                }

                Form d4 = make("SplitDesk self-test D (desktop 2)");
                Check(Vis(d4), "new window opens on Desktop 2");

                mgr.Switch(dev, 0);
                Application.DoEvents();
                Check(Vis(a) && Vis(b) && Vis(c) && !Vis(d4), "back to Desktop 1: A,B,C shown, D hidden");

                string moved = mgr.MoveWindow(a.Handle, 2);
                Check(moved == dev && !Vis(a) && Vis(b), "send window A to Desktop 3");

                mgr.Switch(dev, 2);
                Application.DoEvents();
                Check(Vis(a) && !Vis(b) && !Vis(c) && !Vis(d4), "Desktop 3 shows only A");

                mgr.Switch(dev, 0);
                mgr.TogglePin(b.Handle);
                mgr.Switch(dev, 1);
                Application.DoEvents();
                Check(Vis(b) && Vis(d4) && !Vis(c) && !Vis(a), "pinned window B stays visible on Desktop 2");
                mgr.TogglePin(b.Handle);

                Native.ShowWindow(c.Handle, Native.SW_SHOWNA); // app re-shows its own window
                mgr.Reconcile();
                Check(!mgr.Hidden.Any(x => x.Hwnd == c.Handle), "window re-shown by its app joins the visible desktop");

                mgr.SaveRecovery();
                int expected = mgr.Hidden.Count;
                var second = new DeskManager(settings, recovery);
                int recovered = second.RecoverFromFile();
                Check(recovered == expected && expected > 0 && forms.All(Vis), "crash recovery restores all " + expected + " hidden window(s)");
                mgr.Reconcile();
                Check(mgr.Hidden.Count == 0, "bookkeeping cleaned after recovery");

                mgr.Switch(dev, 3);
                Check(!forms.Any(Vis), "switch to Desktop 4 hides everything");
                int restored = mgr.RestoreAll();
                Check(restored == 4 && forms.All(Vis) && !File.Exists(recovery), "Show all / exit restores every window");

                var overlay = new Overlay();
                overlay.ShowOn(primary, "Display " + primary.Number, "Desktop 2", 4, 1);
                Application.DoEvents();
                Check(overlay.Visible, "on-screen indicator shows");
                overlay.Close();

                IntPtr icon = TrayApp.DrawIcon("13");
                Check(icon != IntPtr.Zero, "tray icon renders");
                Native.DestroyIcon(icon);

                // Slide animation: the overlay must be invisible to screen capture
                Rectangle probe = new Rectangle(primary.Work.Left + 100, primary.Work.Top + 100, 400, 260);
                using (var magenta = new Bitmap(probe.Width, probe.Height))
                using (var cyan = new Bitmap(probe.Width, probe.Height))
                {
                    using (Graphics g = Graphics.FromImage(magenta))
                    {
                        g.Clear(Color.Magenta);
                    }
                    using (Graphics g = Graphics.FromImage(cyan))
                    {
                        g.Clear(Color.Cyan);
                    }
                    var slideOverlay = new SlideOverlay();
                    bool begun = slideOverlay.Begin(probe, magenta);
                    Check(begun, "slide overlay can be excluded from screen capture");
                    ScreenGrab.Settle(60);
                    int magentaPixels = 0;
                    using (Bitmap seen = ScreenGrab.Capture(probe))
                    {
                        for (int y = 10; y < seen.Height; y += 25)
                        {
                            for (int x = 10; x < seen.Width; x += 25)
                            {
                                Color p = seen.GetPixel(x, y);
                                if (p.R > 240 && p.G < 20 && p.B > 240)
                                {
                                    magentaPixels++;
                                }
                            }
                        }
                    }
                    Check(magentaPixels == 0, "screen capture sees through the slide overlay (" + magentaPixels + " overlay pixels captured)");
                    var watch = Stopwatch.StartNew();
                    slideOverlay.Animate(cyan, 1, 450);
                    long ms = watch.ElapsedMilliseconds;
                    slideOverlay.End();
                    slideOverlay.Close();
                    log.AppendLine("      slide: " + slideOverlay.LastFrameCount + " frames in " + ms + " ms ("
                        + (slideOverlay.LastFrameCount * 1000 / Math.Max(1, ms)) + " fps)");
                    Check(slideOverlay.LastFrameCount >= 15 && ms < 800, "slide animation runs smoothly");
                    double first = Gfx.Spring(16.7 / 450.0) * probe.Width;
                    Check(first < 0.04 * probe.Width && Math.Abs(Gfx.Spring(1) - 1) < 1e-9 && Gfx.Spring(0.5) > 0.8,
                        "spring easing: gentle first frame (" + first.ToString("0") + " px of " + probe.Width + "), smooth settle, ends exactly");
                }

                // Overview: live previews of this desktop's windows, tiles for every desktop
                var cache = new ThumbCache();
                using (Bitmap shot = ScreenGrab.Capture(Gfx.ToRectangle(primary.Bounds)))
                {
                    cache.Store(dev, 0, shot);
                    int switchedTo = -1;
                    var ov = new Overview(mgr, primary, cache, () => 4, i => switchedTo = i, () => false);
                    ov.ShowLayers();
                    ScreenGrab.Settle(300);
                    Check(ov.DesktopTileCount == 4, "overview shows 4 desktop tiles");
                    Check(ov.WindowCount == forms.Count, "overview shows live previews of all " + forms.Count + " windows (" + ov.WindowCount + ")");
                    using (Bitmap ovShot = ScreenGrab.Capture(Gfx.ToRectangle(primary.Bounds)))
                    {
                        ovShot.Save(Path.Combine(Path.GetDirectoryName(logPath), "overview-test.png"), ImageFormat.Png);
                    }
                    ov.CloseOverview();
                    Check(ov.IsDisposed || !ov.Visible, "overview closes");

                    // Overview on every display at once: focus moving between them keeps them open,
                    // closing one closes all, and only the clicked display switches.
                    var group = new List<Overview>();
                    int groupSwitch = -1;
                    Action closeAll = () =>
                    {
                        foreach (Overview o in group.ToList())
                        {
                            o.CloseOverview();
                        }
                    };
                    Func<IntPtr, bool> isMember = h => group.Any(o => !o.IsDisposed && o.Owns(h));
                    Overview.ExcludeFromCapture = false; // so the test can photograph the overview
                    for (int k = 0; k < 2; k++)
                    {
                        int which = k;
                        var member = new Overview(mgr, primary, cache, () => 4,
                            i => groupSwitch = which * 10 + i, () => false);
                        member.JoinGroup(closeAll, isMember);
                        group.Add(member);
                    }
                    Func<string> state = () =>
                    {
                        IntPtr fg = Native.GetForegroundWindow();
                        Form af = Form.ActiveForm;
                        return "[" + string.Join(", ", group.Select(o => o.IsDisposed ? "closed" : (o.Visible ? "open" : "hidden")))
                            + "] fg=" + (isMember(fg) ? "member" : Native.ClassOf(fg) + ":" + Native.TitleOf(fg))
                            + " active=" + (af == null ? "none" : af.Text);
                    };
                    foreach (Overview o in group)
                    {
                        o.PrepareOpening(true);
                    }
                    foreach (Overview o in group)
                    {
                        o.ShowLayers();
                    }
                    Overview.AnimateGroup(group, true, 420);
                    log.AppendLine("      open animation: " + group[0].LastFrameCount + " frames, worst frame gap "
                        + Overview.LastMaxFrameGapMs.ToString("0.0") + " ms, on " + group.Count + " overviews at once");
                    Check(group.All(o => o.LastFrameCount == group[0].LastFrameCount) && group[0].LastFrameCount >= 15,
                        "open animation plays on every display in the same frames");
                    Check(Overview.LastMaxFrameGapMs < 40, "open animation has no long stalls");
                    ScreenGrab.Settle(120);
                    log.AppendLine("      after show: " + state());
                    log.AppendLine("      layers: " + group[1].Diagnostics());
                    Check(group.All(o => o.WindowCount == forms.Count), "previews end up in the grid on every display");
                    using (Bitmap ovShot = ScreenGrab.Capture(Gfx.ToRectangle(primary.Bounds)))
                    {
                        ovShot.Save(Path.Combine(Path.GetDirectoryName(logPath), "overview-test.png"), ImageFormat.Png);
                        Rectangle preview = group[1].FirstPreviewRect;
                        Color previewPixel = ovShot.GetPixel(preview.Left + preview.Width / 2, preview.Top + preview.Height * 2 / 3);
                        Check(Math.Abs(previewPixel.R - 240) < 16 && Math.Abs(previewPixel.G - 240) < 16 && Math.Abs(previewPixel.B - 240) < 16,
                            "live preview renders in the transparent preview layer (pixel " + previewPixel.R + "," + previewPixel.G + "," + previewPixel.B + ")");
                    }
                    group[0].TakeFocus();
                    ScreenGrab.Settle(150);
                    log.AppendLine("      after activate 0: " + state());
                    group[1].TakeFocus();
                    ScreenGrab.Settle(200);
                    log.AppendLine("      after activate 1: " + state());
                    Check(group.All(o => !o.IsDisposed && o.Visible), "moving focus between display overviews keeps all open");
                    Overview.AnimateGroup(group, false, 315);
                    log.AppendLine("      close animation: " + group[0].LastFrameCount + " frames, worst frame gap "
                        + Overview.LastMaxFrameGapMs.ToString("0.0") + " ms");
                    Check(group[0].LastFrameCount >= 10, "close animation plays");
                    closeAll();
                    Overview.ExcludeFromCapture = true;
                    ScreenGrab.Settle(100);
                    Check(group.All(o => o.IsDisposed || !o.Visible), "closing one overview closes them on every display");
                    Check(groupSwitch == -1, "closing without picking a desktop switches nothing");

                    // ---- latency before anything moves: old path vs new path
                    Rectangle work = Gfx.ToRectangle(primary.Work);
                    var oldWatch = Stopwatch.StartNew();
                    using (Bitmap before = ScreenGrab.Capture(work))
                    {
                        cache.Store(dev, 3, before);
                        var oldSlide = new SlideOverlay();
                        oldSlide.Begin(work, before);
                        ScreenGrab.Settle(110);
                        using (Bitmap after = ScreenGrab.Capture(work))
                        {
                            IntPtr dc, bmp, prev;
                            Gfx.LoadToDc(after, out dc, out bmp, out prev);
                            Gfx.FreeDc(ref dc, ref bmp, ref prev);
                        }
                        oldSlide.End();
                        oldSlide.Close();
                    }
                    long oldMs = oldWatch.ElapsedMilliseconds;
                    var fastSlide = new SlideOverlay();
                    IntPtr warm = fastSlide.Handle; // created once at start-up in the real app
                    var newWatch = Stopwatch.StartNew();
                    fastSlide.BeginFromScreen(work);
                    long tBegin = newWatch.ElapsedMilliseconds;
                    ScreenGrab.Settle(45);
                    long tSettle = newWatch.ElapsedMilliseconds;
                    fastSlide.AnimateFromScreen(1, 1);
                    long newMs = newWatch.ElapsedMilliseconds;
                    log.AppendLine("      slide steps: begin " + tBegin + " ms, settle " + (tSettle - tBegin) + " ms, capture+first frames " + (newMs - tSettle) + " ms");
                    Bitmap tile = fastSlide.SnapshotBefore(640);
                    Check(tile != null && tile.Width == 640, "desktop tile picture is saved after the slide");
                    cache.StoreSmall(dev, 3, tile);
                    string keyA = SlideOverlay.SnapshotKey(dev, 0, work);
                    string keyB = SlideOverlay.SnapshotKey(dev, 1, work);
                    fastSlide.KeepBefore(keyB); // pretend we just left desktop 2
                    fastSlide.End();
                    // Now slide "back" to desktop 2: its picture is remembered, so motion starts at once.
                    fastSlide.BeginFromScreen(work);
                    fastSlide.AnimateFast(keyB, -1, 120, 45);
                    long rememberedMs = fastSlide.LastDelayToMotionMs;
                    bool usedSnapshot = fastSlide.LastSlideUsedSnapshot;
                    fastSlide.KeepBefore(keyA);
                    fastSlide.End();
                    log.AppendLine("      delay before the slide moves: old " + oldMs + " ms -> first visit " + newMs
                        + " ms -> remembered desktop " + rememberedMs + " ms");
                    Check(usedSnapshot && rememberedMs < 100, "slide to a visited desktop starts almost instantly (" + rememberedMs + " ms)");
                    Check(newMs < oldMs, "first-visit slide starts faster than before");
                    // Slow apps: hiding/showing their windows takes 300 ms. The slide must start at once
                    // anyway (no frozen old screen) and only finish after the windows have switched.
                    Wallpaper.Warm(new[] { primary });
                    var slowWatch = Stopwatch.StartNew();
                    long switchDoneAt = -1;
                    fastSlide.BeginFromScreen(work);
                    fastSlide.SlideWhileSwitching(keyA, IntPtr.Zero, () =>
                    {
                        Thread.Sleep(300);
                        switchDoneAt = slowWatch.ElapsedMilliseconds;
                    }, 1, 200, 45);
                    long slideEndedAt = slowWatch.ElapsedMilliseconds;
                    long motionAfter = fastSlide.LastDelayToMotionMs;
                    bool usedPicture = fastSlide.LastSlideUsedSnapshot;
                    fastSlide.KeepBefore(keyB);
                    fastSlide.End();
                    log.AppendLine("      slow apps (300 ms switch), remembered desktop: motion after " + motionAfter
                        + " ms, windows switched at " + switchDoneAt + " ms, slide ended at " + slideEndedAt + " ms");
                    Check(usedPicture && motionAfter < 100 && motionAfter < switchDoneAt / 3, "slide starts at once even when apps are slow to switch (" + motionAfter + " ms)");
                    Check(switchDoneAt > 0 && slideEndedAt >= switchDoneAt, "slide never ends before the windows have switched");

                    slowWatch.Restart();
                    fastSlide.BeginFromScreen(work);
                    fastSlide.SlideWhileSwitching(SlideOverlay.SnapshotKey(dev, 7, work), Wallpaper.BaseFor(primary).Dc,
                        () => Thread.Sleep(300), -1, 200, 45);
                    long emptyMotion = fastSlide.LastDelayToMotionMs;
                    bool usedWallpaper = fastSlide.LastSlideUsedWallpaper;
                    fastSlide.End();
                    log.AppendLine("      slow apps, never-visited empty desktop: motion after " + emptyMotion + " ms (wallpaper as the incoming picture)");
                    Check(usedWallpaper && emptyMotion < 100, "slide to a new empty desktop starts at once (" + emptyMotion + " ms)");

                    // Rearranging keeps remembered pictures with their desktops.
                    SlideOverlay.RemapSnapshots(dev, 1, 3);
                    fastSlide.BeginFromScreen(work);
                    fastSlide.SlideWhileSwitching(SlideOverlay.SnapshotKey(dev, 3, work), IntPtr.Zero, () => { }, 1, 50, 10);
                    Check(fastSlide.LastSlideUsedSnapshot, "remembered pictures follow rearranged desktops");
                    fastSlide.End();
                    SlideOverlay.ForgetSnapshots(dev);
                    fastSlide.Close();

                    // The reported case: send a window to a new desktop, then swipe there.
                    var sendSlide = new SlideOverlay();
                    IntPtr sendHandle = sendSlide.Handle;
                    Form sent = forms[1];
                    Rectangle sentBounds = sent.Bounds;
                    string sentKey = SlideOverlay.SnapshotKey(dev, 3, work);
                    string movedTo = SlideOverlay.SendWindow(mgr, primary, sent.Handle, 3);
                    Check(movedTo == dev && !Vis(sent) && SlideOverlay.HasSnapshot(sentKey),
                        "sending a window to a new desktop prepares that desktop's picture");
                    using (Bitmap pic = SlideOverlay.SnapshotImage(sentKey))
                    {
                        Color px = pic.GetPixel(sentBounds.Left + sentBounds.Width / 2 - work.Left,
                            sentBounds.Top + sentBounds.Height * 2 / 3 - work.Top);
                        Check(Math.Abs(px.R - 240) < 16 && Math.Abs(px.G - 240) < 16 && Math.Abs(px.B - 240) < 16,
                            "the sent window is painted into that picture (pixel " + px.R + "," + px.G + "," + px.B + ")");
                    }
                    bool sentFgHidden = false;
                    bool sentChanged = false;
                    sendSlide.BeginFromScreen(work);
                    sendSlide.SlideWhileSwitching(sentKey, IntPtr.Zero, () =>
                    {
                        mgr.SwitchWindows(dev, 3, out sentFgHidden, out sentChanged);
                        Thread.Sleep(250); // slow apps
                    }, 1, 200, 45);
                    long sentMotion = sendSlide.LastDelayToMotionMs;
                    bool sentUsedPicture = sendSlide.LastSlideUsedSnapshot;
                    sendSlide.End();
                    sendSlide.Close();
                    log.AppendLine("      send window to new desktop, then slide there: motion after " + sentMotion + " ms");
                    Check(sentUsedPicture && sentMotion < 100 && Vis(sent) && sentChanged,
                        "slide to the desktop you just sent a window to starts at once (" + sentMotion + " ms)");
                    mgr.RestoreAll();
                    SlideOverlay.ForgetSnapshots(dev);

                    Wallpaper.Warm(new[] { primary }); // done at start-up in the real app
                    var openWatch = Stopwatch.StartNew();
                    long tTile = 0;
                    long tBlur = openWatch.ElapsedMilliseconds;
                    Overview quick = new Overview(mgr, primary, cache, () => 4, i => { }, () => false);
                    long tCtor = openWatch.ElapsedMilliseconds;
                    quick.JoinGroup(() => quick.CloseOverview(), h => quick.Owns(h));
                    quick.PrepareOpening(true);
                    long tPrep = openWatch.ElapsedMilliseconds;
                    quick.ShowLayers();
                    long openMs = openWatch.ElapsedMilliseconds;
                    log.AppendLine("      overview steps: tile " + tTile + ", blur " + (tBlur - tTile) + ", build " + (tCtor - tBlur)
                        + ", layout " + (tPrep - tCtor) + ", show+paint " + (openMs - tPrep) + " ms");
                    log.AppendLine("      delay before the overview starts opening: " + openMs + " ms");
                    Check(openMs < 200, "overview starts opening quickly (" + openMs + " ms)");
                    quick.CloseOverview();

                    // ---- rearranging desktops
                    Check(DeskManager.MapReorder(0, 0, 2) == 2 && DeskManager.MapReorder(1, 0, 2) == 0
                        && DeskManager.MapReorder(2, 0, 2) == 1 && DeskManager.MapReorder(3, 0, 2) == 3
                        && DeskManager.MapReorder(3, 3, 1) == 1 && DeskManager.MapReorder(1, 3, 1) == 2,
                        "desktop reorder mapping is correct");
                    mgr.Switch(dev, 1); // all test windows now hidden on desktop 1 (index 0)
                    mgr.ReorderDesktops(dev, 0, 2);
                    Check(mgr.Hidden.All(w => w.Desktop == 2) && mgr.GetCurrent(dev) == 0,
                        "dragging Desktop 1 to position 3 carries its windows along");
                    mgr.Switch(dev, 2);
                    Check(forms.All(Vis), "switching to the moved desktop shows its windows");
                    var probeCache = new ThumbCache();
                    var marks = new List<Bitmap>();
                    for (int k = 0; k < 3; k++)
                    {
                        var mark = new Bitmap(10 + k, 10);
                        marks.Add(mark);
                        probeCache.StoreSmall(dev, k, mark);
                    }
                    probeCache.Reorder(dev, 0, 2, 3);
                    Check(probeCache.Get(dev, 2) == marks[0] && probeCache.Get(dev, 0) == marks[1] && probeCache.Get(dev, 1) == marks[2],
                        "desktop pictures move with their desktops");
                    mgr.RestoreAll();

                    // Simulated mouse drag in the overview: Desktop 1 tile dropped on the Desktop 3 slot.
                    var dragOverview = new Overview(mgr, primary, cache, () => 4, i => { }, () => false);
                    dragOverview.JoinGroup(() => dragOverview.CloseOverview(), h => dragOverview.Owns(h));
                    dragOverview.PrepareOpening(false);
                    dragOverview.ShowLayers();
                    ScreenGrab.Settle(100);
                    Rectangle t0 = dragOverview.DeskRect(0);
                    Rectangle t2 = dragOverview.DeskRect(2);
                    Point p0 = new Point(t0.Left + t0.Width / 2, t0.Top + t0.Height / 2);
                    Point p2 = new Point(t2.Left + t2.Width / 2, t2.Top + t2.Height / 2);
                    Type formType = typeof(Overview);
                    var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
                    formType.GetMethod("OnMouseDown", flags).Invoke(dragOverview, new object[] { new MouseEventArgs(MouseButtons.Left, 1, p0.X, p0.Y, 0) });
                    for (int step = 1; step <= 10; step++)
                    {
                        int x = p0.X + (p2.X - p0.X) * step / 10;
                        formType.GetMethod("OnMouseMove", flags).Invoke(dragOverview, new object[] { new MouseEventArgs(MouseButtons.Left, 0, x, p0.Y, 0) });
                        Application.DoEvents();
                    }
                    using (Bitmap midDrag = ScreenGrab.Capture(Gfx.ToRectangle(primary.Bounds)))
                    {
                        midDrag.Save(Path.Combine(Path.GetDirectoryName(logPath), "overview-drag-test.png"), ImageFormat.Png);
                    }
                    formType.GetMethod("OnMouseUp", flags).Invoke(dragOverview, new object[] { new MouseEventArgs(MouseButtons.Left, 1, p2.X, p0.Y, 0) });
                    Check(mgr.GetCurrent(dev) == 2, "dragging the Desktop 1 tile onto slot 3 rearranges the desktops (current is now " + (mgr.GetCurrent(dev) + 1) + ")");
                    dragOverview.CloseOverview();
                    mgr.RestoreAll();
                }

                // Real windows on this PC that SplitDesk would manage (read-only listing).
                var real = new DeskManager(settings, recovery);
                foreach (Display d in displays)
                {
                    List<IntPtr> wins = real.VisibleWindowsOn(d.Device);
                    log.AppendLine("Display " + d.Number + " manageable windows: " + wins.Count);
                    foreach (IntPtr h in wins.Take(15))
                    {
                        log.AppendLine("    [" + Native.ClassOf(h) + "] " + Native.TitleOf(h));
                    }
                }
            }
            catch (Exception ex)
            {
                failures++;
                log.AppendLine("EXCEPTION " + ex);
            }
            finally
            {
                foreach (Form f in forms)
                {
                    f.Close();
                }
            }
            log.AppendLine(failures == 0 ? "ALL TESTS PASSED" : failures + " FAILURE(S)");
            File.WriteAllText(logPath, log.ToString());
            return failures;
        }
    }

    // ------------------------------------------------------------------ Entry point
    static class Program
    {
        public static void Log(string message)
        {
            try
            {
                Directory.CreateDirectory(Settings.Dir);
                File.AppendAllText(Path.Combine(Settings.Dir, "splitdesk.log"),
                    DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + message + Environment.NewLine);
            }
            catch (Exception)
            {
            }
        }

        public const string ExitEventName = @"Local\SplitDesk.Exit";
        public const string InstanceMutexName = @"Local\SplitDesk.SingleInstance";
        public static bool AutoStarted;

        [STAThread]
        static int Main(string[] args)
        {
            try
            {
                Native.SetProcessDPIAware();
            }
            catch (Exception)
            {
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            if (args.Length > 0 && args[0] == "--selftest")
            {
                string logPath = args.Length > 1 ? args[1] : Path.Combine(Path.GetTempPath(), "splitdesk-selftest.log");
                return SelfTest.Run(logPath);
            }
            if (args.Length > 0 && args[0] == "--exit")
            {
                // Asks a running SplitDesk to quit cleanly (it shows all hidden windows first).
                try
                {
                    using (EventWaitHandle exitEvent = EventWaitHandle.OpenExisting(ExitEventName))
                    {
                        exitEvent.Set();
                    }
                }
                catch (WaitHandleCannotBeOpenedException)
                {
                }
                return 0;
            }
            AutoStarted = args.Contains("--autostart");
            if (args.Length > 0 && args[0] == "--restore")
            {
                var mgr = new DeskManager(new Settings(), Path.Combine(Settings.Dir, "hidden-windows.txt"));
                int n = mgr.RecoverFromFile();
                MessageBox.Show(n + " hidden window(s) restored.", "SplitDesk");
                return 0;
            }

            bool createdNew;
            using (var mutex = new Mutex(true, InstanceMutexName, out createdNew))
            {
                if (!createdNew)
                {
                    MessageBox.Show("SplitDesk is already running \u2013 look for its icon in the system tray.", "SplitDesk");
                    return 0;
                }
                TrayApp app = null;
                Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
                Application.ThreadException += (s, e) =>
                {
                    Log("Unhandled: " + e.Exception);
                };
                AppDomain.CurrentDomain.UnhandledException += (s, e) =>
                {
                    Log("Fatal: " + e.ExceptionObject);
                    if (app != null)
                    {
                        app.EmergencyRestore();
                    }
                };
                app = new TrayApp();
                Application.Run(app);
            }
            return 0;
        }
    }
}
