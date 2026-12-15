"""SplitDesk - polished product film.

A 48 s, 1080p film: a laptop + external monitor in 3D on a glossy desk, a slowly moving camera,
three-finger gestures on the trackpad, motion-blurred slides, Segoe UI Variable typography and a
mastered 120 BPM deep-house soundtrack with synced sound effects.

    python make_polished_video.py            -> SplitDesk-film.mp4 (+ SplitDesk-film-720p.mp4, poster)
    python make_polished_video.py --preview  -> still frames
"""
import math
import runpy
import shutil
import sys
from fractions import Fraction
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import fftconvolve, lfilter

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / "make_video.py"), run_name="splitdesk_scene_assets")

W, H, FPS = 1920, 1080, 30
DURATION = 48.0
SR = 48000
SW, SH = P["SW"], P["SH"]
VAR_FONT = r"C:\Windows\Fonts\SegUIVar.ttf"


# ================================================================================ basics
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
    return P["spring"](t)


def window(t, t0, t1, fade_in=0.6, fade_out=0.45):
    """0..1 visibility of something shown from t0 to t1."""
    if t < t0 or t > t1:
        return 0.0
    return ease_out((t - t0) / fade_in) * (1 - smooth((t - (t1 - fade_out)) / fade_out))


FONT_CACHE = {}


def vfont(size, weight=600, opsz=36):
    key = (size, weight, opsz)
    if key not in FONT_CACHE:
        f = ImageFont.truetype(VAR_FONT, size)
        f.set_variation_by_axes([weight, opsz])
        FONT_CACHE[key] = f
    return FONT_CACHE[key]


TEXT_CACHE = {}


def text_img(text, size, weight=600, color=(245, 246, 250), tracking=-1.0, gradient=None):
    key = (text, size, weight, color, tracking, gradient)
    if key in TEXT_CACHE:
        return TEXT_CACHE[key]
    f = vfont(size, weight, 36 if size >= 36 else max(8, int(size)))
    width = sum(f.getlength(ch) for ch in text) + tracking * (len(text) - 1) + size
    height = int(size * 1.5)
    mask = Image.new("L", (int(width), height), 0)
    d = ImageDraw.Draw(mask)
    x = size * 0.5
    for ch in text:
        d.text((x, size * 0.15), ch, font=f, fill=255)
        x += f.getlength(ch) + tracking
    bbox = mask.getbbox() or (0, 0, 1, 1)
    mask = mask.crop((bbox[0] - 4, 0, bbox[2] + 4, height))
    if gradient:
        top, bottom = gradient
        g = np.linspace(0, 1, mask.height)[:, None]
        rgb = (np.array(top) * (1 - g) + np.array(bottom) * g)[:, None, :].repeat(mask.width, axis=1).reshape(mask.height, mask.width, 3)
        img = Image.fromarray(rgb.astype(np.uint8), "RGB").convert("RGBA")
    else:
        img = Image.new("RGBA", mask.size, color + (255,))
    img.putalpha(mask)
    TEXT_CACHE[key] = img
    return img


def put(frame, img, cx, cy, alpha=1.0, scale=1.0, anchor="center"):
    if alpha <= 0.004:
        return
    if abs(scale - 1) > 0.003:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    x = cx - img.width / 2 if anchor == "center" else cx
    frame.alpha_composite(img, (int(round(x)), int(round(cy - img.height / 2))))


def reveal(frame, text, size, cx, cy, t_local, vis, weight=600, color=(245, 246, 250), gradient=None, anchor="center"):
    """Apple-style reveal: rises 26 px while fading in."""
    if vis <= 0:
        return
    rise = (1 - ease_out(t_local / 0.75)) * 26
    put(frame, text_img(text, size, weight, color, -1.2 if size > 40 else -0.3, gradient), cx, cy + rise, vis, anchor=anchor)


def glass(frame, box, radius=22, fill=(255, 255, 255, 22), outline=(255, 255, 255, 48), alpha=1.0):
    if alpha <= 0:
        return
    x0, y0, x1, y1 = [int(v) for v in box]
    ss = 2
    layer = Image.new("RGBA", ((x1 - x0) * ss, (y1 - y0) * ss), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle((0, 0, layer.width - 1, layer.height - 1), radius * ss,
                                             fill=fill[:3] + (int(fill[3] * alpha),),
                                             outline=outline[:3] + (int(outline[3] * alpha),), width=2 * ss)
    frame.alpha_composite(layer.reduce(ss), (x0, y0))


# ================================================================================ background
def make_stage():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.array([6, 7, 10], np.float32)
    bottom = np.array([12, 13, 18], np.float32)
    g = (y / H)[..., None]
    img = top * (1 - g) + bottom * g
    spot = np.exp(-(((x - W * 0.5) / (W * 0.42)) ** 2 + ((y - H * 0.42) / (H * 0.45)) ** 2))
    img += spot[..., None] * np.array([16, 22, 40], np.float32)
    desk = 1 / (1 + np.exp(-(y - H * 0.80) / 22))
    img += desk[..., None] * np.array([7, 8, 11], np.float32)
    vign = 1 - 0.45 * (((x - W / 2) / (W * 0.75)) ** 2 + ((y - H / 2) / (H * 0.85)) ** 2)
    img *= np.clip(vign, 0.4, 1)[..., None]
    stages = []
    for seed in range(3):
        noise = np.random.default_rng(seed).uniform(-1.6, 1.6, img.shape).astype(np.float32)
        stages.append(Image.fromarray(np.clip(img + noise, 0, 255).astype(np.uint8), "RGB").convert("RGBA"))
    return stages


STAGES = make_stage()


# ================================================================================ 3D camera
# ---- world geometry (metres; desk at y = 0, camera looks towards +z)
MON_C = np.array([0.27, 0.405, 2.32])
MON_W, MON_H = 0.56, 0.315
LAP_HINGE = np.array([-0.37, 0.0, 2.17])
LAP_W, LAP_D = 0.37, 0.25
LID_TILT = math.radians(13)
LID_H = 0.228
SCR_W, SCR_H = 0.322, 0.181


def monitor_screen_quad(mirror=False):
    s = -1 if mirror else 1
    c = MON_C
    pts = [c + [-MON_W / 2, MON_H / 2, 0], c + [MON_W / 2, MON_H / 2, 0], c + [MON_W / 2, -MON_H / 2, 0], c + [-MON_W / 2, -MON_H / 2, 0]]
    return [p * [1, s, 1] for p in pts]


def lid_point(u, v):
    """u: -0.5..0.5 across, v: 0 (hinge) .. 1 (top of lid)."""
    up = np.array([0, math.cos(LID_TILT), math.sin(LID_TILT)])
    return LAP_HINGE + np.array([u * LAP_W * 0.98, 0, 0]) + up * (v * LID_H)


def laptop_screen_quad(mirror=False):
    s = -1 if mirror else 1
    up = np.array([0, math.cos(LID_TILT), math.sin(LID_TILT)])
    base = LAP_HINGE + up * 0.03
    pts = [base + up * SCR_H + [-SCR_W / 2, 0, 0], base + up * SCR_H + [SCR_W / 2, 0, 0], base + [SCR_W / 2, 0, 0], base + [-SCR_W / 2, 0, 0]]
    return [p * [1, s, 1] for p in pts]


def deck_point(u, v):
    """u: -0.5..0.5 across, v: 0 (hinge) .. 1 (front edge)."""
    return LAP_HINGE + np.array([u * LAP_W, 0.0, -v * LAP_D])


def trackpad_point(u, v):
    """u, v in 0..1 over the trackpad (v = 0 near the keyboard)."""
    return deck_point(-0.17 + 0.34 * u, 0.60 + 0.32 * v)


class Camera:
    def __init__(self, yaw, pitch, dist, target, f=1.0, cx=0.0, cy=0.0):
        yaw, pitch = math.radians(yaw), math.radians(pitch)
        self.target = np.array(target, float)
        self.pos = self.target + dist * np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch)])
        fwd = self.target - self.pos
        self.fwd = fwd / np.linalg.norm(fwd)
        right = np.cross(np.array([0, 1.0, 0]), self.fwd)
        self.right = right / np.linalg.norm(right)
        self.up = np.cross(self.fwd, self.right)
        self.f, self.cx, self.cy = f, cx, cy

    def project(self, p):
        d = np.asarray(p, float) - self.pos
        x, y, z = d @ self.right, d @ self.up, d @ self.fwd
        return (self.cx + self.f * x / z, self.cy - self.f * y / z)


