// SplitDesk touchpad gestures: maps 3- and 4-finger swipes to SplitDesk's shortcuts, the same way
// Settings > Bluetooth & devices > Touchpad > Advanced gestures > "Custom shortcut" stores them.
// Shared by SplitDesk.exe and the installer.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Microsoft.Win32;

namespace SplitDesk
{
    static class TouchpadGestures
    {
        const string KeyPath = @"Software\Microsoft\Windows\CurrentVersion\PrecisionTouchPad";
        const int CustomShortcut = 0xFFFF;
        const int CtrlAlt = 0x11; // modifier bits used by Settings for Ctrl+Alt
        const int VkLeft = 0x25;
        const int VkUp = 0x26;
        const int VkRight = 0x27;
        const int VkDown = 0x28;

        static readonly string[] Fingers = { "Three", "Four" };

        static string BackupPath
        {
            get
            {
                return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                    "SplitDesk", "touchpad-gestures-backup.txt");
            }
        }

        // Precision touchpads (the only kind with these gestures) have this registry key.
        public static bool HasPrecisionTouchpad()
        {
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(KeyPath))
            {
                return key != null;
            }
        }

        static IEnumerable<string> ValueNames()
        {
            foreach (string f in Fingers)
            {
                yield return f + "FingerSlideEnabled";
                foreach (string dir in new[] { "Left", "Right", "Up", "Down" })
                {
                    yield return f + "Finger" + dir;
                    yield return f + "Finger" + dir + "KeyParams";
                }
            }
        }

        public static bool IsApplied()
        {
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(KeyPath))
            {
                if (key == null)
                {
                    return false;
                }
                object value = key.GetValue("ThreeFingerLeftKeyParams");
                return value is int && (int)value == ((VkRight << 16) | CtrlAlt);
            }
        }

        // Swipe left = next desktop, right = previous, up = overview, down = close overview / show desktop.
        public static bool Apply()
        {
            if (!HasPrecisionTouchpad())
            {
                return false;
            }
            Backup();
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(KeyPath))
            {
                foreach (string f in Fingers)
                {
                    key.SetValue(f + "FingerSlideEnabled", CustomShortcut, RegistryValueKind.DWord);
                    Set(key, f + "FingerLeft", VkRight);
                    Set(key, f + "FingerRight", VkLeft);
                    Set(key, f + "FingerUp", VkUp);
                    Set(key, f + "FingerDown", VkDown);
                }
            }
            return true;
        }

        static void Set(RegistryKey key, string name, int vk)
        {
            key.SetValue(name, CustomShortcut, RegistryValueKind.DWord);
            key.SetValue(name + "KeyParams", (vk << 16) | CtrlAlt, RegistryValueKind.DWord);
        }

        // Remembers the user's own gesture settings once, so uninstall can put them back.
        static void Backup()
        {
            if (File.Exists(BackupPath))
            {
                return;
            }
            Directory.CreateDirectory(Path.GetDirectoryName(BackupPath));
            var lines = new List<string>();
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(KeyPath))
            {
                foreach (string name in ValueNames())
                {
                    object value = key == null ? null : key.GetValue(name);
                    lines.Add(name + "=" + (value is int ? ((int)value).ToString() : "-"));
                }
            }
            File.WriteAllLines(BackupPath, lines);
        }

        public static bool HasBackup()
        {
            return File.Exists(BackupPath);
        }

        public static void Restore()
        {
            if (!File.Exists(BackupPath))
            {
                return;
            }
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(KeyPath))
            {
                foreach (string line in File.ReadAllLines(BackupPath))
                {
                    int eq = line.IndexOf('=');
                    if (eq <= 0)
                    {
                        continue;
                    }
                    string name = line.Substring(0, eq);
                    string value = line.Substring(eq + 1);
                    int number;
                    if (value == "-")
                    {
                        key.DeleteValue(name, false);
                    }
                    else if (int.TryParse(value, out number))
                    {
                        key.SetValue(name, number, RegistryValueKind.DWord);
                    }
                }
            }
            File.Delete(BackupPath);
        }

        public static void OpenSettingsPage()
        {
            try
            {
                Process.Start("ms-settings:devices-touchpad");
            }
            catch (Exception)
            {
            }
        }
    }
}
