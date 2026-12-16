"""SplitDesk setup tutorial (about 80 s, 1080p).

    python tutorial.py            -> ../SplitDesk-setup-tutorial.mp4 (+ 720p copy and poster)
    python tutorial.py --preview  -> preview stills
"""
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui
from ui import (W, H, FPS, SR, K, INK, INK2, INK3, ACCENT, WHITE, clamp, smooth, smoother, ease_out, spring, window,
                lerp, reveal, put, text_img, vfont, mono)

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CAP = HERE / "captures"
DURATION = 80.0
SPX, SPY = ui.SCR_PX                     # 1600 x 900 content pixels
SCREEN = (300, 214, 1320, 742.5)         # big screen on the stage

CHAPTERS = [  # start, end, number, title, instruction
    (4.0, 12.0, 1, "Download", "Get SplitDesk-Setup.exe from the Releases page on GitHub."),
    (12.0, 19.4, 2, "Open the installer", "New apps can show this warning. Click More info, then Run anyway."),
    (19.4, 30.0, 3, "Install", "Keep the options ticked and click Install. No admin rights needed."),
    (30.0, 39.0, 4, "Find SplitDesk", "It lives next to the clock. Right-click the icon for every option."),
    (39.0, 52.0, 5, "Switch desktops", "Point at a display and swipe left or right with three fingers."),
    (52.0, 62.0, 6, "See everything", "Swipe up for the overview. Drag desktops to rearrange them."),
    (62.0, 74.0, 7, "Make it yours", "Change desktops, shortcuts and speed in settings.ini."),
]
SHORT = ["Download", "Open", "Install", "Find it", "Switch", "Overview", "Customize"]


# ================================================================================ content helpers
def canvas_desktop(tray="11"):
    return ui.desktop_image("L", 3, tray).convert("RGBA")     # empty desktop with the taskbar


def text(d, xy, s, pt, color=INK, weight=400):
    d.text((xy[0] * K, xy[1] * K), s, font=vfont(pt * K, weight), fill=color)


def window_frame(w_pt, h_pt, title, icon_color=(20, 140, 200), dark=False, body=(250, 250, 251)):
    w, h = int(w_pt * K), int(h_pt * K)
    img = Image.new("RGBA", (w, h), body + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 13 * K), fill=(243, 244, 247))
    d.rounded_rectangle((5 * K, 3.6 * K, 10.6 * K, 9.2 * K), 1.6 * K, fill=icon_color)
    text(d, (14, 2.6), title, 5.6)
    for i in range(3):
        gx = w - (3 - i) * 16 * K + 6 * K
        gy = 6.5 * K
        if i == 0:
            d.line((gx, gy, gx + 5 * K, gy), fill=(60, 60, 66), width=1)
        elif i == 1:
            d.rounded_rectangle((gx, gy - 2.5 * K, gx + 5 * K, gy + 2.5 * K), 0.8 * K, outline=(60, 60, 66), width=1)
        else:
            d.line((gx, gy - 2.5 * K, gx + 5 * K, gy + 2.5 * K), fill=(60, 60, 66), width=1)
            d.line((gx, gy + 2.5 * K, gx + 5 * K, gy - 2.5 * K), fill=(60, 60, 66), width=1)
    return img, d


_CHROME = {}


def with_window_chrome(img, radius=4):
    key = (id(img), radius)
    if key in _CHROME:
        return _CHROME[key]
    _CHROME[key] = _with_window_chrome(img, radius)
    return _CHROME[key]


def _with_window_chrome(img, radius=4):
    w, h = img.size
    img.putalpha(ui.rounded((w, h), radius * K, (255, 255, 255, 255)).getchannel("A"))
    sh, pad = ui.soft_shadow((w, h), radius * K, 12 * K, 70)
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 3 * K))
    out.alpha_composite(img, (pad, pad))
    return out, pad


# ---- 1. GitHub releases page in Edge (maximised)
ASSET_ROWS_PT = []


@lru_cache(maxsize=64)
def releases_page(hover=None):
    img, d = window_frame(800, 426, "Releases - ChandanYdv0402/SplitDesk - Microsoft Edge")
    d.rectangle((0, 13 * K, 800 * K, 28 * K), fill=(239, 241, 245))
    d.rounded_rectangle((40 * K, 16 * K, 620 * K, 25.5 * K), 5 * K, fill=WHITE)
    text(d, (48, 17.1), "github.com/ChandanYdv0402/SplitDesk/releases", 5.6, INK2)
    d.rectangle((0, 28 * K, 800 * K, 48 * K), fill=(36, 41, 47))
    d.ellipse((14 * K, 32 * K, 26 * K, 44 * K), fill=WHITE)
    text(d, (34, 33.6), "ChandanYdv0402 / SplitDesk", 6.4, WHITE, 600)
    tabs = ["Code", "Issues", "Pull requests", "Actions", "Releases"]
    x = 20
    for i, tname in enumerate(tabs):
        text(d, (x, 54), tname, 5.8, INK if i == 4 else INK2, 600 if i == 4 else 400)
        if i == 4:
            d.rectangle((x * K, 64 * K, (x + 30) * K, 65.4 * K), fill=(253, 140, 115))
        x += 16 + len(tname) * 4.2
    d.line((0, 66 * K, 800 * K, 66 * K), fill=(222, 225, 230), width=1)
    text(d, (120, 76), "Releases", 11, INK, 650)
    card = (120, 98, 680, 412)
    d.rounded_rectangle([v * K for v in card], 5 * K, fill=WHITE, outline=(214, 218, 224), width=1)
    text(d, (136, 108), "SplitDesk 1.0.0", 11, INK, 650)
    d.rounded_rectangle((232 * K, 110 * K, 256 * K, 119 * K), 4.5 * K, outline=(31, 136, 61), width=1)
    text(d, (236.5, 110.2), "Latest", 5.2, (31, 136, 61), 600)
    text(d, (136, 126), "ChandanYdv0402 released this  \u00b7  v1.0.0", 5.4, INK2)
    notes = ["Separate virtual desktops for every display", "3- and 4-finger touchpad swipes", "Spring-smooth slides and an overview of every screen",
             "Per-user installer - no admin rights needed"]
    for i, s in enumerate(notes):
        d.ellipse((140 * K, (146 + i * 11) * K, 142.4 * K, (148.4 + i * 11) * K), fill=INK)
        text(d, (148, 143 + i * 11), s, 6, INK)
    text(d, (136, 198), "Assets  3", 7.5, INK, 650)
    rows = [("SplitDesk-1.0.0-Setup.exe", "166 KB"), ("SplitDesk-1.0.0-portable.zip", "62 KB"), ("SHA256SUMS.txt", "174 Bytes"),
            ("Source code (zip)", "")]
    ASSET_ROWS_PT.clear()
    for i, (name, size) in enumerate(rows):
        y = 214 + i * 20
        ASSET_ROWS_PT.append((136, y, 664, y + 18))
        if hover == i:
            d.rounded_rectangle((136 * K, y * K, 664 * K, (y + 18) * K), 3 * K, fill=(243, 246, 250))
        d.rounded_rectangle((142 * K, (y + 5) * K, 150 * K, (y + 13) * K), 1.5 * K, outline=INK2, width=1)
        text(d, (156, y + 4.5), name, 6.2, ACCENT if i < 3 else INK, 600 if i == 0 else 400)
        text(d, (610, y + 4.5), size, 5.6, INK2)
        d.line((136 * K, (y + 19) * K, 664 * K, (y + 19) * K), fill=(234, 236, 240), width=1)
    return img


