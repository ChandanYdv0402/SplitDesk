// SplitDesk overview ("Mission Control") for one display.
//
// Three stacked windows per display, composited by DWM on the GPU:
//   1. OverviewBase  - wallpaper (no windows) + the real taskbar strip, opaque, painted once
//   2. Overview      - blurred background, desktop strip, labels; faded in with layered alpha
//   3. ThumbHost     - fully transparent, click-through window that hosts the live window previews
// At progress 0 the previews sit exactly on top of the real windows, so the overview appears
// seamlessly; the previews then glide into the grid while the background fades in.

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
using System.Windows.Forms;

namespace SplitDesk
{
    static class OvNative
    {
        public const uint LWA_COLORKEY = 0x1;
        public const uint LWA_ALPHA = 0x2;
        public const long WS_EX_LAYERED = 0x00080000L;
        public const uint SPI_GETDESKWALLPAPER = 0x0073;

        [DllImport("user32.dll")] public static extern bool SetLayeredWindowAttributes(IntPtr hWnd, uint colorKey, byte alpha, uint flags);
        [DllImport("user32.dll")] public static extern bool GetLayeredWindowAttributes(IntPtr hWnd, out uint colorKey, out byte alpha, out uint flags);
        [DllImport("user32.dll")] public static extern uint GetWindowDisplayAffinity(IntPtr hWnd, out uint affinity);
        [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr insertAfter, int x, int y, int cx, int cy, uint flags);
        public static readonly IntPtr HWND_TOPMOST = new IntPtr(-1);
        public const uint SWP_NOSIZE = 0x0001;
        public const uint SWP_NOMOVE = 0x0002;
        public const uint SWP_NOACTIVATE = 0x0010;

        // Puts the windows at the top of the always-on-top band in the given order (last = top-most).
        public static void StackBottomToTop(params IntPtr[] windows)
        {
            foreach (IntPtr h in windows)
            {
                SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
            }
        }
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool SystemParametersInfo(uint action, uint param, StringBuilder value, uint winIni);

        public static void ExcludeFromCapture(IntPtr handle)
        {
            if (Overview.ExcludeFromCapture)
            {
                Gfx.SetWindowDisplayAffinity(handle, Gfx.WDA_EXCLUDEFROMCAPTURE);
            }
        }
    }

    static class Wallpaper
    {
        static string cachedPath;
        static DateTime cachedTime;
        static Bitmap cachedImage;

        static Bitmap Load()
        {
            try
            {
                var sb = new StringBuilder(520);
                if (!OvNative.SystemParametersInfo(OvNative.SPI_GETDESKWALLPAPER, (uint)sb.Capacity, sb, 0))
                {
                    return null;
                }
                string path = sb.ToString();
                if (string.IsNullOrEmpty(path) || !File.Exists(path))
                {
                    return null;
                }
                DateTime time = File.GetLastWriteTimeUtc(path);
                if (cachedImage != null && path == cachedPath && time == cachedTime)
                {
                    return cachedImage;
                }
                using (var stream = new MemoryStream(File.ReadAllBytes(path)))
                using (var img = Image.FromStream(stream))
                {
                    var copy = new Bitmap(img);
                    if (cachedImage != null)
                    {
                        cachedImage.Dispose();
                    }
                    cachedImage = copy;
                    cachedPath = path;
                    cachedTime = time;
                    return copy;
                }
            }
            catch (Exception ex)
            {
                Program.Log("Wallpaper: " + ex.Message);
                return null;
            }
        }

        static readonly Dictionary<string, Surface> baseCache = new Dictionary<string, Surface>();
        static readonly Dictionary<string, Surface> blurCache = new Dictionary<string, Surface>();

        static string KeyFor(Display display, Bitmap wall)
        {
            return display.Device + "|" + Gfx.ToRectangle(display.Bounds) + "|" + Gfx.ToRectangle(display.Work) + "|"
                + (wall == null ? "none" : cachedPath + cachedTime.Ticks);
        }

        static void DropOld(Dictionary<string, Surface> cache, string device)
        {
            foreach (string old in cache.Keys.Where(k => k.StartsWith(device + "|")).ToList())
            {
                cache[old].Dispose();
                cache.Remove(old);
            }
        }

        // Draws the wallpaper the way Windows does ("fill") for a monitor, into 'target' scaled by 'scale'
        // with the monitor point (originX, originY) at the target's top-left.
        static void DrawWallpaper(Graphics g, Bitmap wall, Rectangle bounds, float originX, float originY, float scale)
        {
            float fill = Math.Max(bounds.Width / (float)wall.Width, bounds.Height / (float)wall.Height);
            float w = wall.Width * fill;
            float h = wall.Height * fill;
            g.DrawImage(wall, new RectangleF(
                ((bounds.Width - w) / 2f - originX) * scale,
                ((bounds.Height - h) / 2f - originY) * scale, w * scale, h * scale));
        }