TARGET = (-0.05, 0.2, 2.27)


def framing_points(which="all"):
    c = MON_C
    mon = [c + [sx * (MON_W / 2 + 0.011), sy * (MON_H / 2 + 0.011), 0] for sx in (-1, 1) for sy in (-1, 1)]
    stand = [(MON_C[0] + 0.13 * math.cos(a), 0.0, 2.40 + 0.075 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16)]
    lap = [deck_point(u, v) for u in (-0.5, 0.5) for v in (0, 1)] + [lid_point(u, 1) for u in (-0.5, 0.5)]
    if which == "monitor":
        return mon
    if which == "laptop":
        return [lid_point(u, v) for u in (-0.5, 0.5) for v in (0, 1)] + [deck_point(u, 0.55) for u in (-0.5, 0.5)]
    return mon + stand + lap


def fitted(yaw, pitch, dist, box, which="all"):
    """Focal length and centre so the devices exactly fill 'box' (x0, y0, x1, y1) on screen."""
    cam = Camera(yaw, pitch, dist, TARGET)
    xy = np.array([cam.project(p) for p in framing_points(which)])
    x0, y0 = xy.min(axis=0)
    x1, y1 = xy.max(axis=0)
    f = min((box[2] - box[0]) / (x1 - x0), (box[3] - box[1]) / (y1 - y0))
    cx = (box[0] + box[2]) / 2 - f * (x0 + x1) / 2
    cy = (box[1] + box[3]) / 2 - f * (y0 + y1) / 2
    return f, cx, cy


MAIN_BOX = (380, 300, 1540, 1000)
CLOSE_BOX = (250, 268, 1670, 1012)
SIDE_BOX = (110, 250, 1000, 990)
FOCUS_BOX = (340, 268, 1580, 1004)
CAM_SPEC = [  # time, yaw, pitch, dist, framing box
    (0.0, -12, 14, 1.75, MAIN_BOX),
    (3.6, -12, 14, 1.75, MAIN_BOX),
    (8.0, -4, 12, 1.55, MAIN_BOX),
    (12.0, 9, 12, 1.55, MAIN_BOX),
    (23.6, -4, 11, 1.50, MAIN_BOX),
    (25.0, 0, 9, 1.40, CLOSE_BOX),
    (27.4, 0, 9, 1.40, CLOSE_BOX),
    (28.0, -7, 13, 1.15, FOCUS_BOX, "laptop"),
    (29.9, -5, 13, 1.15, FOCUS_BOX, "laptop"),
    (30.5, 5, 9, 1.25, FOCUS_BOX, "monitor"),
    (32.5, 4, 9, 1.25, FOCUS_BOX, "monitor"),
    (33.3, 1, 9, 1.40, CLOSE_BOX),
    (35.8, 2, 9, 1.40, CLOSE_BOX),
    (37.4, -9, 12, 1.65, SIDE_BOX),
    (48.0, -12, 13, 1.70, SIDE_BOX),
]


def build_keys():
    return [(s[0], s[1], s[2], s[3], s[4], s[5] if len(s) > 5 else "all") for s in CAM_SPEC]


def camera_at(t):
    """Interpolates the camera angle, then re-fits both keyframes' framings at that angle and
    blends them - so moves between very different framings stay smooth and centred."""
    keys = CAM_KEYS
    a = b = keys[-1]
    u = 1.0
    for i in range(len(keys) - 1):
        if keys[i][0] <= t <= keys[i + 1][0]:
            a, b = keys[i], keys[i + 1]
            u = smoother((t - a[0]) / (b[0] - a[0])) if b[0] > a[0] else 1.0
            break
    yaw, pitch, dist = [a[k] + (b[k] - a[k]) * u for k in (1, 2, 3)]
    fa = fitted(yaw, pitch, dist, a[4], a[5])
    fb = fa if (a[4], a[5]) == (b[4], b[5]) else fitted(yaw, pitch, dist, b[4], b[5])
    f, cx, cy = [fa[k] + (fb[k] - fa[k]) * u for k in range(3)]
    if (a[4], a[5]) != (b[4], b[5]) and "all" not in (a[5], b[5]):
        # moving between two close-ups: ease out to show both devices mid-move, then push in
        wide = fitted(yaw, pitch, dist, CLOSE_BOX, "all")
        w = math.sin(math.pi * u) ** 2 * 0.85
        f, cx, cy = [(f, cx, cy)[k] + (wide[k] - (f, cx, cy)[k]) * w for k in range(3)]
    return Camera(yaw, pitch, dist, TARGET, f, cx, cy)


