# SplitDesk setup guide

![SplitDesk](docs/images/hero.png)

SplitDesk gives **every display its own virtual desktops** on Windows 10 and 11, like Spaces on a Mac.
Swipe on one screen and only that screen changes; the other one stays put.

This guide takes about **5 minutes**. Prefer to watch? The
[80-second setup tutorial](media/SplitDesk-setup-tutorial-720p.mp4) shows every step.

---

## 1. Check that your PC is ready

| You need | How to check |
|---|---|
| Windows 10 or Windows 11 | Settings > System > About |
| Nothing else to install | SplitDesk uses the .NET Framework that is already part of Windows |
| A precision touchpad (optional) | Settings > Bluetooth & devices > Touchpad says *"Your device has a precision touchpad"* |

No administrator rights are needed. One monitor works too; SplitDesk shines with two or more.

---

## 2. Download

Download **`SplitDesk-<version>-Setup.exe`** from the project's *Releases* page.

Prefer no installer? Download **`SplitDesk-<version>-portable.zip`** instead and skip to
[Portable version](#portable-version).

> **Windows may warn you.** New apps from small developers have no download history yet.
> - **"Windows protected your PC"** (SmartScreen): click **More info** > **Run anyway**.
> - **"Smart App Control blocked an app"**: Smart App Control only allows signed apps and has no
>   "run anyway" button. Use a release marked **signed** on the Releases page. (Turning Smart App
>   Control off is possible but Windows won't let you turn it back on without resetting the PC,
>   so we don't recommend it.)

---

## 3. Install

1. Double-click **SplitDesk-Setup.exe**.
2. Choose your options (all on by default):
   - **Start SplitDesk when I sign in to Windows**
   - **Use 3- and 4-finger touchpad swipes for SplitDesk** - your current gesture settings are
     saved first and put back if you uninstall
   - **Start SplitDesk when setup finishes**
3. Click **Install**, then **Finish**.

SplitDesk installs to `%LOCALAPPDATA%\Programs\SplitDesk`, adds a Start Menu shortcut and appears
in **Settings > Apps > Installed apps**.

---

## 4. Find SplitDesk

SplitDesk lives in the **system tray**, next to the clock: a small blue icon with numbers - the
current desktop of each display, left to right (`11` = both on Desktop 1).

Can't see it? Click the **^** arrow next to the clock and drag the icon onto the taskbar.
Right-click the icon for every option.

---

## 5. Switch desktops

![Only one screen slides](docs/images/one-screen-slide.png)

Point at a display with the mouse, then:

| Action | Touchpad (3 or 4 fingers) | Keyboard |
|---|---|---|
| Next desktop on this display | swipe **left** | **Ctrl+Alt+→** |
| Previous desktop | swipe **right** | **Ctrl+Alt+←** |
| Jump to desktop 1-4 | | **Ctrl+Alt+1...4** |
| Overview of every display | swipe **up** | **Ctrl+Alt+↑** |
| Close overview (or show desktop) | swipe **down** | **Ctrl+Alt+↓** |
| Send the active window to desktop 1-4 | | **Ctrl+Alt+Shift+1...4** |
| Send the active window left / right | | **Ctrl+Alt+Shift+← / →** |
| Pin a window to every desktop of its display | | **Ctrl+Alt+P** |

Things to know:

- **New windows** open on the current desktop of the display they appear on.
- **Move a window to another display** (drag it, or Win+Shift+←/→) and it joins that display's current desktop.
- Windows on other desktops are hidden from the taskbar and Alt+Tab - just like on a Mac.

---

## 6. The overview

![Overview on every display](docs/images/overview.png)

Swipe up (or **Ctrl+Alt+↑**) and every display shows its own desktops along the top and its windows below.

- **Click a desktop** to slide to it.
- **Click a window** to bring it forward.
- **Drag a window onto a desktop** to move it there.
- **Drag desktops left or right** to rearrange them.
- **+** adds a desktop (up to 9).
- **Esc**, a click on empty space or a swipe down closes it.

![Rearranging desktops](docs/images/rearrange.png)

---

## 7. Touchpad swipes not working?

If you ticked the touchpad option during setup and swipes still switch **both** screens (or do nothing):

1. **Sign out of Windows and back in** - Windows sometimes only picks up new gesture settings then.
2. Still not working? Right-click the tray icon > **Set up touchpad swipes...**, then sign out and in again.
3. Prefer to do it by hand?
   1. Right-click the tray icon > **Exit** (SplitDesk must be closed while you record shortcuts).
   2. Open **Settings > Bluetooth & devices > Touchpad > Advanced gestures**.
   3. Under *Configure three-finger gestures* set each swipe to **Custom shortcut** and record:
      swipe left = **Ctrl+Alt+→**, swipe right = **Ctrl+Alt+←**, swipe up = **Ctrl+Alt+↑**,
      swipe down = **Ctrl+Alt+↓**. Repeat for four-finger gestures if you like.
   4. Start SplitDesk again from the Start Menu.

Windows' own **Task View** (Win+Tab, Win+Ctrl+←/→) still switches all screens together - those are
Windows' desktops, separate from SplitDesk's.

---

## 8. Settings

Right-click the tray icon > **Edit settings...** opens `%APPDATA%\SplitDesk\settings.ini` in Notepad.
Save, then choose **Reload settings**.

| Setting | Default | What it does |
|---|---|---|
| `Desktops` | `4` | Desktops per display (1-9) |
| `SwitchModifiers` | `Ctrl+Alt` | Keys for switching: any mix of Ctrl, Alt, Shift, Win |
| `MoveModifiers` | `Ctrl+Alt+Shift` | Keys for sending windows to another desktop |
| `PinKey` | `P` | Key (with SwitchModifiers) to pin a window |
| `TargetDisplay` | `cursor` | `cursor` = display under the mouse, `focus` = display of the active window |
| `WrapAround` | `true` | After the last desktop, go back to the first |
| `FollowMovedWindow` | `false` | Switch along when sending a window to another desktop |
| `Animate` | `true` | Slide and overview animations |
| `AnimationMs` / `OverviewMs` | `450` / `420` | Animation length - lower is snappier |

Other tray options: **Start with Windows**, **Show all hidden windows**, **Hotkeys...**, **About**.

---

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| *"These hotkeys are taken by another app"* when SplitDesk starts | Another program uses the same shortcuts. Change `SwitchModifiers` (for example to `Ctrl+Win`) and reload settings. |
| Typing symbols like `{` `@` `€` switches desktops | Keyboards with an **AltGr** key send Ctrl+Alt. Change `SwitchModifiers` to `Ctrl+Win` or `Alt+Shift`. |
| One window shows on every desktop | It was pinned (Ctrl+Alt+P to unpin), or the app runs **as administrator** - Windows doesn't let normal apps hide those. |
| A window seems lost | Right-click the tray icon > **Show all hidden windows**. Quitting SplitDesk also shows everything. If SplitDesk ever crashed, just start it again - hidden windows come back automatically. |
| Unplugged a monitor | Windows from that monitor's other desktops are shown on the remaining screen. |
| A black box flashes during a slide | Some apps can't be photographed for the animation; it's replaced by the live window a moment later. |
| SplitDesk won't start | It may already be running - look in the tray (click **^**). |

---

## 10. Uninstall

**Settings > Apps > Installed apps > SplitDesk > Uninstall.**
SplitDesk closes, shows every hidden window, restores your previous touchpad gestures and removes
itself. You'll be asked whether to delete your settings too.

---

## Portable version

1. Unzip `SplitDesk-<version>-portable.zip` anywhere, for example `Documents\SplitDesk`.
2. Double-click **SplitDesk.exe**.
3. For swipes: tray icon > **Set up touchpad swipes...**
4. To start it automatically: tray icon > **Start with Windows**.

To remove it: tray icon > **Exit**, turn off *Start with Windows* first if you enabled it, then delete the folder.

---

## Need help?

Open an issue on the project's GitHub page with your Windows version, number of displays and what happened.
