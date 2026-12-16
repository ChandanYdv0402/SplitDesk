"""Shared building blocks for the SplitDesk film and setup tutorial.

Clean, light design: soft stage, flat device illustrations, Windows 11 style screen content drawn
at 2x so it stays crisp, Segoe UI Variable typography, and a small synth + mastering engine.
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.signal import fftconvolve, lfilter

W, H, FPS = 1920, 1080, 30
SR = 48000
K = 2                                  # screen content pixels per point
SCR_PT = (800, 450)                    # screen size in points
SCR_PX = (SCR_PT[0] * K, SCR_PT[1] * K)
TASKBAR_PT = 24

INK = (29, 29, 31)
INK2 = (110, 110, 115)
INK3 = (150, 150, 156)
ACCENT = (0, 103, 192)
WHITE = (255, 255, 255)

FONTS = Path(r"C:\Windows\Fonts")
VAR = str(FONTS / "SegUIVar.ttf")
MONO = str(FONTS / "consola.ttf")
HERE = Path(__file__).resolve().parent


# ================================================================================ math
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def smoother(t):
    t = clamp(t)
    return t * t * t * (t * (6 * t - 15) + 10)


def ease_out(t, p=3):
    return 1 - (1 - clamp(t)) ** p


def spring(t):
    """Critically damped spring, ends exactly at 1 (same curve as the app)."""
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    k = 6.64
    return min(1.0, (1 - (1 + k * t) * math.exp(-k * t)) / (1 - (1 + k) * math.exp(-k)))


def window(t, t0, t1, fade_in=0.6, fade_out=0.45):
    if t < t0 or t > t1:
        return 0.0
    return ease_out((t - t0) / fade_in) * (1 - smooth((t - (t1 - fade_out)) / fade_out))


def lerp(a, b, u):
    return a + (b - a) * u


# ================================================================================ type
@lru_cache(maxsize=256)
def vfont(px, weight=400, opsz=None):
    f = ImageFont.truetype(VAR, max(6, int(round(px))))
    f.set_variation_by_axes([weight, opsz if opsz else (36 if px >= 40 else max(8, min(36, px / 1.6)))])
    return f


@lru_cache(maxsize=64)
def mono(px):
    return ImageFont.truetype(MONO, max(6, int(round(px))))


TEXT_CACHE = {}


def text_img(text, px, weight=500, color=INK, tracking=None):
    """Tightly tracked text rendered to an RGBA image (cached)."""
    if tracking is None:
        tracking = -0.022 * px if px >= 40 else -0.005 * px
    key = (text, px, weight, color, round(tracking, 2))
    if key in TEXT_CACHE:
        return TEXT_CACHE[key]
    f = vfont(px, weight)
    widths = [f.getlength(c) for c in text]
    width = int(sum(widths) + tracking * max(0, len(text) - 1) + px)
    height = int(px * 1.45)
    mask = Image.new("L", (max(1, width), height), 0)
    d = ImageDraw.Draw(mask)
    x = px * 0.5
    for c, w in zip(text, widths):
        d.text((x, px * 0.12), c, font=f, fill=255)
        x += w + tracking
    box = mask.getbbox() or (0, 0, 1, 1)
    mask = mask.crop((max(0, box[0] - 3), 0, min(mask.width, box[2] + 3), height))
    img = Image.new("RGBA", mask.size, color + (255,))
    img.putalpha(mask)
    TEXT_CACHE[key] = img
    return img


def put(frame, img, x, y, alpha=1.0, scale=1.0, anchor="center"):
    if alpha <= 0.004 or img is None:
        return
    if abs(scale - 1) > 0.003:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    if anchor == "center":
        px, py = x - img.width / 2, y - img.height / 2
    elif anchor == "left":
        px, py = x, y - img.height / 2
    else:  # top-left
        px, py = x, y
    frame.alpha_composite(img, (int(round(px)), int(round(py))))


def reveal(frame, text, px, x, y, t_local, vis, weight=600, color=INK, anchor="center"):
    if vis <= 0:
        return
    rise = (1 - ease_out(t_local / 0.8)) * px * 0.42
    put(frame, text_img(text, px, weight, color), x, y + rise, vis, anchor=anchor)


def rounded(size, radius, fill, ss=3, outline=None, width=0):
    """Antialiased rounded rectangle (cached; returns a copy that callers may draw on)."""
    key = (int(size[0]), int(size[1]), round(float(radius), 1), fill if not isinstance(fill, list) else tuple(fill), ss, outline, width)
    return _rounded_cached(*key).copy()


@lru_cache(maxsize=512)
def _rounded_cached(w, h, radius, fill, ss, outline, width):
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius * ss, fill=fill,
                                          outline=outline, width=width * ss)
    return img.resize((w, h), Image.LANCZOS)


def soft_shadow(size, radius, blur, alpha=70, spread=0):
    img, pad = _shadow_cached(int(size[0]), int(size[1]), round(float(radius), 1), round(float(blur), 1), alpha, spread)
    return img, pad


@lru_cache(maxsize=256)
def _shadow_cached(w, h, radius, blur, alpha, spread):
    pad = int(blur * 3)
    img = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    ImageDraw.Draw(img).rounded_rectangle((pad - spread, pad - spread, pad + w + spread, pad + h + spread), radius, fill=alpha)
    img = img.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", img.size, (12, 14, 22, 0))
    out.putalpha(img)
    return out, pad


# ================================================================================ stage
def make_stage(top=(248, 249, 251), bottom=(232, 234, 239)):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    g = (y / H)[..., None]
    img = np.array(top, np.float32) * (1 - g) + np.array(bottom, np.float32) * g
    glow = np.exp(-(((x - W * 0.5) / (W * 0.55)) ** 2 + ((y - H * 0.38) / (H * 0.55)) ** 2))
    img += glow[..., None] * 5
    out = []
    for seed in range(3):
        n = np.random.default_rng(seed).uniform(-1.4, 1.4, img.shape).astype(np.float32)
        out.append(Image.fromarray(np.clip(img + n, 0, 255).astype(np.uint8), "RGB").convert("RGBA"))
    return out


STAGE = make_stage()


# ================================================================================ wallpapers + taskbar
def wallpaper(variant, size=SCR_PX):
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    if variant == "blue":
        base, blobs = (206, 222, 246), [((0.30, 0.55), 0.36, (70, 130, 235)), ((0.62, 0.62), 0.30, (40, 90, 210)),
                                        ((0.48, 0.40), 0.22, (120, 175, 250)), ((0.80, 0.30), 0.30, (175, 205, 250))]
    else:
        base, blobs = (240, 226, 236), [((0.35, 0.60), 0.34, (205, 120, 190)), ((0.65, 0.55), 0.30, (245, 150, 120)),
                                        ((0.50, 0.42), 0.20, (250, 200, 170)), ((0.20, 0.25), 0.30, (190, 170, 240))]
    img = np.zeros((h, w, 3), np.float32) + np.array(base, np.float32)
    for (cx, cy), r, col in blobs:
        d = np.exp(-(((x - cx * w) / (r * w)) ** 2 + ((y - cy * h) / (r * w * 0.75)) ** 2))
        img += d[..., None] * (np.array(col, np.float32) - img) * 0.9
    # petal: a bright curved band like Windows 11 "Bloom"
    ang = np.arctan2(y - h * 0.62, x - w * 0.5)
    rad = np.hypot((x - w * 0.5) / w, (y - h * 0.62) / h)
    petal = np.exp(-((rad - 0.22 - 0.05 * np.sin(ang * 3)) / 0.05) ** 2) * (ang < 0)
    img += petal[..., None] * 38
    img += np.random.default_rng(1).uniform(-1.2, 1.2, img.shape)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def icon_tile(size, color, glyph=None):
    s = size
    img = Image.new("RGBA", (s * 3, s * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if glyph == "start":
        q = int(s * 3 * 0.42)
        g = int(s * 3 * 0.07)
        o = int(s * 3 * 0.05)
        for dx in (0, q + g):
            for dy in (0, q + g):
                d.rounded_rectangle((o + dx, o + dy, o + dx + q, o + dy + q), s * 0.3, fill=(0, 120, 212))
    elif glyph == "folder":
        d.rounded_rectangle((s * 0.3, s * 0.75, s * 2.7, s * 2.6), s * 0.25, fill=(255, 190, 40))
        d.rounded_rectangle((s * 0.3, s * 0.55, s * 1.4, s * 1.0), s * 0.2, fill=(240, 170, 20))
    elif glyph == "edge":
        d.ellipse((s * 0.3, s * 0.3, s * 2.7, s * 2.7), fill=(20, 140, 200))
        d.ellipse((s * 0.9, s * 1.0, s * 2.7, s * 2.6), fill=(60, 200, 120))
        d.ellipse((s * 1.1, s * 1.15, s * 2.1, s * 2.0), fill=(20, 140, 200))
    elif glyph == "splitdesk":
        for i, c in enumerate([(0, 120, 212), (96, 175, 255)]):
            x0 = s * (0.25 + i * 1.3)
            d.rounded_rectangle((x0, s * 0.7, x0 + s * 1.15, s * 1.75), s * 0.18, fill=c)
            d.rectangle((x0 + s * 0.5, s * 1.75, x0 + s * 0.65, s * 2.1), fill=c)
            d.rounded_rectangle((x0 + s * 0.25, s * 2.05, x0 + s * 0.9, s * 2.25), s * 0.08, fill=c)
    else:
        d.rounded_rectangle((s * 0.35, s * 0.35, s * 2.65, s * 2.65), s * 0.55, fill=color)
    return img.resize((s, s), Image.LANCZOS)


def tray_icon(label, px):
    """The SplitDesk tray icon: one blue tile per display with its desktop number."""
    ss = 4
    s = px * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cells = len(label)
    cw = s / cells
    f = vfont(s * (0.66 if cells == 2 else 0.78), 700)
    for i, ch in enumerate(label):
        d.rounded_rectangle((i * cw + ss, ss, (i + 1) * cw - ss, s - ss), s * 0.18, fill=(0, 120, 212))
        tw = f.getlength(ch)
        d.text((i * cw + cw / 2 - tw / 2, s * 0.02), ch, font=f, fill=WHITE)
    return img.resize((px, px), Image.LANCZOS)


def taskbar(width_px=SCR_PX[0], k=K, tray_label=None, clock="9:41", date="16-12-2026"):
    h = TASKBAR_PT * k
    img = Image.new("RGBA", (width_px, h), (243, 244, 247, 246))
    d = ImageDraw.Draw(img)
    d.line((0, 0, width_px, 0), fill=(222, 224, 229, 255), width=max(1, k // 2))
    icons = [("start", None), ("search", None), ("folder", None), ("edge", None),
             (None, (0, 120, 212)), (None, (37, 170, 100)), (None, (110, 90, 220)), (None, (232, 80, 60))]
    size = int(15 * k)
    gap = int(9 * k)
    search_w = int(70 * k)
    total = sum(search_w if g == "search" else size for g, _ in icons) + gap * (len(icons) - 1)
    x = (width_px - total) // 2
    for glyph, col in icons:
        y = (h - size) // 2
        if glyph == "search":
            d.rounded_rectangle((x, y + k, x + search_w, y + size - k), size // 2, fill=(255, 255, 255), outline=(220, 222, 228), width=max(1, k // 2))
            d.ellipse((x + 5 * k, y + 4.5 * k, x + 10 * k, y + 9.5 * k), outline=(90, 90, 96), width=max(1, k // 2))
            d.text((x + 14 * k, y + 2.6 * k), "Search", font=vfont(6.5 * k, 400), fill=(110, 110, 115))
            x += search_w + gap
            continue
        img.alpha_composite(icon_tile(size, col, glyph), (x, y))
        x += size + gap
    # tray: chevron, (SplitDesk), wifi, volume, clock
    right = width_px - 8 * k
    d.text((right - 40 * k, 3.2 * k), clock, font=vfont(6.2 * k, 400), fill=INK)
    d.text((right - 48 * k, 11.5 * k), date, font=vfont(6.2 * k, 400), fill=INK)
    tx = right - 74 * k
    for i in range(2):     # wifi / volume glyphs
        cx = tx + i * 11 * k
        d.arc((cx - 3.5 * k, 8 * k, cx + 3.5 * k, 15 * k), 200, 340, fill=INK, width=max(1, k // 2))
        d.ellipse((cx - k * 0.8, 13 * k, cx + k * 0.8, 14.6 * k), fill=INK)
    tray_x = tx - 22 * k
    if tray_label:
        img.alpha_composite(tray_icon(tray_label, int(11 * k)), (int(tray_x), int(6.5 * k)))
    d.text((tray_x - 13 * k, 5.5 * k), "^", font=vfont(7 * k, 500), fill=INK2)
    return img


TRAY_POS_PT = (SCR_PT[0] - 8 - 74 - 22, 6.5)   # where the SplitDesk tray icon sits (points)


# ================================================================================ app windows
def _lines(d, x, y, w, rows, gap, h, color, rng, minw=0.35):
    for i in range(rows):
        lw = w * rng.uniform(minw, 1.0)
        d.rounded_rectangle((x, y + i * gap, x + lw, y + i * gap + h), h / 2, fill=color)


def _text(d, xy, s, px, color, weight=400):
    d.text(xy, s, font=vfont(px, weight), fill=color)


def app_content(kind, img, d, x0, y0, w, h, k, rng):
    """Draws the inside of an app window (light Windows 11 style unless the app is dark)."""
    if kind == "editor":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(30, 30, 32))
        d.rectangle((x0, y0, x0 + 16 * k, y0 + h), fill=(44, 44, 48))
        d.rectangle((x0 + 16 * k, y0, x0 + 82 * k, y0 + h), fill=(37, 37, 40))
        files = ["src", "  app.py", "  layout.py", "  monitors.py", "tests", "  test_app.py", "README.md"]
        for i, f in enumerate(files):
            _text(d, (x0 + 22 * k, y0 + (6 + i * 9) * k), f, 5.5 * k, (190, 190, 196))
        code = [("def ", (197, 134, 192)), ("switch_desktop", (220, 220, 170)), ("(display, target):", (212, 212, 212))]
        lines = [
            [("from ", (197, 134, 192)), ("splitdesk ", (78, 201, 176)), ("import ", (197, 134, 192)), ("Display", (78, 201, 176))],
            [],
            code,
            [("    current ", (156, 220, 254)), ("= display.current", (212, 212, 212))],
            [("    if ", (197, 134, 192)), ("target ", (156, 220, 254)), ("== current:", (212, 212, 212))],
            [("        return ", (197, 134, 192)), ("False", (86, 156, 214))],
            [("    display.", (212, 212, 212)), ("slide_to", (220, 220, 170)), ("(target, spring=", (212, 212, 212)), ("True", (86, 156, 214)), (")", (212, 212, 212))],
            [("    return ", (197, 134, 192)), ("True", (86, 156, 214))],
            [],
            [("# each display keeps its own desktops", (106, 153, 85))],
            [("displays ", (156, 220, 254)), ("= [", (212, 212, 212)), ("Display", (78, 201, 176)), ("(i) ", (212, 212, 212)), ("for ", (197, 134, 192)), ("i ", (156, 220, 254)), ("in ", (197, 134, 192)), ("range", (220, 220, 170)), ("(2)]", (212, 212, 212))],
        ]
        f = mono(5.6 * k)
        for i, parts in enumerate(lines):
            x = x0 + 92 * k
            yy = y0 + (8 + i * 9.5) * k
            if yy > y0 + h - 8 * k:
                break
            d.text((x0 + 84 * k, yy), str(i + 1).rjust(2), font=f, fill=(110, 110, 118))
            for s, col in parts:
                d.text((x, yy), s, font=f, fill=col)
                x += f.getlength(s)
    elif kind == "terminal":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(12, 12, 14))
        f = mono(5.6 * k)
        rows = ["PS C:\\dev\\splitdesk> git pull", "Already up to date.", "PS C:\\dev\\splitdesk> .\\build.bat",
                "Built SplitDesk.exe", "PS C:\\dev\\splitdesk> .\\SplitDesk.exe --selftest log.txt",
                "ALL TESTS PASSED", "PS C:\\dev\\splitdesk> _"]
        for i, s in enumerate(rows):
            d.text((x0 + 8 * k, y0 + (7 + i * 10) * k), s, font=f, fill=(120, 220, 140) if s.startswith("PS") else (210, 210, 214))
    elif kind == "browser":
        d.rectangle((x0, y0, x0 + w, y0 + 15 * k), fill=(239, 241, 245))
        d.rounded_rectangle((x0 + 26 * k, y0 + 3 * k, x0 + w - 30 * k, y0 + 12.5 * k), 5 * k, fill=WHITE)
        _text(d, (x0 + 32 * k, y0 + 4.2 * k), "github.com/ChandanYdv0402/SplitDesk", 5.4 * k, INK2)
        top = y0 + 15 * k
        d.rectangle((x0, top, x0 + w, top + 16 * k), fill=(36, 41, 47))
        d.ellipse((x0 + 8 * k, top + 4 * k, x0 + 16 * k, top + 12 * k), fill=WHITE)
        _text(d, (x0 + 22 * k, top + 4.3 * k), "ChandanYdv0402 / SplitDesk", 5.6 * k, WHITE, 600)
        y = top + 26 * k
        _text(d, (x0 + 14 * k, y), "SplitDesk", 13 * k, INK, 650)
        _text(d, (x0 + 14 * k, y + 18 * k), "Separate virtual desktops for every display on Windows.", 6 * k, INK2)
        cw = (w - 40 * k) / 3
        for i in range(3):
            cx = x0 + 14 * k + i * (cw + 6 * k)
            cy = y + 34 * k
            d.rounded_rectangle((cx, cy, cx + cw, y0 + h - 10 * k), 5 * k, fill=WHITE, outline=(222, 225, 230), width=max(1, k // 2))
            d.rounded_rectangle((cx + 6 * k, cy + 6 * k, cx + cw - 6 * k, cy + 26 * k), 3 * k,
                                fill=[(220, 234, 252), (226, 246, 234), (252, 232, 226)][i])
            _lines(d, cx + 6 * k, cy + 32 * k, cw - 12 * k, 3, 7 * k, 2.6 * k, (214, 217, 223), rng)
    elif kind == "notes":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(255, 244, 179))
        items = ["Ship SplitDesk 1.0", "Record the film", "Write setup guide", "Order code-signing cert", "Plan v1.1"]
        for i, s in enumerate(items):
            done = i < 3
            yy = y0 + (8 + i * 11) * k
            d.rounded_rectangle((x0 + 8 * k, yy + 1.5 * k, x0 + 13 * k, yy + 6.5 * k), 1.2 * k, outline=(140, 120, 40), width=max(1, k // 2),
                                fill=(140, 120, 40) if done else None)
            _text(d, (x0 + 17 * k, yy), s, 6 * k, (90, 76, 20))
    elif kind == "music":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(24, 20, 30))
        a = int(min(h * 0.55, w * 0.34))
        art = Image.new("RGB", (a, a))
        ad = ImageDraw.Draw(art)
        for i in range(a):
            ad.line((0, i, a, i), fill=(int(lerp(255, 120, i / a)), int(lerp(110, 70, i / a)), int(lerp(150, 230, i / a))))
        ad.ellipse((a * 0.25, a * 0.25, a * 0.75, a * 0.75), outline=(255, 255, 255), width=max(1, a // 40))
        img.paste(art, (int(x0 + 10 * k), int(y0 + 10 * k)))
        tx = x0 + 20 * k + a
        _text(d, (tx, y0 + 12 * k), "Midnight Drive", 9 * k, WHITE, 650)
        _text(d, (tx, y0 + 25 * k), "Neon Coast", 6 * k, (170, 160, 190))
        for i, s in enumerate(["Night Lights", "Coastline", "Afterglow", "Slow Motion"]):
            _text(d, (tx, y0 + (40 + i * 10) * k), "%d   %s" % (i + 1, s), 5.6 * k, (200, 195, 210) if i else (30, 215, 96))
        py = y0 + h - 14 * k
        d.rounded_rectangle((x0 + 10 * k, py, x0 + w - 10 * k, py + 2.6 * k), 1.3 * k, fill=(70, 64, 82))
        d.rounded_rectangle((x0 + 10 * k, py, x0 + w * 0.42, py + 2.6 * k), 1.3 * k, fill=(30, 215, 96))
    elif kind == "chat":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(245, 246, 248))
        d.rectangle((x0, y0, x0 + 78 * k, y0 + h), fill=(236, 238, 242))
        people = [("Design team", (110, 90, 220)), ("Priya", (232, 110, 80)), ("Aarav", (37, 170, 100)), ("Mom", (0, 120, 212)), ("Rohan", (230, 170, 30))]
        for i, (n, c) in enumerate(people):
            yy = y0 + (6 + i * 15) * k
            if i == 0:
                d.rounded_rectangle((x0 + 3 * k, yy - 2 * k, x0 + 75 * k, yy + 12 * k), 3 * k, fill=(222, 226, 233))
            d.ellipse((x0 + 7 * k, yy, x0 + 17 * k, yy + 10 * k), fill=c)
            _text(d, (x0 + 21 * k, yy + 1.5 * k), n, 5.8 * k, INK, 600 if i == 0 else 400)
        msgs = [(False, "Can we see the new overview?"), (True, "Sure - swipe up on any screen"), (False, "Wait, only one screen moved?!"),
                (True, "Yep. Every display, its own desktops"), (False, "Shipping it today")]
        bx = x0 + 86 * k
        for i, (mine, s) in enumerate(msgs):
            f = vfont(5.6 * k, 400)
            tw = f.getlength(s) + 12 * k
            yy = y0 + (8 + i * 17) * k
            if yy + 13 * k > y0 + h - 20 * k:
                break
            x = x0 + w - 8 * k - tw if mine else bx
            d.rounded_rectangle((x, yy, x + tw, yy + 12 * k), 6 * k, fill=(0, 120, 212) if mine else WHITE,
                                outline=None if mine else (226, 228, 232), width=max(1, k // 2))
            d.text((x + 6 * k, yy + 2.6 * k), s, font=f, fill=WHITE if mine else INK)
        d.rounded_rectangle((bx, y0 + h - 16 * k, x0 + w - 8 * k, y0 + h - 5 * k), 5.5 * k, fill=WHITE, outline=(222, 224, 230), width=max(1, k // 2))
        _text(d, (bx + 6 * k, y0 + h - 14 * k), "Type a message", 5.6 * k, INK3)
    elif kind == "docs":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(236, 238, 242))
        px0, px1 = x0 + 26 * k, x0 + w - 26 * k
        d.rectangle((px0, y0 + 8 * k, px1, y0 + h), fill=WHITE)
        _text(d, (px0 + 14 * k, y0 + 18 * k), "Q3 Product Proposal", 10 * k, (31, 56, 120), 650)
        _text(d, (px0 + 14 * k, y0 + 34 * k), "Multi-monitor workflows", 6.5 * k, INK, 600)
        _lines(d, px0 + 14 * k, y0 + 47 * k, px1 - px0 - 28 * k, int((h - 60 * k) / (7 * k)), 7 * k, 2.4 * k, (200, 204, 212), rng, 0.6)
    elif kind == "photos":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(250, 250, 252))
        n = 4
        tw = (w - (n + 1) * 5 * k) / n
        th = tw * 0.72
        for r in range(4):
            for c in range(n):
                cx = x0 + 5 * k + c * (tw + 5 * k)
                cy = y0 + 5 * k + r * (th + 5 * k)
                if cy + th > y0 + h - 3 * k:
                    continue
                hue = rng.uniform(0, 1)
                sky = tuple(int(150 + 90 * math.sin(hue * 6.28 + q * 2.0)) for q in range(3))
                tile = Image.new("RGB", (int(tw), int(th)), sky)
                td = ImageDraw.Draw(tile)
                hill = tuple(int(c2 * 0.55) for c2 in sky[::-1])
                td.polygon([(0, th), (0, th * 0.62), (tw * 0.35, th * 0.45), (tw * 0.7, th * 0.66), (tw, th * 0.5), (tw, th)], fill=hill)
                td.ellipse((tw * 0.68, th * 0.12, tw * 0.84, th * 0.34), fill=(255, 244, 214))
                img.paste(tile, (int(cx), int(cy)))
    elif kind == "design":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(44, 44, 48))
        d.rectangle((x0, y0, x0 + 60 * k, y0 + h), fill=(34, 34, 38))
        d.rectangle((x0 + w - 70 * k, y0, x0 + w, y0 + h), fill=(34, 34, 38))
        for i, s in enumerate(["Frame 1", "  Hero", "  Cards", "  Button", "Frame 2"]):
            _text(d, (x0 + 6 * k, y0 + (6 + i * 9) * k), s, 5.4 * k, (200, 200, 206))
        for i, s in enumerate(["Fill", "#0067C0", "Radius 12", "Shadow 24"]):
            _text(d, (x0 + w - 64 * k, y0 + (6 + i * 9) * k), s, 5.4 * k, (200, 200, 206))
        cx0, cx1 = x0 + 70 * k, x0 + w - 80 * k
        d.rectangle((cx0, y0 + 10 * k, cx1, y0 + h - 10 * k), fill=(252, 252, 253))
        mx, my = (cx0 + cx1) / 2, y0 + h / 2
        d.ellipse((mx - 40 * k, my - 34 * k, mx + 14 * k, my + 20 * k), fill=(255, 122, 92))
        d.rounded_rectangle((mx - 8 * k, my - 20 * k, mx + 54 * k, my + 34 * k), 8 * k, fill=(0, 103, 192))
        d.polygon([(mx - 46 * k, my + 40 * k), (mx - 12 * k, my - 6 * k), (mx + 22 * k, my + 40 * k)], fill=(255, 200, 60))
    elif kind == "mail":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=WHITE)
        d.rectangle((x0, y0, x0 + 64 * k, y0 + h), fill=(243, 246, 251))
        for i, s in enumerate(["Inbox", "Drafts", "Sent", "Archive"]):
            _text(d, (x0 + 8 * k, y0 + (8 + i * 11) * k), s, 5.8 * k, INK if i else ACCENT, 600 if i == 0 else 400)
        lx = x0 + 68 * k
        rows = [("GitHub", "[SplitDesk] 3 new stars"), ("Priya Sharma", "Re: overview animation"), ("Certum", "Your order"),
                ("Aarav", "Lunch Friday?"), ("Design team", "Final logo files"), ("Rohan", "Two screens tip")]
        for i, (who, subj) in enumerate(rows):
            yy = y0 + (4 + i * 19) * k
            if yy + 17 * k > y0 + h:
                break
            if i == 0:
                d.rectangle((lx, yy, lx + 110 * k, yy + 18 * k), fill=(229, 239, 252))
            _text(d, (lx + 6 * k, yy + 2 * k), who, 5.8 * k, INK, 600)
            _text(d, (lx + 6 * k, yy + 10 * k), subj, 5.2 * k, INK2)
        rx = lx + 118 * k
        _text(d, (rx, y0 + 8 * k), "[SplitDesk] 3 new stars", 8 * k, INK, 650)
        _lines(d, rx, y0 + 26 * k, x0 + w - rx - 10 * k, int((h - 36 * k) / (7 * k)), 7 * k, 2.4 * k, (205, 208, 215), rng, 0.6)
    elif kind == "calendar":
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=WHITE)
        days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
        cw = (w - 20 * k) / 5
        for i, s in enumerate(days):
            _text(d, (x0 + 12 * k + i * cw, y0 + 4 * k), s, 5.6 * k, INK2, 600)
            d.line((x0 + 10 * k + i * cw, y0 + 14 * k, x0 + 10 * k + i * cw, y0 + h), fill=(236, 238, 242), width=max(1, k // 2))
        events = [(0, 0.1, 0.25, "Standup", (0, 120, 212)), (1, 0.3, 0.5, "Design review", (110, 90, 220)), (2, 0.15, 0.35, "1:1 Priya", (232, 110, 80)),
                  (3, 0.55, 0.8, "Launch", (37, 170, 100)), (4, 0.2, 0.4, "Film edit", (230, 170, 30)), (0, 0.6, 0.75, "Gym", (232, 80, 60))]
        for day, a, b, s, c in events:
            ex = x0 + 11 * k + day * cw
            ey0, ey1 = y0 + 16 * k + a * (h - 20 * k), y0 + 16 * k + b * (h - 20 * k)
            d.rounded_rectangle((ex, ey0, ex + cw - 3 * k, ey1), 2.5 * k, fill=tuple(int(v * 0.25 + 255 * 0.75) for v in c))
            d.rectangle((ex, ey0, ex + 1.3 * k, ey1), fill=c)
            _text(d, (ex + 4 * k, ey0 + 2 * k), s, 5 * k, INK, 600)


DARK = {"editor", "terminal", "music", "design"}
APP_COLOR = {"editor": (0, 122, 204), "terminal": (60, 60, 70), "browser": (20, 140, 200), "notes": (240, 190, 40),
             "music": (30, 215, 96), "chat": (37, 170, 100), "docs": (40, 100, 220), "photos": (110, 90, 220),
             "design": (255, 122, 92), "mail": (0, 120, 212), "calendar": (37, 170, 100)}
_WIN_CACHE = {}
SHADOW_PT = 10


def app_window(kind, w_pt, h_pt, title, seed=0, k=K):
    key = (kind, w_pt, h_pt, title, seed, k)
    if key in _WIN_CACHE:
        return _WIN_CACHE[key]
    w, h = int(w_pt * k), int(h_pt * k)
    dark = kind in DARK
    img = Image.new("RGB", (w, h), (32, 32, 34) if dark else (250, 250, 251))
    d = ImageDraw.Draw(img)
    tb = 13 * k
    d.rectangle((0, 0, w, tb), fill=(40, 40, 43) if dark else (243, 244, 247))
    d.rounded_rectangle((5 * k, 3.6 * k, 10.6 * k, 9.2 * k), 1.6 * k, fill=APP_COLOR[kind])
    d.text((14 * k, 2.6 * k), title, font=vfont(5.6 * k, 400), fill=(225, 225, 230) if dark else INK)
    fg = (210, 210, 214) if dark else (60, 60, 66)
    for i in range(3):
        gx = w - (3 - i) * 16 * k + 6 * k
        gy = 6.5 * k
        lw = max(1, k // 2)
        if i == 0:
            d.line((gx, gy, gx + 5 * k, gy), fill=fg, width=lw)
        elif i == 1:
            d.rounded_rectangle((gx, gy - 2.5 * k, gx + 5 * k, gy + 2.5 * k), 0.8 * k, outline=fg, width=lw)
        else:
            d.line((gx, gy - 2.5 * k, gx + 5 * k, gy + 2.5 * k), fill=fg, width=lw)
            d.line((gx, gy + 2.5 * k, gx + 5 * k, gy - 2.5 * k), fill=fg, width=lw)
    app_content(kind, img, d, 0, tb, w, h - tb, k, np.random.default_rng(seed))
    win = img.convert("RGBA")
    win.putalpha(rounded((w, h), 4 * k, (255, 255, 255, 255)).getchannel("A"))
    # 1 px hairline border (Windows 11)
    border = rounded((w, h), 4 * k, (0, 0, 0, 0), outline=(0, 0, 0, 40 if not dark else 90), width=max(1, k // 2))
    win.alpha_composite(border)
    sh, pad = soft_shadow((w, h), 4 * k, SHADOW_PT * k * 0.55, 62)
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, int(2.5 * k)))
    out.alpha_composite(win, (pad, pad))
    _WIN_CACHE[key] = (out, pad)
    return out, pad


# ================================================================================ desktops
WALL = {"L": wallpaper("blue"), "R": wallpaper("rose")}
TASKBAR = {}


def get_taskbar(label=None):
    if label not in TASKBAR:
        TASKBAR[label] = taskbar(tray_label=label)
    return TASKBAR[label]


DESKTOPS = {   # display -> desktop -> [(kind, (x, y, w, h) in points, title)]
    "L": {
        0: [("editor", (30, 24, 470, 320), "app.py - SplitDesk - Visual Studio Code"), ("terminal", (420, 210, 340, 190), "Terminal")],
        1: [("browser", (52, 22, 560, 360), "SplitDesk - Microsoft Edge"), ("notes", (580, 140, 190, 200), "Sticky Notes")],
        2: [("music", (70, 40, 430, 290), "Spotify"), ("calendar", (430, 110, 330, 270), "Calendar")],
        3: [],
    },
    "R": {
        0: [("chat", (40, 28, 400, 340), "Messages"), ("docs", (400, 20, 370, 370), "Proposal.docx - Word")],
        1: [("photos", (40, 30, 470, 330), "Photos"), ("design", (380, 92, 390, 290), "Figma")],
        2: [("mail", (60, 28, 520, 345), "Outlook"), ("calendar", (480, 110, 290, 260), "Calendar")],
        3: [],
    },
}
_DESK_CACHE = {}


def window_image(display, desktop, i):
    kind, (x, y, w, h), title = DESKTOPS[display][desktop][i]
    return app_window(kind, w, h, title, seed=hash((display, desktop, i)) % 997)


def desktop_image(display, desktop, tray=None):
    key = (display, desktop, tuple(DESKTOPS[display][desktop]), tray)
    if key in _DESK_CACHE:
        return _DESK_CACHE[key]
    img = WALL[display].convert("RGBA")
    for i, (kind, (x, y, w, h), title) in enumerate(DESKTOPS[display][desktop]):
        win, pad = window_image(display, desktop, i)
        img.alpha_composite(win, (int(x * K - pad), int(y * K - pad)))
    img.alpha_composite(get_taskbar(tray), (0, SCR_PX[1] - TASKBAR_PT * K))
    _DESK_CACHE[key] = img.convert("RGB")
    return _DESK_CACHE[key]


def slide_image(display, a, b, p, direction, tray=None):
    gap = 8 * K
    shift = int(round(p * (SCR_PX[0] + gap)))
    out = Image.new("RGB", SCR_PX, (0, 0, 0))
    ia, ib = desktop_image(display, a, tray), desktop_image(display, b, tray)
    if direction > 0:
        out.paste(ia, (-shift, 0))
        out.paste(ib, (SCR_PX[0] + gap - shift, 0))
    else:
        out.paste(ia, (shift, 0))
        out.paste(ib, (-(SCR_PX[0] + gap) + shift, 0))
    return out


# ---- overview (matches the app: blurred, dimmed wallpaper, desktop strip, window grid)
BLUR = {k2: v.filter(ImageFilter.GaussianBlur(26 * K)).point(lambda c: int(c * 0.56)) for k2, v in WALL.items()}
TILE_H = int(SCR_PT[1] * 0.12) + 6
TILE_W = int(TILE_H * SCR_PT[0] / (SCR_PT[1] - TASKBAR_PT))
TILE_GAP = 12
TILE_TOP = 14
STRIP_BOTTOM = TILE_TOP + TILE_H + 28


def tile_rect(slot, n=4):
    plus = int(TILE_H * 0.55)
    total = n * TILE_W + (n - 1) * TILE_GAP + TILE_GAP + plus
    return ((SCR_PT[0] - total) / 2 + slot * (TILE_W + TILE_GAP), TILE_TOP, TILE_W, TILE_H)


def grid_rects(windows):
    area = (24, STRIP_BOTTOM + 6, SCR_PT[0] - 48, SCR_PT[1] - STRIP_BOTTOM - 26)
    n = len(windows)
    if n == 0:
        return []
    sizes = [(w, h) for _, (x, y, w, h), _ in windows]
    aw, ah = sum(s[0] for s in sizes) / n, sum(s[1] for s in sizes) / n
    best, cols_best = 0, 1
    for cols in range(1, n + 1):
        rows = -(-n // cols)
        sc = min((area[2] / cols - 24) / aw, (area[3] / rows - 40) / ah)
        if sc > best:
            best, cols_best = sc, cols
    rows = -(-n // cols_best)
    cw, ch = area[2] / cols_best, area[3] / rows
    out = []
    for i, (w, h) in enumerate(sizes):
        r, c = divmod(i, cols_best)
        in_row = min(cols_best, n - r * cols_best)
        off = (area[2] - in_row * cw) / 2
        iw, ih = cw - 24, ch - 40
        s = min(1.0, iw / w, ih / h)
        out.append((area[0] + off + c * cw + 12 + (iw - w * s) / 2, area[1] + r * ch + 12 + (ih - h * s) / 2, w * s, h * s))
    return out


_TILE_CACHE = {}


def tile_image(display, desktop):
    key = (display, desktop, tuple(DESKTOPS[display][desktop]))
    if key not in _TILE_CACHE:
        src = desktop_image(display, desktop).crop((0, 0, SCR_PX[0], SCR_PX[1] - TASKBAR_PT * K))
        t = src.resize((TILE_W * K, TILE_H * K), Image.LANCZOS).convert("RGBA")
        t.putalpha(rounded((TILE_W * K, TILE_H * K), 5 * K, (255, 255, 255, 255)).getchannel("A"))
        _TILE_CACHE[key] = t
    return _TILE_CACHE[key]


def overview_image(display, current, t, order=(0, 1, 2, 3), tile_pos=None, highlight=None, lifted=None,
                   hidden=None, dragged=None, tray=None):
    base = WALL[display].convert("RGBA")
    base.alpha_composite(get_taskbar(tray), (0, SCR_PX[1] - TASKBAR_PT * K))
    layer = BLUR[display].convert("RGBA")
    d = ImageDraw.Draw(layer)
    items = []
    for slot, desk in enumerate(order):
        r = tile_pos[desk] if tile_pos and desk in tile_pos else tile_rect(slot)
        items.append((desk == lifted, slot, desk, r))
    items.sort(key=lambda e: e[0])
    lf = vfont(6 * K, 400)
    for is_lifted, slot, desk, (x, y, w, h) in items:
        px, py = int(x * K), int((y - (4 if is_lifted else 0)) * K)
        if is_lifted:
            sh, pad = soft_shadow((TILE_W * K, TILE_H * K), 5 * K, 5 * K, 120)
            layer.alpha_composite(sh, (px - pad, py - pad + 4 * K))
        layer.alpha_composite(tile_image(display, desk), (px, py))
        col = None
        if desk == highlight or is_lifted:
            col, wd = (0, 120, 212), 3
        elif desk == current:
            col, wd = (245, 245, 248), 2
        if col:
            d.rounded_rectangle((px - 2 * K, py - 2 * K, px + (TILE_W + 2) * K, py + (TILE_H + 2) * K), 6 * K, outline=col, width=wd * K // 2 + 1)
        label = "Desktop %d" % (slot + 1)
        tw = d.textlength(label, font=lf)
        d.text((px + TILE_W * K / 2 - tw / 2, py + (TILE_H + 3) * K), label, font=lf, fill=(245, 245, 248) if desk == current else (205, 205, 212))
    plus = int(TILE_H * 0.55)
    px, py, _, _ = tile_rect(4)
    py = TILE_TOP + (TILE_H - plus) / 2
    d.ellipse((px * K, py * K, (px + plus) * K, (py + plus) * K), fill=(120, 124, 138))
    cx, cy, arm = (px + plus / 2) * K, (py + plus / 2) * K, plus * 0.22 * K
    d.line((cx - arm, cy, cx + arm, cy), fill=WHITE, width=K)
    d.line((cx, cy - arm, cx, cy + arm), fill=WHITE, width=K)
    canvas = Image.blend(base, layer, clamp(t))
    wins = DESKTOPS[display][current]
    grid = grid_rects(wins)
    dd = ImageDraw.Draw(canvas)
    tf = vfont(6 * K, 400)
    for i, (kind, (x, y, w, h), title) in enumerate(wins):
        if i == hidden:
            continue
        r = tuple(lerp(a, b, t) for a, b in zip((x, y, w, h), grid[i]))
        _paste_window(canvas, display, current, i, r)
        if t > 0.85:
            a = int(255 * (t - 0.85) / 0.15)
            gx, gy, gw, gh = grid[i]
            tw = dd.textlength(title.split(" - ")[0], font=tf)
            dd.text(((gx + gw / 2) * K - tw / 2, (gy + gh + 4) * K), title.split(" - ")[0], font=tf, fill=(240, 240, 244, a))
    if dragged is not None:
        _paste_window(canvas, display, current, dragged[0], dragged[1])
    return canvas.convert("RGB")


def _paste_window(canvas, display, desktop, i, rect):
    kind, (x, y, w, h), title = DESKTOPS[display][desktop][i]
    win, pad = window_image(display, desktop, i)
    rx, ry, rw, rh = rect
    s = rw / w
    if s <= 0.02:
        return
    img = win.resize((max(1, int(win.width * s)), max(1, int(win.height * s))), Image.BILINEAR)
    canvas.alpha_composite(img, (int(round(rx * K - pad * s)), int(round(ry * K - pad * s))))


# ================================================================================ cursor + click
def make_cursor(px=22):
    ss = 4
    pts = [(0, 0), (0, 17), (4.2, 13.2), (7.4, 20), (10.2, 18.8), (7.1, 12.3), (12.6, 12.3)]
    s = px / 20
    img = Image.new("RGBA", (int(px * 1.3 * ss), int(px * 1.5 * ss)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    poly = [((2 + x * s) * ss, (2 + y * s) * ss) for x, y in pts]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + ss, y + 2 * ss) for x, y in poly], fill=(0, 0, 0, 80))
    sh = sh.filter(ImageFilter.GaussianBlur(ss * 1.2))
    d.polygon(poly, fill=(255, 255, 255), outline=(10, 10, 12), width=int(ss * 1.1))
    sh.alpha_composite(img)
    return sh.resize((img.width // ss, img.height // ss), Image.LANCZOS)


CURSOR = make_cursor(36)


def draw_cursor(img, pos, click=None):
    """Cursor into a screen image (pixel coords). click: 0..1 progress of a click ripple."""
    if pos is None:
        return img
    img = img.convert("RGBA")
    if click is not None and 0 <= click <= 1:
        r = (8 + 26 * ease_out(click)) * K / 2
        a = int(150 * (1 - click))
        ring = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse((pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r), fill=(0, 103, 192, a // 3), outline=(0, 103, 192, a), width=K)
        img.alpha_composite(ring)
    img.alpha_composite(CURSOR, (int(pos[0] - 3), int(pos[1] - 3)))
    return img.convert("RGB")


# ================================================================================ devices (flat illustrations)
def draw_monitor(frame, x, y, w, h, screen, alpha=1.0, stand=True):
    """Screen area at (x, y, w, h) in frame pixels; draws bezel, stand, floor shadow."""
    bez = max(6, w * 0.012)
    ox, oy, ow, oh = x - bez, y - bez, w + 2 * bez, h + 2 * bez
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    if stand:
        neck_w, neck_h = w * 0.075, h * 0.30
        base_w, base_h = w * 0.30, max(8, h * 0.028)
        nx, ny = x + w / 2 - neck_w / 2, oy + oh - 4
        floor = ny + neck_h + base_h
        sh, pad = soft_shadow((base_w * 1.5, base_h * 1.4), base_h, base_h * 1.6, 60)
        layer.alpha_composite(sh, (int(x + w / 2 - base_w * 0.75 - pad), int(floor - base_h * 0.6 - pad)))
        neck = Image.new("RGBA", (int(neck_w), int(neck_h)), (0, 0, 0, 0))
        g = np.linspace(0, 1, int(neck_w))[None, :, None]
        col = (np.array([206, 209, 215]) * (1 - g) + np.array([168, 172, 180]) * g)
        neck = Image.fromarray(np.repeat(col, int(neck_h), axis=0).astype(np.uint8), "RGB").convert("RGBA")
        layer.alpha_composite(neck, (int(nx), int(ny)))
        layer.alpha_composite(rounded((base_w, base_h), base_h / 2, (214, 217, 222, 255)), (int(x + w / 2 - base_w / 2), int(floor - base_h)))
    sh, pad = soft_shadow((ow, oh), bez * 1.6, max(10, w * 0.02), 55)
    layer.alpha_composite(sh, (int(ox - pad), int(oy - pad + w * 0.012)))
    layer.alpha_composite(rounded((ow, oh), bez * 1.6, (20, 20, 22, 255), outline=(70, 72, 78, 255), width=1), (int(ox), int(oy)))
    scr = screen.resize((int(round(w)), int(round(h))), Image.LANCZOS).convert("RGBA")
    scr.putalpha(rounded((int(round(w)), int(round(h))), max(2, bez * 0.6), (255, 255, 255, 255)).getchannel("A"))
    layer.alpha_composite(scr, (int(round(x)), int(round(y))))
    if alpha < 0.999:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer)


def draw_laptop(frame, x, y, w, h, screen, alpha=1.0):
    bez = max(6, w * 0.022)
    ox, oy, ow, oh = x - bez, y - bez * 1.1, w + 2 * bez, h + bez * 2.6
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    base_w, base_h = ow * 1.16, max(8, h * 0.05)
    bx, by = x + w / 2 - base_w / 2, oy + oh - 1
    sh, pad = soft_shadow((base_w * 0.96, base_h), base_h / 2, base_h * 1.4, 70)
    layer.alpha_composite(sh, (int(bx + base_w * 0.02 - pad), int(by + base_h * 0.4 - pad)))
    sh2, pad2 = soft_shadow((ow, oh), bez * 1.2, max(10, w * 0.02), 45)
    layer.alpha_composite(sh2, (int(ox - pad2), int(oy - pad2 + w * 0.01)))
    layer.alpha_composite(rounded((ow, oh), bez * 1.3, (22, 22, 24, 255), outline=(70, 72, 78, 255), width=1), (int(ox), int(oy)))
    # base: aluminium bar with a thumb notch
    base = Image.new("RGBA", (int(base_w), int(base_h)), (0, 0, 0, 0))
    g = np.linspace(0, 1, int(base_h))[:, None, None]
    col = np.array([222, 224, 229]) * (1 - g) + np.array([176, 180, 188]) * g
    bar = Image.fromarray(np.repeat(col, int(base_w), axis=1).astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", bar.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, bar.width - 1, bar.height * 2), bar.height * 0.9, fill=255)
    bar.putalpha(mask)
    ImageDraw.Draw(bar).rounded_rectangle((bar.width * 0.43, 0, bar.width * 0.57, bar.height * 0.32), bar.height * 0.2, fill=(160, 164, 172, 255))
    layer.alpha_composite(bar, (int(bx), int(by)))
    scr = screen.resize((int(round(w)), int(round(h))), Image.LANCZOS).convert("RGBA")
    scr.putalpha(rounded((int(round(w)), int(round(h))), max(2, bez * 0.3), (255, 255, 255, 255)).getchannel("A"))
    layer.alpha_composite(scr, (int(round(x)), int(round(y))))
    if alpha < 0.999:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer)


def page_dots(frame, cx, y, count, current, alpha=1.0, label=None):
    if alpha <= 0:
        return
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    gap = 24
    x0 = cx - (count - 1) * gap / 2
    for i in range(count):
        # current dot stretches into a pill (animated by fractional 'current')
        w = 8 + 16 * max(0.0, 1 - abs(i - current))
        x = x0 + i * gap
        col = (40, 40, 44, a) if abs(i - current) < 0.5 else (178, 180, 188, a)
        d.rounded_rectangle((x - w / 2, y - 4, x + w / 2, y + 4), 4, fill=col)
    frame.alpha_composite(layer)
    if label:
        put(frame, text_img(label, 22, 500, INK2), cx, y + 30, alpha)


def gesture_chip(frame, cx, cy, direction, g, alpha=1.0, label=None, scale=1.0):
    """A small trackpad with three fingertips performing a swipe (g = 0..1)."""
    if alpha <= 0:
        return
    w, h = 150 * scale, 96 * scale
    chip = rounded((w, h), 18 * scale, (255, 255, 255, 235), outline=(214, 217, 223, 255), width=1)
    sh, pad = soft_shadow((w, h), 18 * scale, 14 * scale, 40)
    frame.alpha_composite(_alpha(sh, alpha), (int(cx - w / 2 - pad), int(cy - h / 2 - pad + 6 * scale)))
    d = ImageDraw.Draw(chip)
    pw, ph = w * 0.62, h * 0.56
    d.rounded_rectangle((w / 2 - pw / 2, h * 0.16, w / 2 + pw / 2, h * 0.16 + ph), 8 * scale, fill=(240, 241, 244), outline=(222, 224, 229))
    if direction:
        e = smoother(g)
        fade = smooth(g / 0.15) * (1 - smooth((g - 0.85) / 0.15))
        dx = {"left": -1, "right": 1}.get(direction, 0)
        dy = {"up": -1, "down": 1}.get(direction, 0)
        tx, ty = pw * 0.30, ph * 0.30
        for k2 in range(3):
            ox = (k2 - 1) * 17 * scale            # three fingers side by side
            oy = (-3 if k2 == 1 else 0) * scale   # middle finger slightly higher
            px = w / 2 + ox - dx * tx / 2 + dx * tx * e
            py = h * 0.16 + ph / 2 + oy - dy * ty / 2 + dy * ty * e
            r = 6 * scale
            d.ellipse((px - r * 1.8, py - r * 1.8, px + r * 1.8, py + r * 1.8), fill=(0, 103, 192, int(40 * fade)))
            d.ellipse((px - r, py - r, px + r, py + r), fill=(0, 103, 192, int(255 * fade)))
    frame.alpha_composite(_alpha(chip, alpha), (int(cx - w / 2), int(cy - h / 2)))
    if label:
        put(frame, text_img(label, int(20 * scale), 500, INK2), cx, cy + h / 2 - 16 * scale, alpha)


def _alpha(img, a):
    if a >= 0.999:
        return img
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return img


def keycap_row(frame, cx, cy, keys, alpha=1.0, pressed=0.0, scale=1.0):
    if alpha <= 0:
        return
    widths = [max(64, 26 + len(k2) * 15) * scale for k2 in keys]
    gap = 14 * scale
    plus_w = 26 * scale
    total = sum(widths) + (len(keys) - 1) * (gap * 2 + plus_w)
    x = cx - total / 2
    for i, (k2, w) in enumerate(zip(keys, widths)):
        dy = 3 * pressed * scale
        sh, pad = soft_shadow((w, 58 * scale), 12 * scale, 6 * scale, 50)
        frame.alpha_composite(_alpha(sh, alpha), (int(x - pad), int(cy - 29 * scale - pad + 5 * scale)))
        cap = rounded((w, 58 * scale), 12 * scale, (255, 255, 255, 255) if pressed < 0.5 else (236, 240, 247, 255), outline=(208, 211, 218, 255), width=1)
        frame.alpha_composite(_alpha(cap, alpha), (int(x), int(cy - 29 * scale + dy)))
        put(frame, text_img(k2, int(26 * scale), 600, INK), x + w / 2, cy + dy, alpha)
        x += w
        if i < len(keys) - 1:
            put(frame, text_img("+", int(26 * scale), 400, INK3), x + gap + plus_w / 2, cy, alpha)
            x += gap * 2 + plus_w


def logo(size):
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (col, back) in enumerate([((0, 103, 192), (0, 103, 192, 90)), ((76, 160, 245), (76, 160, 245, 90))]):
        x0 = int(s * (0.05 + i * 0.47))
        w = int(s * 0.42)
        d.rounded_rectangle((x0 + int(w * 0.16), int(s * 0.16), x0 + w + int(w * 0.16), int(s * 0.48)), int(s * 0.05), fill=back)
        d.rounded_rectangle((x0, int(s * 0.24), x0 + w, int(s * 0.64)), int(s * 0.06), fill=col)
        cx = x0 + w // 2
        d.rectangle((cx - int(s * 0.03), int(s * 0.64), cx + int(s * 0.03), int(s * 0.76)), fill=col)
        d.rounded_rectangle((cx - int(s * 0.12), int(s * 0.75), cx + int(s * 0.12), int(s * 0.81)), int(s * 0.02), fill=col)
    return img.resize((size, size), Image.LANCZOS)


def blur_frames(fn, t, samples, shutter=0.36 / FPS):
    acc = None
    for k2 in range(samples):
        tk = t + (k2 / (samples - 1) - 0.5) * shutter * 2
        a = np.asarray(fn(tk), np.float32)
        acc = a if acc is None else acc + a
    return Image.fromarray((acc / samples).astype(np.uint8), "RGB")


# ================================================================================ audio
def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    return lfilter([1 - a], [1, -a], x)


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def reverb(x, seconds, seed, tone=6000):
    n = int(seconds * SR)
    ir = np.random.default_rng(seed).standard_normal(n).astype(np.float32) * np.exp(-np.arange(n) / (SR * seconds / 6.5)).astype(np.float32)
    ir = lowpass(ir, tone).astype(np.float32)
    ir /= np.sqrt(np.sum(ir ** 2))
    return fftconvolve(x, ir)[: len(x)].astype(np.float32)


def place(buf, t0, sig, gain=1.0, pan=0.0):
    s0 = int(t0 * SR)
    if s0 >= len(buf) or s0 + len(sig) <= 0:
        return
    if s0 < 0:
        sig, s0 = sig[-s0:], 0
    s1 = min(len(buf), s0 + len(sig))
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[s0:s1, 0] += sig[: s1 - s0] * gain * l
    buf[s0:s1, 1] += sig[: s1 - s0] * gain * r


def tone_epiano(m, length, vel):
    t = np.arange(int(length * SR)) / SR
    f = hz(m)
    idx = 2.0 * np.exp(-t * 3.2) + 0.2
    s = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) + 0.15 * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 30)
    return (s * (1 - np.exp(-t * 400)) * np.exp(-t * 1.2) * vel).astype(np.float32)


def tone_pluck(m, length, vel):
    t = np.arange(int(length * SR)) / SR
    f = hz(m)
    mod = np.sin(2 * np.pi * f * 2.0 * t) * 1.6 * np.exp(-t * 10)
    s = np.sin(2 * np.pi * f * t + mod) + 0.25 * np.sin(4 * np.pi * f * t) * np.exp(-t * 14)
    return (s * (1 - np.exp(-t * 600)) * np.exp(-t * 4.5) * vel).astype(np.float32)


def kick(length=0.32):
    t = np.arange(int(length * SR)) / SR
    f = 46 + 95 * np.exp(-t * 36)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10) + 0.18 * np.exp(-t * 700)).astype(np.float32)


def clap(seed):
    t = np.arange(int(0.22 * SR)) / SR
    noise = np.random.default_rng(seed).standard_normal(len(t)).astype(np.float32)
    env = sum(np.where(t >= o, np.exp(-(t - o) * (60 if i < 2 else 16)), 0) for i, o in enumerate((0, 0.008, 0.016)))
    return highpass(noise * env, 1200).astype(np.float32)


def hat(seed, length=0.045, decay=85):
    t = np.arange(int(length * SR)) / SR
    return (highpass(np.random.default_rng(seed).standard_normal(len(t)).astype(np.float32), 8000) * np.exp(-t * decay)).astype(np.float32)


def swish(seed, length, rise=True):
    t = np.arange(int(length * SR)) / SR
    noise = np.random.default_rng(seed).standard_normal(len(t)).astype(np.float32)
    prog = t / length
    out = np.zeros_like(noise)
    acc = 0.0
    cut = 0.012 + 0.2 * (np.sin(np.pi * prog) if rise else 1 - prog)
    for i in range(len(noise)):
        acc += cut[i] * (noise[i] - acc)
        out[i] = acc
    return (out * np.sin(np.pi * np.clip(prog, 0, 1)) ** 1.5).astype(np.float32)


def click(freq=2600):
    t = np.arange(int(0.07 * SR)) / SR
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 110) + 0.5 * np.sin(2 * np.pi * freq / 2 * t) * np.exp(-t * 70)).astype(np.float32)


def master(mix, target_rms_db=-15.5, ceiling_db=-3.2):
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)
    rms = np.sqrt(np.mean(mix ** 2))
    mix = mix * (10 ** (target_rms_db / 20) / rms)
    ceiling = 10 ** (ceiling_db / 20)
    peak = np.max(np.abs(mix), axis=1)
    gain = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    width = int(0.02 * SR)
    gain = uniform_filter1d(minimum_filter1d(gain, width), width)
    return np.clip(mix * gain[:, None], -ceiling, ceiling).astype(np.float32)


# ================================================================================ encoding
def encode(render, duration, audio, outputs):
    """outputs: [(path, (w, h), crf, audio_bitrate)]. Renders each frame once."""
    import av
    from fractions import Fraction
    outs = []
    for path, size, crf, br in outputs:
        c = av.open(str(path), mode="w", options={"movflags": "+faststart"})
        vs = c.add_stream("libx264", rate=FPS)
        vs.width, vs.height, vs.pix_fmt = size[0], size[1], "yuv420p"
        vs.options = {"crf": str(crf), "preset": "slow", "profile:v": "high", "tune": "film"}
        a = c.add_stream("aac", rate=SR)
        a.layout = "stereo"
        a.bit_rate = br
        outs.append((c, vs, a, size))
    frames = int(round(duration * FPS))
    per = SR // FPS
    pts = 0
    for i in range(frames):
        img = render(i / FPS)
        chunk = audio[i * per:(i + 1) * per]
        for c, vs, a, size in outs:
            fi = img if size == img.size else img.resize(size, Image.LANCZOS)
            for p in vs.encode(av.VideoFrame.from_image(fi)):
                c.mux(p)
            if len(chunk):
                af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk.T), format="fltp", layout="stereo")
                af.sample_rate, af.pts, af.time_base = SR, pts, Fraction(1, SR)
                for p in a.encode(af):
                    c.mux(p)
        pts += len(chunk)
        if i % 300 == 0:
            print("frame %d / %d" % (i, frames), flush=True)
    for c, vs, a, size in outs:
        for p in vs.encode():
            c.mux(p)
        for p in a.encode():
            c.mux(p)
        c.close()


# ================================================================================ modern motion helpers
def spring_out(t, overshoot=1.0):
    """Fast spring with a small overshoot (for pops)."""
    t = clamp(t)
    if t >= 1:
        return 1.0
    return 1 - math.exp(-7.5 * t) * math.cos(7.5 * t * (0.55 + 0.25 * overshoot))


def ease_in(t, p=3):
    return clamp(t) ** p


def kinetic(frame, text, px, cx, cy, t_in, t_out=None, weight=650, color=INK, stagger=0.055, dur=0.5,
            anchor="center", highlight=None, highlight_color=ACCENT):
    """Words rise into place from behind an invisible baseline (mask reveal), one after another;
    on exit they continue upwards and disappear. Returns the line width."""
    words = text.split(" ")
    imgs = [text_img(w, px, weight, highlight_color if highlight and w.strip(".,!?") in highlight else color) for w in words]
    space = px * 0.26
    total = sum(i.width for i in imgs) + space * (len(imgs) - 1)
    x = cx - total / 2 if anchor == "center" else cx
    for i, img in enumerate(imgs):
        w, h = img.size
        top = int(round(cy - h / 2))
        li = t_in - i * stagger
        if li <= 0:
            x += w + space
            continue
        p = spring(li / dur)
        dy = int(round((1 - p) * h))
        crop = None
        if dy < h:
            crop = img.crop((0, 0, w, h - dy))
            ypos = top + dy
        if t_out is not None and t_out > 0:
            lo = t_out - i * stagger * 0.6
            if lo > 0:
                q = ease_in(lo / 0.32, 2)
                cut = int(round(q * h))
                if cut >= h:
                    crop = None
                elif crop is not None:
                    crop = img.crop((0, cut, w, h))
                    ypos = top
        if crop is not None and crop.height > 0:
            frame.alpha_composite(crop, (int(round(x)), ypos))
        x += w + space
    return total


def letters(frame, text, px, cx, cy, t_in, weight=700, color=INK, stagger=0.035, dur=0.55):
    """Letter-by-letter mask reveal (for the wordmark)."""
    f = vfont(px, weight)
    tracking = -0.025 * px
    widths = [f.getlength(c) + tracking for c in text]
    total = sum(widths)
    x = cx - total / 2
    for i, c in enumerate(text):
        img = text_img(c, px, weight, color, tracking=0)
        li = t_in - i * stagger
        if li > 0:
            p = spring(li / dur)
            dy = int(round((1 - p) * img.height))
            if dy < img.height:
                frame.alpha_composite(img.crop((0, 0, img.width, img.height - dy)), (int(round(x + widths[i] / 2 - img.width / 2)), int(round(cy - img.height / 2 + dy))))
        x += widths[i]


def push(a, b, u, direction=(-1, 0), blur_samples=6):
    """Motion-blurred push transition from frame a to frame b (u = 0..1)."""
    e = smoother(u)
    vel = 30 * e * (1 - e)              # proportional to the speed of the move
    dxu, dyu = direction
    acc = None
    n = blur_samples if vel > 0.6 else 1
    for k in range(n):
        ek = clamp(e + (k / max(1, n - 1) - 0.5) * 0.045) if n > 1 else e
        ox, oy = int(round(dxu * ek * W)), int(round(dyu * ek * H))
        canvas = Image.new("RGB", (W, H))
        canvas.paste(a, (ox, oy))
        canvas.paste(b, (int(round(ox - dxu * W)), int(round(oy - dyu * H))))
        arr = np.asarray(canvas, np.float32)
        acc = arr if acc is None else acc + arr
    return Image.fromarray((acc / n).astype(np.uint8), "RGB")


def zoom_through(a, b, u):
    """A scales up and dissolves into b, which settles from slightly small."""
    e = smoother(u)
    sa = 1 + 0.10 * e
    sb = 0.94 + 0.06 * e
    def scaled(img, s):
        big = img.resize((int(W * s), int(H * s)), Image.BILINEAR)
        if s >= 1:
            x0, y0 = (big.width - W) // 2, (big.height - H) // 2
            return big.crop((x0, y0, x0 + W, y0 + H))
        canvas = Image.new("RGB", (W, H), img.getpixel((2, 2)))
        canvas.paste(big, ((W - big.width) // 2, (H - big.height) // 2))
        return canvas
    return Image.blend(scaled(a, sa), scaled(b, sb), e)