@lru_cache(maxsize=64)
def download_flyout(progress):
    """Edge's download flyout (top right)."""
    w, h = 250 * K, 64 * K
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    card = ui.rounded((w, h), 6 * K, (255, 255, 255, 255), outline=(214, 218, 224, 255), width=1)
    img.alpha_composite(card)
    d = ImageDraw.Draw(img)
    text(d, (10, 6), "Downloads", 6.6, INK, 650)
    d.rounded_rectangle((10 * K, 24 * K, 22 * K, 38 * K), 2 * K, fill=(0, 103, 192))
    text(d, (28, 23), "SplitDesk-1.0.0-Setup.exe", 6.2, INK, 600)
    if progress < 1:
        d.rounded_rectangle((28 * K, 36 * K, 236 * K, 38 * K), K, fill=(226, 229, 234))
        d.rounded_rectangle((28 * K, 36 * K, (28 + 208 * progress) * K, 38 * K), K, fill=ACCENT)
    else:
        text(d, (28, 33), "Open file", 6, ACCENT, 600)
    text(d, (28, 47), "166 KB  \u00b7  Done" if progress >= 1 else "Downloading\u2026", 5.4, INK2)
    sh, pad = ui.soft_shadow((w, h), 6 * K, 10 * K, 60)
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 3 * K))
    out.alpha_composite(img, (pad, pad))
    return out, pad


FLYOUT_POS_PT = (530, 30)          # top-left of the flyout card
OPEN_FILE_PT = (FLYOUT_POS_PT[0] + 40, FLYOUT_POS_PT[1] + 36)


# ---- 2. SmartScreen
SS_POS_PT = (220, 70)
SS_SIZE_PT = (360, 260)


@lru_cache(maxsize=64)
def smartscreen(expanded, hover=None):
    w, h = int(SS_SIZE_PT[0] * K), int(SS_SIZE_PT[1] * K)
    img = Image.new("RGBA", (w, h), (31, 95, 165, 255))
    d = ImageDraw.Draw(img)
    text(d, (334, 6), "\u2715", 7, WHITE)
    text(d, (20, 26), "Windows protected your PC", 15, WHITE, 400)
    text(d, (20, 62), "Microsoft Defender SmartScreen prevented an unrecognised app from", 6.4, WHITE)
    text(d, (20, 72), "starting. Running this app might put your PC at risk.", 6.4, WHITE)
    if not expanded:
        text(d, (20, 90), "More info", 6.4, WHITE, 600)
        d.line((20 * K, 99 * K, 50 * K, 99 * K), fill=WHITE, width=K)
    else:
        text(d, (20, 92), "App:         SplitDesk-1.0.0-Setup.exe", 6.4, WHITE)
        text(d, (20, 104), "Publisher:  Unknown publisher", 6.4, WHITE)
    d.line((0, 214 * K, w, 214 * K), fill=(70, 128, 190), width=1)
    btns = [("Don't run", 270)] if not expanded else [("Run anyway", 196), ("Don't run", 270)]
    for label, bx in btns:
        hov = hover == label
        d.rectangle((bx * K, 224 * K, (bx + 70) * K, 244 * K), fill=(60, 120, 185) if hov else (31, 95, 165), outline=WHITE, width=K)
        tw = vfont(6.4 * K, 400).getlength(label)
        d.text(((bx + 35) * K - tw / 2, 228.5 * K), label, font=vfont(6.4 * K, 400), fill=WHITE)
    sh, pad = ui.soft_shadow((w, h), 2, 14 * K, 90)
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 4 * K))
    out.alpha_composite(img, (pad, pad))
    return out, pad


MORE_INFO_PT = (SS_POS_PT[0] + 34, SS_POS_PT[1] + 94)
RUN_ANYWAY_PT = (SS_POS_PT[0] + 231, SS_POS_PT[1] + 234)


# ---- 3. The real installer (captured), with the SplitDesk icon in its title bar
def setup_capture(name):
    img = Image.open(CAP / name).convert("RGBA")
    scale = (SPX / 1920) * 1.0          # the capture is 150 % on a 1920-wide screen
    img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    icon = ui.icon_tile(int(15 * scale * 1.5 / 1.25), None, "splitdesk")
    d = ImageDraw.Draw(img)
    d.rectangle((int(8 * scale), int(6 * scale), int(36 * scale), int(34 * scale)), fill=(255, 255, 255, 255))
    img.alpha_composite(icon, (int(10 * scale), int(9 * scale)))
    img.putalpha(ui.rounded(img.size, 5 * K, (255, 255, 255, 255)).getchannel("A"))
    sh, pad = ui.soft_shadow(img.size, 5 * K, 14 * K, 80)
    out = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 4 * K))
    out.alpha_composite(img, (pad, pad))
    return out, pad, img.size