        // Desktop without windows for one display's work area. Built once and cached until the
        // wallpaper or the display layout changes. The real taskbar stays visible around it.
        public static Surface BaseFor(Display display)
        {
            Rectangle bounds = Gfx.ToRectangle(display.Bounds);
            Rectangle work = Gfx.ToRectangle(display.Work);
            Bitmap wall = Load();
            string key = KeyFor(display, wall);
            Surface cached;
            if (baseCache.TryGetValue(key, out cached))
            {
                return cached;
            }
            DropOld(baseCache, display.Device);
            var result = new Bitmap(Math.Max(1, work.Width), Math.Max(1, work.Height), PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(result))
            {
                g.Clear(Color.FromArgb(24, 26, 30));
                if (wall != null)
                {
                    g.InterpolationMode = InterpolationMode.HighQualityBilinear;
                    DrawWallpaper(g, wall, bounds, work.Left - bounds.Left, work.Top - bounds.Top, 1f);
                }
            }
            var surface = new Surface(result);
            baseCache[key] = surface;
            return surface;
        }

        // Blurred, dimmed wallpaper covering the whole monitor - the overview background (as on macOS).
        public static Surface BackgroundFor(Display display)
        {
            Rectangle bounds = Gfx.ToRectangle(display.Bounds);
            Bitmap wall = Load();
            string key = KeyFor(display, wall);
            Surface cached;
            if (blurCache.TryGetValue(key, out cached))
            {
                return cached;
            }
            DropOld(blurCache, display.Device);
            int tinyW = Math.Max(16, bounds.Width / 24);
            int tinyH = Math.Max(9, bounds.Height / 24);
            var result = new Bitmap(Math.Max(1, bounds.Width), Math.Max(1, bounds.Height), PixelFormat.Format32bppRgb);
            using (var tiny = new Bitmap(tinyW, tinyH, PixelFormat.Format32bppRgb))
            {
                using (Graphics g = Graphics.FromImage(tiny))
                {
                    g.Clear(Color.FromArgb(24, 26, 30));
                    if (wall != null)
                    {
                        g.InterpolationMode = InterpolationMode.HighQualityBilinear;
                        DrawWallpaper(g, wall, bounds, 0, 0, tinyW / (float)bounds.Width);
                    }
                    using (var dim = new SolidBrush(Color.FromArgb(110, 0, 0, 0)))
                    {
                        g.FillRectangle(dim, 0, 0, tinyW, tinyH);
                    }
                }
                using (Graphics g = Graphics.FromImage(result))
                {
                    g.CompositingMode = CompositingMode.SourceCopy;
                    g.InterpolationMode = InterpolationMode.Bilinear;
                    g.PixelOffsetMode = PixelOffsetMode.Half;
                    using (var attributes = new ImageAttributes())
                    {
                        attributes.SetWrapMode(WrapMode.TileFlipXY);
                        g.DrawImage(tiny, new Rectangle(0, 0, result.Width, result.Height), 0, 0, tinyW, tinyH,
                            GraphicsUnit.Pixel, attributes);
                    }
                }
            }
            var surface = new Surface(result);
            blurCache[key] = surface;
            return surface;
        }

        // Builds the cached pictures ahead of time so the first overview opens instantly.
        public static void Warm(IEnumerable<Display> displays)
        {
            foreach (Display d in displays)
            {
                BaseFor(d).Prepare();
                BackgroundFor(d).Prepare();
            }
        }
    }

    // A cached picture kept ready in a GDI memory DC, so painting it is one fast BitBlt.
    class Surface : IDisposable
    {
        public readonly Bitmap Image;
        IntPtr dc = IntPtr.Zero;
        IntPtr bitmap = IntPtr.Zero;
        IntPtr previous = IntPtr.Zero;

        public Surface(Bitmap image)
        {
            Image = image;
        }

        public IntPtr Dc
        {
            get
            {
                Prepare();
                return dc;
            }
        }

        public void Prepare()
        {
            if (dc == IntPtr.Zero)
            {
                Gfx.LoadToDc(Image, out dc, out bitmap, out previous);
            }
        }

        public void Blit(Graphics g, int x, int y)
        {
            Prepare();
            IntPtr target = g.GetHdc();
            try
            {
                Gfx.BitBlt(target, x, y, Image.Width, Image.Height, dc, 0, 0, Gfx.SRCCOPY);
            }
            finally
            {
                g.ReleaseHdc(target);
            }
        }

        public void Dispose()
        {
            Gfx.FreeDc(ref dc, ref bitmap, ref previous);
            Image.Dispose();
        }
    }

    // Layer 1: static picture of the empty desktop (work area only; the picture is shared/cached).
    class OverviewBase : Form
    {
        readonly Surface image;

        public OverviewBase(Rectangle bounds, Surface picture)
        {
            image = picture;
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Color.Black;
            Text = "SplitDesk overview base";
            Bounds = bounds;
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

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            OvNative.ExcludeFromCapture(Handle);
        }

        protected override void OnPaintBackground(PaintEventArgs e)
        {
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            image.Blit(e.Graphics, 0, 0);
        }

    }

    // Layer 3: transparent, click-through host for the DWM live previews.
    class ThumbHost : Form
    {
        static readonly Color Key = Color.FromArgb(1, 0, 1);

