SplitDesk - separate virtual desktops for each display
=====================================================

On a Mac, each display has its own Spaces: switching one screen leaves the other alone.
SplitDesk brings that to Windows 10 and 11.

GETTING STARTED
  After installing, SplitDesk runs in the system tray (the numbered blue icon next to the clock;
  the digits are the current desktop of each display, left to right). Right-click it for options.

TOUCHPAD (3 or 4 fingers, if you let setup configure it)
  Swipe left / right   next / previous desktop on the display under the mouse pointer
  Swipe up             overview of every display (like Mission Control)
  Swipe down           close the overview (or show the desktop)
  Set up later from the tray menu: "Set up touchpad swipes...". If swipes don't respond right
  away, sign out of Windows and back in.

KEYBOARD
  Ctrl+Alt+1...4            switch the display under the mouse to desktop N
  Ctrl+Alt+Left/Right       previous / next desktop on that display
  Ctrl+Alt+Up               overview of every display
  Ctrl+Alt+Down             close the overview (otherwise: show desktop)
  Ctrl+Alt+Shift+1...4      send the active window to desktop N of its display
  Ctrl+Alt+Shift+Left/Right send the active window to the previous / next desktop
  Ctrl+Alt+P                pin / unpin the active window (shown on every desktop of its display)

OVERVIEW
  Click a desktop to slide to it, click a window to bring it forward, drag a window onto a
  desktop to move it there, drag desktops left/right to rearrange them, + adds a desktop
  (up to 9). Esc closes it.

GOOD TO KNOW
  - New windows open on the current desktop of the display they appear on. Move a window to
    another display and it joins that display's current desktop.
  - Windows on other desktops are hidden from the taskbar and Alt+Tab, just like on a Mac.
  - Apps running as administrator can't be hidden by a normal program, so they stay visible on
    every desktop.
  - Quitting SplitDesk (tray menu > Exit) shows every hidden window again. If it is ever closed
    unexpectedly, starting it again brings hidden windows back.
  - SplitDesk is separate from Windows' own Task View desktops (Win+Ctrl+Left/Right).

SETTINGS
  Tray menu > "Edit settings..." opens %APPDATA%\SplitDesk\settings.ini (number of desktops,
  shortcut keys, animation speed and more). Choose "Reload settings" afterwards.

UNINSTALL
  Settings > Apps > Installed apps > SplitDesk > Uninstall. Your previous touchpad gestures are
  restored and all hidden windows are shown.