SETUP = {n: setup_capture("setup-%s.png" % n) for n in ("options", "installing", "finished")}
SETUP_SIZE = SETUP["options"][2]
SETUP_XY = ((SPX - SETUP_SIZE[0]) / 2, (SPY - 48 - SETUP_SIZE[1]) / 2)
# button centres inside the captured window (captured at 150 %: Install at ~ (603, 449), Finish same place)
INSTALL_BTN = (SETUP_XY[0] + SETUP_SIZE[0] * (603 / 844), SETUP_XY[1] + SETUP_SIZE[1] * (449 / 542))


@lru_cache(maxsize=64)
def toast(alpha_t):
    w, h = 300 * K, 76 * K
    img = ui.rounded((w, h), 6 * K, (250, 250, 251, 255), outline=(214, 218, 224, 255), width=1)
    d = ImageDraw.Draw(img)
    img.alpha_composite(ui.icon_tile(int(12 * K), None, "splitdesk"), (int(10 * K), int(8 * K)))
    text(d, (28, 9), "SplitDesk", 5.8, INK2)
    text(d, (10, 26), "SplitDesk is running", 7.6, INK, 650)
    text(d, (10, 42), "Ctrl+Alt+1..4 switches the display under the mouse.", 6, INK2)
    text(d, (10, 53), "Right-click this icon for options.", 6, INK2)
    sh, pad = ui.soft_shadow((w, h), 6 * K, 12 * K, 70)
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 3 * K))
    out.alpha_composite(img, (pad, pad))
    return out, pad


# ---- 4. tray close-up + the real context menu
MENU_ITEMS = [
    ("SplitDesk 1.0.0 \u2013 separate desktops per display", "header"),
    (None, "sep"),
    ("Display 1   (1920\u00d71080)   \u2013   Desktop 1", "sub"),
    ("Display 2   (1920\u00d71080)   \u2013   Desktop 1", "sub"),
    (None, "sep"),
    ("Show all hidden windows", ""),
    ("Hotkeys\u2026", ""),
    ("Touchpad swipes: on (set up again\u2026)", ""),
    ("Start with Windows", "check"),
    ("Edit settings\u2026", ""),
    ("Reload settings", ""),
    ("About SplitDesk", ""),
    (None, "sep"),
    ("Exit (shows all windows)", ""),
]


K3 = 6


def _tray_base():
    base = ui.WALL["L"].resize((SPX * 3, SPY * 3), Image.BILINEAR).crop((SPX * 3 - SPX, SPY * 3 - SPY, SPX * 3, SPY * 3)).convert("RGBA")
    tb = ui.taskbar(width_px=SPX * 3, k=K3, tray_label="11")
    tb_crop = tb.crop((SPX * 3 - SPX, 0, SPX * 3, tb.height))
    base.alpha_composite(tb_crop, (0, SPY - tb.height))
    tray_x = (ui.TRAY_POS_PT[0] * K3) - (SPX * 3 - SPX)
    tray_y = SPY - tb.height + 6.5 * K3
    return base, tb.height, (tray_x + 5.5 * K3, tray_y + 5.5 * K3), tray_y


TRAY_BASE, TB_H, TRAY_ICON_C, TRAY_Y = _tray_base()


@lru_cache(maxsize=16)
def _tray_menu(hover):
    f = vfont(24, 400)
    row_h, sep_h = 46, 14
    mw = 620
    mh = sum(sep_h if kind == "sep" else row_h for _, kind in MENU_ITEMS) + 16
    menu = ui.rounded((mw, mh), 10, (252, 252, 253, 255), outline=(206, 209, 216, 255), width=1)
    md = ImageDraw.Draw(menu)
    y = 8
    rows = {}
    for label, kind in MENU_ITEMS:
        if kind == "sep":
            md.line((14, y + sep_h / 2, mw - 14, y + sep_h / 2), fill=(222, 224, 229), width=2)
            y += sep_h
            continue
        if hover == label:
            md.rounded_rectangle((6, y + 2, mw - 6, y + row_h - 2), 8, fill=(232, 238, 248))
        md.text((56, y + 9), label, font=f, fill=INK3 if kind == "header" else INK)
        if kind == "check":
            md.line([(22, y + 24), (30, y + 32), (44, y + 14)], fill=INK, width=3)
        if kind == "sub":
            md.text((mw - 34, y + 7), "\u203a", font=vfont(28, 400), fill=INK2)
        rows[label] = (mw / 2, y + row_h / 2)
        y += row_h
    sh, pad = ui.soft_shadow((mw, mh), 10, 18, 70)
    return menu, sh, pad, rows


def tray_closeup(menu_t, hover=None, tooltip=0.0):
    """A sharp close-up of the right end of the taskbar (drawn at 3x the normal scale)."""
    base = TRAY_BASE.copy()
    icon_c = TRAY_ICON_C
    d = ImageDraw.Draw(base)
    if tooltip > 0:
        lines = ["SplitDesk", "Display 1: Desktop 1", "Display 2: Desktop 1"]
        tw, th = 290, 96
        tx, ty = icon_c[0] - tw / 2, TRAY_Y - th - 40
        tip = ui.rounded((tw, th), 10, (250, 250, 251, int(255 * tooltip)), outline=(210, 213, 220, int(255 * tooltip)), width=1)
        base.alpha_composite(tip, (int(tx), int(ty)))
        for i, s in enumerate(lines):
            d.text((tx + 16, ty + 10 + i * 26), s, font=vfont(21, 400), fill=INK + (int(255 * tooltip),))
    menu, sh, pad, rows_local = _tray_menu(hover)
    mw, mh = menu.size
    mx, my = icon_c[0] - mw + 40, SPY - TB_H - mh - 10 + (1 - ease_out(menu_t)) * 20
    tray_closeup.rows = {k: (mx + v[0], my + v[1]) for k, v in rows_local.items()}
    if menu_t > 0:
        base.alpha_composite(ui._alpha(sh, ease_out(menu_t)), (int(mx - pad), int(my - pad + 6)))
        base.alpha_composite(ui._alpha(menu, ease_out(menu_t)), (int(mx), int(my)))
    tray_closeup.icon = icon_c
    return base.convert("RGB")


