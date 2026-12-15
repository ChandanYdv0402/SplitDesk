"""SplitDesk product video renderer.

Renders a ~38 s 1080p motion-graphics video of SplitDesk (two monitors, per-display slides,
the overview, rearranging) with a synthesized soundtrack, using Pillow + numpy + PyAV.

    python make_video.py            -> SplitDesk-product-video.mp4 (+ poster PNG)
    python make_video.py --preview  -> a few still frames for checking the look
"""
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 30
DURATION = 38.0
FONT_DIR = Path(r"C:\Windows\Fonts")

# --------------------------------------------------------------------------------- helpers
def font(name, size):
    return ImageFont.truetype(str(FONT_DIR / name), size)


F = {
    "title": font("seguisb.ttf", 112),
    "h1": font("seguisb.ttf", 52),
    "h2": font("segoeui.ttf", 30),
    "tag": font("seguisb.ttf", 20),
    "card_t": font("seguisb.ttf", 30),
    "card_b": font("segoeui.ttf", 22),
    "small": font("segoeui.ttf", 20),
    "label": font("segoeui.ttf", 18),
}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def spring(t):
    """Same critically damped spring as the app (Gfx.Spring)."""
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    k = 6.64
    v = 1 - (1 + k * t) * math.exp(-k * t)
    end = 1 - (1 + k) * math.exp(-k)
    return min(1.0, v / end)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def progress(time, start, duration):
    return clamp((time - start) / duration)


def lerp_rect(a, b, t):
    return tuple(lerp(a[i], b[i], t) for i in range(4))


def rounded_mask(size, radius, ss=3):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def text_center(draw, cx, y, s, fnt, fill):
    w = draw.textlength(s, font=fnt)
    draw.text((cx - w / 2, y), s, font=fnt, fill=fill)


def with_alpha(img, alpha):
    if alpha >= 0.999:
        return img
    img = img.copy()
    a = img.getchannel("A").point(lambda v: int(v * alpha))
    img.putalpha(a)
    return img


# --------------------------------------------------------------------------------- scene layout
SW, SH = 800, 450          # screen size inside each monitor
TB = 30                    # taskbar height
WORK_H = SH - TB
BEZEL = 14
GAP = 64
MON_W = SW + 2 * BEZEL
LEFT_X = (W - (2 * MON_W + GAP)) // 2
SCREEN_Y = 268
SCREENS = {
    "L": (LEFT_X + BEZEL, SCREEN_Y),
    "R": (LEFT_X + MON_W + GAP + BEZEL, SCREEN_Y),
}

# --------------------------------------------------------------------------------- assets
def make_wallpaper(seed, colors, base):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:SH, 0:SW].astype(np.float32)
    img = np.zeros((SH, SW, 3), np.float32)
    img[:] = np.array(base, np.float32)
    for color in colors:
        cx, cy = rng.uniform(-0.1, 1.1) * SW, rng.uniform(-0.1, 1.1) * SH
        r = rng.uniform(0.35, 0.7) * SW
        d = np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / (2 * r * r)))
        img += d[..., None] * (np.array(color, np.float32) - img) * 0.85
    band = np.exp(-(((x * 0.6 + y) - SW * 0.55) ** 2) / (2 * (SW * 0.08) ** 2))
    img += band[..., None] * 18
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


WALL = {
    "L": make_wallpaper(3, [(40, 120, 220), (20, 190, 200), (90, 60, 200)], (12, 24, 52)),
    "R": make_wallpaper(11, [(230, 110, 70), (170, 60, 160), (250, 180, 90)], (40, 18, 48)),
}
BLUR = {
    k: Image.eval(v.filter(ImageFilter.GaussianBlur(22)), lambda c: int(c * 0.55)) for k, v in WALL.items()
}


def make_taskbar():
    ss = 3
    tb = Image.new("RGBA", (SW * ss, TB * ss), (24, 26, 32, 236))
    d = ImageDraw.Draw(tb)
    icons = [(0, 120, 212), (90, 90, 96), (255, 196, 0), (37, 211, 102), (0, 122, 204), (251, 84, 43), (130, 90, 220)]
    size = 18 * ss
    total = len(icons) * size + (len(icons) - 1) * 8 * ss
    x = (SW * ss - total) // 2
    for i, c in enumerate(icons):
        y = (TB * ss - size) // 2
        if i == 0:
            q = size // 2 - 2
            for dx in (0, q + 4):
                for dy in (0, q + 4):
                    d.rectangle((x + dx, y + dy, x + dx + q, y + dy + q), fill=c)
        else:
            d.rounded_rectangle((x, y, x + size, y + size), 5 * ss, fill=c)
        x += size + 8 * ss
    d.text((SW * ss - 70 * ss, 7 * ss), "12:30", font=font("segoeui.ttf", 12 * ss), fill=(235, 235, 240))
    return tb.resize((SW, TB), Image.LANCZOS)


TASKBAR = make_taskbar()

# --- app windows -----------------------------------------------------------------------
THEMES = {
    "dark": ((32, 33, 38), (44, 46, 52), (225, 225, 230)),
    "light": ((248, 249, 251), (232, 234, 238), (40, 42, 48)),
}