CAM_KEYS = build_keys()


# ================================================================================ drawing devices
def find_coeffs(dst, src):
    m = []
    for (x, y), (X, Y) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -X * x, -X * y])
        m.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])
    return np.linalg.solve(np.array(m, float), np.array(src, float).reshape(8))


def warp(layer, img, quad, opacity=1.0, fade=None):
    xs = [p[0] for p in quad]
    ys = [p[1] for p in quad]
    bx, by = int(math.floor(min(xs))) - 1, int(math.floor(min(ys))) - 1
    bw, bh = int(math.ceil(max(xs))) - bx + 2, int(math.ceil(max(ys))) - by + 2
    if bw <= 2 or bh <= 2:
        return
    dst = [(x - bx, y - by) for x, y in quad]
    src = [(0, 0), (img.width, 0), (img.width, img.height), (0, img.height)]
    warped = img.transform((bw, bh), Image.PERSPECTIVE, tuple(find_coeffs(dst, src)), Image.BICUBIC)
    ss = 3
    mask = Image.new("L", (bw * ss, bh * ss), 0)
    ImageDraw.Draw(mask).polygon([(x * ss, y * ss) for x, y in dst], fill=int(255 * opacity))
    mask = mask.reduce(ss)
    if fade is not None:
        a0, a1 = fade
        g = np.linspace(a0, a1, bh)[:, None]
        mask = Image.fromarray((np.asarray(mask, np.float32) * g).astype(np.uint8), "L")
    layer.paste(warped.convert("RGB"), (bx, by), mask)


def draw_devices(cam, screen_l, screen_r, fingers, alpha):
    """Returns an RGBA layer with both devices, reflections and fingertips."""
    ss = 2
    geo = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(geo)

    def pp(p):
        x, y = cam.project(p)
        return (x * ss, y * ss)

    # monitor stand
    sx = MON_C[0]
    base = [pp((sx + 0.13 * math.cos(a), 0.0, 2.40 + 0.075 * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 40)]
    d.polygon(base, fill=(58, 61, 68, 255))
    d.line(base + [base[0]], fill=(96, 100, 110, 255), width=2 * ss)
    neck = [pp((sx - 0.026, MON_C[1] - 0.06, 2.37)), pp((sx + 0.026, MON_C[1] - 0.06, 2.37)), pp((sx + 0.03, 0.006, 2.39)), pp((sx - 0.03, 0.006, 2.39))]
    d.polygon(neck, fill=(74, 78, 86, 255))
    # monitor body + bezel
    bez = 0.011
    c = MON_C
    body = [pp(c + [-MON_W / 2 - bez, MON_H / 2 + bez, 0.004]), pp(c + [MON_W / 2 + bez, MON_H / 2 + bez, 0.004]),
            pp(c + [MON_W / 2 + bez, -MON_H / 2 - bez - 0.012, 0.004]), pp(c + [-MON_W / 2 - bez, -MON_H / 2 - bez - 0.012, 0.004])]
    d.polygon(body, fill=(10, 10, 12, 255))
    d.line(body + [body[0]], fill=(70, 74, 84, 255), width=2 * ss)
    # laptop lid
    lid = [pp(lid_point(-0.5, 1)), pp(lid_point(0.5, 1)), pp(lid_point(0.5, 0)), pp(lid_point(-0.5, 0))]
    d.polygon(lid, fill=(9, 9, 11, 255))
    d.line(lid + [lid[0]], fill=(80, 84, 94, 255), width=2 * ss)
    geo_lo = geo.reduce(ss)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # reflections on the glossy desk (mirrored screens, fading out)
    refl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # planar reflection: the image is not flipped - the mirrored quad already puts its bottom row next to the desk
    warp(refl, screen_r, [cam.project(p) for p in monitor_screen_quad(True)], 0.16, (0.0, 1.0))
    layer.alpha_composite(refl)
    layer.alpha_composite(geo_lo)
    warp(layer, screen_r, [cam.project(p) for p in monitor_screen_quad()])
    warp(layer, screen_l, [cam.project(p) for p in laptop_screen_quad()])

    # laptop deck drawn after the lid (it is in front of it)
    deck = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deck)
    corners = [pp(deck_point(-0.5, 0)), pp(deck_point(0.5, 0)), pp(deck_point(0.5, 1)), pp(deck_point(-0.5, 1))]
    dd.polygon(corners, fill=(54, 57, 64, 255))
    front = [pp(deck_point(-0.5, 1)), pp(deck_point(0.5, 1)), pp(deck_point(0.5, 1) + [0, -0.012, 0]), pp(deck_point(-0.5, 1) + [0, -0.012, 0])]
    dd.polygon(front, fill=(32, 34, 39, 255))
    dd.line([corners[3], corners[2]], fill=(120, 124, 134, 255), width=2 * ss)
    kb = [pp(deck_point(-0.44, 0.07)), pp(deck_point(0.44, 0.07)), pp(deck_point(0.44, 0.52)), pp(deck_point(-0.44, 0.52))]
    dd.polygon(kb, fill=(24, 25, 29, 255))
    for row in range(5):
        v0 = 0.09 + row * 0.085
        keys = 13 if row < 4 else 9
        for k in range(keys):
            u0 = -0.43 + k * (0.86 / keys)
            u1 = u0 + 0.86 / keys - 0.008
            if row == 4 and k == 4:
                u1 = u0 + 0.86 / keys * 1.0 - 0.008
            q = [pp(deck_point(u0, v0)), pp(deck_point(u1, v0)), pp(deck_point(u1, v0 + 0.07)), pp(deck_point(u0, v0 + 0.07))]
            dd.polygon(q, fill=(40, 42, 48, 255))
    tp = [pp(trackpad_point(0, 0)), pp(trackpad_point(1, 0)), pp(trackpad_point(1, 1)), pp(trackpad_point(0, 1))]
    dd.polygon(tp, fill=(66, 70, 78, 255))
    dd.line(tp + [tp[0]], fill=(92, 96, 106, 255), width=ss)
    # fingertips
    for (u, v, a) in fingers:
        cxy = pp(trackpad_point(u, v))
        edge = pp(trackpad_point(u + 0.045, v))
        r = max(4.0, abs(edge[0] - cxy[0]))
        for k, (rr, aa) in enumerate([(2.4, 0.10), (1.7, 0.18), (1.0, 0.95)]):
            col = (210, 228, 255) if k < 2 else (250, 252, 255)
            dd.ellipse((cxy[0] - r * rr, cxy[1] - r * rr * 0.6, cxy[0] + r * rr, cxy[1] + r * rr * 0.6), fill=col + (int(255 * aa * a),))
    layer.alpha_composite(deck.reduce(ss))
    if alpha < 0.999:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    return layer