tray_closeup.rows = {}
tray_closeup.icon = (0, 0)
releases_page.__wrapped__(None)
ASSET_ROWS_FIXED = list(ASSET_ROWS_PT)


# ---- 7. settings.ini in Notepad, and Settings > Apps
SETTINGS_LINES = [
    "; SplitDesk settings. Edit, save, then choose \"Reload settings\" in the tray menu.",
    "",
    "; Number of independent desktops on EACH display (1-9)",
    "Desktops=4",
    "",
    "; Modifier keys for switching:  <SwitchModifiers>+1..9  and  <SwitchModifiers>+Left/Right",
    "SwitchModifiers=Ctrl+Alt",
    "",
    "; Modifier keys for sending the active window to another desktop of its display",
    "MoveModifiers=Ctrl+Alt+Shift",
    "",
    "; Which display a switch hotkey acts on:  cursor  or  focus",
    "TargetDisplay=cursor",
    "",
    "; Animations: slide length and overview length (ms)",
    "AnimationMs=450",
    "OverviewMs=420",
]


@lru_cache(maxsize=64)
def notepad(edit_desktops=None, highlight=None):
    img, d = window_frame(640, 360, "settings.ini - Notepad", icon_color=(70, 150, 220))
    d.rectangle((0, 13 * K, 640 * K, 26 * K), fill=(243, 244, 247))
    for i, s in enumerate(["File", "Edit", "View"]):
        text(d, (10 + i * 26, 15.6), s, 6, INK)
    f = mono(6.6 * K)
    for i, line in enumerate(SETTINGS_LINES):
        y = (34 + i * 10.6) * K
        if line.startswith("Desktops=") and edit_desktops is not None:
            line = "Desktops=" + edit_desktops
        if highlight is not None and line.split("=")[0] == highlight:
            d.rectangle((6 * K, y - 1.5 * K, 630 * K, y + 9 * K), fill=(222, 236, 252))
        d.text((10 * K, y), line, font=f, fill=(0, 128, 0) if line.startswith(";") else INK)
    return img


@lru_cache(maxsize=64)
def apps_page(menu=False, hover=False):
    img, d = window_frame(640, 360, "Settings", icon_color=(90, 90, 96), body=(243, 244, 247))
    nav = ["Home", "System", "Bluetooth & devices", "Network & internet", "Personalisation", "Apps", "Accounts", "Time & language"]
    for i, s in enumerate(nav):
        y = 30 + i * 14
        if s == "Apps":
            d.rounded_rectangle((8 * K, (y - 2) * K, 150 * K, (y + 10) * K), 3 * K, fill=(230, 233, 239))
            d.rounded_rectangle((8 * K, (y + 1) * K, 10 * K, (y + 7) * K), K, fill=ACCENT)
        text(d, (18, y), s, 6.2, INK)
    text(d, (170, 26), "Apps  \u203a  Installed apps", 13, INK, 600)
    d.rounded_rectangle((170 * K, 54 * K, 620 * K, 70 * K), 4 * K, fill=WHITE, outline=(222, 225, 230), width=1)
    text(d, (178, 57.5), "splitdesk", 6.4, INK)
    rows = [("SplitDesk", "1.0.0  |  Chandan Kumar Yadav  |  16-12-2026", "295 KB")]
    y = 80
    for name, sub, size in rows:
        d.rounded_rectangle((170 * K, y * K, 620 * K, (y + 34) * K), 4 * K, fill=WHITE, outline=(226, 229, 234), width=1)
        img.alpha_composite(ui.icon_tile(int(16 * K), None, "splitdesk"), (int(180 * K), int((y + 9) * K)))
        text(d, (204, y + 6), name, 7, INK, 600)
        text(d, (204, y + 19), sub, 5.6, INK2)
        text(d, (560, y + 12), size, 6, INK2)
        d.rounded_rectangle((592 * K, (y + 10) * K, 612 * K, (y + 24) * K), 3 * K, fill=(236, 238, 242) if menu else WHITE)
        text(d, (596.5, y + 9.5), "\u00b7\u00b7\u00b7", 7, INK)
    if menu:
        mx, my = 520, y + 30
        card = ui.rounded((100 * K, 46 * K), 5 * K, (252, 252, 253, 255), outline=(210, 213, 220, 255), width=1)
        cd = ImageDraw.Draw(card)
        cd.text((10 * K, 6 * K), "Modify", font=vfont(6.4 * K, 400), fill=INK3)
        if hover:
            cd.rounded_rectangle((3 * K, 24 * K, 97 * K, 42 * K), 3 * K, fill=(232, 238, 248))
        cd.text((10 * K, 28 * K), "Uninstall", font=vfont(6.4 * K, 400), fill=INK)
        img.alpha_composite(card, (int(mx * K), int(my * K)))
    return img


# ================================================================================ timeline of the big screen
def ripple(t, t_click):
    p = (t - t_click) / 0.45
    return p if 0 <= p <= 1 else None


def path(t, keys):
    """Cursor path keyframes [(time, x, y)] in content pixels."""
    if t <= keys[0][0]:
        return keys[0][1:]
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        if a[0] <= t <= b[0]:
            u = smoother((t - a[0]) / (b[0] - a[0])) if b[0] > a[0] else 1
            return (lerp(a[1], b[1], u), lerp(a[2], b[2], u))
    return keys[-1][1:]


ZOOMS = [   # time, zoom, centre (content px)
    (0, 1.0, SPX / 2, SPY / 2), (4.6, 1.0, SPX / 2, SPY / 2), (5.6, 1.4, 800, 470), (9.4, 1.4, 800, 470),
    (10.1, 1.4, 1100, 260), (12.2, 1.4, 1100, 260), (12.9, 1.22, 800, 400), (19.2, 1.22, 800, 400),
    (19.9, 1.3, 800, 430), (27.0, 1.3, 800, 430), (27.6, 1.0, SPX / 2, SPY / 2),
    (62.0, 1.0, SPX / 2, SPY / 2), (62.6, 1.25, 820, 380), (67.4, 1.25, 820, 380), (68.0, 1.0, SPX / 2, SPY / 2),
    (68.6, 1.35, 1000, 300), (74.5, 1.35, 1000, 300),
]


