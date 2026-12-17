<p align="center">
  <img src="media/SplitDesk-film-poster.png" alt="SplitDesk - every display gets its own desktops" width="900">
</p>

<h1 align="center">SplitDesk</h1>

<p align="center">
  <b>Separate virtual desktops for every display on Windows - like Spaces on a Mac.</b><br>
  Swipe on one screen and only that screen changes. The other one stays put.
</p>

<p align="center">
  <a href="https://chandanydv0402.github.io/SplitDesk/"><b>Website &amp; live demo</b></a> &nbsp;·&nbsp;
  <a href="media/SplitDesk-film-720p.mp4">Watch the film</a> &nbsp;·&nbsp;
  <a href="media/SplitDesk-vs-Windows-720p.mp4">Windows vs SplitDesk (24 s)</a> &nbsp;·&nbsp;
  <a href="media/SplitDesk-setup-tutorial-720p.mp4">Setup tutorial (video)</a> &nbsp;·&nbsp;
  <a href="SETUP-GUIDE.md">Setup guide</a> &nbsp;·&nbsp;
  <a href="https://github.com/ChandanYdv0402/SplitDesk/releases">Download</a>
</p>

---

## Why

Windows' built-in virtual desktops switch **every monitor at once**. If you keep chat on one screen
and code on the other, switching desktops on one throws away what you were looking at on the other.

SplitDesk gives **each display its own set of desktops**, switched independently with touchpad
swipes or keyboard shortcuts, with smooth macOS-style animations.

## Features

- **Independent desktops per display** - up to 9 on each screen.
- **Touchpad swipes** - 3- and 4-finger swipes act on the display under the mouse pointer (set up for you by the installer).
- **Spring-smooth slides** - the screen slides like Spaces, starting instantly even with slow apps.
- **Overview of every display** - swipe up to see each screen's desktops and windows; drag desktops to rearrange them, drop windows onto any desktop.
- **Send and pin windows** - move the active window to another desktop, or pin it to all of them.
- **Safe by design** - quitting, uninstalling, sign-out or a crash never loses windows; they are always brought back.
- **Tiny and fast** - a few hundred KB, no admin rights, no runtime to install (uses the .NET Framework built into Windows).

## Install

1. Download `SplitDesk-<version>-Setup.exe` from [Releases](https://github.com/ChandanYdv0402/SplitDesk/releases).
2. Run it and keep the default options.
3. Look for the SplitDesk icon next to the clock.

Prefer to watch? The [50-second setup tutorial](media/SplitDesk-setup-tutorial-720p.mp4) walks through
every step. The [setup guide](SETUP-GUIDE.md) covers everything else: Windows warnings for new apps,
touchpad setup, settings, troubleshooting and uninstalling.

## Shortcuts

| Action | Touchpad (3 or 4 fingers) | Keyboard |
|---|---|---|
| Next / previous desktop on the display under the mouse | swipe left / right | `Ctrl` `Alt` `→` / `←` |
| Jump to desktop 1-4 | | `Ctrl` `Alt` `1`...`4` |
| Overview of every display | swipe up | `Ctrl` `Alt` `↑` |
| Close the overview (or show desktop) | swipe down | `Ctrl` `Alt` `↓` |
| Send the active window to desktop 1-4 | | `Ctrl` `Alt` `Shift` `1`...`4` |
| Pin / unpin the active window | | `Ctrl` `Alt` `P` |

All shortcuts can be changed in `%APPDATA%\SplitDesk\settings.ini`.

## Build from source

Everything builds with the C# compiler that ships with Windows - no Visual Studio needed.

```powershell
git clone https://github.com/ChandanYdv0402/SplitDesk.git
cd SplitDesk
.\build.bat                 # quick build of SplitDesk.exe
.\build-release.ps1         # app + installer + portable zip + checksums in .\dist (runs the self-test)
```

`SplitDesk.exe --selftest <log>` runs the automated tests (they only touch their own test windows).
See [SHIPPING.md](SHIPPING.md) for code signing and the release checklist.

| File | Contents |
|---|---|
| `SplitDesk.cs` | Settings, desktop and window management, tray app, hotkeys, self-test |
| `SplitDesk.Visuals.cs` | Screen capture, slide animation, remembered desktop pictures |
| `SplitDesk.Overview.cs` | Overview of every display |
| `SplitDesk.Gestures.cs` | Touchpad swipe setup and restore |
| `Setup.cs` | Installer and uninstaller |
| `media/film/` | Renders the product film and the setup tutorial (Python, Pillow, numpy, PyAV) |
| `docs/` | The website (GitHub Pages) with the live interactive demo; `docs/clip.html` is the comparison clip |

## How it works

Each display keeps its own "current desktop". Switching a display hides the windows on that
display and shows the windows of the target desktop; other displays are untouched. A small
recovery file lists every hidden window, so they always come back - even after a crash.
The slide is drawn by an overlay that is invisible to screen capture, which lets SplitDesk
photograph the new desktop underneath it while the animation plays.

## Requirements

Windows 10 or 11. A precision touchpad for swipes (keyboard shortcuts work everywhere).

## License

[MIT](LICENSE.txt) © 2026 Chandan Kumar Yadav