# ================================================================================ screen content
CURSOR = P["CURSOR"]
TS, TILE_W, TILE_H = P["tile_slot_rect"], P["TILE_W"], P["TILE_H"]


def with_cursor(img, pos):
    if pos is None:
        return img
    img = img.convert("RGBA")
    img.alpha_composite(CURSOR, (int(pos[0]), int(pos[1])))
    return img.convert("RGB")


SLIDE_LEN = 0.6
OPEN_LEN, CLOSE_LEN = 0.7, 0.55
# per display: (time, from, to, direction)
SLIDES = {
    "L": [(5.6, 0, 1, 1), (13.8, 0, 1, 1), (18.8, 1, 2, 1), (21.6, 2, 1, -1)],
    "R": [(5.6, 0, 1, 1), (17.0, 0, 1, 1)],
}
RESET_AT = 12.0           # both displays start fresh on Desktop 1 for the SplitDesk demo
OV_OPEN, OV_CLOSE = 25.2, 33.6
TILE_DRAG = (28.0, 29.6)  # laptop: Desktop 1 tile -> slot 3
WIN_DRAG = (30.5, 32.0)   # monitor: Figma -> Desktop 4
GESTURES = [(5.35, "left"), (13.55, "left"), (16.75, "left"), (18.55, "left"), (24.95, "up"), (33.35, "down")]
KEY_PRESS = 21.6


def desk_state(key, t):
    events = [e for e in SLIDES[key] if (e[0] >= RESET_AT) == (t >= RESET_AT)]
    cur = 0
    for start, a, b, direction in events:
        if t >= start + SLIDE_LEN:
            cur = b
        elif t >= start:
            return ("slide", a, b, spring((t - start) / SLIDE_LEN), direction)
    return ("static", cur)


def static_or_slide(key, t):
    s = desk_state(key, t)
    if s[0] == "static":
        return P["desktop_image"](key, s[1])
    return P["slide_image"](key, s[1], s[2], s[3], s[4])


def moving(key, t):
    s0, s1 = desk_state(key, t - 0.02), desk_state(key, t + 0.02)
    return s0[0] == "slide" or s1[0] == "slide"


def overview_progress(t):
    if t < OV_OPEN:
        return 0.0
    if t < OV_CLOSE:
        return spring((t - OV_OPEN) / OPEN_LEN)
    return 1 - spring((t - OV_CLOSE) / CLOSE_LEN)


def laptop_overview(t):
    ov = overview_progress(t)
    order = [0, 1, 2, 3] if t < TILE_DRAG[1] else [1, 2, 0, 3]
    pos, lifted, cursor = None, None, None
    if TILE_DRAG[0] <= t < TILE_DRAG[1]:
        p = smoother((t - TILE_DRAG[0] - 0.2) / (TILE_DRAG[1] - TILE_DRAG[0] - 0.4))
        start, end = TS(0), TS(2)
        dx = start[0] + (end[0] - start[0]) * p
        others = [1, 2, 3]
        others.insert(max(0, min(3, int(round((dx - start[0]) / (TILE_W + P["TILE_GAP"]))))), 0)
        pos = {dsk: TS(i) for i, dsk in enumerate(others) if dsk != 0}
        pos[0] = (dx, start[1], TILE_W, TILE_H)
        lifted = 0
        cursor = (dx + TILE_W * 0.55, P["TILE_TOP"] + TILE_H * 0.55)
    elif TILE_DRAG[0] - 0.8 <= t < TILE_DRAG[0]:
        p = smoother((t - (TILE_DRAG[0] - 0.8)) / 0.8)
        s = TS(0)
        cursor = (560 + (s[0] + TILE_W * 0.55 - 560) * p, 255 + (P["TILE_TOP"] + TILE_H * 0.55 - 255) * p)
    elif TILE_DRAG[1] <= t < TILE_DRAG[1] + 0.6:
        e = TS(2)
        cursor = (e[0] + TILE_W * 0.55, P["TILE_TOP"] + TILE_H * 0.55)
    elif TILE_DRAG[1] + 0.6 <= t < WIN_DRAG[0] - 0.5:
        e = TS(2)
        p = smoother((t - TILE_DRAG[1] - 0.6) / (WIN_DRAG[0] - 0.5 - TILE_DRAG[1] - 0.6))
        cursor = (e[0] + TILE_W * 0.55 + (SW + 10 - e[0] - TILE_W * 0.55) * p, P["TILE_TOP"] + TILE_H * 0.55 + 140 * p)
    if cursor is None and t < TILE_DRAG[0]:
        cursor = (560, 255)
    img = P["overview_image"]("L", 1, ov, order, pos, None, lifted)
    return with_cursor(img, cursor)


def monitor_overview(t):
    ov = overview_progress(t)
    D = P["DESKTOPS"]["R"]
    figma = ("design", (390, 90, 380, 290), "Figma")
    moved = t >= WIN_DRAG[1]
    saved1, saved3 = list(D[1]), list(D[3])
    if moved:
        D[1], D[3] = [D[1][0]], [figma]
    hidden, dragged, high, cursor = None, None, None, None
    windows_before = saved1
    if WIN_DRAG[0] - 0.5 <= t < WIN_DRAG[0]:
        g = P["grid_rects"](windows_before)[1]
        p = smoother((t - (WIN_DRAG[0] - 0.5)) / 0.5)
        cursor = (-10 + (g[0] + g[2] * 0.5 + 10) * p, 300 + (g[1] + g[3] * 0.4 - 300) * p)
    elif WIN_DRAG[0] <= t < WIN_DRAG[1]:
        g = P["grid_rects"](windows_before)[1]
        p = smoother((t - WIN_DRAG[0]) / (WIN_DRAG[1] - WIN_DRAG[0]))
        target = TS(3)
        sx0, sy0 = g[0] + g[2] * 0.5, g[1] + g[3] * 0.4
        ex, ey = target[0] + TILE_W * 0.5, target[1] + TILE_H * 0.5
        cx, cy = sx0 + (ex - sx0) * p, sy0 + (ey - sy0) * p
        sc = 1 - 0.68 * smooth(p * 1.3)
        w, h = g[2] * sc, g[3] * sc
        hidden, dragged = 1, (1, (cx - w / 2, cy - h * 0.4, w, h))
        high = 3 if p > 0.55 else None
        cursor = (cx, cy)
    elif WIN_DRAG[1] <= t < WIN_DRAG[1] + 0.7:
        target = TS(3)
        cursor = (target[0] + TILE_W * 0.5, target[1] + TILE_H * 0.5)
    img = P["overview_image"]("R", 1, ov, [0, 1, 2, 3], None, high, None, hidden_window=hidden, dragged=dragged)
    D[1], D[3] = saved1, saved3
    return with_cursor(img, cursor)