def content_zoom(t):
    for i in range(len(ZOOMS) - 1):
        a, b = ZOOMS[i], ZOOMS[i + 1]
        if a[0] <= t <= b[0]:
            u = smoother((t - a[0]) / (b[0] - a[0]))
            return tuple(lerp(a[j], b[j], u) for j in (1, 2, 3))
    return ZOOMS[-1][1:]


def big_screen_content(t):
    img = canvas_desktop("11" if t >= 27.6 else None)
    cursor, click = None, None
    if t < 12.4:                                                  # 1. download
        hover = 0 if 7.4 <= t < 9.2 else None
        page = releases_page(hover)
        img.alpha_composite(page, (0, 0))
        row = ASSET_ROWS_FIXED[0]
        target = ((row[0] + 60) * K, (row[1] + 9) * K)
        cursor = path(t, [(4.6, 1100, 700), (7.2, target[0], target[1]), (9.4, target[0], target[1]),
                          (10.6, OPEN_FILE_PT[0] * K, OPEN_FILE_PT[1] * K)])
        click = ripple(t, 8.0) or ripple(t, 11.2)
        if t >= 8.1:
            prog = round(clamp((t - 8.1) / 0.9) * 24) / 24
            fly, pad = download_flyout(prog)
            a = ease_out((t - 8.1) / 0.3)
            img.alpha_composite(ui._alpha(fly, a), (int(FLYOUT_POS_PT[0] * K - pad), int(FLYOUT_POS_PT[1] * K - pad + (1 - a) * 10)))
    elif t < 19.4:                                                # 2. SmartScreen
        page = releases_page()
        img.alpha_composite(page, (0, 0))
        dim = Image.new("RGBA", img.size, (0, 0, 0, 70))
        img.alpha_composite(dim)
        expanded = t >= 15.2
        hover = "Run anyway" if 17.4 <= t < 18.4 else None
        a = ease_out((t - 12.0) / 0.35)
        if t < 18.5:
            ss, pad = smartscreen(expanded, hover)
            img.alpha_composite(ui._alpha(ss, a), (int(SS_POS_PT[0] * K - pad), int(SS_POS_PT[1] * K - pad)))
        cursor = path(t, [(12.0, OPEN_FILE_PT[0] * K, OPEN_FILE_PT[1] * K), (14.2, MORE_INFO_PT[0] * K, MORE_INFO_PT[1] * K),
                          (15.6, MORE_INFO_PT[0] * K, MORE_INFO_PT[1] * K), (17.2, RUN_ANYWAY_PT[0] * K, RUN_ANYWAY_PT[1] * K)])
        click = ripple(t, 14.9) or ripple(t, 18.1)
    elif t < 30.0:                                                # 3. install
        if t < 27.4:
            state = "options" if t < 23.2 else ("installing" if t < 24.8 else "finished")
            win, pad, size = SETUP[state]
            a = ease_out((t - 19.4) / 0.35) * (1 - smooth((t - 27.1) / 0.3))
            sc = 0.96 + 0.04 * ease_out((t - 19.4) / 0.4)
            if sc < 0.999:
                win = win.resize((int(win.width * sc), int(win.height * sc)), Image.LANCZOS)
            img.alpha_composite(ui._alpha(win, a), (int(SETUP_XY[0] - pad * sc + size[0] * (1 - sc) / 2), int(SETUP_XY[1] - pad * sc + size[1] * (1 - sc) / 2)))
        cursor = path(t, [(19.4, RUN_ANYWAY_PT[0] * K, RUN_ANYWAY_PT[1] * K), (22.4, INSTALL_BTN[0], INSTALL_BTN[1]),
                          (26.0, INSTALL_BTN[0], INSTALL_BTN[1]), (28.4, 1250, 620)])
        click = ripple(t, 22.9) or ripple(t, 26.7)
        if t >= 27.8:
            ts, pad = toast(0)
            a = ease_out((t - 27.8) / 0.4) * (1 - smooth((t - 29.6) / 0.35))
            img.alpha_composite(ui._alpha(ts, a), (int(SPX - ts.width + pad - 12 * K + (1 - a) * 30), int(SPY - 48 - ts.height + pad - 10 * K)))
    elif 62.0 <= t < 74.0:                                        # 7. settings + uninstall
        if t < 67.8:
            edit = None
            if t >= 64.6:
                edit = "6" if t >= 65.4 else ("" if t >= 65.0 else "4")
            note = notepad(edit, "Desktops" if t >= 63.6 else None)
            nw, pad = with_window_chrome(note)
            a = ease_out((t - 62.0) / 0.35)
            img.alpha_composite(ui._alpha(nw, a), (int(160 * K - pad), int(40 * K - pad)))
            cursor = path(t, [(62.0, 900, 500), (63.4, 420, 160), (67.0, 420, 160)])
        else:
            menu = t >= 70.0
            page = apps_page(menu, t >= 71.4)
            pw, pad = with_window_chrome(page)
            a = ease_out((t - 67.8) / 0.35)
            img.alpha_composite(ui._alpha(pw, a), (int(80 * K - pad), int(36 * K - pad)))
            cursor = path(t, [(67.8, 840, 520), (69.4, (80 + 602) * K, (36 + 97) * K), (70.6, (80 + 602) * K, (36 + 97) * K),
                              (71.4, (80 + 560) * K, (36 + 146) * K)])
            click = ripple(t, 69.8) or ripple(t, 72.0)
    if cursor is not None:
        img = ui.draw_cursor(img.convert("RGB"), cursor, click)
    return img.convert("RGB")


def tray_content(t):
    """Chapter 4: tray close-up with tooltip and menu."""
    tooltip = window(t, 31.6, 33.6, 0.3, 0.3)
    menu_t = clamp((t - 34.0) / 0.3) if t >= 34.0 else 0
    hover = None
    if t >= 35.4:
        hover = "Touchpad swipes: on (set up again\u2026)" if t < 36.6 else ("Edit settings\u2026" if t < 37.8 else "Hotkeys\u2026")
    img = tray_closeup(menu_t, hover, tooltip)
    ic = tray_closeup.icon
    rows = tray_closeup.rows
    keys = [(30.0, 1100, 500), (31.2, ic[0] - 4, ic[1] - 6), (34.6, ic[0] - 4, ic[1] - 6)]
    if rows:
        for tk, label in [(35.4, "Touchpad swipes: on (set up again\u2026)"), (36.6, "Edit settings\u2026"), (37.8, "Hotkeys\u2026")]:
            x, y = rows[label]
            keys.append((tk, x + 120, y + 4))
    cur = path(t, keys)
    click = ripple(t, 33.8)
    return ui.draw_cursor(img, cur, click)