        public ThumbHost(Rectangle bounds)
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Key;
            Text = "SplitDesk overview previews";
            Bounds = bounds;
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
                cp.ExStyle |= (int)(OvNative.WS_EX_LAYERED | Native.WS_EX_TRANSPARENT | Native.WS_EX_TOOLWINDOW
                    | Native.WS_EX_NOACTIVATE | Native.WS_EX_TOPMOST);
                return cp;
            }
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            uint colorRef = (uint)(Key.R | (Key.G << 8) | (Key.B << 16));
            OvNative.SetLayeredWindowAttributes(Handle, colorRef, 255, OvNative.LWA_COLORKEY);
            OvNative.ExcludeFromCapture(Handle);
        }
    }

    // Layer 2 (the interactive one): background, desktops strip, labels, mouse and keyboard.
    class Overview : Form
    {
        class DeskTile
        {
            public int Index;
            public Rectangle Rect;
        }

        class WinTile
        {
            public IntPtr Hwnd;
            public IntPtr Thumb;
            public Rectangle Rect;
            public Rectangle StartRect;
            public string Title;
        }

        // Hidden from screen capture so slides/overviews never photograph each other.
        // The self-test turns this off to take a picture of the overview.
        public static bool ExcludeFromCapture = true;
        public static double LastMaxFrameGapMs;
        public int LastFrameCount;

        readonly DeskManager manager;
        readonly Display display;
        readonly ThumbCache cache;
        readonly Func<int> desktopCount;
        readonly Action<int> switchAfterClose;
        readonly Func<bool> addDesktop;
        readonly Surface background;
        readonly OverviewBase baseLayer;
        readonly ThumbHost host;
        readonly float s;
        readonly Font labelFont;
        readonly Font titleFont;
        readonly Font plusFont;
        readonly List<DeskTile> desks = new List<DeskTile>();
        readonly List<WinTile> wins = new List<WinTile>();
        Action closeGroup;
        Func<IntPtr, bool> isGroupWindow;
        Rectangle plusRect = Rectangle.Empty;
        int hoverDesk = -1;
        bool hoverPlus;
        WinTile hoverWin;
        WinTile pressedWin;
        DeskTile pressedDesk;
        bool deskDragActive;
        int deskDragX;
        int deskDragOffset;
        int deskInsertIndex;
        Point pressPoint;
        bool dragActive;
        bool closing;
        bool built;
        bool animating;
        double progress = 1;
        int pendingSwitch = -1;
        bool disposingLayers;

        public Overview(DeskManager manager, Display display, ThumbCache cache,
            Func<int> desktopCount, Action<int> switchAfterClose, Func<bool> addDesktop)
        {
            this.manager = manager;
            this.display = display;
            this.cache = cache;
            this.desktopCount = desktopCount;
            this.switchAfterClose = switchAfterClose;
            this.addDesktop = addDesktop;

            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            KeyPreview = true;
            DoubleBuffered = true;
            BackColor = Color.Black;
            Text = "SplitDesk overview";
            Rectangle bounds = Gfx.ToRectangle(display.Bounds);
            Bounds = bounds;

            using (Graphics g = CreateGraphics())
            {
                s = g.DpiX / 96f;
            }
            labelFont = new Font("Segoe UI", 13 * s, FontStyle.Regular, GraphicsUnit.Pixel);
            titleFont = new Font("Segoe UI", 13 * s, FontStyle.Regular, GraphicsUnit.Pixel);
            plusFont = new Font("Segoe UI Light", 34 * s, FontStyle.Regular, GraphicsUnit.Pixel);
            background = Wallpaper.BackgroundFor(display);
            baseLayer = new OverviewBase(Gfx.ToRectangle(display.Work), Wallpaper.BaseFor(display));
            host = new ThumbHost(bounds);
        }

        int CurrentDesktop
        {
            get { return manager.GetCurrent(display.Device); }
        }

        public int WindowCount
        {
            get { return wins.Count(w => w.Thumb != IntPtr.Zero); }
        }

        public int DesktopTileCount
        {
            get { return desks.Count; }
        }

        public IntPtr PreviewHostHandle
        {
            get { return host.Handle; }
        }

        public Rectangle DeskRect(int index)
        {
            return index >= 0 && index < desks.Count ? desks[index].Rect : Rectangle.Empty;
        }

        public Rectangle FirstPreviewRect
        {
            get { return wins.Count > 0 ? wins[0].Rect : Rectangle.Empty; }
        }

        public bool Owns(IntPtr hwnd)
        {
            return (IsHandleCreated && hwnd == Handle)
                || (host.IsHandleCreated && hwnd == host.Handle)
                || (baseLayer.IsHandleCreated && hwnd == baseLayer.Handle);
        }

        static string Describe(string name, Form f)
        {
            if (!f.IsHandleCreated)
            {
                return name + ": no handle";
            }
            uint key;
            byte alpha;
            uint flags;
            bool layeredInfo = OvNative.GetLayeredWindowAttributes(f.Handle, out key, out alpha, out flags);
            uint affinity;
            OvNative.GetWindowDisplayAffinity(f.Handle, out affinity);
            long ex = Native.GetWindowLong(f.Handle, Native.GWL_EXSTYLE);
            return name + ": visible=" + Native.IsWindowVisible(f.Handle)
                + " layered=" + ((ex & OvNative.WS_EX_LAYERED) != 0)
                + (layeredInfo ? " alpha=" + alpha + " flags=" + flags : " (no layered attrs)")
                + " affinity=0x" + affinity.ToString("X")
                + " cloaked=" + Native.IsCloaked(f.Handle);
        }

        public string Diagnostics()
        {
            var order = new List<IntPtr>();
            Native.EnumWindows((h, l) =>
            {
                order.Add(h);
                return true;
            }, IntPtr.Zero);
            return Describe("base", baseLayer) + " z=" + order.IndexOf(baseLayer.Handle)
                + " | " + Describe("overview", this) + " z=" + order.IndexOf(Handle)
                + " | " + Describe("previews", host) + " z=" + order.IndexOf(host.Handle)
                + " (lower z = closer to the top)";
        }

        public void JoinGroup(Action closeAll, Func<IntPtr, bool> isMember)
        {
            closeGroup = closeAll;
            isGroupWindow = isMember;
        }

        void RequestClose()
        {
            if (closeGroup != null)
            {
                closeGroup();
            }
            else
            {
                CloseOverview();
            }
        }

        protected override bool ShowWithoutActivation
        {
            get { return closeGroup != null; }
        }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= (int)(OvNative.WS_EX_LAYERED | Native.WS_EX_TOOLWINDOW | Native.WS_EX_TOPMOST);
                return cp;
            }
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            SetAlpha(animating ? 0 : 1);
            OvNative.ExcludeFromCapture(Handle);
        }

        void SetAlpha(double p)
        {
            if (IsHandleCreated)
            {
                byte a = (byte)Math.Max(0, Math.Min(255, (int)Math.Round(p * 255)));
                OvNative.SetLayeredWindowAttributes(Handle, 0, a, OvNative.LWA_ALPHA);
            }
        }

        public void TakeFocus()
        {
            if (!Native.SetForegroundWindow(Handle))
            {
                Gfx.keybd_event(0x12, 0x38, 0, UIntPtr.Zero);
                Gfx.keybd_event(0x12, 0x38, 2, UIntPtr.Zero);
                Native.SetForegroundWindow(Handle);
            }
            Activate();
        }

        // ---- showing / animation
        public void PrepareOpening(bool animate)
        {
            animating = animate;
            progress = animate ? 0 : 1;
            IntPtr hostHandle = host.Handle;
            IntPtr baseHandle = baseLayer.Handle;
            IntPtr handle = Handle;
            SetAlpha(progress);
            BuildLayout();
        }

        // Shows the three layers bottom-up (base, overview, previews) in one go.
        public void ShowLayers()
        {
            if (!built)
            {
                PrepareOpening(false);
            }
            baseLayer.Show();
            Show();
            host.Show(this);
            RestackLayers();
            // Paint every layer now so nothing is blank when the animation's first frame is shown.
            baseLayer.Update();
            Update();
            host.Update();
        }

        // Wallpaper at the bottom, this overview in the middle, live previews on top.
        void RestackLayers()
        {
            if (IsHandleCreated && host.IsHandleCreated && baseLayer.IsHandleCreated && !closing)
            {
                OvNative.StackBottomToTop(baseLayer.Handle, Handle, host.Handle);
            }
        }

        protected override void OnActivated(EventArgs e)
        {
            base.OnActivated(e);
            RestackLayers();
        }

        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            if (!built)
            {
                BuildLayout();
            }
            if (closeGroup == null)
            {
                Activate();
                Native.SetForegroundWindow(Handle);
            }
        }

        void SetFrame(double p)
        {
            progress = p;
            SetAlpha(p);
            foreach (WinTile w in wins)
            {
                PlaceThumb(w, Gfx.Lerp(w.StartRect, w.Rect, p), true);
            }
        }

        void BeginClosing()
        {
            hoverWin = null;
            hoverDesk = -1;
            hoverPlus = false;
            Invalidate();
            Update();
            foreach (WinTile w in wins)
            {
                if (Native.IsWindow(w.Hwnd))
                {
                    w.StartRect = RealRect(w.Hwnd);
                }
            }
            animating = true;
        }

        void EndOpening()
        {
            animating = false;
            SetFrame(1);
        }

        // Plays the open (or close) animation on every display's overview in the same frames.
        public static void AnimateGroup(IList<Overview> group, bool opening, int durationMs)
        {
            List<Overview> live = group.Where(o => !o.IsDisposed && o.IsHandleCreated).ToList();
            if (live.Count == 0)
            {
                return;
            }
            if (!opening)
            {
                foreach (Overview o in live)
                {
                    o.BeginClosing();
                }
            }
            else
            {
                // Let DWM compose the freshly shown layers before the clock starts, so the
                // first moving frame is not a stall.
                foreach (Overview o in live)
                {
                    o.SetFrame(0);
                }
                Gfx.Flush();
                Gfx.Flush();
            }
            var watch = Stopwatch.StartNew();
            int frames = 0;
            double lastMs = 0;
            double maxGap = 0;
            while (true)
            {
                double t = Math.Min(1.0, watch.Elapsed.TotalMilliseconds / Math.Max(1, durationMs));
                double e = Gfx.Spring(t);
                foreach (Overview o in live)
                {
                    o.SetFrame(opening ? e : 1 - e);
                }
                frames++;
                Gfx.Flush();
                double nowMs = watch.Elapsed.TotalMilliseconds;
                maxGap = Math.Max(maxGap, nowMs - lastMs);
                lastMs = nowMs;
                if (t >= 1.0)
                {
                    break;
                }
            }
            LastMaxFrameGapMs = maxGap;
            foreach (Overview o in live)
            {
                o.LastFrameCount = frames;
                if (opening)
                {
                    o.EndOpening();
                }
            }
        }

        public void RefreshLayout()
        {
            if (!closing)
            {
                BuildLayout();
            }
        }

        // ---- layout
        Rectangle RealRect(IntPtr hwnd)
        {
            Native.RECT r;
            Native.GetWindowRect(hwnd, out r);
            return new Rectangle(r.Left - Bounds.Left, r.Top - Bounds.Top, Math.Max(1, r.Width), Math.Max(1, r.Height));
        }

        void ClearThumbs()
        {
            foreach (WinTile w in wins)
            {
                if (w.Thumb != IntPtr.Zero)
                {
                    Gfx.DwmUnregisterThumbnail(w.Thumb);
                }
            }
            wins.Clear();
        }

        void BuildLayout()
        {
            ClearThumbs();
            desks.Clear();
            int width = ClientSize.Width;
            int height = ClientSize.Height;

            int n = desktopCount();
            float aspect = display.Work.Width / (float)Math.Max(1, display.Work.Height);
            int tileH = (int)(height * 0.12f);
            int tileW = (int)(tileH * aspect);
            int gap = (int)(22 * s);
            int plusSide = n < 9 ? (int)(tileH * 0.55f) : 0;
            int total = n * tileW + (n - 1) * gap + (n < 9 ? gap + plusSide : 0);
            if (total > width * 0.92)
            {
                float k = (float)(width * 0.92 / total);
                tileW = (int)(tileW * k);
                tileH = (int)(tileH * k);
                gap = (int)(gap * k);
                plusSide = (int)(plusSide * k);
                total = n * tileW + (n - 1) * gap + (n < 9 ? gap + plusSide : 0);
            }
            int x = (width - total) / 2;
            int top = (int)(26 * s);
            for (int i = 0; i < n; i++)
            {
                var tile = new DeskTile();
                tile.Index = i;
                tile.Rect = new Rectangle(x + i * (tileW + gap), top, tileW, tileH);
                desks.Add(tile);
            }
            plusRect = n < 9
                ? new Rectangle(x + n * (tileW + gap), top + (tileH - plusSide) / 2, plusSide, plusSide)
                : Rectangle.Empty;

            int stripBottom = top + tileH + (int)(44 * s);
            var area = new Rectangle((int)(48 * s), stripBottom, width - (int)(96 * s), height - stripBottom - (int)(40 * s));
            List<IntPtr> handles = manager.VisibleWindowsOn(display.Device)
                .Where(h => !Owns(h) && !Native.IsIconic(h) && Native.GetWindow(h, Native.GW_OWNER) == IntPtr.Zero)
                .ToList();
            int count = handles.Count;
            if (count > 0 && area.Width > 50 && area.Height > 50)
            {
                var sizes = handles.Select(h =>
                {
                    Native.RECT r;
                    Native.GetWindowRect(h, out r);
                    return new Size(Math.Max(100, r.Width), Math.Max(80, r.Height));
                }).ToList();
                double avgW = sizes.Average(z => z.Width);
                double avgH = sizes.Average(z => z.Height);
                int titleH = (int)(28 * s);
                int pad = (int)(22 * s);
                int bestCols = 1;
                double bestScale = 0;
                for (int cols = 1; cols <= count; cols++)
                {
                    int rows = (count + cols - 1) / cols;
                    double cw = area.Width / (double)cols - 2 * pad;
                    double ch = area.Height / (double)rows - 2 * pad - titleH;
                    double sc = Math.Min(cw / avgW, ch / avgH);
                    if (sc > bestScale)
                    {
                        bestScale = sc;
                        bestCols = cols;
                    }
                }
                int rowCount = (count + bestCols - 1) / bestCols;
                int cellW = area.Width / bestCols;
                int cellH = area.Height / rowCount;
                for (int i = 0; i < count; i++)
                {
                    int row = i / bestCols;
                    int col = i % bestCols;
                    int inRow = Math.Min(bestCols, count - row * bestCols);
                    int rowOffset = (area.Width - inRow * cellW) / 2;
                    var cell = new Rectangle(area.Left + rowOffset + col * cellW, area.Top + row * cellH, cellW, cellH);
                    var inner = new Rectangle(cell.Left + pad, cell.Top + pad, cell.Width - 2 * pad, cell.Height - 2 * pad - titleH);
                    Size src = sizes[i];
                    double scale = Math.Min(1.0, Math.Min(inner.Width / (double)src.Width, inner.Height / (double)src.Height));
                    int w = Math.Max(1, (int)(src.Width * scale));
                    int h = Math.Max(1, (int)(src.Height * scale));

                    var tile = new WinTile();
                    tile.Hwnd = handles[i];
                    tile.Rect = new Rectangle(inner.Left + (inner.Width - w) / 2, inner.Top + (inner.Height - h) / 2, w, h);
                    tile.StartRect = RealRect(handles[i]);
                    tile.Title = Native.TitleOf(handles[i]);
                    wins.Add(tile);
                }
                // Register bottom-most first so previews stack like the real windows.
                for (int i = wins.Count - 1; i >= 0; i--)
                {
                    IntPtr thumb;
                    if (Gfx.DwmRegisterThumbnail(host.Handle, wins[i].Hwnd, out thumb) == 0)
                    {
                        wins[i].Thumb = thumb;
                        PlaceThumb(wins[i], animating ? Gfx.Lerp(wins[i].StartRect, wins[i].Rect, progress) : wins[i].Rect, true);
                    }
                }
            }
            built = true;
            Invalidate();
        }

        static void PlaceThumb(WinTile tile, Rectangle dest, bool visible)
        {
            if (tile.Thumb == IntPtr.Zero)
            {
                return;
            }
            var props = new Gfx.DWM_THUMBNAIL_PROPERTIES();
            props.dwFlags = Gfx.DWM_TNP_RECTDESTINATION | Gfx.DWM_TNP_VISIBLE | Gfx.DWM_TNP_OPACITY | Gfx.DWM_TNP_SOURCECLIENTAREAONLY;
            props.rcDestination = Gfx.ToRECT(dest);
            props.opacity = 255;
            props.fVisible = visible;
            props.fSourceClientAreaOnly = false;
            Gfx.DwmUpdateThumbnailProperties(tile.Thumb, ref props);
        }

        // ---- painting (static; the fade is done by DWM through the layered alpha)
        protected override void OnPaintBackground(PaintEventArgs e)
        {
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            background.Blit(g, 0, 0);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            g.InterpolationMode = InterpolationMode.Bilinear;

            var center = new StringFormat();
            center.Alignment = StringAlignment.Center;
            center.LineAlignment = StringAlignment.Center;
            center.Trimming = StringTrimming.EllipsisCharacter;
            center.FormatFlags = StringFormatFlags.NoWrap;

            using (var accent = new Pen(Color.FromArgb(0, 120, 212), 3 * s))
            using (var white = new Pen(Color.FromArgb(235, 255, 255, 255), 2.5f * s))
            using (var hover = new Pen(Color.FromArgb(150, 255, 255, 255), 2 * s))
            using (var empty = new SolidBrush(Color.FromArgb(150, 40, 40, 40)))
            using (var labelBrush = new SolidBrush(Color.FromArgb(230, 255, 255, 255)))
            using (var dimLabel = new SolidBrush(Color.FromArgb(160, 255, 255, 255)))
            {
                int current = CurrentDesktop;
                foreach (DeskTile d in desks)
                {
                    if (deskDragActive && d == pressedDesk)
                    {
                        continue;
                    }
                    int slot = deskDragActive ? SlotOf(d.Index) : d.Index;
                    Pen border = null;
                    if (dragActive && d.Index == hoverDesk)
                    {
                        border = accent;
                    }
                    else if (d.Index == current)
                    {
                        border = white;
                    }
                    else if (!deskDragActive && d.Index == hoverDesk)
                    {
                        border = hover;
                    }
                    DrawDesk(g, d.Index, desks[slot].Rect, slot, border, d.Index == current ? labelBrush : dimLabel, empty, center, current);
                }
                if (deskDragActive && pressedDesk != null)
                {
                    Rectangle r = DraggedDeskRect();
                    Rectangle shadowRect = r;
                    shadowRect.Offset((int)(4 * s), (int)(6 * s));
                    using (GraphicsPath shadowPath = Gfx.RoundedRect(shadowRect, 8 * s))
                    using (var shadow = new SolidBrush(Color.FromArgb(110, 0, 0, 0)))
                    {
                        g.FillPath(shadow, shadowPath);
                    }
                    DrawDesk(g, pressedDesk.Index, r, deskInsertIndex, accent, labelBrush, empty, center, current);
                }

                if (!plusRect.IsEmpty)
                {
                    using (GraphicsPath path = Gfx.RoundedRect(plusRect, plusRect.Width / 2f))
                    using (var plusFill = new SolidBrush(Color.FromArgb(hoverPlus ? 140 : 90, 255, 255, 255)))
                    {
                        g.FillPath(plusFill, path);
                    }
                    g.DrawString("+", plusFont, Brushes.White,
                        new RectangleF(plusRect.X, plusRect.Y - 3 * s, plusRect.Width, plusRect.Height), center);
                }

                if (wins.Count == 0)
                {
                    g.DrawString("No open windows on this desktop", labelFont, dimLabel,
                        new RectangleF(0, ClientSize.Height / 2f, ClientSize.Width, 30 * s), center);
                }
                foreach (WinTile w in wins)
                {
                    if (dragActive && w == pressedWin)
                    {
                        continue;
                    }
                    if (w == hoverWin)
                    {
                        Rectangle r = w.Rect;
                        r.Inflate((int)(4 * s), (int)(4 * s));
                        using (GraphicsPath path = Gfx.RoundedRect(r, 8 * s))
                        {
                            g.DrawPath(accent, path);
                        }
                    }
                    g.DrawString(w.Title, titleFont, w == hoverWin ? labelBrush : dimLabel,
                        new RectangleF(w.Rect.Left - 40 * s, w.Rect.Bottom + 8 * s, w.Rect.Width + 80 * s, 22 * s), center);
                }
            }
        }

        // ---- desktop strip drawing / rearranging
        void DrawDesk(Graphics g, int index, Rectangle rect, int slot, Pen border, Brush labelBrush, Brush emptyBrush,
            StringFormat center, int current)
        {
            using (GraphicsPath path = Gfx.RoundedRect(rect, 8 * s))
            {
                Bitmap img = cache.Get(display.Device, index);
                if (img != null)
                {
                    g.SetClip(path);
                    g.DrawImage(img, rect);
                    g.ResetClip();
                }
                else
                {
                    g.FillPath(emptyBrush, path);
                }
                if (border != null)
                {
                    g.DrawPath(border, path);
                }
            }
            int hidden = manager.Hidden.Count(w => w.Device == display.Device && w.Desktop == index);
            string label = "Desktop " + (slot + 1);
            if (index != current && cache.Get(display.Device, index) == null && hidden > 0)
            {
                label += "  \u00B7  " + hidden + (hidden == 1 ? " window" : " windows");
            }
            g.DrawString(label, labelFont, labelBrush,
                new RectangleF(rect.Left - 20 * s, rect.Bottom + 4 * s, rect.Width + 40 * s, 22 * s), center);
        }

        // Where desktop 'index' sits while another desktop is being dragged.
        int SlotOf(int index)
        {
            var order = Enumerable.Range(0, desks.Count).Where(i => i != pressedDesk.Index).ToList();
            order.Insert(Math.Max(0, Math.Min(order.Count, deskInsertIndex)), pressedDesk.Index);
            return order.IndexOf(index);
        }

        Rectangle DraggedDeskRect()
        {
            Rectangle r = pressedDesk.Rect;
            int minX = desks[0].Rect.Left;
            int maxX = desks[desks.Count - 1].Rect.Left;
            r.X = Math.Max(minX, Math.Min(maxX, deskDragX - deskDragOffset));
            r.Y -= (int)(6 * s); // lifted while dragging
            return r;
        }

        // ---- input
        DeskTile DeskAt(Point p)
        {
            return desks.FirstOrDefault(d => d.Rect.Contains(p));
        }

        WinTile WinAt(Point p)
        {
            return wins.FirstOrDefault(w => w.Rect.Contains(p));
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button == MouseButtons.Left && !animating)
            {
                pressedWin = WinAt(e.Location);
                pressedDesk = pressedWin == null ? DeskAt(e.Location) : null;
                if (pressedDesk != null)
                {
                    deskDragOffset = e.X - pressedDesk.Rect.Left;
                    deskDragX = e.X;
                    deskInsertIndex = pressedDesk.Index;
                }
                pressPoint = e.Location;
                dragActive = false;
                deskDragActive = false;
            }
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            if (animating)
            {
                return;
            }
            if (pressedDesk != null && e.Button == MouseButtons.Left && desks.Count > 1)
            {
                if (!deskDragActive && Math.Abs(e.X - pressPoint.X) > 6 * s)
                {
                    deskDragActive = true;
                    Cursor = Cursors.SizeWE;
                }
                if (deskDragActive)
                {
                    deskDragX = e.X;
                    int pitch = Math.Max(1, desks[1].Rect.Left - desks[0].Rect.Left);
                    int index = (int)Math.Round((DraggedDeskRect().Left - desks[0].Rect.Left) / (double)pitch);
                    deskInsertIndex = Math.Max(0, Math.Min(desks.Count - 1, index));
                    Invalidate();
                    return;
                }
            }
            if (pressedWin != null && e.Button == MouseButtons.Left)
            {
                if (!dragActive && (Math.Abs(e.X - pressPoint.X) > 6 * s || Math.Abs(e.Y - pressPoint.Y) > 6 * s))
                {
                    dragActive = true;
                }
                if (dragActive)
                {
                    int w = Math.Max(60, pressedWin.Rect.Width / 2);
                    int h = Math.Max(40, pressedWin.Rect.Height / 2);
                    PlaceThumb(pressedWin, new Rectangle(e.X - w / 2, e.Y - h / 2, w, h), true);
                    DeskTile over = DeskAt(e.Location);
                    int newHover = over == null ? -1 : over.Index;
                    if (newHover != hoverDesk)
                    {
                        hoverDesk = newHover;
                        Invalidate();
                    }
                    return;
                }
            }
            DeskTile desk = DeskAt(e.Location);
            WinTile win = desk == null ? WinAt(e.Location) : null;
            bool plus = !plusRect.IsEmpty && plusRect.Contains(e.Location);
            int deskIndex = desk == null ? -1 : desk.Index;
            if (deskIndex != hoverDesk || win != hoverWin || plus != hoverPlus)
            {
                hoverDesk = deskIndex;
                hoverWin = win;
                hoverPlus = plus;
                Cursor = (desk != null || win != null || plus) ? Cursors.Hand : Cursors.Default;
                Invalidate();
            }
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e);
            if (e.Button != MouseButtons.Left || animating)
            {
                return;
            }
            if (deskDragActive && pressedDesk != null)
            {
                int from = pressedDesk.Index;
                int to = deskInsertIndex;
                int count = desks.Count;
                deskDragActive = false;
                pressedDesk = null;
                Cursor = Cursors.Default;
                if (from != to)
                {
                    manager.ReorderDesktops(display.Device, from, to);
                    cache.Reorder(display.Device, from, to, count);
                    SlideOverlay.RemapSnapshots(display.Device, from, to);
                }
                BuildLayout();
                return;
            }
            pressedDesk = null;
            if (dragActive && pressedWin != null)
            {
                DeskTile target = DeskAt(e.Location);
                IntPtr hwnd = pressedWin.Hwnd;
                dragActive = false;
                pressedWin = null;
                hoverDesk = -1;
                if (target != null && target.Index != CurrentDesktop)
                {
                    SlideOverlay.SendWindow(manager, display, hwnd, target.Index);
                }
                BuildLayout();
                return;
            }
            WinTile clickedWin = WinAt(e.Location);
            if (pressedWin != null && clickedWin == pressedWin)
            {
                IntPtr hwnd = pressedWin.Hwnd;
                pressedWin = null;
                RequestClose();
                if (Native.IsIconic(hwnd))
                {
                    Native.ShowWindow(hwnd, 9);
                }
                Native.SetForegroundWindow(hwnd);
                return;
            }
            pressedWin = null;
            DeskTile desk = DeskAt(e.Location);
            if (desk != null)
            {
                if (desk.Index != CurrentDesktop)
                {
                    pendingSwitch = desk.Index;
                }
                RequestClose();
                return;
            }
            if (!plusRect.IsEmpty && plusRect.Contains(e.Location))
            {
                if (addDesktop())
                {
                    BuildLayout();
                }
                return;
            }
            RequestClose();
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);
            if (e.KeyCode == Keys.Escape || e.KeyCode == Keys.Return)
            {
                RequestClose();
            }
            else if (e.KeyCode >= Keys.D1 && e.KeyCode <= Keys.D9 && !e.Control && !e.Alt)
            {
                int index = e.KeyCode - Keys.D1;
                if (index < desktopCount() && index != CurrentDesktop)
                {
                    pendingSwitch = index;
                }
                RequestClose();
            }
        }

        protected override void OnDeactivate(EventArgs e)
        {
            base.OnDeactivate(e);
            if (closing || dragActive)
            {
                return;
            }
            BeginInvoke(new Action(() =>
            {
                if (closing)
                {
                    return;
                }
                IntPtr foreground = Native.GetForegroundWindow();
                if (Owns(foreground) || (isGroupWindow != null && isGroupWindow(foreground)))
                {
                    return; // focus moved to the overview on another display
                }
                Form active = Form.ActiveForm;
                if (active != null && active.IsHandleCreated
                    && (Owns(active.Handle) || (isGroupWindow != null && isGroupWindow(active.Handle))))
                {
                    return;
                }
                RequestClose();
            }));
        }

        public void CloseOverview()
        {
            if (closing)
            {
                return;
            }
            closing = true;
            ClearThumbs();
            host.Hide();
            Hide();
            baseLayer.Hide();
            int target = pendingSwitch;
            host.Close();
            Close();
            if (!baseLayer.IsDisposed)
            {
                baseLayer.Close();
            }
            if (target >= 0 && switchAfterClose != null)
            {
                switchAfterClose(target);
            }
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            ClearThumbs();
            base.OnFormClosed(e);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                labelFont.Dispose();
                titleFont.Dispose();
                plusFont.Dispose();
                // The base layer owns this form, and disposing an owner disposes its owned forms,
                // so guard against disposing each other in a loop.
                if (!disposingLayers)
                {
                    disposingLayers = true;
                    if (!host.IsDisposed && !host.Disposing)
                    {
                        host.Dispose();
                    }
                    if (!baseLayer.IsDisposed && !baseLayer.Disposing)
                    {
                        baseLayer.Dispose();
                    }
                }
            }
            base.Dispose(disposing);
        }
    }
}