def solution_cursor(t):
    """Cursor position per display during the one-screen demo: returns {key: (x, y)}."""
    keys = [  # time, display, x, y
        (12.0, "L", 520, 270), (15.6, "L", 540, 260), (16.0, "L", 805, 240), (16.01, "R", -5, 240), (16.5, "R", 300, 230),
        (17.8, "R", 320, 235), (18.15, "R", -5, 250), (18.16, "L", 805, 250), (18.5, "L", 560, 255), (23.8, "L", 560, 255),
    ]
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        if a[0] <= t < b[0]:
            if a[1] != b[1]:
                return {a[1]: (a[2], a[3])}
            u = smoother((t - a[0]) / (b[0] - a[0]))
            return {a[1]: (a[2] + (b[2] - a[2]) * u, a[3] + (b[3] - a[3]) * u)}
    return {"L": (560, 255)}


def screens_at(t):
    if t < OV_OPEN - 1.2 or t >= OV_CLOSE + CLOSE_LEN + 0.3:
        imgs = {"L": static_or_slide("L", t), "R": static_or_slide("R", t)}
        if t >= 36.0:   # after the overview: rearranged laptop, Figma moved away on the monitor
            D = P["DESKTOPS"]["R"]
            saved = list(D[1])
            D[1] = [D[1][0]]
            imgs["R"] = P["desktop_image"]("R", 1)
            D[1] = saved
            imgs["L"] = P["desktop_image"]("L", 1)
        if RESET_AT <= t < OV_OPEN - 1.2:
            for k, pos in solution_cursor(t).items():
                imgs[k] = with_cursor(imgs[k], pos)
        return imgs
    return {"L": laptop_overview(t), "R": monitor_overview(t)}


def blurred(fn, t, samples, shutter=0.36 / FPS):
    acc = None
    for k in range(samples):
        tk = t + (k / (samples - 1) - 0.5) * shutter * 2
        a = np.asarray(fn(tk), np.float32)
        acc = a if acc is None else acc + a
    return Image.fromarray((acc / samples).astype(np.uint8), "RGB")


def screen_images(t):
    in_overview_motion = (OV_OPEN - 0.05 <= t <= OV_OPEN + OPEN_LEN) or (OV_CLOSE - 0.05 <= t <= OV_CLOSE + CLOSE_LEN)
    if in_overview_motion:
        return {k: blurred(lambda tt, k=k: screens_at(tt)[k], t, 4) for k in ("L", "R")}
    out = {}
    for k in ("L", "R"):
        if moving(k, t):
            out[k] = blurred(lambda tt, k=k: screens_at(tt)[k], t, 12)
        else:
            out[k] = screens_at(t)[k]
    return out


def fingers_at(t):
    for start, direction in GESTURES:
        g = (t - start) / 0.55
        if 0 <= g <= 1:
            a = smooth(g / 0.2) * (1 - smooth((g - 0.8) / 0.2))
            e = smoother(g)
            out = []
            for k in range(3):
                if direction in ("left", "right"):
                    du = (0.65 - 0.30 * e) if direction == "left" else (0.35 + 0.30 * e)
                    out.append((du, 0.30 + k * 0.2, a))
                else:
                    dv = (0.78 - 0.45 * e) if direction == "up" else (0.33 + 0.45 * e)
                    out.append((0.30 + k * 0.2, dv, a))
            return out
    return []


def devices_alpha(t):
    a = 0.0
    a = max(a, window(t, 3.6, 8.0, 0.9, 0.45))
    a = max(a, window(t, 12.0, 44.0, 0.7, 0.6))
    return a


# ================================================================================ overlays
def caption(frame, title, sub, t, t0, t1, y=118):
    vis = window(t, t0, t1)
    reveal(frame, title, 60, W / 2, y, t - t0, vis, 600)
    if sub:
        vis2 = window(t, t0 + 0.25, t1)
        reveal(frame, sub, 32, W / 2, y + 66, t - t0 - 0.25, vis2, 400, (160, 168, 186))


def keycaps(frame, t, t0, t1, pressed_at):
    vis = window(t, t0, t1)
    if vis <= 0:
        return
    keys = ["Ctrl", "Alt", "\u2190", "\u2192"]
    widths = [120, 100, 84, 84]
    gap, plus_w = 18, 34
    total = sum(widths) + gap * 6 + plus_w * 2
    x = W / 2 - total / 2
    y = 238 + (1 - ease_out((t - t0) / 0.7)) * 20
    for i, (k, w) in enumerate(zip(keys, widths)):
        press = 0.0
        if k in ("Ctrl", "Alt", "\u2190") and pressed_at - 0.08 <= t <= pressed_at + 0.35:
            press = 1 - smooth((t - pressed_at) / 0.35) if t > pressed_at else smooth((t - pressed_at + 0.08) / 0.08)
        dy = 4 * press
        glass(frame, (x, y + dy, x + w, y + 64 + dy), 14, (255, 255, 255, int(26 + 60 * press)), (255, 255, 255, 70), vis)
        put(frame, text_img(k, 30, 600), x + w / 2, y + 32 + dy, vis)
        x += w + gap
        if i == 1:
            put(frame, text_img("+", 30, 400, (150, 158, 176)), x + plus_w / 2 - gap / 2, y + 32, vis)
            x += plus_w
        elif i == 0:
            put(frame, text_img("+", 30, 400, (150, 158, 176)), x + plus_w / 2 - gap / 2, y + 32, vis)
            x += plus_w


