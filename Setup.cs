// SplitDesk installer: per-user install (no administrator rights), Start Menu shortcut,
// "Apps > Installed apps" entry with uninstaller, optional autostart and touchpad swipes.
//
//   SplitDesk-Setup.exe                 interactive install / update
//   SplitDesk-Setup.exe /S              silent install with default options
//   "Uninstall SplitDesk.exe" /uninstall [/S] [/purge]
//
// Options used by the automated test (keep the real install untouched):
//   /dir:<folder> /shortcuts:<folder> /regkey:<name> /runvalue:<name> /self:<path>
//   /noautostart /nogestures /nolaunch

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace SplitDesk
{
    class SetupOptions
    {
        public bool Silent;
        public bool Uninstall;
        public bool Purge;
        public bool Autostart = true;
        public bool Gestures = true;
        public bool Launch = true;
        public string InstallDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "SplitDesk");
        public string ShortcutDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs));
        public string UninstallKeyName = "SplitDesk";
        public string RunValueName = "SplitDesk";
        public string SelfPath;

        public static SetupOptions Parse(string[] args)
        {
            var o = new SetupOptions();
            foreach (string raw in args)
            {
                string a = raw.Trim();
                string lower = a.ToLowerInvariant();
                if (lower == "/s" || lower == "/silent" || lower == "/quiet")
                {
                    o.Silent = true;
                }
                else if (lower == "/uninstall")
                {
                    o.Uninstall = true;
                }
                else if (lower == "/purge")
                {
                    o.Purge = true;
                }
                else if (lower == "/noautostart")
                {
                    o.Autostart = false;
                }
                else if (lower == "/nogestures")
                {
                    o.Gestures = false;
                }
                else if (lower == "/nolaunch")
                {
                    o.Launch = false;
                }
                else if (lower.StartsWith("/dir:"))
                {
                    o.InstallDir = a.Substring(5).Trim('"');
                }
                else if (lower.StartsWith("/shortcuts:"))
                {
                    o.ShortcutDir = a.Substring(11).Trim('"');
                }
                else if (lower.StartsWith("/regkey:"))
                {
                    o.UninstallKeyName = a.Substring(8);
                }
                else if (lower.StartsWith("/runvalue:"))
                {
                    o.RunValueName = a.Substring(10);
                }
                else if (lower.StartsWith("/self:"))
                {
                    o.SelfPath = a.Substring(6).Trim('"');
                }
            }
            if (string.IsNullOrEmpty(o.SelfPath))
            {
                Assembly entry = Assembly.GetEntryAssembly();
                o.SelfPath = entry == null ? null : entry.Location;
            }
            return o;
        }
    }

    static class Installer
    {
        const string UninstallRoot = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\";
        const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
        public const string AppExe = "SplitDesk.exe";
        public const string UninstallerExe = "Uninstall SplitDesk.exe";
        static readonly string[] Payload = { "SplitDesk.exe", "README.txt", "LICENSE.txt" };

        public static string InstalledVersion(SetupOptions o)
        {
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(UninstallRoot + o.UninstallKeyName))
            {
                return key == null ? null : key.GetValue("DisplayVersion") as string;
            }
        }

        // Asks a running SplitDesk to quit cleanly (it restores hidden windows) and waits for it.
        public static bool CloseRunningApp(int timeoutMs)
        {
            try
            {
                using (EventWaitHandle exitEvent = EventWaitHandle.OpenExisting(@"Local\SplitDesk.Exit"))
                {
                    exitEvent.Set();
                }
            }
            catch (WaitHandleCannotBeOpenedException)
            {
            }
            var watch = Stopwatch.StartNew();
            while (watch.ElapsedMilliseconds < timeoutMs)
            {
                try
                {
                    using (Mutex m = Mutex.OpenExisting(@"Local\SplitDesk.SingleInstance"))
                    {
                    }
                }
                catch (WaitHandleCannotBeOpenedException)
                {
                    return true; // no instance any more
                }
                Thread.Sleep(150);
            }
            return false;
        }

        public static void Install(SetupOptions o, Action<string> progress)
        {
            progress("Closing SplitDesk if it is running\u2026");
            CloseRunningApp(10000);

            progress("Copying files\u2026");
            Directory.CreateDirectory(o.InstallDir);
            Assembly me = Assembly.GetExecutingAssembly();
            long totalBytes = 0;
            foreach (string name in Payload)
            {
                using (Stream s = me.GetManifestResourceStream(name))
                {
                    if (s == null)
                    {
                        throw new InvalidOperationException("The installer is damaged (missing " + name + ").");
                    }
                    string target = Path.Combine(o.InstallDir, name);
                    WriteWithRetry(target, s);
                    totalBytes += new FileInfo(target).Length;
                }
            }
            string uninstaller = Path.Combine(o.InstallDir, UninstallerExe);
            if (!string.IsNullOrEmpty(o.SelfPath) && File.Exists(o.SelfPath)
                && !string.Equals(Path.GetFullPath(o.SelfPath), Path.GetFullPath(uninstaller), StringComparison.OrdinalIgnoreCase))
            {
                File.Copy(o.SelfPath, uninstaller, true);
                totalBytes += new FileInfo(uninstaller).Length;
            }
            string exe = Path.Combine(o.InstallDir, AppExe);

            progress("Creating shortcuts\u2026");
            Directory.CreateDirectory(o.ShortcutDir);
            CreateShortcut(Path.Combine(o.ShortcutDir, "SplitDesk.lnk"), exe, "", o.InstallDir, ProductInfo.Name + " - separate desktops for each display");

            progress("Registering with Windows\u2026");
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(UninstallRoot + o.UninstallKeyName))
            {
                key.SetValue("DisplayName", ProductInfo.Name);
                key.SetValue("DisplayVersion", ProductInfo.Version);
                key.SetValue("Publisher", ProductInfo.Publisher);
                key.SetValue("DisplayIcon", exe + ",0");
                key.SetValue("InstallLocation", o.InstallDir);
                key.SetValue("InstallDate", DateTime.Now.ToString("yyyyMMdd"));
                key.SetValue("UninstallString", "\"" + uninstaller + "\" /uninstall");
                key.SetValue("QuietUninstallString", "\"" + uninstaller + "\" /uninstall /S");
                key.SetValue("EstimatedSize", (int)Math.Max(1, totalBytes / 1024), RegistryValueKind.DWord);
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                if (!string.IsNullOrEmpty(ProductInfo.Website))
                {
                    key.SetValue("URLInfoAbout", ProductInfo.Website);
                }
            }

            using (RegistryKey run = Registry.CurrentUser.CreateSubKey(RunKey))
            {
                if (o.Autostart)
                {
                    run.SetValue(o.RunValueName, "\"" + exe + "\" --autostart");
                }
                else
                {
                    run.DeleteValue(o.RunValueName, false);
                }
            }

            if (o.Gestures && TouchpadGestures.HasPrecisionTouchpad())
            {
                progress("Setting up touchpad swipes\u2026");
                TouchpadGestures.Apply();
            }

            if (o.Launch)
            {
                progress("Starting SplitDesk\u2026");
                Process.Start(new ProcessStartInfo(exe) { WorkingDirectory = o.InstallDir, UseShellExecute = true });
            }
            progress("Done.");
        }

        static void WriteWithRetry(string target, Stream source)
        {
            for (int attempt = 0; ; attempt++)
            {
                try
                {
                    using (FileStream f = File.Create(target))
                    {
                        source.CopyTo(f);
                    }
                    return;
                }
                catch (IOException)
                {
                    if (attempt >= 20)
                    {
                        throw;
                    }
                    Thread.Sleep(250); // the old SplitDesk.exe may still be closing
                    source.Position = 0;
                }
            }
        }

        public static void Uninstall(SetupOptions o, Action<string> progress)
        {
            progress("Closing SplitDesk\u2026");
            CloseRunningApp(10000);

            if (o.Gestures && TouchpadGestures.HasBackup())
            {
                progress("Restoring your touchpad gestures\u2026");
                TouchpadGestures.Restore();
            }

            progress("Removing shortcuts and registry entries\u2026");
            using (RegistryKey run = Registry.CurrentUser.CreateSubKey(RunKey))
            {
                run.DeleteValue(o.RunValueName, false);
            }
            try
            {
                File.Delete(Path.Combine(o.ShortcutDir, "SplitDesk.lnk"));
            }
            catch (Exception)
            {
            }
            Registry.CurrentUser.DeleteSubKeyTree(UninstallRoot + o.UninstallKeyName, false);

            if (o.Purge)
            {
                try
                {
                    Directory.Delete(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "SplitDesk"), true);
                }
                catch (Exception)
                {
                }
            }

            progress("Removing files\u2026");
            string running = string.IsNullOrEmpty(o.SelfPath) ? "" : Path.GetFullPath(o.SelfPath);
            bool selfInside = running.StartsWith(Path.GetFullPath(o.InstallDir).TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase);
            if (Directory.Exists(o.InstallDir))
            {
                foreach (string file in Directory.GetFiles(o.InstallDir))
                {
                    if (!string.Equals(Path.GetFullPath(file), running, StringComparison.OrdinalIgnoreCase))
                    {
                        try
                        {
                            File.Delete(file);
                        }
                        catch (Exception)
                        {
                        }
                    }
                }
                if (selfInside)
                {
                    // The uninstaller cannot delete itself while running: remove the folder right after it exits.
                    Process.Start(new ProcessStartInfo("cmd.exe",
                        "/c ping 127.0.0.1 -n 3 > nul & rmdir /s /q \"" + o.InstallDir + "\"")
                    {
                        CreateNoWindow = true,
                        UseShellExecute = false,
                        WindowStyle = ProcessWindowStyle.Hidden
                    });
                }
                else
                {
                    try
                    {
                        Directory.Delete(o.InstallDir, true);
                    }
                    catch (Exception)
                    {
                    }
                }
            }
            progress("Done.");
        }

        static void CreateShortcut(string path, string target, string arguments, string workingDir, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            object shell = Activator.CreateInstance(shellType);
            object link = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { path });
            Type linkType = link.GetType();
            linkType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, link, new object[] { target });
            linkType.InvokeMember("Arguments", BindingFlags.SetProperty, null, link, new object[] { arguments });
            linkType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, link, new object[] { workingDir });
            linkType.InvokeMember("Description", BindingFlags.SetProperty, null, link, new object[] { description });
            linkType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, link, new object[] { target + ",0" });
            linkType.InvokeMember("Save", BindingFlags.InvokeMethod, null, link, null);
        }
    }

    class SetupForm : Form
    {
        readonly SetupOptions options;
        readonly Label heading;
        readonly Label body;
        readonly Label status;
        readonly CheckBox autostart;
        readonly CheckBox gestures;
        readonly CheckBox launch;
        readonly Button primary;
        readonly Button cancel;
        bool finished;

        public SetupForm(SetupOptions o)
        {
            options = o;
            Text = ProductInfo.Name + " " + ProductInfo.Version + " Setup";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.None; // scaled for the display's DPI in ScaleForDpi()
            ClientSize = new Size(560, 330);
            Font = new Font("Segoe UI", 9F);
            BackColor = Color.White;
            try
            {
                Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch (Exception)
            {
            }

            string installed = Installer.InstalledVersion(o);
            heading = new Label
            {
                Text = o.Uninstall ? "Uninstall " + ProductInfo.Name
                    : installed != null ? "Update " + ProductInfo.Name + (installed == ProductInfo.Version ? "" : " " + installed + " \u2192 " + ProductInfo.Version)
                    : "Install " + ProductInfo.Name + " " + ProductInfo.Version,
                Font = new Font("Segoe UI Semibold", 15F),
                Location = new Point(24, 20),
                AutoSize = true
            };
            body = new Label
            {
                Text = o.Uninstall
                    ? "This removes SplitDesk from your PC. Any windows hidden on other desktops are shown again,\nand your previous touchpad gestures are restored."
                    : "Separate virtual desktops for each display, with macOS-style gestures.\n\nInstalls for your user account only (no administrator rights needed) to:\n" + o.InstallDir,
                Location = new Point(26, 62),
                Size = new Size(510, 90)
            };
            bool hasTouchpad = TouchpadGestures.HasPrecisionTouchpad();
            autostart = new CheckBox { Text = "Start SplitDesk when I sign in to Windows", Checked = o.Autostart, Location = new Point(28, 160), AutoSize = true };
            gestures = new CheckBox
            {
                Text = hasTouchpad ? "Use 3- and 4-finger swipes for SplitDesk (your current gestures are saved)"
                    : "Touchpad swipes (no precision touchpad found)",
                Checked = o.Gestures && hasTouchpad,
                Enabled = hasTouchpad,
                Location = new Point(28, 186),
                AutoSize = true
            };
            launch = new CheckBox { Text = "Start SplitDesk when setup finishes", Checked = o.Launch, Location = new Point(28, 212), AutoSize = true };
            status = new Label { Location = new Point(26, 250), Size = new Size(510, 22), ForeColor = Color.DimGray };
            primary = new Button
            {
                Text = o.Uninstall ? "Uninstall" : installed != null ? "Update" : "Install",
                Location = new Point(356, 284),
                Size = new Size(92, 30)
            };
            cancel = new Button { Text = "Cancel", Location = new Point(454, 284), Size = new Size(92, 30) };
            primary.Click += (s, e) => Run();
            cancel.Click += (s, e) => Close();
            AcceptButton = primary;
            CancelButton = cancel;
            Controls.AddRange(new Control[] { heading, body, status, primary, cancel });
            if (!o.Uninstall)
            {
                Controls.AddRange(new Control[] { autostart, gestures, launch });
            }
            ScaleForDpi();
        }

        // Fonts are in points and already follow the display scaling; positions and sizes are in
        // pixels, so scale them by the same factor (e.g. 1.5 at 150 %) to keep the layout intact.
        void ScaleForDpi()
        {
            float s;
            using (Graphics g = CreateGraphics())
            {
                s = g.DpiX / 96f;
            }
            if (Math.Abs(s - 1f) < 0.01f)
            {
                return;
            }
            ClientSize = new Size((int)(ClientSize.Width * s), (int)(ClientSize.Height * s));
            foreach (Control c in Controls)
            {
                c.Location = new Point((int)(c.Left * s), (int)(c.Top * s));
                if (!c.AutoSize)
                {
                    c.Size = new Size((int)(c.Width * s), (int)(c.Height * s));
                }
            }
        }

        void Run()
        {
            if (finished)
            {
                Close();
                return;
            }
            primary.Enabled = false;
            cancel.Enabled = false;
            autostart.Enabled = false;
            gestures.Enabled = false;
            launch.Enabled = false;
            options.Autostart = autostart.Checked;
            options.Gestures = options.Uninstall || gestures.Checked;
            options.Launch = launch.Checked;
            Action<string> progress = text =>
            {
                status.Text = text;
                status.Refresh();
            };
            try
            {
                if (options.Uninstall)
                {
                    options.Purge = MessageBox.Show(this, "Also delete your SplitDesk settings?", Text,
                        MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) == DialogResult.Yes;
                    Installer.Uninstall(options, progress);
                    heading.Text = ProductInfo.Name + " was removed";
                    body.Text = "Thanks for trying SplitDesk.";
                }
                else
                {
                    Installer.Install(options, progress);
                    heading.Text = ProductInfo.Name + " is installed";
                    body.Text = "Look for the SplitDesk icon next to the clock.\n\n"
                        + "Ctrl+Alt+\u2190/\u2192 or a 3-finger swipe switches the desktop of the display under the mouse.\n"
                        + "Ctrl+Alt+\u2191 or a swipe up shows the overview. Right-click the tray icon for options.";
                }
                status.Text = "";
                finished = true;
                primary.Text = "Finish";
                primary.Enabled = true;
            }
            catch (Exception ex)
            {
                status.ForeColor = Color.Firebrick;
                status.Text = "Failed: " + ex.Message;
                primary.Enabled = true;
                cancel.Enabled = true;
            }
        }
    }

    static class SetupProgram
    {
        [STAThread]
        static int Main(string[] args)
        {
            SetupOptions o = SetupOptions.Parse(args);
            if (o.Silent)
            {
                try
                {
                    if (o.Uninstall)
                    {
                        Installer.Uninstall(o, s => { });
                    }
                    else
                    {
                        Installer.Install(o, s => { });
                    }
                    return 0;
                }
                catch (Exception ex)
                {
                    try
                    {
                        File.WriteAllText(Path.Combine(Path.GetTempPath(), "SplitDesk-setup-error.txt"), ex.ToString());
                    }
                    catch (Exception)
                    {
                    }
                    return 1;
                }
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm(o));
            return 0;
        }
    }
}