# ================================================================================ device chapters (5, 6)
LAP = (170, 330, 660, 371)
MON = (900, 214, 880, 495)
SLIDES_T = {"L": [(42.2, 0, 1, 1), (48.6, 1, 2, 1)], "R": [(45.0, 0, 1, 1)]}
OV_OPEN, OV_CLOSE = 54.0, 60.6
TILE_DRAG = (56.4, 57.9)


def desk_state(key, t):
    cur = 0
    for start, a, b, d in SLIDES_T[key]:
        if t >= start + 0.6:
            cur = b
        elif t >= start:
            return ("slide", a, b, spring((t - start) / 0.6), d)
    return ("static", cur)


def dev_screen_raw(key, t):
    tray = None
    if key == "L":
        l = desk_state("L", t)
        r = desk_state("R", t)
        lc = l[1] if l[0] == "static" else (l[2] if l[3] > 0.5 else l[1])
        rc = r[1] if r[0] == "static" else (r[2] if r[3] > 0.5 else r[1])
        tray = "%d%d" % (lc + 1, rc + 1)
    if OV_OPEN - 0.05 <= t <= OV_CLOSE + 0.6:
        ov = spring((t - OV_OPEN) / 0.7) if t < OV_CLOSE else 1 - spring((t - OV_CLOSE) / 0.55)
        if key == "L":
            order = (0, 1, 2, 3) if t < TILE_DRAG[1] else (1, 2, 0, 3)
            pos, lifted, cursor = None, None, (560, 260)
            if TILE_DRAG[0] <= t < TILE_DRAG[1]:
                p = smoother((t - TILE_DRAG[0] - 0.15) / (TILE_DRAG[1] - TILE_DRAG[0] - 0.35))
                s0, s2 = ui.tile_rect(0), ui.tile_rect(2)
                dx = lerp(s0[0], s2[0], p)
                others = [1, 2, 3]
                others.insert(max(0, min(3, int(round((dx - s0[0]) / (ui.TILE_W + ui.TILE_GAP))))), 0)
                pos = {d: ui.tile_rect(i) for i, d in enumerate(others) if d != 0}
                pos[0] = (dx, s0[1], ui.TILE_W, ui.TILE_H)
                lifted = 0
                cursor = (dx + ui.TILE_W * 0.55, ui.TILE_TOP + ui.TILE_H * 0.6)
            elif TILE_DRAG[0] - 0.7 <= t < TILE_DRAG[0]:
                p = smoother((t - TILE_DRAG[0] + 0.7) / 0.7)
                s0 = ui.tile_rect(0)
                cursor = (lerp(560, s0[0] + ui.TILE_W * 0.55, p), lerp(260, ui.TILE_TOP + ui.TILE_H * 0.6, p))
            elif t >= TILE_DRAG[1]:
                e = ui.tile_rect(2)
                cursor = (e[0] + ui.TILE_W * 0.55, ui.TILE_TOP + ui.TILE_H * 0.6)
            img = ui.overview_image("L", 2, ov, order, pos, None, lifted, tray=tray)
            return ui.draw_cursor(img, (cursor[0] * K, cursor[1] * K))
        return ui.overview_image("R", 1, ov)
    s = desk_state(key, t)
    img = ui.desktop_image(key, s[1], tray) if s[0] == "static" else ui.slide_image(key, s[1], s[2], s[3], s[4], tray)
    # cursor: on the laptop, over to the monitor for its swipe, then back
    cur_keys = [(39.0, "L", 520, 250), (43.6, "L", 540, 250), (44.0, "L", 805, 240), (44.01, "R", -6, 240), (44.5, "R", 320, 240),
                (46.4, "R", 330, 240), (46.8, "R", -6, 250), (46.81, "L", 805, 250), (47.3, "L", 560, 260), (60.0, "L", 560, 260)]
    disp, pos = "L", (560, 260)
    for i in range(len(cur_keys) - 1):
        a, b = cur_keys[i], cur_keys[i + 1]
        if a[0] <= t < b[0]:
            if a[1] != b[1]:
                disp, pos = a[1], (a[2], a[3])
            else:
                u = smoother((t - a[0]) / (b[0] - a[0]))
                disp, pos = a[1], (lerp(a[2], b[2], u), lerp(a[3], b[3], u))
            break
    if disp == key:
        img = ui.draw_cursor(img, (pos[0] * K, pos[1] * K))
    return img


def dev_screen(key, t):
    if (OV_OPEN - 0.04 <= t <= OV_OPEN + 0.7) or (OV_CLOSE - 0.04 <= t <= OV_CLOSE + 0.55):
        return ui.blur_frames(lambda tt: dev_screen_raw(key, tt), t, 4)
    s0, s1 = desk_state(key, t - 0.02), desk_state(key, t + 0.02)
    if s0[0] == "slide" or s1[0] == "slide":
        return ui.blur_frames(lambda tt: dev_screen_raw(key, tt), t, 10)
    return dev_screen_raw(key, t)


GEST = [(41.95, "left"), (44.75, "left"), (53.75, "up"), (60.35, "down")]
KEYPRESS = 48.6


def device_stage(frame, t, alpha):
    ui.draw_monitor(frame, *MON, dev_screen("R", t), alpha)
    ui.draw_laptop(frame, *LAP, dev_screen("L", t), alpha)
    for start, direction in GEST:
        g = (t - start) / 0.6
        if -0.4 <= g <= 1.4:
            ui.gesture_chip(frame, 500, 830, direction, clamp(g), window(t, start - 0.25, start + 0.85, 0.2, 0.25) * alpha, scale=0.9)
    kv = window(t, 47.4, 51.6) * alpha
    if kv > 0:
        press = 0.0
        if KEYPRESS - 0.08 <= t <= KEYPRESS + 0.3:
            press = smooth((t - KEYPRESS + 0.08) / 0.08) if t < KEYPRESS else 1 - smooth((t - KEYPRESS) / 0.3)
        ui.keycap_row(frame, 500, 840, ["Ctrl", "Alt", "\u2192"], kv, press, 0.8)