def stays_put(frame, cam, t, t0, t1):
    vis = window(t, t0, t1, 0.4, 0.4)
    if vis <= 0:
        return
    top = cam.project(MON_C + [0, MON_H / 2 + 0.05, 0])
    label = text_img("Stays put", 28, 600)
    w, h = label.width + 44, 52
    x0, y0 = top[0] - w / 2, top[1] - h / 2 + (1 - ease_out((t - t0) / 0.5)) * 12
    glass(frame, (x0, y0, x0 + w, y0 + h), 26, (255, 255, 255, 30), (255, 255, 255, 80), vis)
    put(frame, label, top[0], y0 + h / 2, vis)


LOGO = P["logo"](220)
LOGO_S = P["logo"](140)


def title_card(frame, t):
    t0, t1 = 8.0, 11.9
    if not (t0 <= t <= t1):
        return
    vis_out = 1 - smooth((t - (t1 - 0.5)) / 0.5)
    pop = spring(clamp((t - t0) / 0.7))
    put(frame, LOGO, W / 2, 360, clamp((t - t0) / 0.35) * vis_out, 0.82 + 0.18 * pop)
    # wordmark: tracking tightens from wide to tight
    tr = 1 - ease_out((t - t0 - 0.15) / 1.1)
    word = text_img("SplitDesk", 150, 650, gradient=((255, 255, 255), (178, 205, 255)), tracking=-3 + 40 * tr)
    a = clamp((t - t0 - 0.15) / 0.5) * vis_out
    put(frame, word, W / 2, 575, a)
    # light sweep across the wordmark
    sweep = (t - t0 - 1.3) / 0.9
    if 0 < sweep < 1 and a > 0:
        mask = word.getchannel("A")
        band = np.zeros((word.height, word.width), np.float32)
        xs = np.arange(word.width)[None, :] + np.arange(word.height)[:, None] * 0.35
        c = -120 + sweep * (word.width + 240)
        band = np.clip(1 - np.abs(xs - c) / 70, 0, 1) ** 2
        hl = Image.new("RGBA", word.size, (255, 255, 255, 0))
        hl.putalpha(Image.fromarray((band * np.asarray(mask, np.float32) * 0.8).astype(np.uint8), "L"))
        put(frame, hl, W / 2, 575, a)
    reveal(frame, "Every display gets its own desktops.", 40, W / 2, 700, t - t0 - 0.9, clamp((t - t0 - 0.9) / 0.6) * vis_out, 400, (170, 178, 196))


FEATURES = [
    ("Spring-smooth motion", "Every slide eases like Spaces on a Mac."),
    ("Three- and four-finger swipes", "Set up for you during install."),
    ("Free and open source", "Tiny, fast and no admin rights needed."),
]


def features(frame, t):
    x = 1070
    for i, (title, sub) in enumerate(FEATURES):
        t0 = 37.0 + i * 0.75
        vis = window(t, t0, 43.6, 0.7, 0.5)
        if vis <= 0:
            continue
        y = 360 + i * 170
        dx = (1 - ease_out((t - t0) / 0.8)) * 40
        glass(frame, (x + dx, y - 62, x + dx + 760, y + 70), 26, (255, 255, 255, 16), (255, 255, 255, 40), vis)
        # icon dot
        icon = Image.new("RGBA", (112, 112), (0, 0, 0, 0))
        ImageDraw.Draw(icon).ellipse((4, 4, 107, 107), fill=(0, 120, 212, 255) if i < 2 else (34, 170, 110, 255))
        icon = icon.reduce(2)
        put(frame, icon, x + dx + 66, y + 4, vis)
        put(frame, text_img(str(i + 1), 28, 650), x + dx + 66, y + 4, vis)
        put(frame, text_img(title, 38, 600), x + dx + 112, y - 18, vis, anchor="left")
        put(frame, text_img(sub, 26, 400, (160, 168, 186)), x + dx + 112, y + 28, vis, anchor="left")


def end_card(frame, t):
    t0 = 44.0
    if t < t0:
        return
    put(frame, LOGO_S, W / 2, 340, clamp((t - t0) / 0.6), 0.9 + 0.1 * spring(clamp((t - t0) / 0.8)))
    reveal(frame, "SplitDesk", 120, W / 2, 500, t - t0 - 0.15, clamp((t - t0 - 0.15) / 0.6), 650, gradient=((255, 255, 255), (178, 205, 255)))
    reveal(frame, "Free and open source for Windows 10 and 11", 36, W / 2, 610, t - t0 - 0.45, clamp((t - t0 - 0.45) / 0.6), 400, (165, 172, 190))
    vis = clamp((t - t0 - 0.8) / 0.6)
    if vis > 0:
        label = text_img("Download on GitHub", 32, 600, (255, 255, 255))
        w, h = label.width + 64, 70
        y = 705 + (1 - ease_out((t - t0 - 0.8) / 0.7)) * 16
        pill = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), h, fill=(0, 120, 212, 255))
        put(frame, pill.reduce(2), W / 2, y + h / 2, vis)
        put(frame, label, W / 2, y + h / 2, vis)


def intro_text(frame, t):
    reveal(frame, "You have two displays.", 72, W / 2, 470, t - 0.6, window(t, 0.6, 3.5, 0.8, 0.5), 600)
    reveal(frame, "Windows gives them one set of desktops.", 40, W / 2, 570, t - 1.8, window(t, 1.8, 3.5, 0.8, 0.5), 400, (160, 168, 186))


# ================================================================================ render
def render(t):
    frame = STAGES[int(t * FPS) % 3].copy()
    intro_text(frame, t)
    cam = camera_at(t)
    da = devices_alpha(t)
    if da > 0:
        scr = screen_images(t)
        frame.alpha_composite(draw_devices(cam, scr["L"], scr["R"], fingers_at(t), da))
    caption(frame, "Today, swiping moves every screen.", "Swipe on the laptop \u2014 the monitor switches too.", t, 4.6, 7.6)
    title_card(frame, t)
    caption(frame, "Swipe on one display.", "The other one stays put.", t, 12.5, 15.8)
    stays_put(frame, cam, t, 14.1, 15.6)
    caption(frame, "Every screen, its own desktops.", "Point at a display and swipe.", t, 16.1, 19.8)
    caption(frame, "Or use the keyboard.", None, t, 20.0, 23.4)
    keycaps(frame, t, 20.3, 23.4, KEY_PRESS)
    caption(frame, "Swipe up to see everything.", "An overview on every display at once.", t, 24.0, 27.3)
    caption(frame, "Rearrange desktops. Move windows.", "Just drag them where you want.", t, 27.5, 35.4)
    features(frame, t)
    end_card(frame, t)
    fade = smooth(t / 0.6) * (1 - smooth((t - (DURATION - 0.9)) / 0.9))
    out = frame.convert("RGB")
    if fade < 0.999:
        out = Image.eval(out, lambda c: int(c * fade))
    return out


