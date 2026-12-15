// SplitDesk visuals: macOS-style slide animation and the per-display "Mission Control" overview.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace SplitDesk
{
    static class Gfx
    {
        public const uint SRCCOPY = 0x00CC0020;
        public const uint BLACKNESS = 0x00000042;
        public const uint WDA_NONE = 0x0;
        public const uint WDA_EXCLUDEFROMCAPTURE = 0x11;
        public const uint DWM_TNP_RECTDESTINATION = 0x1;
        public const uint DWM_TNP_OPACITY = 0x4;
        public const uint DWM_TNP_VISIBLE = 0x8;
        public const uint DWM_TNP_SOURCECLIENTAREAONLY = 0x10;

        [StructLayout(LayoutKind.Sequential)]
        public struct DWM_THUMBNAIL_PROPERTIES
        {
            public uint dwFlags;
            public Native.RECT rcDestination;
            public Native.RECT rcSource;
            public byte opacity;
            [MarshalAs(UnmanagedType.Bool)] public bool fVisible;
            [MarshalAs(UnmanagedType.Bool)] public bool fSourceClientAreaOnly;
        }

        [DllImport("user32.dll")] public static extern bool SetWindowDisplayAffinity(IntPtr hWnd, uint affinity);
        [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr hWnd, IntPtr hdc);
        [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vk);
        [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
        [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr hdc);
        [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr hdc);
        [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr hdc, IntPtr obj);
        [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr obj);
        [DllImport("gdi32.dll")] public static extern bool BitBlt(IntPtr dst, int x, int y, int w, int h, IntPtr src, int sx, int sy, uint rop);
        [DllImport("gdi32.dll")] public static extern bool PatBlt(IntPtr hdc, int x, int y, int w, int h, uint rop);
        [DllImport("msimg32.dll")] public static extern bool AlphaBlend(IntPtr dst, int x, int y, int w, int h, IntPtr src, int sx, int sy, int sw, int sh, int blendFunction);
        [DllImport("gdi32.dll")] public static extern bool StretchBlt(IntPtr dst, int x, int y, int w, int h, IntPtr src, int sx, int sy, int sw, int sh, uint rop);
        [DllImport("gdi32.dll")] public static extern int SetStretchBltMode(IntPtr hdc, int mode);
        [DllImport("gdi32.dll")] public static extern bool SetBrushOrgEx(IntPtr hdc, int x, int y, IntPtr previous);
        [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleBitmap(IntPtr hdc, int w, int h);
        public const int HALFTONE = 4;
        [DllImport("dwmapi.dll")] public static extern int DwmFlush();
        [DllImport("dwmapi.dll")] public static extern int DwmRegisterThumbnail(IntPtr dest, IntPtr src, out IntPtr thumb);
        [DllImport("dwmapi.dll")] public static extern int DwmUnregisterThumbnail(IntPtr thumb);
        [DllImport("dwmapi.dll")] public static extern int DwmUpdateThumbnailProperties(IntPtr thumb, ref DWM_THUMBNAIL_PROPERTIES props);
        [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr hWnd, int attribute, out Native.RECT value, int size);
        [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hWnd, IntPtr hdc, uint flags);
        public const int DWMWA_EXTENDED_FRAME_BOUNDS = 9;
        public const uint PW_RENDERFULLCONTENT = 0x2;

        // The visible frame of a window (without the invisible resize borders).
        public static Native.RECT FrameOf(IntPtr hwnd)
        {
            Native.RECT frame;
            try
            {
                if (DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, out frame, Marshal.SizeOf(typeof(Native.RECT))) == 0
                    && frame.Width > 0 && frame.Height > 0)
                {
                    return frame;
                }
            }
            catch (Exception)
            {
            }
            Native.GetWindowRect(hwnd, out frame);
            return frame;
        }

        public static Rectangle ToRectangle(Native.RECT r)
        {
            return new Rectangle(r.Left, r.Top, r.Width, r.Height);
        }

        public static Native.RECT ToRECT(Rectangle r)
        {
            var n = new Native.RECT();
            n.Left = r.Left;
            n.Top = r.Top;
            n.Right = r.Right;
            n.Bottom = r.Bottom;
            return n;
        }

        public static void Flush()
        {
            try
            {
                DwmFlush();
            }
            catch (Exception)
            {
                Thread.Sleep(16);
            }
        }

        // Critically damped spring, normalised so it ends exactly at 1. Starts gently (no jump on the
        // first frame), peaks in speed at ~15% of the duration, then settles with a long soft tail -
        // the feel of the macOS Spaces / Mission Control animations.
        public static double Spring(double t)
        {
            const double k = 6.64; // ~99% settled at t = 1 before normalising
            if (t <= 0)
            {
                return 0;
            }
            if (t >= 1)
            {
                return 1;
            }
            double v = 1 - (1 + k * t) * Math.Exp(-k * t);
            double end = 1 - (1 + k) * Math.Exp(-k);
            return Math.Min(1.0, v / end);
        }

        public static Rectangle Lerp(Rectangle a, Rectangle b, double p)
        {
            return new Rectangle(
                (int)Math.Round(a.X + (b.X - a.X) * p),
                (int)Math.Round(a.Y + (b.Y - a.Y) * p),
                Math.Max(1, (int)Math.Round(a.Width + (b.Width - a.Width) * p)),
                Math.Max(1, (int)Math.Round(a.Height + (b.Height - a.Height) * p)));
        }

        // Selects a bitmap into a memory DC for fast BitBlt/AlphaBlend drawing.
        public static void LoadToDc(Bitmap image, out IntPtr dc, out IntPtr bitmap, out IntPtr previous)
        {
            bitmap = image.GetHbitmap();
            dc = CreateCompatibleDC(IntPtr.Zero);
            previous = SelectObject(dc, bitmap);
        }

        public static void FreeDc(ref IntPtr dc, ref IntPtr bitmap, ref IntPtr previous)
        {
            if (dc != IntPtr.Zero)
            {
                SelectObject(dc, previous);
                DeleteDC(dc);
            }
            if (bitmap != IntPtr.Zero)
            {
                DeleteObject(bitmap);
            }
            dc = IntPtr.Zero;
            bitmap = IntPtr.Zero;
            previous = IntPtr.Zero;
        }

        public static GraphicsPath RoundedRect(RectangleF r, float radius)
        {
            var path = new GraphicsPath();
            float d = Math.Max(1f, Math.Min(radius * 2, Math.Min(r.Width, r.Height)));
            path.AddArc(r.X, r.Y, d, d, 180, 90);
            path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }

        // Presses Win+D (Show desktop) once the user has let go of Ctrl/Alt from the gesture shortcut.
        public static void ShowDesktopWhenReleased()
        {
            var watch = Stopwatch.StartNew();
            var timer = new System.Windows.Forms.Timer();
            timer.Interval = 15;
            timer.Tick += (s, e) =>
            {
                bool held = (GetAsyncKeyState(0x11) & 0x8000) != 0 || (GetAsyncKeyState(0x12) & 0x8000) != 0;
                if (!held || watch.ElapsedMilliseconds > 1500)
                {
                    timer.Stop();
                    timer.Dispose();
                    if (!held)
                    {
                        keybd_event(0x5B, 0x5B, 1, UIntPtr.Zero);
                        keybd_event(0x44, 0x20, 0, UIntPtr.Zero);
                        keybd_event(0x44, 0x20, 2, UIntPtr.Zero);
                        keybd_event(0x5B, 0x5B, 3, UIntPtr.Zero);
                    }
                }
            };
            timer.Start();
        }

        public static void RunLater(int ms, Action action)
        {
            var timer = new System.Windows.Forms.Timer();
            timer.Interval = Math.Max(1, ms);
            timer.Tick += (s, e) =>
            {
                timer.Stop();
                timer.Dispose();
                action();
            };
            timer.Start();
        }
    }

    static class ScreenGrab
    {
        public static Bitmap Capture(Rectangle area)
        {
            var bmp = new Bitmap(area.Width, area.Height, PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                IntPtr screenDc = Gfx.GetDC(IntPtr.Zero);
                IntPtr targetDc = g.GetHdc();
                try
                {
                    Gfx.BitBlt(targetDc, 0, 0, area.Width, area.Height, screenDc, area.Left, area.Top, Gfx.SRCCOPY);
                }
                finally
                {
                    g.ReleaseHdc(targetDc);
                    Gfx.ReleaseDC(IntPtr.Zero, screenDc);
                }
            }
            return bmp;
        }

        // Copies the screen straight into a GDI memory bitmap (no GDI+ conversion) - the fast path
        // used by the slide animation.
        public static void CaptureToDc(Rectangle area, out IntPtr dc, out IntPtr bitmap, out IntPtr previous)
        {
            IntPtr screenDc = Gfx.GetDC(IntPtr.Zero);
            try
            {
                dc = Gfx.CreateCompatibleDC(screenDc);
                bitmap = Gfx.CreateCompatibleBitmap(screenDc, area.Width, area.Height);
                previous = Gfx.SelectObject(dc, bitmap);
                Gfx.BitBlt(dc, 0, 0, area.Width, area.Height, screenDc, area.Left, area.Top, Gfx.SRCCOPY);
            }
            finally
            {
                Gfx.ReleaseDC(IntPtr.Zero, screenDc);
            }
        }

        // Small, smoothly downscaled copy of a screen area, made by GDI in one step.
        public static Bitmap CaptureScaled(Rectangle area, int width)
        {
            IntPtr screenDc = Gfx.GetDC(IntPtr.Zero);
            try
            {
                return ScaleFromDc(screenDc, area, width);
            }
            finally
            {
                Gfx.ReleaseDC(IntPtr.Zero, screenDc);
            }
        }

        public static Bitmap ScaleFromDc(IntPtr sourceDc, Rectangle area, int width)
        {
            width = Math.Max(1, Math.Min(width, area.Width));
            int height = Math.Max(1, (int)Math.Round(area.Height * (width / (double)area.Width)));
            var bmp = new Bitmap(width, height, PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                IntPtr target = g.GetHdc();
                try
                {
                    Gfx.SetStretchBltMode(target, Gfx.HALFTONE);
                    Gfx.SetBrushOrgEx(target, 0, 0, IntPtr.Zero);
                    Gfx.StretchBlt(target, 0, 0, width, height, sourceDc, area.Left, area.Top, area.Width, area.Height, Gfx.SRCCOPY);
                }
                finally
                {
                    g.ReleaseHdc(target);
                }
            }
            return bmp;
        }

        public static Bitmap Crop(Bitmap source, Rectangle part)
        {
            part.Intersect(new Rectangle(0, 0, source.Width, source.Height));
            var bmp = new Bitmap(Math.Max(1, part.Width), Math.Max(1, part.Height), PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                g.DrawImage(source, new Rectangle(0, 0, bmp.Width, bmp.Height), part, GraphicsUnit.Pixel);
            }
            return bmp;
        }

        public static Bitmap Scale(Bitmap source, int width)
        {
            width = Math.Max(1, Math.Min(width, source.Width));
            int height = Math.Max(1, (int)Math.Round(source.Height * (width / (double)source.Width)));
            var bmp = new Bitmap(width, height, PixelFormat.Format32bppPArgb);
            using (Graphics g = Graphics.FromImage(bmp))
            {
                g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                g.DrawImage(source, new Rectangle(0, 0, width, height));
            }
            return bmp;
        }

        // Lets freshly shown windows paint before we take the "after" picture.
        public static void Settle(int ms)
        {
            var watch = Stopwatch.StartNew();
            while (watch.ElapsedMilliseconds < ms)
            {
                Application.DoEvents();
                Thread.Sleep(8);
            }
            Gfx.Flush();
        }
    }

    // Last picture of every desktop of every display, used by the overview.
    class ThumbCache
    {
        readonly Dictionary<string, Bitmap> images = new Dictionary<string, Bitmap>();

        static string Key(string device, int desktop)
        {
            return device + "|" + desktop;
        }

        public void Store(string device, int desktop, Bitmap fullSize)
        {
            if (fullSize == null)
            {
                return;
            }
            Bitmap small = ScreenGrab.Scale(fullSize, 640);
            Bitmap old;
            string key = Key(device, desktop);
            if (images.TryGetValue(key, out old))
            {
                old.Dispose();
            }
            images[key] = small;
        }

        public Bitmap Get(string device, int desktop)
        {
            Bitmap b;
            return images.TryGetValue(Key(device, desktop), out b) ? b : null;
        }

        // Takes ownership of an already small picture.
        public void StoreSmall(string device, int desktop, Bitmap small)
        {
            if (small == null)
            {
                return;
            }
            Bitmap old;
            string key = Key(device, desktop);
            if (images.TryGetValue(key, out old) && old != small)
            {
                old.Dispose();
            }
            images[key] = small;
        }

        // Keeps pictures with their desktops when the desktops of a display are rearranged.
        public void Reorder(string device, int from, int to, int count)
        {
            var moved = new Dictionary<int, Bitmap>();
            for (int i = 0; i < count; i++)
            {
                Bitmap b;
                if (images.TryGetValue(Key(device, i), out b))
                {
                    moved[DeskManager.MapReorder(i, from, to)] = b;
                    images.Remove(Key(device, i));
                }
            }
            foreach (KeyValuePair<int, Bitmap> pair in moved)
            {
                images[Key(device, pair.Key)] = pair.Value;
            }
        }

        public void Forget(string device, int desktop)
        {
            Bitmap old;
            string key = Key(device, desktop);
            if (images.TryGetValue(key, out old))
            {
                old.Dispose();
                images.Remove(key);
            }
        }
    }

    // Full-work-area window that plays the slide between two screenshots. It is excluded from
    // screen capture, so the "after" picture can be taken while it still covers the switch.
    class SlideOverlay : Form
    {
        IntPtr oldDc = IntPtr.Zero;
        IntPtr oldBitmap = IntPtr.Zero;
        IntPtr oldPrevious = IntPtr.Zero;
        IntPtr newDc = IntPtr.Zero;
        IntPtr newBitmap = IntPtr.Zero;
        IntPtr newPrevious = IntPtr.Zero;
        double progress;
        int direction = 1;
        public int LastFrameCount;
        Rectangle area;

        public SlideOverlay()
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Color.Black;
            TopMost = true;
            Text = "SplitDesk slide";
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
                cp.ExStyle |= (int)(Native.WS_EX_TOOLWINDOW | Native.WS_EX_NOACTIVATE | Native.WS_EX_TOPMOST);
                return cp;
            }
        }

        protected override void OnPaintBackground(PaintEventArgs e)
        {
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            PaintFrame();
        }

        public bool Begin(Rectangle area, Bitmap before)
        {
            ReleaseImages();
            this.area = area;
            Bounds = area;
            IntPtr handle = Handle; // make sure the window exists
            if (!Gfx.SetWindowDisplayAffinity(handle, Gfx.WDA_EXCLUDEFROMCAPTURE))
            {
                return false;
            }
            Gfx.LoadToDc(before, out oldDc, out oldBitmap, out oldPrevious);
            progress = 0;
            direction = 1;
            Show();
            PaintFrame();
            Gfx.Flush();
            Gfx.Flush();
            return true;
        }

        // Fast path: photographs the screen straight into graphics memory and covers it.
        readonly Stopwatch sinceBegin = new Stopwatch();
        public long LastDelayToMotionMs;

        public bool BeginFromScreen(Rectangle screenArea)
        {
            sinceBegin.Restart();
            ReleaseImages();
            area = screenArea;
            Bounds = screenArea;
            IntPtr handle = Handle;
            if (!Gfx.SetWindowDisplayAffinity(handle, Gfx.WDA_EXCLUDEFROMCAPTURE))
            {
                return false;
            }
            ScreenGrab.CaptureToDc(screenArea, out oldDc, out oldBitmap, out oldPrevious);
            progress = 0;
            direction = 1;
            Show();
            PaintFrame();
            Gfx.Flush();
            return true;
        }

        // Photographs the new desktop (this window is invisible to capture) and slides to it.
        public void AnimateFromScreen(int dir, int durationMs)
        {
            ScreenGrab.CaptureToDc(area, out newDc, out newBitmap, out newPrevious);
            RunAnimation(dir, durationMs, null);
        }

        // ---- full-size pictures of desktops we left, so the next slide can start immediately.
        // Hidden windows do not change, so the picture is accurate; a fresh photo taken in the
        // background during the slide replaces it anyway.
        static readonly Dictionary<string, IntPtr> snapshots = new Dictionary<string, IntPtr>();
        static readonly List<string> snapshotOrder = new List<string>();
        const int MaxSnapshots = 10;

        public static string SnapshotKey(string device, int desktop, Rectangle area)
        {
            return device + "|" + desktop + "|" + area.Width + "x" + area.Height;
        }

        public static void ForgetSnapshots(string device)
        {
            foreach (string key in snapshots.Keys.Where(k => k.StartsWith(device + "|")).ToList())
            {
                Gfx.DeleteObject(snapshots[key]);
                snapshots.Remove(key);
                snapshotOrder.Remove(key);
            }
        }

        public static void ForgetSnapshot(string key)
        {
            IntPtr old;
            if (snapshots.TryGetValue(key, out old))
            {
                Gfx.DeleteObject(old);
                snapshots.Remove(key);
                snapshotOrder.Remove(key);
            }
        }

        // Keeps the picture of the desktop we just left (instead of throwing it away).
        public void KeepBefore(string key)
        {
            if (oldDc == IntPtr.Zero || oldBitmap == IntPtr.Zero)
            {
                return;
            }
            Gfx.SelectObject(oldDc, oldPrevious);
            Gfx.DeleteDC(oldDc);
            ForgetSnapshot(key);
            snapshots[key] = oldBitmap;
            snapshotOrder.Add(key);
            oldDc = IntPtr.Zero;
            oldBitmap = IntPtr.Zero;
            oldPrevious = IntPtr.Zero;
            while (snapshotOrder.Count > MaxSnapshots)
            {
                ForgetSnapshot(snapshotOrder[0]);
            }
        }

        // Sending a window to another desktop: paint the window onto that desktop's remembered picture
        // (or onto the wallpaper when the desktop was empty) so the next slide there starts at once.
        public static string SendWindow(DeskManager manager, Display display, IntPtr hwnd, int target)
        {
            if (display == null || hwnd == IntPtr.Zero)
            {
                return null;
            }
            string device = display.Device;
            int current = manager.GetCurrent(device);
            if (target < 0 || target >= manager.Settings.Desktops || target == current)
            {
                return null;
            }
            Rectangle area = Gfx.ToRectangle(display.Work);
            bool emptyBefore = !manager.Hidden.Any(w => w.Device == device && w.Desktop == target);
            try
            {
                AddWindowToSnapshot(SnapshotKey(device, target, area), area, hwnd,
                    emptyBefore ? Wallpaper.BaseFor(display).Dc : IntPtr.Zero);
            }
            catch (Exception ex)
            {
                Program.Log("AddWindowToSnapshot: " + ex.Message);
                ForgetSnapshot(device, target);
            }
            string moved = manager.MoveWindow(hwnd, target);
            if (moved == null)
            {
                ForgetSnapshot(device, target);
            }
            return moved;
        }

        public static void AddWindowToSnapshot(string key, Rectangle area, IntPtr hwnd, IntPtr wallpaperDc)
        {
            IntPtr screenDc = Gfx.GetDC(IntPtr.Zero);
            IntPtr targetDc = Gfx.CreateCompatibleDC(screenDc);
            try
            {
                IntPtr picture;
                if (!snapshots.TryGetValue(key, out picture))
                {
                    if (wallpaperDc == IntPtr.Zero)
                    {
                        return; // a desktop with windows we have never seen: nothing to paint on
                    }
                    picture = Gfx.CreateCompatibleBitmap(screenDc, area.Width, area.Height);
                    IntPtr prev0 = Gfx.SelectObject(targetDc, picture);
                    Gfx.BitBlt(targetDc, 0, 0, area.Width, area.Height, wallpaperDc, 0, 0, Gfx.SRCCOPY);
                    Gfx.SelectObject(targetDc, prev0);
                    snapshots[key] = picture;
                    snapshotOrder.Add(key);
                    while (snapshotOrder.Count > MaxSnapshots)
                    {
                        ForgetSnapshot(snapshotOrder[0]);
                    }
                    if (!snapshots.ContainsKey(key))
                    {
                        return;
                    }
                }
                if (Native.IsIconic(hwnd))
                {
                    return; // stays minimized on the other desktop: nothing visible to add
                }

                Native.RECT win;
                Native.GetWindowRect(hwnd, out win);
                Native.RECT frame = Gfx.FrameOf(hwnd);
                IntPtr windowDc = Gfx.CreateCompatibleDC(screenDc);
                IntPtr windowBitmap = Gfx.CreateCompatibleBitmap(screenDc, Math.Max(1, win.Width), Math.Max(1, win.Height));
                IntPtr windowPrev = Gfx.SelectObject(windowDc, windowBitmap);
                IntPtr prev = Gfx.SelectObject(targetDc, picture);
                try
                {
                    int dx = frame.Left - area.Left;
                    int dy = frame.Top - area.Top;
                    // The window's own pixels, even where other windows cover it.
                    if (Gfx.PrintWindow(hwnd, windowDc, Gfx.PW_RENDERFULLCONTENT))
                    {
                        Gfx.BitBlt(targetDc, dx, dy, frame.Width, frame.Height, windowDc,
                            frame.Left - win.Left, frame.Top - win.Top, Gfx.SRCCOPY);
                    }
                    else
                    {
                        Gfx.BitBlt(targetDc, dx, dy, frame.Width, frame.Height, screenDc, frame.Left, frame.Top, Gfx.SRCCOPY);
                    }
                }
                finally
                {
                    Gfx.SelectObject(targetDc, prev);
                    Gfx.SelectObject(windowDc, windowPrev);
                    Gfx.DeleteObject(windowBitmap);
                    Gfx.DeleteDC(windowDc);
                }
            }
            finally
            {
                Gfx.DeleteDC(targetDc);
                Gfx.ReleaseDC(IntPtr.Zero, screenDc);
            }
        }

        public static bool HasSnapshot(string key)
        {
            return snapshots.ContainsKey(key);
        }

        // Copy of a remembered picture (for the self-test).
        public static Bitmap SnapshotImage(string key)
        {
            IntPtr picture;
            return snapshots.TryGetValue(key, out picture) ? Image.FromHbitmap(picture) : null;
        }

        public bool LastSlideUsedSnapshot;
        public bool LastSlideUsedWallpaper;
        public long LastWaitForSwitchMs;

        public static void ForgetSnapshot(string device, int desktop)
        {
            foreach (string key in snapshots.Keys.Where(k => k.StartsWith(device + "|" + desktop + "|")).ToList())
            {
                ForgetSnapshot(key);
            }
        }

        // Keeps remembered pictures with their desktops when a display's desktops are rearranged.
        public static void RemapSnapshots(string device, int from, int to)
        {
            var moved = new List<KeyValuePair<string, IntPtr>>();
            foreach (string key in snapshots.Keys.Where(k => k.StartsWith(device + "|")).ToList())
            {
                string[] parts = key.Split('|');
                int desktop;
                if (parts.Length == 3 && int.TryParse(parts[1], out desktop))
                {
                    string newKey = parts[0] + "|" + DeskManager.MapReorder(desktop, from, to) + "|" + parts[2];
                    moved.Add(new KeyValuePair<string, IntPtr>(newKey, snapshots[key]));
                    snapshots.Remove(key);
                    snapshotOrder.Remove(key);
                }
            }
            foreach (KeyValuePair<string, IntPtr> pair in moved)
            {
                snapshots[pair.Key] = pair.Value;
                snapshotOrder.Add(pair.Key);
            }
        }

        // Starts sliding at once while 'switchWindows' hides/shows the windows on a worker thread.
        // Incoming picture: the remembered picture of the target desktop, or the wallpaper when the
        // target desktop is empty; otherwise we wait for the live photo. A live photo is taken once
        // the windows have switched and swapped in; the overlay is only removed after the switch.
        public void SlideWhileSwitching(string targetKey, IntPtr wallpaperDc, Action switchWindows,
            int dir, int durationMs, int settleMs)
        {
            IntPtr cached;
            LastSlideUsedSnapshot = snapshots.TryGetValue(targetKey, out cached);
            LastSlideUsedWallpaper = false;
            LastWaitForSwitchMs = 0;
            if (LastSlideUsedSnapshot)
            {
                snapshots.Remove(targetKey);
                snapshotOrder.Remove(targetKey);
                newBitmap = cached;
                newDc = Gfx.CreateCompatibleDC(IntPtr.Zero);
                newPrevious = Gfx.SelectObject(newDc, newBitmap);
            }
            else if (wallpaperDc != IntPtr.Zero)
            {
                IntPtr screenDc = Gfx.GetDC(IntPtr.Zero);
                newDc = Gfx.CreateCompatibleDC(screenDc);
                newBitmap = Gfx.CreateCompatibleBitmap(screenDc, area.Width, area.Height);
                newPrevious = Gfx.SelectObject(newDc, newBitmap);
                Gfx.ReleaseDC(IntPtr.Zero, screenDc);
                Gfx.BitBlt(newDc, 0, 0, area.Width, area.Height, wallpaperDc, 0, 0, Gfx.SRCCOPY);
                LastSlideUsedWallpaper = true;
            }

            Rectangle captureArea = area;
            IntPtr freshDc = IntPtr.Zero;
            IntPtr freshBitmap = IntPtr.Zero;
            IntPtr freshPrevious = IntPtr.Zero;
            Exception workerError = null;
            var ready = new ManualResetEvent(false);
            var worker = new Thread(() =>
            {
                try
                {
                    switchWindows();
                    Thread.Sleep(Math.Max(0, settleMs));
                    ScreenGrab.CaptureToDc(captureArea, out freshDc, out freshBitmap, out freshPrevious);
                }
                catch (Exception ex)
                {
                    workerError = ex;
                }
                ready.Set();
            });
            worker.IsBackground = true;
            worker.Start();

            bool swapped = false;
            Action swapIfReady = () =>
            {
                if (!swapped && ready.WaitOne(0))
                {
                    swapped = true;
                    if (freshDc != IntPtr.Zero)
                    {
                        Gfx.FreeDc(ref newDc, ref newBitmap, ref newPrevious);
                        newDc = freshDc;
                        newBitmap = freshBitmap;
                        newPrevious = freshPrevious;
                    }
                }
            };

            var waitWatch = Stopwatch.StartNew();
            if (newDc == IntPtr.Zero)
            {
                // Nothing to show yet (a desktop with windows we have never seen): wait for the photo.
                ready.WaitOne(3000);
                swapIfReady();
            }
            RunAnimation(dir, durationMs, swapIfReady);
            if (!swapped)
            {
                // Hold the last frame until the windows have really switched, then show the live photo.
                ready.WaitOne(3000);
                swapIfReady();
                PaintFrame();
                Gfx.Flush();
            }
            LastWaitForSwitchMs = waitWatch.ElapsedMilliseconds - durationMs;
            ready.Close();
            if (workerError != null)
            {
                throw new InvalidOperationException("Switching windows failed", workerError);
            }
        }

        // Slides to the target desktop. With a remembered picture the slide starts at once and a
        // live photo (taken on a worker thread after apps had time to repaint) is swapped in.
        public void AnimateFast(string targetKey, int dir, int durationMs, int settleMs)
        {
            IntPtr cached;
            LastSlideUsedSnapshot = snapshots.TryGetValue(targetKey, out cached);
            if (!LastSlideUsedSnapshot)
            {
                ScreenGrab.Settle(settleMs);
                AnimateFromScreen(dir, durationMs);
                return;
            }
            snapshots.Remove(targetKey);
            snapshotOrder.Remove(targetKey);
            newBitmap = cached;
            newDc = Gfx.CreateCompatibleDC(IntPtr.Zero);
            newPrevious = Gfx.SelectObject(newDc, newBitmap);

            Rectangle captureArea = area;
            IntPtr freshDc = IntPtr.Zero;
            IntPtr freshBitmap = IntPtr.Zero;
            IntPtr freshPrevious = IntPtr.Zero;
            var ready = new ManualResetEvent(false);
            var worker = new Thread(() =>
            {
                try
                {
                    Thread.Sleep(Math.Max(0, settleMs));
                    ScreenGrab.CaptureToDc(captureArea, out freshDc, out freshBitmap, out freshPrevious);
                }
                catch (Exception)
                {
                }
                ready.Set();
            });
            worker.IsBackground = true;
            worker.Start();

            bool swapped = false;
            RunAnimation(dir, durationMs, () =>
            {
                if (!swapped && ready.WaitOne(0))
                {
                    swapped = true;
                    if (freshDc != IntPtr.Zero)
                    {
                        Gfx.FreeDc(ref newDc, ref newBitmap, ref newPrevious);
                        newDc = freshDc;
                        newBitmap = freshBitmap;
                        newPrevious = freshPrevious;
                    }
                }
            });
            if (!swapped)
            {
                ready.WaitOne(500);
                if (freshDc != IntPtr.Zero)
                {
                    Gfx.FreeDc(ref freshDc, ref freshBitmap, ref freshPrevious);
                }
            }
            ready.Close();
        }

        // Small copy of the desktop we left, for the overview's desktop tiles.
        public Bitmap SnapshotBefore(int width)
        {
            if (oldDc == IntPtr.Zero)
            {
                return null;
            }
            return ScreenGrab.ScaleFromDc(oldDc, new Rectangle(0, 0, area.Width, area.Height), width);
        }

        public void Animate(Bitmap after, int dir, int durationMs)
        {
            Gfx.LoadToDc(after, out newDc, out newBitmap, out newPrevious);
            RunAnimation(dir, durationMs, null);
        }

        void RunAnimation(int dir, int durationMs, Action beforeEachFrame)
        {
            direction = dir >= 0 ? 1 : -1;
            // The overlay already shows the first frame (painted in Begin), so start moving right away.
            LastDelayToMotionMs = sinceBegin.ElapsedMilliseconds;
            var watch = Stopwatch.StartNew();
            LastFrameCount = 0;
            while (true)
            {
                double t = Math.Min(1.0, watch.Elapsed.TotalMilliseconds / Math.Max(1, durationMs));
                progress = Gfx.Spring(t);
                if (beforeEachFrame != null)
                {
                    beforeEachFrame();
                }
                PaintFrame();
                LastFrameCount++;
                Gfx.Flush();
                if (t >= 1.0)
                {
                    break;
                }
            }
        }

        public void End()
        {
            Hide();
            ReleaseImages();
        }

        void PaintFrame()
        {
            if (oldDc == IntPtr.Zero || !IsHandleCreated)
            {
                return;
            }
            int w = ClientSize.Width;
            int h = ClientSize.Height;
            int gap = Math.Max(8, w / 50);
            int shift = (int)Math.Round(progress * (w + gap));
            int oldX = direction > 0 ? -shift : shift;
            int newX = direction > 0 ? w + gap - shift : -(w + gap) + shift;
            IntPtr hdc = Gfx.GetDC(Handle);
            try
            {
                Gfx.BitBlt(hdc, oldX, 0, w, h, oldDc, 0, 0, Gfx.SRCCOPY);
                if (newDc != IntPtr.Zero)
                {
                    Gfx.BitBlt(hdc, newX, 0, w, h, newDc, 0, 0, Gfx.SRCCOPY);
                    int gapX = direction > 0 ? oldX + w : newX + w;
                    Gfx.PatBlt(hdc, gapX, 0, gap, h, Gfx.BLACKNESS);
                }
            }
            finally
            {
                Gfx.ReleaseDC(Handle, hdc);
            }
        }

        void ReleaseImages()
        {
            Gfx.FreeDc(ref oldDc, ref oldBitmap, ref oldPrevious);
            Gfx.FreeDc(ref newDc, ref newBitmap, ref newPrevious);
        }

        protected override void Dispose(bool disposing)
        {
            ReleaseImages();
            base.Dispose(disposing);
        }
    }

}