# ================================================================================ chrome: header + progress
def header(frame, t):
    for start, end, num, title, sub in CHAPTERS:
        if not (start <= t <= end + 0.6):
            continue
        tin = t - start - 0.1
        tout = t - (end - 0.45)
        pop = ui.spring_out(tin / 0.6, 0.6) if tin > 0 else 0
        vis_badge = clamp(tin / 0.15) * (1 - clamp(tout / 0.3))
        badge = ui.rounded((52, 52), 26, ACCENT + (255,))
        put(frame, badge, 326, 104, vis_badge, 0.5 + 0.5 * pop)
        put(frame, text_img(str(num), 28, 650, WHITE), 326, 104, vis_badge, 0.5 + 0.5 * pop)
        ui.kinetic(frame, title, 46, 368, 104, tin - 0.08, tout if tout > 0 else None, 650, anchor="left", stagger=0.05, dur=0.6)
        vis = clamp((tin - 0.3) / 0.4) * (1 - clamp(tout / 0.3))
        rise = (1 - ease_out((tin - 0.3) / 0.6)) * 12
        put(frame, text_img(sub, 27, 400, INK2), 300, 162 + rise, vis, anchor="left")


def progress_bar(frame, t):
    vis = window(t, 3.6, 75.0, 0.6, 0.6)
    if vis <= 0:
        return
    x0, x1, y = 300, 1620, 1012
    n = len(CHAPTERS)
    gap = 14
    seg = (x1 - x0 - gap * (n - 1)) / n
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, (start, end, num, title, sub) in enumerate(CHAPTERS):
        sx = x0 + i * (seg + gap)
        d.rounded_rectangle((sx, y - 3, sx + seg, y + 3), 3, fill=(214, 217, 223, int(255 * vis)))
        fill = clamp((t - start) / (end - start))
        if fill > 0:
            d.rounded_rectangle((sx, y - 3, sx + max(6, seg * fill), y + 3), 3, fill=ACCENT + (int(255 * vis),))
        active = start <= t < end
        col = INK if active else (INK2 if t >= end else INK3)
        lab = text_img(SHORT[i], 21, 600 if active else 400, col)
        layer.alpha_composite(ui._alpha(lab, vis), (int(sx), int(y + 14)))
    frame.alpha_composite(layer)


LOGO = ui.logo(150)


def intro(frame, t):
    if t > 4.2:
        return
    p = ui.spring_out((t - 0.2) / 0.6) if t > 0.2 else 0
    out = clamp((t - 3.5) / 0.4)
    put(frame, LOGO, W / 2, 380, clamp((t - 0.2) / 0.15) * (1 - out), 0.6 + 0.4 * p)
    ui.kinetic(frame, "Set up SplitDesk", 96, W / 2, 560, t - 0.35, (t - 3.4) if t > 3.4 else None, 680)
    ui.kinetic(frame, "in under a minute.", 42, W / 2, 662, t - 0.9, (t - 3.45) if t > 3.45 else None, 400, color=INK2, stagger=0.04)


def outro(frame, t):
    t0 = 74.4
    if t < t0:
        return
    tl = t - t0
    p = ui.spring_out(tl / 0.6)
    put(frame, LOGO, W / 2, 340, clamp(tl / 0.15), 0.6 + 0.4 * p)
    ui.kinetic(frame, "You're all set.", 96, W / 2, 510, tl - 0.15, None, 680)
    ui.kinetic(frame, "Full setup guide and help:", 34, W / 2, 610, tl - 0.6, None, 400, color=INK2, stagger=0.035)
    lt = tl - 1.0
    if lt > 0:
        q = ui.spring_out(lt / 0.6, 0.5)
        label = text_img("github.com/ChandanYdv0402/SplitDesk", 30, 600, WHITE)
        pw, ph = label.width + 70, 68
        put(frame, ui.rounded((pw, ph), ph / 2, ACCENT + (255,)), W / 2, 704 + (1 - q) * 16, clamp(lt / 0.2), 0.9 + 0.1 * q)
        put(frame, label, W / 2, 704 + (1 - q) * 16, clamp(lt / 0.2))


def big_screen(frame, t, alpha, content):
    z, cx, cy = content_zoom(t)
    if z > 1.001:
        cw, ch = SPX / z, SPY / z
        x0 = clamp(cx - cw / 2, 0, SPX - cw)
        y0 = clamp(cy - ch / 2, 0, SPY - ch)
        content = content.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    ui.draw_monitor(frame, *SCREEN, content, alpha, stand=False)


def render_timeline(t):
    frame = ui.STAGE[int(t * FPS) % 3].copy()
    intro(frame, t)
    big_vis = max(window(t, 4.0, 30.2, 0.6, 0.4), window(t, 30.0, 39.2, 0.4, 0.4), window(t, 62.0, 74.2, 0.5, 0.45))
    if 4.0 <= t <= 30.2:
        big_screen(frame, t, window(t, 4.0, 30.2, 0.6, 0.35), big_screen_content(t))
    elif 30.0 < t <= 39.2:
        big_screen(frame, t, window(t, 29.9, 39.2, 0.35, 0.4), tray_content(t))
    elif 62.0 <= t <= 74.2:
        big_screen(frame, t, window(t, 61.9, 74.2, 0.4, 0.45), big_screen_content(t))
    if 38.8 <= t <= 62.3:
        device_stage(frame, t, window(t, 38.8, 62.3, 0.5, 0.45))
    header(frame, t)
    progress_bar(frame, t)
    outro(frame, t)
    return frame.convert("RGB")


# ---- re-timing: (timeline seconds, film seconds) anchors per chapter boundary
WARP = [(0, 0), (4.0, 2.4), (12.0, 7.4), (19.4, 12.2), (30.0, 18.8), (39.0, 24.4), (52.0, 33.0), (62.0, 39.6),
        (74.0, 47.2), (80.0, 51.2)]
DURATION_TIMELINE = DURATION
DURATION = WARP[-1][1]