# ================================================================================ soundtrack
BPM = 120
BEAT = 60 / BPM
BAR = 4 * BEAT
DROP = 8.0
OUTRO = 44.0


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    return lfilter([1 - a], [1, -a], x)


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def reverb(x, seconds, seed):
    n = int(seconds * SR)
    ir = np.random.default_rng(seed).standard_normal(n).astype(np.float32) * np.exp(-np.arange(n) / (SR * seconds / 6.5)).astype(np.float32)
    ir = lowpass(ir, 6000).astype(np.float32)
    ir /= np.sqrt(np.sum(ir ** 2))
    return fftconvolve(x, ir)[: len(x)].astype(np.float32)


def place(buf, t0, sig, gain=1.0, pan=0.0):
    s0 = int(t0 * SR)
    if s0 >= len(buf) or s0 + len(sig) <= 0:
        return
    s1 = min(len(buf), s0 + len(sig))
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[s0:s1, 0] += sig[: s1 - s0] * gain * l
    buf[s0:s1, 1] += sig[: s1 - s0] * gain * r


def soundtrack():
    n = int(DURATION * SR) + SR * 3
    tt_all = np.arange(n) / SR
    music = np.zeros((n, 2), np.float32)     # sidechained bus
    drums = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    bars = int(DURATION / BAR)
    # Am9 - Fmaj7 - Cmaj7 - G6(add9)
    voicings = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 67], [48, 55, 59, 64, 67], [55, 59, 62, 64, 69]]
    roots = [45, 41, 48, 43]

    def epiano(m, length, vel):
        t = np.arange(int(length * SR)) / SR
        f = hz(m)
        idx = 2.6 * np.exp(-t * 3.0) + 0.25
        tine = 0.18 * np.sin(2 * np.pi * f * 14.0 * t) * np.exp(-t * 28)
        s = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) + tine
        env = (1 - np.exp(-t * 400)) * np.exp(-t * 1.1)
        return (s * env * vel).astype(np.float32)

    # ---- electric piano + pad
    for bar in range(bars + 1):
        t0 = bar * BAR
        if t0 >= DURATION - 0.5:
            break
        v = voicings[bar % 4]
        if t0 < DROP or t0 >= OUTRO:
            hits = [(0.0, 3.6, 0.9)]
        else:
            hits = [(0.0, 1.2, 0.85), (1.5, 0.45, 0.55), (2.5, 1.2, 0.7), (3.5, 0.4, 0.45)]
        if t0 >= OUTRO:
            hits = [(0.0, 4.2 if bar * BAR + BAR < DURATION else 3.0, 0.9)]
        for beat, length, vel in hits:
            for i, m in enumerate(v):
                pan = -0.35 + 0.7 * i / (len(v) - 1)
                place(music, t0 + beat * BEAT + i * 0.004, epiano(m, length + 0.6, vel * 0.06), 1.0, pan)
        # pad: detuned saws, low-passed
        t = np.arange(int((BAR + 0.8) * SR)) / SR
        pad = np.zeros_like(t)
        for m in v[:4]:
            for det in (-0.07, 0.0, 0.07):
                ph = (hz(m) * (1 + det / 100) * t) % 1.0
                pad += (2 * ph - 1)
        pad = lowpass(lowpass(pad, 900), 1400) * np.minimum(1, t / 0.4) * np.minimum(1, np.maximum(0, (BAR + 0.8 - t) / 0.6))
        place(music, t0, (pad * 0.010).astype(np.float32), 1.0, -0.2)
        place(music, t0 + 0.012, (pad * 0.010).astype(np.float32), 1.0, 0.2)

    # ---- sub bass (offbeat house pattern) from the drop
    for bar in range(bars):
        t0 = bar * BAR
        if t0 < DROP or t0 >= OUTRO:
            continue
        r = roots[bar % 4] - 12
        for step, length, note in [(0.5, 0.35, r), (1.5, 0.35, r), (2.5, 0.3, r), (2.75, 0.2, r + 12), (3.5, 0.35, r + 7)]:
            t = np.arange(int(length * SR)) / SR
            s = np.sin(2 * np.pi * hz(note + 12) * t) + 0.25 * np.sin(4 * np.pi * hz(note + 12) * t)
            env = (1 - np.exp(-t * 300)) * np.minimum(1, (length - t) / 0.03)
            place(music, t0 + step * BEAT, (np.tanh(s * 1.4) * env * 0.16).astype(np.float32))

    # ---- drums
    kicks = []
    for bar in range(bars):
        t0 = bar * BAR
        if t0 < DROP or t0 >= OUTRO:
            continue
        for b in range(4):
            tk = t0 + b * BEAT
            kicks.append(tk)
            t = np.arange(int(0.35 * SR)) / SR
            f = 48 + 110 * np.exp(-t * 38)
            k = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) + 0.25 * np.exp(-t * 600) * np.random.default_rng(1).standard_normal(len(t))
            place(drums, tk, (k * 0.42).astype(np.float32))
        # clap on 2 and 4 (from bar 6 for build)
        if t0 >= DROP + 2 * BAR:
            for b in (1, 3):
                t = np.arange(int(0.25 * SR)) / SR
                noise = np.random.default_rng(int(t0 * 10 + b)).standard_normal(len(t)).astype(np.float32)
                env = sum(np.where(t >= o, np.exp(-(t - o) * (55 if i < 2 else 15)), 0) for i, o in enumerate((0, 0.008, 0.017)))
                clap = highpass(noise * env, 1100)
                place(drums, t0 + b * BEAT, (clap * 0.15).astype(np.float32), 1.0, 0.05)
        # swung hats
        for i in range(8):
            th = t0 + i * BEAT / 2 + (0.035 if i % 2 else 0)
            t = np.arange(int(0.05 * SR)) / SR
            hat = highpass(np.random.default_rng(int(th * 1000)).standard_normal(len(t)).astype(np.float32), 8000) * np.exp(-t * 80)
            place(drums, th, hat * (0.07 if i % 2 else 0.035), 1.0, 0.3)
        # open hats on the offbeat in the overview / features sections
        if t0 >= 24.0:
            for b in range(4):
                th = t0 + b * BEAT + BEAT / 2
                t = np.arange(int(0.22 * SR)) / SR
                oh = highpass(np.random.default_rng(int(th * 777)).standard_normal(len(t)).astype(np.float32), 7000) * np.exp(-t * 14)
                place(drums, th, oh * 0.035, 1.0, -0.3)
    drums_rev = np.stack([reverb(drums[:, 0], 0.8, 4), reverb(drums[:, 1], 0.8, 5)], axis=1)
    drums = drums + drums_rev * 0.12

    # ---- sidechain: duck the music bus on every kick
    duck = np.ones(n, np.float32)
    for tk in kicks:
        s0 = int(tk * SR)
        seg = np.arange(min(n - s0, int(0.45 * SR))) / SR
        duck[s0:s0 + len(seg)] = np.minimum(duck[s0:s0 + len(seg)], 1 - 0.55 * np.exp(-seg / 0.11))
    music_wet = np.stack([reverb(music[:, 0], 2.4, 7), reverb(music[:, 1], 2.4, 8)], axis=1)
    music = (music * 0.8 + music_wet * 0.35) * duck[:, None]
    # intro filter: open up the music into the drop
    blend = np.clip(tt_all / DROP, 0, 1) ** 2
    for c in range(2):
        filt = lowpass(lowpass(music[:, c], 700), 1200)
        music[:, c] = filt * (1 - blend) + music[:, c] * blend

    # ---- transitions + sound effects
    def whoosh(t0, length, pan, gain, rise=True):
        t = np.arange(int(length * SR)) / SR
        noise = np.random.default_rng(int(t0 * 100)).standard_normal(len(t)).astype(np.float32)
        out = np.zeros_like(noise)
        acc = 0.0
        prog = t / length
        cut = 0.015 + 0.22 * (np.sin(np.pi * prog) if rise else 1 - prog)
        for k in range(len(noise)):
            acc += cut[k] * (noise[k] - acc)
            out[k] = acc
        env = np.sin(np.pi * np.clip(prog, 0, 1)) ** 1.5
        place(fx, t0, out * env * gain, 1.0, pan)

    whoosh(DROP - 2.0, 2.0, 0.0, 0.5)                    # riser into the title
    t = np.arange(int(2.5 * SR)) / SR                     # sub drop / impact on the title
    impact = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-t * 6)) / SR) * np.exp(-t * 2.2)
    place(fx, DROP, (impact * 0.35).astype(np.float32))
    for key, events in SLIDES.items():
        for start, a, b, direction in events:
            whoosh(start - 0.04, 0.55, -0.45 if key == "L" else 0.45, 0.32)
    whoosh(OV_OPEN - 0.05, 0.75, 0.0, 0.3)
    whoosh(OV_CLOSE - 0.05, 0.6, 0.0, 0.25)
    for tk, pan in [(TILE_DRAG[1], -0.4), (WIN_DRAG[1], 0.4), (KEY_PRESS, 0.0)]:
        t = np.arange(int(0.08 * SR)) / SR
        tick = np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 90) + 0.5 * np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 60)
        place(fx, tk, (tick * 0.12).astype(np.float32), 1.0, pan)
    whoosh(OUTRO - 1.0, 1.0, 0.0, 0.25)                 # into the end card
    fx = fx + np.stack([reverb(fx[:, 0], 1.2, 9), reverb(fx[:, 1], 1.2, 10)], axis=1) * 0.2

    mix = music + drums + fx
    mix = mix[: int(DURATION * SR)]
    t = np.arange(len(mix)) / SR
    mix *= (np.minimum(1, t / 0.8) * np.minimum(1, (DURATION - t) / 1.6))[:, None]
    mix = np.tanh(mix * 1.2) / np.tanh(1.2)
    return master(mix).astype(np.float32)