def lines(d, x, y, w, rows, gap, colors, rng, h=None, maxw=1.0):
    h = h or max(2, gap // 2)
    for i in range(rows):
        lw = int(w * rng.uniform(0.25, maxw))
        d.rounded_rectangle((x, y + i * gap, x + lw, y + i * gap + h), h // 2, fill=colors[i % len(colors)])


def paint_content(kind, img, d, x0, y0, w, h, ss, rng):
    if kind == "editor":
        d.rectangle((x0, y0, x0 + 18 * ss, y0 + h), fill=(40, 40, 46))
        d.rectangle((x0 + 18 * ss, y0, x0 + 90 * ss, y0 + h), fill=(37, 37, 42))
        lines(d, x0 + 26 * ss, y0 + 10 * ss, 56 * ss, 12, 12 * ss, [(110, 110, 120)], rng, 4 * ss)
        cols = [(86, 156, 214), (206, 145, 120), (78, 201, 176), (197, 134, 192), (220, 220, 170), (150, 150, 160)]
        for i in range(int((h - 16 * ss) / (11 * ss))):
            x = x0 + 100 * ss + (i % 4 > 1) * 14 * ss
            for j in range(rng.integers(1, 4)):
                lw = int(rng.uniform(18, 70) * ss)
                d.rounded_rectangle((x, y0 + 10 * ss + i * 11 * ss, x + lw, y0 + 14 * ss + i * 11 * ss), 2 * ss,
                                    fill=cols[rng.integers(0, len(cols))])
                x += lw + 6 * ss
    elif kind == "terminal":
        f = font("consola.ttf", 10 * ss)
        texts = ["PS C:\\dev> git pull", "Already up to date.", "PS C:\\dev> npm run build",
                 "> vite build", "  dist/index.html   0.4 kB", "  built in 812ms", "PS C:\\dev> _"]
        for i, t in enumerate(texts):
            d.text((x0 + 10 * ss, y0 + 8 * ss + i * 15 * ss), t, font=f,
                   fill=(120, 220, 140) if t.startswith("PS") else (200, 200, 205))
    elif kind == "browser":
        d.rectangle((x0, y0, x0 + w, y0 + 26 * ss), fill=(236, 238, 242))
        d.rounded_rectangle((x0 + 40 * ss, y0 + 5 * ss, x0 + w - 40 * ss, y0 + 21 * ss), 8 * ss, fill=(255, 255, 255))
        hero = (x0 + 18 * ss, y0 + 38 * ss, x0 + w - 18 * ss, y0 + 38 * ss + int(h * 0.38))
        d.rounded_rectangle(hero, 8 * ss, fill=(70, 110, 240))
        d.rounded_rectangle((hero[0] + 18 * ss, hero[1] + 18 * ss, hero[0] + 160 * ss, hero[1] + 30 * ss), 4 * ss, fill=(255, 255, 255))
        d.rounded_rectangle((hero[0] + 18 * ss, hero[1] + 38 * ss, hero[0] + 110 * ss, hero[1] + 46 * ss), 4 * ss, fill=(200, 215, 255))
        cw = (w - 36 * ss - 2 * 12 * ss) // 3
        for i in range(3):
            cx = x0 + 18 * ss + i * (cw + 12 * ss)
            cy = hero[3] + 14 * ss
            d.rounded_rectangle((cx, cy, cx + cw, y0 + h - 14 * ss), 8 * ss, fill=(255, 255, 255), outline=(225, 228, 235), width=ss)
            d.rounded_rectangle((cx + 10 * ss, cy + 10 * ss, cx + cw - 10 * ss, cy + 40 * ss), 5 * ss,
                                fill=[(255, 196, 80), (90, 200, 160), (240, 110, 140)][i])
            lines(d, cx + 10 * ss, cy + 50 * ss, cw - 20 * ss, 3, 10 * ss, [(205, 208, 215)], rng, 4 * ss)
    elif kind == "notes":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(255, 241, 170))
        lines(d, x0 + 14 * ss, y0 + 14 * ss, w - 28 * ss, int(h / (14 * ss)) - 1, 14 * ss, [(150, 130, 60)], rng, 4 * ss)
    elif kind == "music":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(30, 22, 44))
        a = min(int(h * 0.62), int(w * 0.36))
        art = Image.new("RGB", (a, a))
        ad = ImageDraw.Draw(art)
        for i in range(a):
            ad.line((0, i, a, i), fill=(int(lerp(250, 120, i / a)), int(lerp(90, 60, i / a)), int(lerp(140, 220, i / a))))
        img.paste(art, (x0 + 18 * ss, y0 + 18 * ss))
        tx = x0 + 36 * ss + a
        d.rounded_rectangle((tx, y0 + 24 * ss, tx + 150 * ss, y0 + 36 * ss), 4 * ss, fill=(240, 240, 245))
        d.rounded_rectangle((tx, y0 + 44 * ss, tx + 90 * ss, y0 + 52 * ss), 4 * ss, fill=(160, 150, 180))
        for i in range(5):
            yy = y0 + 72 * ss + i * 18 * ss
            d.rounded_rectangle((tx, yy, tx + int(rng.uniform(100, 200)) * ss, yy + 7 * ss), 3 * ss, fill=(110, 100, 130))
        py = y0 + h - 26 * ss
        d.rounded_rectangle((x0 + 18 * ss, py, x0 + w - 18 * ss, py + 5 * ss), 3 * ss, fill=(70, 60, 90))
        d.rounded_rectangle((x0 + 18 * ss, py, x0 + int(w * 0.45), py + 5 * ss), 3 * ss, fill=(250, 90, 140))
    elif kind == "call":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(24, 26, 30))
        cols = [(70, 90, 160), (60, 130, 110), (150, 80, 100), (120, 100, 60)]
        tw, th = (w - 30 * ss) // 2, (h - 50 * ss) // 2
        for i in range(4):
            cx = x0 + 10 * ss + (i % 2) * (tw + 10 * ss)
            cy = y0 + 10 * ss + (i // 2) * (th + 10 * ss)
            d.rounded_rectangle((cx, cy, cx + tw, cy + th), 8 * ss, fill=cols[i])
            r = min(tw, th) // 5
            d.ellipse((cx + tw // 2 - r, cy + th // 2 - r, cx + tw // 2 + r, cy + th // 2 + r), fill=(235, 225, 215))
        for i, c in enumerate([(220, 60, 60), (70, 70, 80), (70, 70, 80)]):
            cx = x0 + w // 2 + (i - 1) * 34 * ss
            d.ellipse((cx - 12 * ss, y0 + h - 34 * ss, cx + 12 * ss, y0 + h - 10 * ss), fill=c)
    elif kind == "chat":
        d.rectangle((x0, y0, x0 + 110 * ss, y0 + h), fill=(240, 242, 245))
        for i in range(7):
            yy = y0 + 12 * ss + i * 30 * ss
            d.ellipse((x0 + 10 * ss, yy, x0 + 30 * ss, yy + 20 * ss), fill=[(37, 211, 102), (255, 160, 60), (90, 140, 250), (230, 90, 120)][i % 4])
            d.rounded_rectangle((x0 + 38 * ss, yy + 4 * ss, x0 + 100 * ss, yy + 10 * ss), 3 * ss, fill=(170, 175, 185))
        bx = x0 + 122 * ss
        for i in range(6):
            mine = i % 2 == 1
            bw = int(rng.uniform(80, 150)) * ss
            yy = y0 + 14 * ss + i * 40 * ss
            if yy + 28 * ss > y0 + h - 40 * ss:
                break
            x = x0 + w - 14 * ss - bw if mine else bx
            d.rounded_rectangle((x, yy, x + bw, yy + 28 * ss), 10 * ss, fill=(215, 250, 205) if mine else (255, 255, 255),
                                outline=(225, 228, 232), width=ss)
        d.rounded_rectangle((bx, y0 + h - 32 * ss, x0 + w - 14 * ss, y0 + h - 10 * ss), 10 * ss, fill=(255, 255, 255), outline=(220, 222, 228), width=ss)
    elif kind == "docs":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(236, 238, 242))
        px0, px1 = x0 + 34 * ss, x0 + w - 34 * ss
        d.rectangle((px0, y0 + 12 * ss, px1, y0 + h), fill=(255, 255, 255))
        d.rounded_rectangle((px0 + 20 * ss, y0 + 30 * ss, px0 + 170 * ss, y0 + 44 * ss), 4 * ss, fill=(40, 60, 120))
        lines(d, px0 + 20 * ss, y0 + 60 * ss, px1 - px0 - 40 * ss, int((h - 70 * ss) / (12 * ss)), 12 * ss, [(190, 195, 205)], rng, 4 * ss, 1.0)
    elif kind == "photos":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(28, 28, 32))
        n = 5
        tw = (w - (n + 1) * 8 * ss) // n
        for r in range(4):
            for c in range(n):
                cx = x0 + 8 * ss + c * (tw + 8 * ss)
                cy = y0 + 8 * ss + r * (tw * 3 // 4 + 8 * ss)
                if cy + tw * 3 // 4 > y0 + h - 4 * ss:
                    continue
                h1 = rng.uniform(0, 1)
                col = tuple(int(150 + 100 * math.sin(h1 * 6.28 + k * 2.1)) for k in range(3))
                col2 = tuple(int(c2 * 0.55) for c2 in col)
                tile = Image.new("RGB", (tw, tw * 3 // 4), col)
                td = ImageDraw.Draw(tile)
                td.polygon([(0, tw * 3 // 4), (tw // 2, tw // 4), (tw, tw * 3 // 4)], fill=col2)
                img.paste(tile, (cx, cy))
    elif kind == "design":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(44, 44, 48))
        d.rectangle((x0, y0, x0 + 80 * ss, y0 + h), fill=(36, 36, 40))
        d.rectangle((x0 + w - 90 * ss, y0, x0 + w, y0 + h), fill=(36, 36, 40))
        lines(d, x0 + 10 * ss, y0 + 12 * ss, 60 * ss, 9, 14 * ss, [(120, 120, 130)], rng, 5 * ss)
        lines(d, x0 + w - 80 * ss, y0 + 12 * ss, 70 * ss, 9, 14 * ss, [(120, 120, 130)], rng, 5 * ss)
        cx0, cx1 = x0 + 96 * ss, x0 + w - 106 * ss
        d.rectangle((cx0, y0 + 16 * ss, cx1, y0 + h - 16 * ss), fill=(250, 250, 252))
        mx, my = (cx0 + cx1) // 2, y0 + h // 2
        d.ellipse((mx - 60 * ss, my - 50 * ss, mx + 20 * ss, my + 30 * ss), fill=(255, 120, 90))
        d.rounded_rectangle((mx - 10 * ss, my - 30 * ss, mx + 80 * ss, my + 50 * ss), 12 * ss, fill=(80, 120, 255))
        d.polygon([(mx - 70 * ss, my + 60 * ss), (mx - 20 * ss, my - 10 * ss), (mx + 30 * ss, my + 60 * ss)], fill=(255, 205, 70))
    elif kind == "mail":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(255, 255, 255))
        d.rectangle((x0, y0, x0 + 90 * ss, y0 + h), fill=(240, 244, 250))
        lines(d, x0 + 12 * ss, y0 + 14 * ss, 66 * ss, 6, 18 * ss, [(110, 130, 170)], rng, 5 * ss)
        lx = x0 + 96 * ss
        for i in range(7):
            yy = y0 + 8 * ss + i * 34 * ss
            if yy + 28 * ss > y0 + h:
                break
            d.rectangle((lx, yy, lx + 170 * ss, yy + 30 * ss), fill=(232, 240, 255) if i == 0 else (255, 255, 255))
            d.rounded_rectangle((lx + 8 * ss, yy + 6 * ss, lx + 90 * ss, yy + 11 * ss), 3 * ss, fill=(60, 64, 72))
            d.rounded_rectangle((lx + 8 * ss, yy + 17 * ss, lx + 150 * ss, yy + 21 * ss), 2 * ss, fill=(170, 175, 185))
        rx = lx + 182 * ss
        d.rounded_rectangle((rx, y0 + 16 * ss, rx + 200 * ss, y0 + 30 * ss), 4 * ss, fill=(40, 44, 52))
        lines(d, rx, y0 + 46 * ss, x0 + w - rx - 16 * ss, int((h - 60 * ss) / (13 * ss)), 13 * ss, [(190, 195, 205)], rng, 4 * ss, 1.0)
    elif kind == "calendar":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(255, 255, 255))
        cols, rows = 7, 5
        cw, ch = (w - 20 * ss) // cols, (h - 30 * ss) // rows
        for r in range(rows):
            for c in range(cols):
                cx = x0 + 10 * ss + c * cw
                cy = y0 + 20 * ss + r * ch
                d.rectangle((cx, cy, cx + cw, cy + ch), outline=(230, 232, 238), width=ss)
                if rng.uniform() < 0.35:
                    col = [(90, 140, 250), (255, 150, 80), (60, 190, 140), (230, 90, 130)][rng.integers(0, 4)]
                    d.rounded_rectangle((cx + 4 * ss, cy + 14 * ss, cx + cw - 4 * ss, cy + 24 * ss), 3 * ss, fill=col)


APP_ICON = {
    "editor": (0, 122, 204), "terminal": (60, 60, 70), "browser": (251, 84, 43), "notes": (240, 190, 40),
    "music": (250, 90, 140), "call": (90, 100, 230), "chat": (37, 211, 102), "docs": (40, 100, 220),
    "photos": (150, 90, 220), "design": (255, 120, 90), "mail": (0, 120, 212), "calendar": (60, 170, 120),
}
DARK_APPS = {"editor", "terminal", "music", "call", "photos", "design"}
WINDOW_CACHE = {}
SHADOW = 18


def make_window(kind, w, h, title, seed):
    key = (kind, w, h, title, seed)
    if key in WINDOW_CACHE:
        return WINDOW_CACHE[key]
    ss = 3
    theme = "dark" if kind in DARK_APPS else "light"
    bg, bar, fg = THEMES[theme]
    img = Image.new("RGB", (w * ss, h * ss), bg)
    d = ImageDraw.Draw(img)
    tbh = 24 * ss
    d.rectangle((0, 0, w * ss, tbh), fill=bar)
    d.rounded_rectangle((9 * ss, 7 * ss, 19 * ss, 17 * ss), 3 * ss, fill=APP_ICON[kind])
    d.text((26 * ss, 5 * ss), title, font=font("segoeui.ttf", 11 * ss), fill=fg)
    for i, glyph in enumerate(["min", "max", "close"]):
        gx = w * ss - (3 - i) * 30 * ss + 11 * ss
        gy = 12 * ss
        if glyph == "min":
            d.line((gx, gy, gx + 9 * ss, gy), fill=fg, width=ss)
        elif glyph == "max":
            d.rectangle((gx, gy - 4 * ss, gx + 8 * ss, gy + 4 * ss), outline=fg, width=ss)
        else:
            d.line((gx, gy - 4 * ss, gx + 8 * ss, gy + 4 * ss), fill=fg, width=ss)
            d.line((gx, gy + 4 * ss, gx + 8 * ss, gy - 4 * ss), fill=fg, width=ss)
    paint_content(kind, img, d, 0, tbh, w * ss, h * ss - tbh, ss, np.random.default_rng(seed))
    img = img.resize((w, h), Image.LANCZOS).convert("RGBA")
    img.putalpha(rounded_mask((w, h), 8))
    # shadow
    full = Image.new("RGBA", (w + 2 * SHADOW, h + 2 * SHADOW), (0, 0, 0, 0))
    sh = Image.new("L", full.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((SHADOW, SHADOW + 5, SHADOW + w, SHADOW + h + 5), 10, fill=120)
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    full.putalpha(sh)
    full = Image.alpha_composite(full, Image.new("RGBA", full.size, (0, 0, 0, 0)))
    full.alpha_composite(img, (SHADOW, SHADOW))
    WINDOW_CACHE[key] = full
    return full


# Desktops: screen -> desktop index -> windows (kind, (x, y, w, h), title) in work-area coordinates
DESKTOPS = {
    "L": {
        0: [("editor", (34, 26, 470, 320), "main.py - Code"), ("terminal", (430, 196, 330, 196), "Terminal")],
        1: [("browser", (60, 24, 560, 352), "Brave"), ("notes", (560, 150, 200, 210), "Sticky Notes")],
        2: [("music", (70, 40, 420, 290), "Spotify"), ("call", (420, 120, 340, 250), "Meet")],
        3: [],
    },
    "R": {
        0: [("chat", (40, 30, 380, 340), "WhatsApp"), ("docs", (380, 20, 380, 370), "Proposal.docx")],
        1: [("photos", (40, 30, 470, 330), "Photos"), ("design", (390, 90, 380, 290), "Figma")],
        2: [("mail", (60, 30, 520, 340), "Outlook"), ("calendar", (470, 110, 300, 260), "Calendar")],
        3: [],
    },
}
DESK_CACHE = {}


def window_image(screen, desktop, i):
    kind, (x, y, w, h), title = DESKTOPS[screen][desktop][i]
    return make_window(kind, w, h, title, hash((screen, desktop, i)) % 1000)


def desktop_image(screen, desktop):
    key = (screen, desktop, tuple(DESKTOPS[screen][desktop]))
    if key in DESK_CACHE:
        return DESK_CACHE[key]
    img = WALL[screen].convert("RGBA")
    for i, (kind, (x, y, w, h), title) in enumerate(DESKTOPS[screen][desktop]):
        img.alpha_composite(window_image(screen, desktop, i), (x - SHADOW, y - SHADOW))
    img.alpha_composite(TASKBAR, (0, SH - TB))
    DESK_CACHE[key] = img.convert("RGB")
    return DESK_CACHE[key]


def slide_image(screen, a, b, p, direction):
    gap = 16
    shift = int(round(p * (SW + gap)))
    out = Image.new("RGB", (SW, SH), (0, 0, 0))
    ia, ib = desktop_image(screen, a), desktop_image(screen, b)
    if direction > 0:
        out.paste(ia, (-shift, 0))
        out.paste(ib, (SW + gap - shift, 0))
    else:
        out.paste(ia, (shift, 0))
        out.paste(ib, (-(SW + gap) + shift, 0))
    return out


# --- overview ---------------------------------------------------------------------------
OS = 0.47  # overview scale factor (the app's DPI scale for a screen this size)
TILE_H = int(SH * 0.12) + 6
TILE_W = int(TILE_H * SW / WORK_H)
TILE_GAP = 12
TILE_TOP = 14
STRIP_BOTTOM = TILE_TOP + TILE_H + 28


def tile_slot_rect(slot, n=4):
    plus = int(TILE_H * 0.55)
    total = n * TILE_W + (n - 1) * TILE_GAP + TILE_GAP + plus
    x = (SW - total) // 2 + slot * (TILE_W + TILE_GAP)
    return (x, TILE_TOP, TILE_W, TILE_H)


def plus_rect(n=4):
    plus = int(TILE_H * 0.55)
    total = n * TILE_W + (n - 1) * TILE_GAP + TILE_GAP + plus
    x = (SW - total) // 2 + n * (TILE_W + TILE_GAP)
    return (x, TILE_TOP + (TILE_H - plus) // 2, plus, plus)


def grid_rects(windows):
    area = (24, STRIP_BOTTOM + 6, SW - 48, SH - STRIP_BOTTOM - 26)
    count = len(windows)
    if count == 0:
        return []
    sizes = [(w, h) for _, (x, y, w, h), _ in windows]
    avg_w = sum(s[0] for s in sizes) / count
    avg_h = sum(s[1] for s in sizes) / count
    title_h, pad = 16, 12
    best_cols, best = 1, 0
    for cols in range(1, count + 1):
        rows = -(-count // cols)
        cw = area[2] / cols - 2 * pad
        ch = area[3] / rows - 2 * pad - title_h
        sc = min(cw / avg_w, ch / avg_h)
        if sc > best:
            best, best_cols = sc, cols
    rows = -(-count // best_cols)
    cell_w, cell_h = area[2] // best_cols, area[3] // rows
    rects = []
    for i, (w, h) in enumerate(sizes):
        row, col = divmod(i, best_cols)
        in_row = min(best_cols, count - row * best_cols)
        off = (area[2] - in_row * cell_w) // 2
        cx, cy = area[0] + off + col * cell_w, area[1] + row * cell_h
        iw, ih = cell_w - 2 * pad, cell_h - 2 * pad - title_h
        s = min(1.0, iw / w, ih / h)
        rw, rh = w * s, h * s
        rects.append((cx + pad + (iw - rw) / 2, cy + pad + (ih - rh) / 2, rw, rh))
    return rects


def paste_window(canvas, screen, desktop, i, rect, alpha=1.0):
    kind, (x, y, w, h), title = DESKTOPS[screen][desktop][i]
    img = window_image(screen, desktop, i)
    rx, ry, rw, rh = rect
    s = rw / w
    if s <= 0.02:
        return
    full = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)
    if alpha < 1:
        full = with_alpha(full, alpha)
    canvas.alpha_composite(full, (int(round(rx - SHADOW * s)), int(round(ry - SHADOW * s))))


TILE_CACHE = {}


def tile_image(screen, desktop):
    key = (screen, desktop, tuple(DESKTOPS[screen][desktop]))
    if key not in TILE_CACHE:
        src = desktop_image(screen, desktop).crop((0, 0, SW, WORK_H))
        t = src.resize((TILE_W, TILE_H), Image.LANCZOS).convert("RGBA")
        t.putalpha(rounded_mask((TILE_W, TILE_H), 5))
        TILE_CACHE[key] = t
    return TILE_CACHE[key]


def overview_layer(screen, current, order, tile_pos=None, highlight=None, lifted=None):
    """Blurred background + desktop strip. order[slot] = desktop index. tile_pos overrides slot rects."""
    layer = BLUR[screen].convert("RGBA")
    d = ImageDraw.Draw(layer)
    lf = font("segoeui.ttf", 11)
    draw_list = []
    for slot, desk in enumerate(order):
        rect = tile_pos[desk] if tile_pos and desk in tile_pos else tile_slot_rect(slot)
        draw_list.append((desk == lifted, slot, desk, rect))
    draw_list.sort(key=lambda e: e[0])  # lifted tile drawn last
    for is_lifted, slot, desk, (x, y, w, h) in draw_list:
        x, y = int(round(x)), int(round(y - (5 if is_lifted else 0)))
        if is_lifted:
            sh = Image.new("RGBA", (TILE_W + 20, TILE_H + 20), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((10, 14, TILE_W + 10, TILE_H + 14), 6, fill=(0, 0, 0, 130))
            layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (x - 10, y - 10))
        layer.alpha_composite(tile_image(screen, desk), (x, y))
        if desk == highlight or is_lifted:
            d.rounded_rectangle((x - 2, y - 2, x + TILE_W + 1, y + TILE_H + 1), 6, outline=(0, 120, 212), width=3)
        elif desk == current:
            d.rounded_rectangle((x - 2, y - 2, x + TILE_W + 1, y + TILE_H + 1), 6, outline=(240, 240, 245), width=2)
        label = "Desktop %d" % (slot + 1)
        lw = d.textlength(label, font=lf)
        d.text((x + TILE_W / 2 - lw / 2, y + TILE_H + 3), label, font=lf,
               fill=(240, 240, 245) if desk == current else (200, 200, 210))
    px, py, pw, ph = plus_rect()
    d.ellipse((px, py, px + pw, py + ph), fill=(118, 122, 136, 255))
    cx, cy, arm = px + pw / 2, py + ph / 2, pw * 0.22
    d.line((cx - arm, cy, cx + arm, cy), fill=(255, 255, 255, 255), width=2)
    d.line((cx, cy - arm, cx, cy + arm), fill=(255, 255, 255, 255), width=2)
    return layer


def overview_image(screen, current, t, order, tile_pos=None, highlight=None, lifted=None,
                   hidden_window=None, dragged=None, titles=True):
    """t: 0 = normal desktop, 1 = overview fully open."""
    base = WALL[screen].convert("RGBA")
    base.alpha_composite(TASKBAR, (0, SH - TB))
    layer = overview_layer(screen, current, order, tile_pos, highlight, lifted)
    canvas = Image.blend(base, layer, clamp(t))
    windows = DESKTOPS[screen][current]
    grid = grid_rects(windows)
    d = ImageDraw.Draw(canvas)
    tf = font("segoeui.ttf", 11)
    for i, (kind, (x, y, w, h), title) in enumerate(windows):
        if i == hidden_window:
            continue
        rect = lerp_rect((x, y, w, h), grid[i], t)
        paste_window(canvas, screen, current, i, rect)
        if titles and t > 0.85:
            a = int(255 * (t - 0.85) / 0.15)
            gx, gy, gw, gh = grid[i]
            tw = d.textlength(title, font=tf)
            d.text((gx + gw / 2 - tw / 2, gy + gh + 4), title, font=tf, fill=(235, 235, 240, a))
    if dragged is not None:
        i, rect = dragged
        paste_window(canvas, screen, current, i, rect)
    return canvas.convert("RGB")


# --------------------------------------------------------------------------------- frame furniture
def make_background():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.array([16, 18, 26], np.float32)
    bottom = np.array([8, 9, 13], np.float32)
    g = (y / H)[..., None]
    img = top * (1 - g) + bottom * g
    glow = np.exp(-(((x - W / 2) / (W * 0.45)) ** 2 + ((y - H * 0.55) / (H * 0.5)) ** 2))
    img += glow[..., None] * np.array([18, 26, 48], np.float32)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


BG = make_background()


def make_monitor():
    ss = 2
    mw, mh = MON_W, SH + 2 * BEZEL
    total_h = mh + 70 + 16
    img = Image.new("RGBA", (mw * ss, total_h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = mw * ss // 2
    d.polygon([(cx - 34 * ss, mh * ss - 4), (cx + 34 * ss, mh * ss - 4), (cx + 44 * ss, (mh + 70) * ss), (cx - 44 * ss, (mh + 70) * ss)], fill=(46, 48, 56))
    d.rounded_rectangle((cx - 130 * ss, (mh + 66) * ss, cx + 130 * ss, (mh + 80) * ss), 7 * ss, fill=(58, 60, 68))
    d.rounded_rectangle((0, 0, mw * ss - 1, mh * ss - 1), 16 * ss, fill=(22, 23, 27), outline=(70, 72, 80), width=2 * ss)
    d.rectangle((BEZEL * ss, BEZEL * ss, (BEZEL + SW) * ss - 1, (BEZEL + SH) * ss - 1), fill=(0, 0, 0, 0))
    return img.resize((mw, total_h), Image.LANCZOS)


MONITOR = make_monitor()


def make_cursor():
    ss = 4
    pts = [(0, 0), (0, 22), (5.5, 17), (9.5, 26), (13, 24.5), (9, 16), (16, 16)]
    img = Image.new("RGBA", (24 * ss, 32 * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(2 * ss + x * ss, 2 * ss + y * ss) for x, y in pts], fill=(255, 255, 255), outline=(0, 0, 0), width=ss + 1)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(3 * ss + x * ss, 4 * ss + y * ss) for x, y in pts], fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(ss))
    sh.alpha_composite(img)
    return sh.resize((24, 32), Image.LANCZOS)


CURSOR = make_cursor()


def draw_monitors(frame, screens, alpha=1.0, dy=0):
    for key, img in screens.items():
        sx, sy = SCREENS[key]
        sy += dy
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0)) if alpha < 1 else frame
        layer.alpha_composite(MONITOR, (sx - BEZEL, sy - BEZEL))
        mask = rounded_mask((SW, SH), 3)
        layer.paste(img, (sx, sy), mask)
        if alpha < 1:
            frame.alpha_composite(with_alpha(layer, alpha))


def caption(frame, title, sub=None, alpha=1.0, tag=None, tag_color=(0, 120, 212), y=70):
    if alpha <= 0:
        return
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    off = int((1 - ease_out(alpha)) * 14)
    if tag:
        tw = d.textlength(tag, font=F["tag"]) + 28
        d.rounded_rectangle((W / 2 - tw / 2, y - 44 + off, W / 2 + tw / 2, y - 12 + off), 16, fill=tag_color + (a,))
        text_center(d, W / 2, y - 42 + off, tag, F["tag"], (255, 255, 255, a))
    text_center(d, W / 2, y + off, title, F["h1"], (245, 246, 250, a))
    if sub:
        text_center(d, W / 2, y + 70 + off, sub, F["h2"], (170, 176, 190, a))
    frame.alpha_composite(layer)


def desktop_dots(frame, key, desktop, alpha=1.0, n=4):
    if alpha <= 0:
        return
    sx, sy = SCREENS[key]
    cx = sx + SW / 2
    y = sy + SH + BEZEL + 96
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    label = ("Display %d  \u00b7  Desktop %d" % (1 if key == "L" else 2, desktop + 1))
    text_center(d, cx, y, label, F["label"], (190, 195, 210, a))
    for i in range(n):
        x = cx - (n - 1) * 9 + i * 18
        r = 4
        d.ellipse((x - r, y + 32 - r, x + r, y + 32 + r), fill=(255, 255, 255, a) if i == desktop else (90, 95, 110, a))
    frame.alpha_composite(layer)


def trackpad(frame, gesture, g, alpha=1.0, label=None):
    """gesture: 'left', 'right', 'up', 'down' or None; g = 0..1 progress of the swipe."""
    if alpha <= 0:
        return
    pw, ph = 230, 146
    x0, y0 = W - pw - 70, H - ph - 92
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), 18, fill=(36, 38, 46, int(a * 0.95)), outline=(80, 84, 96, a), width=2)
    if gesture:
        e = smooth(g)
        dx = {"left": -1, "right": 1, "up": 0, "down": 0}[gesture]
        dy = {"left": 0, "right": 0, "up": -1, "down": 1}[gesture]
        travel = 60
        fade = 1.0 if g < 0.85 else (1 - (g - 0.85) / 0.15)
        for k in range(3):
            ox = (k - 1) * 30 if dy else 0
            oy = (k - 1) * 30 if dx else 0
            cx = x0 + pw / 2 + ox - dx * travel / 2 + dx * travel * e
            cy = y0 + ph / 2 + oy - dy * travel / 2 + dy * travel * e
            for trail in range(6):
                te = max(0.0, e - trail * 0.05)
                tx = x0 + pw / 2 + ox - dx * travel / 2 + dx * travel * te
                ty = y0 + ph / 2 + oy - dy * travel / 2 + dy * travel * te
                ta = int(a * fade * 0.12 * (6 - trail) / 6)
                d.ellipse((tx - 11, ty - 11, tx + 11, ty + 11), fill=(120, 170, 255, ta))
            d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(235, 240, 255, int(a * fade)))
    if label:
        text_center(d, x0 + pw / 2, y0 + ph + 12, label, F["small"], (170, 176, 190, a))
    frame.alpha_composite(layer)


def logo(size):
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (col, back) in enumerate([((0, 120, 212), (0, 120, 212, 110)), ((96, 175, 255), (96, 175, 255, 110))]):
        x0 = int(s * (0.05 + i * 0.47))
        w = int(s * 0.42)
        d.rounded_rectangle((x0 + int(w * 0.16), int(s * 0.16), x0 + w + int(w * 0.16), int(s * 0.48)), int(s * 0.05), fill=back)
        d.rounded_rectangle((x0, int(s * 0.24), x0 + w, int(s * 0.64)), int(s * 0.06), fill=col)
        cx = x0 + w // 2
        d.rectangle((cx - int(s * 0.03), int(s * 0.64), cx + int(s * 0.03), int(s * 0.76)), fill=col)
        d.rounded_rectangle((cx - int(s * 0.12), int(s * 0.75), cx + int(s * 0.12), int(s * 0.81)), int(s * 0.02), fill=col)
    return img.resize((size, size), Image.LANCZOS)


LOGO_BIG = logo(260)
LOGO_MED = logo(150)


def draw_cursor(frame, x, y, alpha=1.0):
    if alpha <= 0:
        return
    frame.alpha_composite(with_alpha(CURSOR, alpha), (int(x), int(y)))


def screen_point(key, x, y):
    sx, sy = SCREENS[key]
    return sx + x, sy + y


# --------------------------------------------------------------------------------- timeline
SLIDE = 0.62      # slide length (s) - the app's 450 ms, slowed slightly for video
OPEN = 0.7        # overview open
CLOSE = 0.55

T1 = 0.0          # title
T2 = 4.2          # problem
T3 = 10.6         # solution
T4 = 18.8         # overview
T5 = 28.2         # features
T6 = 33.4         # end card

# Scene 3 events (screen, from, to, start)
S3_SLIDES = [("L", 0, 1, T3 + 1.9), ("R", 0, 1, T3 + 4.4), ("L", 1, 2, T3 + 6.4)]
SWOOSHES = [(T2 + 2.2, 0.0), (T2 + 4.3, 0.0)] + [(s, -0.6 if k == "L" else 0.6) for k, a, b, s in S3_SLIDES]


def screen_states_problem(t):
    s1, s2 = T2 + 2.2, T2 + 4.3
    out = {}
    for key in ("L", "R"):
        if t < s1:
            out[key] = desktop_image(key, 0)
        elif t < s1 + SLIDE:
            out[key] = slide_image(key, 0, 1, spring((t - s1) / SLIDE), 1)
        elif t < s2:
            out[key] = desktop_image(key, 1)
        elif t < s2 + SLIDE:
            out[key] = slide_image(key, 1, 2, spring((t - s2) / SLIDE), 1)
        else:
            out[key] = desktop_image(key, 2)
    desk = 0 if t < s1 + SLIDE / 2 else (1 if t < s2 + SLIDE / 2 else 2)
    return out, {"L": desk, "R": desk}


def screen_states_solution(t):
    cur = {"L": 0, "R": 0}
    imgs = {}
    sliding = {}
    for key, a, b, start in S3_SLIDES:
        if t >= start + SLIDE:
            cur[key] = b
        elif t >= start:
            sliding[key] = (a, b, spring((t - start) / SLIDE))
    for key in ("L", "R"):
        if key in sliding:
            a, b, p = sliding[key]
            imgs[key] = slide_image(key, a, b, p, 1)
        else:
            imgs[key] = desktop_image(key, cur[key])
    shown = dict(cur)
    for key, (a, b, p) in sliding.items():
        shown[key] = b if p > 0.5 else a
    return imgs, shown


def cursor_solution(t):
    # path keyframes (time, screen, x, y)
    keys = [(T3 + 0.0, "L", 520, 300), (T3 + 1.2, "L", 400, 230), (T3 + 3.2, "L", 400, 230),
            (T3 + 4.0, "R", 380, 240), (T3 + 5.6, "R", 380, 240), (T3 + 6.0, "L", 420, 250), (T3 + 9.0, "L", 420, 250)]
    pts = [(k[0],) + screen_point(k[1], k[2], k[3]) for k in keys]
    for i in range(len(pts) - 1):
        if pts[i][0] <= t <= pts[i + 1][0]:
            e = smooth((t - pts[i][0]) / (pts[i + 1][0] - pts[i][0]))
            return lerp(pts[i][1], pts[i + 1][1], e), lerp(pts[i][2], pts[i + 1][2], e)
    return pts[-1][1], pts[-1][2]


# overview scene state
OV_OPEN_AT = T4 + 1.3
OV_CLOSE_AT = T4 + 8.3
L_ORDER_BEFORE = [0, 1, 2, 3]
L_ORDER_AFTER = [1, 2, 0, 3]
DRAG_T0, DRAG_T1 = T4 + 3.6, T4 + 5.0            # left: drag Desktop 1 tile to slot 3
WIN_T0, WIN_T1 = T4 + 5.6, T4 + 7.2              # right: drag Figma onto Desktop 4
R_CURRENT_OV = 1
L_CURRENT_OV = 2


def overview_frames(t):
    """Returns screen images, current-desktop labels and a cursor position (or None)."""
    if t < OV_OPEN_AT:
        ov = 0.0
    elif t < OV_CLOSE_AT:
        ov = spring((t - OV_OPEN_AT) / OPEN)
    else:
        ov = 1 - spring((t - OV_CLOSE_AT) / CLOSE)
    cursor = None
    imgs = {}

    # left: rearrange desktops
    order = L_ORDER_BEFORE if t < DRAG_T1 else L_ORDER_AFTER
    tile_pos, lifted, highlight = None, None, None
    if DRAG_T0 <= t < DRAG_T1 + 0.35:
        p = smooth((t - DRAG_T0 - 0.25) / (DRAG_T1 - DRAG_T0 - 0.5))
        start = tile_slot_rect(0)
        end = tile_slot_rect(2)
        tile_pos = {}
        if t < DRAG_T1:
            dx = lerp(start[0], end[0], p)
            tile_pos[0] = (dx, start[1], TILE_W, TILE_H)
            lifted = 0
            insert = int(round((dx - start[0]) / (TILE_W + TILE_GAP)))
            others = [d for d in L_ORDER_BEFORE if d != 0]
            others.insert(max(0, min(len(others), insert)), 0)
            for slot, desk in enumerate(others):
                if desk != 0:
                    tile_pos[desk] = tile_slot_rect(slot)
            cx, cy = screen_point("L", dx + TILE_W * 0.55, TILE_TOP + TILE_H * 0.55)
            cursor = (cx, cy)
        else:
            settle = smooth((t - DRAG_T1) / 0.35)
            tile_pos = None
            cx, cy = screen_point("L", end[0] + TILE_W * 0.55, TILE_TOP + TILE_H * 0.55)
            cursor = (cx, cy)
    elif T4 + 2.6 <= t < DRAG_T0:
        p = smooth((t - (T4 + 2.6)) / (DRAG_T0 - T4 - 2.6))
        s = tile_slot_rect(0)
        a = screen_point("L", 420, 300)
        b = screen_point("L", s[0] + TILE_W * 0.55, TILE_TOP + TILE_H * 0.55)
        cursor = (lerp(a[0], b[0], p), lerp(a[1], b[1], p))
    imgs["L"] = overview_image("L", L_CURRENT_OV, ov, order, tile_pos, highlight, lifted)

    # right: drag a window onto Desktop 4
    hidden, dragged, r_high = None, None, None
    moved = t >= WIN_T1
    if moved and len(DESKTOPS["R"][3]) == 0:
        DESKTOPS["R"][3] = [DESKTOPS["R"][1][1]]
    if not moved and len(DESKTOPS["R"][3]) == 1:
        DESKTOPS["R"][3] = []
    windows_now = list(DESKTOPS["R"][1])
    if moved:
        saved = DESKTOPS["R"][1]
        DESKTOPS["R"][1] = [saved[0]]
    grid = grid_rects(DESKTOPS["R"][R_CURRENT_OV])
    if WIN_T0 - 0.8 <= t < WIN_T0:
        p = smooth((t - (WIN_T0 - 0.8)) / 0.8)
        g = grid_rects(windows_now)[1]
        a = cursor or screen_point("L", 700, 300)
        b = screen_point("R", g[0] + g[2] * 0.5, g[1] + g[3] * 0.4)
        cursor = (lerp(a[0], b[0], p), lerp(a[1], b[1], p))
    elif WIN_T0 <= t < WIN_T1:
        p = smooth((t - WIN_T0) / (WIN_T1 - WIN_T0))
        g = grid_rects(windows_now)[1]
        target = tile_slot_rect(3)
        start_c = (g[0] + g[2] * 0.5, g[1] + g[3] * 0.4)
        end_c = (target[0] + TILE_W * 0.5, target[1] + TILE_H * 0.5)
        c = (lerp(start_c[0], end_c[0], p), lerp(start_c[1], end_c[1], p))
        scale = lerp(1.0, 0.32, smooth(p * 1.4))
        w, h = g[2] * scale, g[3] * scale
        hidden = 1
        dragged = (1, (c[0] - w / 2, c[1] - h * 0.4, w, h))
        r_high = 3 if p > 0.55 else None
        cursor = screen_point("R", c[0], c[1])
    elif WIN_T1 <= t < WIN_T1 + 0.6:
        target = tile_slot_rect(3)
        cursor = screen_point("R", target[0] + TILE_W * 0.5, target[1] + TILE_H * 0.5)
    imgs["R"] = overview_image("R", R_CURRENT_OV, ov, [0, 1, 2, 3], None, r_high, None,
                               hidden_window=hidden, dragged=dragged)
    if moved:
        DESKTOPS["R"][1] = saved
    labels = {"L": L_ORDER_AFTER.index(L_CURRENT_OV) if t >= DRAG_T1 else L_CURRENT_OV, "R": R_CURRENT_OV}
    return imgs, labels, cursor, ov


FEATURES = [
    ("Every display, its own desktops", "Switch one screen. The other stays put."),
    ("Mac-style spring animations", "Smooth slides, right under your fingers."),
    ("3- and 4-finger swipes", "Set up for you during install."),
    ("Overview of every display", "Rearrange desktops, move windows."),
    ("Send & pin windows", "Keyboard shortcuts for everything."),
    ("Free & open source", "Tiny, fast, no admin rights needed."),
]


# --------------------------------------------------------------------------------- frame renderer
def render(t):
    frame = BG.copy()

    # ---- 1. title
    if t < T2 + 0.4:
        a = smooth(progress(t, 0.2, 0.9)) * (1 - smooth(progress(t, T2 - 0.4, 0.6)))
        s = lerp(0.86, 1.0, ease_out(progress(t, 0.2, 1.2)))
        lg = LOGO_BIG.resize((int(260 * s), int(260 * s)), Image.LANCZOS)
        frame.alpha_composite(with_alpha(lg, a), (W // 2 - lg.width // 2, 250 + (260 - lg.height) // 2))
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        a2 = smooth(progress(t, 0.7, 0.8)) * (1 - smooth(progress(t, T2 - 0.4, 0.6)))
        text_center(d, W / 2, 545 + (1 - ease_out(a2)) * 12, "SplitDesk", F["title"], (248, 249, 252, int(255 * a2)))
        a3 = smooth(progress(t, 1.3, 0.8)) * (1 - smooth(progress(t, T2 - 0.4, 0.6)))
        text_center(d, W / 2, 700, "Separate desktops for every display \u2014 on Windows.", F["h2"], (175, 182, 198, int(255 * a3)))
        frame.alpha_composite(layer)

    # ---- 2. problem
    if T2 <= t < T3 + 0.5:
        imgs, labels = screen_states_problem(t)
        a = smooth(progress(t, T2, 0.7)) * (1 - smooth(progress(t, T3 - 0.1, 0.5)))
        draw_monitors(frame, imgs, a, int((1 - ease_out(progress(t, T2, 0.9))) * 30))
        for k in ("L", "R"):
            desktop_dots(frame, k, labels[k], a)
        ca = smooth(progress(t, T2 + 0.4, 0.6)) * (1 - smooth(progress(t, T3 - 0.4, 0.4)))
        caption(frame, "Switch desktops on Windows\u2026", "\u2026and every screen switches at once.", ca,
                tag="WINDOWS TODAY", tag_color=(196, 60, 70))

    # ---- 3. solution
    if T3 <= t < T4 + 0.4:
        imgs, labels = screen_states_solution(t)
        a = smooth(progress(t, T3, 0.5))
        draw_monitors(frame, imgs, a)
        for k in ("L", "R"):
            desktop_dots(frame, k, labels[k], a)
        ca = smooth(progress(t, T3 + 0.2, 0.6)) * (1 - smooth(progress(t, T4 - 0.4, 0.4)))
        caption(frame, "SplitDesk gives every display its own desktops.", "Swipe on one screen \u2014 the other stays put.", ca,
                tag="WITH SPLITDESK")
        gest, g = None, 0.0
        for key, a0, b0, start in S3_SLIDES:
            if start - 0.35 <= t < start + 0.5:
                gest, g = "left", (t - (start - 0.35)) / 0.85
        trackpad(frame, gest, g, a * (1 - smooth(progress(t, T4 - 0.3, 0.3))), "3-finger swipe")
        # "stays put" badge on the screen that is not moving
        for key, a0, b0, start in S3_SLIDES:
            other = "R" if key == "L" else "L"
            ba = smooth(progress(t, start, 0.25)) * (1 - smooth(progress(t, start + 1.2, 0.4)))
            if ba > 0:
                sx, sy = SCREENS[other]
                layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                d = ImageDraw.Draw(layer)
                label = "stays put"
                tw = d.textlength(label, font=F["tag"]) + 28
                bx, by = sx + SW / 2 - tw / 2, sy + SH / 2 - 18
                d.rounded_rectangle((bx, by, bx + tw, by + 36), 18, fill=(20, 22, 28, int(220 * ba)))
                text_center(d, sx + SW / 2, by + 5, label, F["tag"], (255, 255, 255, int(255 * ba)))
                frame.alpha_composite(layer)
        cx, cy = cursor_solution(t)
        draw_cursor(frame, cx, cy, a * (1 - smooth(progress(t, T4 - 0.3, 0.3))))

    # ---- 4. overview
    if T4 <= t < T5 + 0.5:
        imgs, labels, cur, ov = overview_frames(t)
        a = 1 - smooth(progress(t, T5 - 0.2, 0.6))
        draw_monitors(frame, imgs, a, int(smooth(progress(t, T5 - 0.2, 0.6)) * -20))
        for k in ("L", "R"):
            desktop_dots(frame, k, labels[k], a)
        c1 = smooth(progress(t, T4 + 0.2, 0.5)) * (1 - smooth(progress(t, T4 + 3.0, 0.4)))
        caption(frame, "Swipe up for an overview of every display.", "Like Mission Control \u2014 on both screens at once.", c1, tag="OVERVIEW")
        c2 = smooth(progress(t, T4 + 3.3, 0.5)) * (1 - smooth(progress(t, T5 - 0.6, 0.4)))
        caption(frame, "Drag desktops to rearrange them.", "Drop a window onto any desktop to move it there.", c2, tag="OVERVIEW")
        gest, g = None, 0.0
        if OV_OPEN_AT - 0.35 <= t < OV_OPEN_AT + 0.5:
            gest, g = "up", (t - (OV_OPEN_AT - 0.35)) / 0.85
        if OV_CLOSE_AT - 0.35 <= t < OV_CLOSE_AT + 0.5:
            gest, g = "down", (t - (OV_CLOSE_AT - 0.35)) / 0.85
        tp_a = smooth(progress(t, T4, 0.3)) * (1 - smooth(progress(t, T5 - 0.4, 0.3)))
        trackpad(frame, gest, g, tp_a, "swipe up / down")
        if cur:
            draw_cursor(frame, cur[0], cur[1], a)

    # ---- 5. features
    if T5 <= t < T6 + 0.4:
        a_out = 1 - smooth(progress(t, T6 - 0.4, 0.5))
        caption(frame, "Everything you loved about Spaces.", None, smooth(progress(t, T5 + 0.1, 0.5)) * a_out, y=150)
        cw, ch, gx, gy = 520, 170, 36, 32
        x0 = (W - (3 * cw + 2 * gx)) // 2
        y0 = 330
        for i, (title, body) in enumerate(FEATURES):
            ca = smooth(progress(t, T5 + 0.5 + i * 0.22, 0.5)) * a_out
            if ca <= 0:
                continue
            col, row = i % 3, i // 3
            x = x0 + col * (cw + gx)
            y = y0 + row * (ch + gy) + (1 - ease_out(ca)) * 24
            layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            aa = int(255 * ca)
            d.rounded_rectangle((x, y, x + cw, y + ch), 22, fill=(30, 33, 42, int(235 * ca)), outline=(60, 66, 82, aa), width=2)
            d.rounded_rectangle((x + 30, y + 34, x + 72, y + 76), 12, fill=(0, 120, 212, aa) if i != 5 else (37, 170, 100, aa))
            text_center(d, x + 51, y + 33, str(i + 1), F["card_t"], (255, 255, 255, aa))
            d.text((x + 94, y + 34), title, font=F["card_t"], fill=(245, 246, 250, aa))
            d.text((x + 94, y + 84), body, font=F["card_b"], fill=(165, 172, 188, aa))
            frame.alpha_composite(layer)

    # ---- 6. end card
    if t >= T6:
        a = smooth(progress(t, T6 + 0.1, 0.8))
        frame.alpha_composite(with_alpha(LOGO_MED, a), (W // 2 - 75, 260))
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        text_center(d, W / 2, 430, "SplitDesk", F["title"], (248, 249, 252, int(255 * a)))
        a2 = smooth(progress(t, T6 + 0.5, 0.7))
        text_center(d, W / 2, 585, "Free and open source for Windows 10 & 11", F["h2"], (175, 182, 198, int(255 * a2)))
        a3 = smooth(progress(t, T6 + 0.9, 0.7))
        bw = 330
        d.rounded_rectangle((W / 2 - bw / 2, 660, W / 2 + bw / 2, 724), 32, fill=(0, 120, 212, int(255 * a3)))
        text_center(d, W / 2, 674, "Download on GitHub", F["card_t"], (255, 255, 255, int(255 * a3)))
        frame.alpha_composite(layer)

    # global fade in / out
    fade = smooth(progress(t, 0, 0.5)) * (1 - smooth(progress(t, DURATION - 0.7, 0.7)))
    out = frame.convert("RGB")
    if fade < 1:
        out = Image.eval(out, lambda c: int(c * fade))
    return out


# --------------------------------------------------------------------------------- audio
SR = 48000


def soundtrack():
    n = int(DURATION * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2), np.float32)
    bpm = 96
    beat = 60 / bpm
    bar = 4 * beat
    # Cmaj9 - Am9 - Fmaj9 - G6/9, two bars each
    chords = [[48, 55, 59, 62, 64], [45, 52, 55, 59, 64], [41, 48, 52, 57, 60], [43, 50, 55, 57, 62]]

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12)

    chord_len = 2 * bar
    for ci in range(int(DURATION / chord_len) + 1):
        start = ci * chord_len
        notes = chords[ci % 4]
        s0, s1 = int(start * SR), min(n, int((start + chord_len + 1.2) * SR))
        if s0 >= n:
            break
        tt = t[s0:s1] - start
        env = np.minimum(1, tt / 1.1) * np.exp(-np.maximum(0, tt - chord_len) * 3.0)
        for k, m in enumerate(notes):
            f = hz(m)
            for det, pan in ((-0.12, 0.3), (0.12, 0.7)):
                ph = 2 * np.pi * f * (1 + det / 100) * tt
                wave = 0.6 * np.sin(ph) + 0.25 * np.sin(2 * ph + 0.3) + 0.1 * np.sin(3 * ph)
                out[s0:s1, 0] += wave * env * (1 - pan) * 0.045
                out[s0:s1, 1] += wave * env * pan * 0.045
        # soft bass
        f = hz(notes[0] - 12)
        out[s0:s1, :] += (np.sin(2 * np.pi * f * tt) * env * 0.09)[:, None]
    # plucked arpeggio (eighth notes) from 4 s on
    step = beat / 2
    i = 0
    rng = random.Random(4)
    while i * step < DURATION - 2:
        start = 4.0 + i * step
        if start > DURATION - 2.5:
            break
        notes = chords[int(start // chord_len) % 4]
        m = notes[[1, 2, 3, 4, 3, 2][i % 6]] + 12
        s0, s1 = int(start * SR), min(n, int((start + 0.9) * SR))
        tt = t[s0:s1] - start
        env = np.exp(-tt * 7) * (1 - np.exp(-tt * 300))
        wave = np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(4 * np.pi * hz(m) * tt)
        pan = 0.5 + 0.3 * math.sin(i * 0.9)
        out[s0:s1, 0] += wave * env * 0.035 * (1 - pan)
        out[s0:s1, 1] += wave * env * 0.035 * pan
        i += 1
    # gentle kick + shaker from the solution scene on
    j = 0
    while True:
        start = T3 + j * beat
        if start > T6 + 2:
            break
        s0, s1 = int(start * SR), min(n, int((start + 0.35) * SR))
        tt = t[s0:s1] - start
        if j % 2 == 0:
            f = 52 + 70 * np.exp(-tt * 30)
            kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
            out[s0:s1, :] += (kick * 0.16)[:, None]
        noise = np.random.default_rng(j).standard_normal(s1 - s0).astype(np.float32)
        hh = np.diff(noise, prepend=0) * np.exp(-tt * 40)
        out[s0:s1, 0] += hh * 0.012
        out[s0:s1, 1] += hh * 0.012
        j += 1
    # whooshes on slides
    whooshes = list(SWOOSHES) + [(OV_OPEN_AT, 0.0), (OV_CLOSE_AT, 0.0)]
    for start, pan in whooshes:
        s0, s1 = int((start - 0.05) * SR), min(n, int((start + 0.6) * SR))
        tt = t[s0:s1] - (start - 0.05)
        noise = np.random.default_rng(int(start * 100)).standard_normal(s1 - s0).astype(np.float32)
        # band-limited: simple one-pole low-pass with a sweeping cutoff
        y = np.zeros_like(noise)
        acc = 0.0
        cut = 0.02 + 0.25 * np.sin(np.pi * np.clip(tt / 0.6, 0, 1))
        for k in range(len(noise)):
            acc += cut[k] * (noise[k] - acc)
            y[k] = acc
        env = np.sin(np.pi * np.clip(tt / 0.6, 0, 1)) ** 2
        l, r = 0.5 - pan / 2, 0.5 + pan / 2
        out[s0:s1, 0] += y * env * 0.5 * l
        out[s0:s1, 1] += y * env * 0.5 * r
    # master fades + normalise to -3 dBFS
    fade = np.minimum(1, t / 1.2) * np.minimum(1, np.maximum(0, (DURATION - t) / 1.8))
    out *= fade[:, None]
    out /= np.max(np.abs(out)) / 0.707
    return out.astype(np.float32)


# --------------------------------------------------------------------------------- main
def encode(path):
    audio = soundtrack()
    container = av.open(str(path), mode="w")
    vs = container.add_stream("libx264", rate=FPS)
    vs.width, vs.height, vs.pix_fmt = W, H, "yuv420p"
    vs.options = {"crf": "18", "preset": "medium", "profile:v": "high", "movflags": "+faststart"}
    as_ = container.add_stream("aac", rate=SR)
    as_.layout = "stereo"
    as_.bit_rate = 192000
    frames = int(DURATION * FPS)
    per_frame = SR // FPS
    pts = 0
    for i in range(frames):
        img = render(i / FPS)
        for packet in vs.encode(av.VideoFrame.from_image(img)):
            container.mux(packet)
        chunk = audio[i * per_frame:(i + 1) * per_frame]
        if len(chunk):
            af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk.T), format="fltp", layout="stereo")
            af.sample_rate = SR
            af.pts = pts
            af.time_base = Fraction(1, SR)
            pts += chunk.shape[0]
            for packet in as_.encode(af):
                container.mux(packet)
        if i % 150 == 0:
            print("frame %d / %d" % (i, frames), flush=True)
    for packet in vs.encode():
        container.mux(packet)
    for packet in as_.encode():
        container.mux(packet)
    container.close()


if __name__ == "__main__":
    if "--preview" in sys.argv:
        for t in [2.5, T2 + 2.5, T3 + 2.1, T4 + 2.6, T4 + 4.4, T4 + 6.6, T5 + 2.5, T6 + 2.5]:
            render(t).save(OUT_DIR / ("preview-%05.1f.png" % t))
    else:
        out = OUT_DIR / "SplitDesk-product-video.mp4"
        encode(out)
        render(T4 + 2.6).save(OUT_DIR / "SplitDesk-poster.png")
        print("wrote", out)