def to_timeline(t):
    for (a0, n0), (a1, n1) in zip(WARP, WARP[1:]):
        if n0 <= t <= n1:
            return a0 + (a1 - a0) * (t - n0) / (n1 - n0)
    return WARP[-1][0]


def to_film(old):
    for (a0, n0), (a1, n1) in zip(WARP, WARP[1:]):
        if a0 <= old <= a1:
            return n0 + (n1 - n0) * (old - a0) / (a1 - a0)
    return WARP[-1][1]


def render(t):
    out = render_timeline(to_timeline(t))
    fade = smooth(t / 0.25) * (1 - smooth((t - (DURATION - 0.6)) / 0.6))
    if fade < 0.999:
        out = Image.eval(out, lambda c: int(255 - (255 - c) * fade))
    return out


# ================================================================================ music
BPM = 120
BEAT = 60 / BPM
CLICKS = [8.0, 11.2, 14.9, 18.1, 22.9, 26.7, 33.8, 69.8, 72.0]     # timeline seconds


def soundtrack():
    n = int((DURATION + 3) * SR)
    music = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    chords = [[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 65]]
    roots = [48, 45, 41, 43]
    beats = int(DURATION / BEAT) + 2
    groove_from, groove_to = to_film(4.0), to_film(74.4)
    for beat in range(beats):
        t0 = beat * BEAT
        bar, pos = divmod(beat, 4)
        ch = chords[bar % 4]
        groove = groove_from <= t0 < groove_to
        if pos == 0:
            length = 4 * BEAT + 0.5
            tt = np.arange(int(length * SR)) / SR
            pad = sum(np.sin(2 * np.pi * ui.hz(m) * tt * (1 + d)) for m in ch for d in (-0.0018, 0.0018))
            pad *= np.minimum(1, tt / 0.3) * np.minimum(1, np.maximum(0, (length - tt) / 0.4))
            ui.place(music, t0, (pad * 0.009).astype(np.float32))
        for k in range(2):
            idx = [0, 2, 1, 3, 2, 1, 3, 2][(beat * 2 + k) % 8]
            ui.place(music, t0 + k * BEAT / 2, ui.tone_pluck(ch[idx] + 12, 0.45, 0.04), 1.0, 0.35 if k else -0.35)
        if groove:
            ui.place(drums, t0, ui.kick() * 0.32)
            if pos in (1, 3):
                ui.place(drums, t0, ui.clap(beat) * 0.09, 1.0, 0.05)
            ui.place(drums, t0 + BEAT / 2, ui.hat(beat, 0.14, 20) * 0.03, 1.0, -0.25)
            for k in range(2):
                ui.place(drums, t0 + k * BEAT / 2 + (0.015 if k else 0), ui.hat(beat * 2 + k) * (0.024 if k else 0.014), 1.0, 0.3)
            length = BEAT * 0.42
            tt = np.arange(int(length * SR)) / SR
            s = np.sin(2 * np.pi * ui.hz(roots[bar % 4]) * tt) * (1 - np.exp(-tt * 300)) * np.minimum(1, (length - tt) / 0.03)
            ui.place(music, t0 + BEAT / 2, (s * 0.13).astype(np.float32))
    duck = np.ones(n, np.float32)
    for beat in range(beats):
        t0 = beat * BEAT
        if groove_from <= t0 < groove_to:
            s0 = int(t0 * SR)
            seg = np.arange(min(n - s0, int(0.3 * SR))) / SR
            duck[s0:s0 + len(seg)] = np.minimum(duck[s0:s0 + len(seg)], 1 - 0.4 * np.exp(-seg / 0.09))
    music = music * 0.85 + np.stack([ui.reverb(music[:, 0], 1.8, 7), ui.reverb(music[:, 1], 1.8, 8)], axis=1) * 0.3
    music *= duck[:, None]
    drums = drums + np.stack([ui.reverb(drums[:, 0], 0.5, 4), ui.reverb(drums[:, 1], 0.5, 5)], axis=1) * 0.08
    for tc in CLICKS:
        ui.place(fx, to_film(tc), ui.click(2200), 0.15)
    for key, events in SLIDES_T.items():
        for start, a, bb, d in events:
            ui.place(fx, to_film(start) - 0.03, ui.swish(int(start * 10), 0.4), 0.24, -0.4 if key == "L" else 0.4)
    ui.place(fx, to_film(OV_OPEN) - 0.03, ui.swish(91, 0.5), 0.22)
    ui.place(fx, to_film(OV_CLOSE) - 0.03, ui.swish(92, 0.4), 0.18)
    for tk in (TILE_DRAG[1], KEYPRESS):
        ui.place(fx, to_film(tk), ui.click(), 0.1)
    for start, end, *_ in CHAPTERS:
        ui.place(fx, to_film(start) - 0.3, ui.swish(int(start * 7), 0.4), 0.16)
    for at in (to_film(4.0), to_film(74.4)):
        tt = np.arange(int(1.2 * SR)) / SR
        boom = np.sin(2 * np.pi * np.cumsum(44 + 60 * np.exp(-tt * 9)) / SR) * np.exp(-tt * 3.5)
        ui.place(fx, at, (boom * 0.3).astype(np.float32))
    mix = (music + drums + fx)[: int(DURATION * SR)]
    t = np.arange(len(mix)) / SR
    mix *= (np.minimum(1, t / 0.4) * np.minimum(1, (DURATION - t) / 1.2))[:, None]
    return ui.master(mix, target_rms_db=-16.5)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        times = [float(a) for a in sys.argv[2:]] or [1.4, 4.0, 7.6, 10.5, 14.5, 17.6, 21.5, 27.0, 35.5, 42.0, 45.5, 49.5]
        for tt in times:
            render(tt).save(HERE / ("tut-preview-%04.1f.png" % tt))
    else:
        ui.encode(render, DURATION, soundtrack(), [
            (OUT / "SplitDesk-setup-tutorial.mp4", (W, H), 18, 192000),
            (OUT / "SplitDesk-setup-tutorial-720p.mp4", (1280, 720), 26, 128000),
        ])
        render(to_film(23.6)).save(OUT / "SplitDesk-setup-tutorial-poster.png")
        print("done")