def master(mix, target_rms_db=-15.0, ceiling_db=-3.2):
    """Raise to a streaming-friendly loudness with a smooth look-ahead peak limiter."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    rms = np.sqrt(np.mean(mix ** 2))
    mix = mix * (10 ** (target_rms_db / 20) / rms)
    ceiling = 10 ** (ceiling_db / 20)
    peak = np.max(np.abs(mix), axis=1)
    gain = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    width = int(0.02 * SR)
    gain = uniform_filter1d(minimum_filter1d(gain, width), width)   # never above the needed gain
    mix = mix * gain[:, None]
    return np.clip(mix, -ceiling, ceiling)


# ================================================================================ encode
def encode_all(audio):
    """Renders each frame once and writes the 1080p master and a 720p web copy together."""
    outs = []
    for name, (w, h), crf, br in [("SplitDesk-film.mp4", (W, H), 17, 256000), ("SplitDesk-film-720p.mp4", (1280, 720), 26, 160000)]:
        c = av.open(str(HERE / name), mode="w", options={"movflags": "+faststart"})
        vs = c.add_stream("libx264", rate=FPS)
        vs.width, vs.height, vs.pix_fmt = w, h, "yuv420p"
        vs.options = {"crf": str(crf), "preset": "slow", "profile:v": "high", "tune": "film"}
        aus = c.add_stream("aac", rate=SR)
        aus.layout = "stereo"
        aus.bit_rate = br
        outs.append((c, vs, aus, (w, h)))
    frames = int(round(DURATION * FPS))
    per = SR // FPS
    pts = 0
    for i in range(frames):
        img = render(i / FPS)
        chunk = audio[i * per:(i + 1) * per]
        for c, vs, aus, size in outs:
            frame_img = img if size == (W, H) else img.resize(size, Image.LANCZOS)
            for packet in vs.encode(av.VideoFrame.from_image(frame_img)):
                c.mux(packet)
            if len(chunk):
                af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk.T), format="fltp", layout="stereo")
                af.sample_rate, af.pts, af.time_base = SR, pts, Fraction(1, SR)
                for packet in aus.encode(af):
                    c.mux(packet)
        pts += len(chunk)
        if i % 240 == 0:
            print("frame %d / %d" % (i, frames), flush=True)
    for c, vs, aus, size in outs:
        for packet in vs.encode():
            c.mux(packet)
        for packet in aus.encode():
            c.mux(packet)
        c.close()


FRAMES = None

if __name__ == "__main__":
    if "--preview" in sys.argv:
        for t in [1.5, 6.0, 9.6, 14.3, 17.2, 21.0, 25.5, 28.8, 31.4, 39.5, 45.6]:
            render(t).save(HERE / ("film-preview-%04.1f.png" % t))
    else:
        encode_all(soundtrack())
        render(10.4).save(HERE / "SplitDesk-film-poster.png")
        print("done")
