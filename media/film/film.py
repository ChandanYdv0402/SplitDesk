"""SplitDesk product film (46 s, 1080p) - clean, light, finished.

    python film.py            -> ../SplitDesk-film.mp4, ../SplitDesk-film-720p.mp4, ../SplitDesk-film-poster.png
    python film.py --preview  -> preview stills in this folder
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui
from ui import (W, H, FPS, SR, K, INK, INK2, INK3, ACCENT, WHITE, clamp, smooth, smoother, ease_out, spring, window,
                lerp, reveal, put, text_img)

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
DURATION = 46.0

# stage layout (frame pixels at camera zoom 1)
LAP = (170, 400, 660, 371)
MON = (900, 250, 880, 495)
LAP_DOTS = (500, 880)
MON_DOTS = (1340, 948)

# ------------------------------------------------------------------ timeline
SLIDE = 0.6
SLIDES = {      # display -> [(start, from, to, direction)]
    "L": [(6.8, 0, 1, 1), (15.8, 0, 1, 1), (22.4, 1, 2, 1)],
    "R": [(6.8, 0, 1, 1), (19.4, 0, 1, 1)],
}
RESET = 14.0
GESTURES = [(6.55, "left", "L"), (15.55, "left", "L"), (19.15, "left", "R"), (26.15, "up", "L"), (34.35, "down", "L")]
KEY_PRESS = 22.4
OV_OPEN, OV_CLOSE = 26.4, 34.6
OPEN_LEN, CLOSE_LEN = 0.7, 0.55
TILE_DRAG = (29.5, 30.9)
WIN_DRAG = (31.95, 33.35)

CAMERA = [   # time, zoom, centre x, centre y
    (0.0, 1.0, 960, 540), (28.6, 1.0, 960, 540), (29.3, 1.42, 500, 562), (30.95, 1.42, 500, 562),
    (31.75, 1.30, 1340, 470), (33.5, 1.30, 1340, 470), (34.25, 1.0, 960, 540), (46.0, 1.0, 960, 540),
]


def camera(t):
    for i in range(len(CAMERA) - 1):
        a, b = CAMERA[i], CAMERA[i + 1]
        if a[0] <= t <= b[0]:
            u = smoother((t - a[0]) / (b[0] - a[0]))
            z = lerp(a[1], b[1], u)
            if a[1] > 1.05 and b[1] > 1.05:          # close-up to close-up: ease out a little mid-move
                z *= 1 - 0.22 * math.sin(math.pi * u) ** 2
            return z, lerp(a[2], b[2], u), lerp(a[3], b[3], u)
    return CAMERA[-1][1:]


def to_frame(rect, cam):
    z, cx, cy = cam
    x, y, w, h = rect
    return ((x - cx) * z + W / 2, (y - cy) * z + H / 2, w * z, h * z)


def to_frame_pt(p, cam):
    z, cx, cy = cam
    return ((p[0] - cx) * z + W / 2, (p[1] - cy) * z + H / 2)


# ------------------------------------------------------------------ screen state
def desk_state(key, t):
    events = [e for e in SLIDES[key] if (e[0] >= RESET) == (t >= RESET)]
    cur = 0
    for start, a, b, direction in events:
        if t >= start + SLIDE:
            cur = b
        elif t >= start:
            return ("slide", a, b, spring((t - start) / SLIDE), direction)
    return ("static", cur)


def dots_position(key, t):
    s = desk_state(key, t)
    if s[0] == "static":
        cur = s[1]
    else:
        cur = s[1] + (s[2] - s[1]) * s[3]
    if key == "L" and t >= TILE_DRAG[1]:
        # Desktop 1 was dragged to slot 3: the current desktop (3) is now in slot 2
        cur = 2 - smooth((t - TILE_DRAG[1]) / 0.4)
    return cur


def tray_label(t):
    l = dots_position("L", t)
    r = dots_position("R", t)
    return "%d%d" % (int(round(l)) + 1, int(round(r)) + 1)


def overview_t(t):
    if t < OV_OPEN:
        return 0.0
    if t < OV_CLOSE:
        return spring((t - OV_OPEN) / OPEN_LEN)
    return 1 - spring((t - OV_CLOSE) / CLOSE_LEN)


def in_overview(t):
    return OV_OPEN - 0.05 <= t <= OV_CLOSE + CLOSE_LEN + 0.05


CURSOR_KEYS = [  # time, display, x, y (points)
    (14.0, "L", 520, 250), (17.6, "L", 540, 250), (18.05, "L", 805, 230), (18.06, "R", -6, 230), (18.6, "R", 330, 230),
    (20.6, "R", 340, 240), (20.95, "R", -6, 250), (20.96, "L", 805, 250), (21.5, "L", 560, 250), (26.0, "L", 560, 250),
]


def solution_cursor(t):
    for i in range(len(CURSOR_KEYS) - 1):
        a, b = CURSOR_KEYS[i], CURSOR_KEYS[i + 1]
        if a[0] <= t < b[0]:
            if a[1] != b[1]:
                return a[1], (a[2], a[3])
            u = smoother((t - a[0]) / (b[0] - a[0]))
            return a[1], (lerp(a[2], b[2], u), lerp(a[3], b[3], u))
    return "L", (560, 250)


def laptop_overview(t):
    ov = overview_t(t)
    order = (0, 1, 2, 3) if t < TILE_DRAG[1] else (1, 2, 0, 3)
    pos, lifted, cursor = None, None, (560, 250)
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
        p = smoother((t - (TILE_DRAG[0] - 0.7)) / 0.7)
        s0 = ui.tile_rect(0)
        cursor = (lerp(560, s0[0] + ui.TILE_W * 0.55, p), lerp(250, ui.TILE_TOP + ui.TILE_H * 0.6, p))
    elif t >= TILE_DRAG[1]:
        e = ui.tile_rect(2)
        if t < TILE_DRAG[1] + 0.5:
            cursor = (e[0] + ui.TILE_W * 0.55, ui.TILE_TOP + ui.TILE_H * 0.6)
        elif t < WIN_DRAG[0] - 0.6:
            p = smoother((t - TILE_DRAG[1] - 0.5) / (WIN_DRAG[0] - 0.6 - TILE_DRAG[1] - 0.5))
            cursor = (lerp(e[0] + ui.TILE_W * 0.55, 806, p), lerp(ui.TILE_TOP + ui.TILE_H * 0.6, 260, p))
        else:
            cursor = None
    img = ui.overview_image("L", 2, ov, order, pos, None, lifted, tray=tray_label(t))
    return img, cursor


def monitor_overview(t):
    ov = overview_t(t)
    D = ui.DESKTOPS["R"]
    saved1, saved3 = list(D[1]), list(D[3])
    figma = D[1][1]
    hidden, dragged, high, cursor = None, None, None, None
    before = list(saved1)
    if t >= WIN_DRAG[1]:
        D[1], D[3] = [saved1[0]], [figma]
    g = ui.grid_rects(before)[1]
    if WIN_DRAG[0] - 0.6 <= t < WIN_DRAG[0]:
        p = smoother((t - (WIN_DRAG[0] - 0.6)) / 0.6)
        cursor = (lerp(-6, g[0] + g[2] * 0.5, p), lerp(260, g[1] + g[3] * 0.4, p))
    elif WIN_DRAG[0] <= t < WIN_DRAG[1]:
        p = smoother((t - WIN_DRAG[0]) / (WIN_DRAG[1] - WIN_DRAG[0]))
        target = ui.tile_rect(3)
        sx, sy = g[0] + g[2] * 0.5, g[1] + g[3] * 0.4
        ex, ey = target[0] + ui.TILE_W * 0.5, target[1] + ui.TILE_H * 0.5
        cx, cy = lerp(sx, ex, p), lerp(sy, ey, p)
        sc = 1 - 0.7 * smooth(p * 1.3)
        w, h = g[2] * sc, g[3] * sc
        hidden, dragged = 1, (1, (cx - w / 2, cy - h * 0.4, w, h))
        high = 3 if p > 0.55 else None
        cursor = (cx, cy)
    elif WIN_DRAG[1] <= t < WIN_DRAG[1] + 0.7:
        target = ui.tile_rect(3)
        cursor = (target[0] + ui.TILE_W * 0.5, target[1] + ui.TILE_H * 0.5)
    img = ui.overview_image("R", 1, ov, (0, 1, 2, 3), None, high, None, hidden, dragged)
    D[1], D[3] = saved1, saved3
    return img, cursor


def plain_screen(key, t):
    s = desk_state(key, t)
    tray = tray_label(t) if key == "L" else None
    if s[0] == "static":
        return ui.desktop_image(key, s[1], tray)
    return ui.slide_image(key, s[1], s[2], s[3], s[4], tray)


def screen_raw(key, t):
    if in_overview(t):
        img, cursor = laptop_overview(t) if key == "L" else monitor_overview(t)
    else:
        img, cursor = plain_screen(key, t), None
        if RESET <= t < OV_OPEN:
            disp, pos = solution_cursor(t)
            cursor = pos if disp == key else None
    if cursor is not None:
        img = ui.draw_cursor(img, (cursor[0] * K, cursor[1] * K))
    return img


def moving(key, t):
    s0, s1 = desk_state(key, t - 0.02), desk_state(key, t + 0.02)
    return s0[0] == "slide" or s1[0] == "slide"


def screen(key, t):
    if (OV_OPEN - 0.04 <= t <= OV_OPEN + OPEN_LEN) or (OV_CLOSE - 0.04 <= t <= OV_CLOSE + CLOSE_LEN):
        return ui.blur_frames(lambda tt: screen_raw(key, tt), t, 4)
    if moving(key, t):
        return ui.blur_frames(lambda tt: screen_raw(key, tt), t, 10)
    return screen_raw(key, t)


# ------------------------------------------------------------------ overlays
def devices_alpha(t):
    return max(window(t, 4.4, 10.0, 0.8, 0.5), window(t, 14.0, 35.6, 0.7, 0.55))


def devices_rise(t):
    if t < 10:
        return (1 - ease_out((t - 4.4) / 1.0)) * 50
    return (1 - ease_out((t - 14.0) / 0.9)) * 36


def caption(frame, title, sub, t, t0, t1, bottom=False):
    y = 985 if bottom else 108
    vis = window(t, t0, t1)
    reveal(frame, title, 46 if bottom else 60, W / 2, y, t - t0, vis, 600)
    if sub:
        reveal(frame, sub, 28 if bottom else 32, W / 2, y + (48 if bottom else 64), t - t0 - 0.2, window(t, t0 + 0.2, t1), 400, INK2)


def stays_put(frame, cam, t):
    vis = window(t, 16.3, 17.9, 0.35, 0.35)
    if vis <= 0:
        return
    x, y, w, h = to_frame(MON, cam)
    label = text_img("Stays put", 26, 600, WHITE)
    pw, ph = label.width + 40, 50
    pill = ui.rounded((pw, ph), ph / 2, (20, 22, 28, 215))
    yy = y + h * 0.5 + (1 - ease_out((t - 16.3) / 0.4)) * 10
    put(frame, pill, x + w / 2, yy, vis)
    put(frame, label, x + w / 2, yy, vis)


def gestures(frame, cam, t, dalpha):
    for start, direction, key in GESTURES:
        g = (t - start) / 0.6
        if -0.4 <= g <= 1.4:
            vis = window(t, start - 0.25, start + 0.85, 0.2, 0.25) * dalpha
            # under the laptop, between the devices
            cx, cy = to_frame_pt((500, 975), cam)
            ui.gesture_chip(frame, cx, cy, direction, clamp(g), vis, scale=0.9)
            return


LOGO = ui.logo(170)
LOGO_S = ui.logo(120)


def title_card(frame, t):
    t0, t1 = 10.0, 13.9
    if not t0 <= t <= t1:
        return
    out = 1 - smooth((t - (t1 - 0.5)) / 0.5)
    pop = spring(clamp((t - t0) / 0.8))
    put(frame, LOGO, W / 2, 400, clamp((t - t0) / 0.3) * out, 0.85 + 0.15 * pop)
    reveal(frame, "SplitDesk", 132, W / 2, 590, t - t0 - 0.2, clamp((t - t0 - 0.2) / 0.5) * out, 650)
    reveal(frame, "Every display. Its own desktops.", 40, W / 2, 704, t - t0 - 0.7, clamp((t - t0 - 0.7) / 0.6) * out, 400, INK2)


def feature_icon(kind, size=64):
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = ACCENT
    lw = int(s * 0.06)
    if kind == "displays":
        d.rounded_rectangle((s * 0.08, s * 0.28, s * 0.46, s * 0.62), s * 0.05, outline=c, width=lw)
        d.rounded_rectangle((s * 0.54, s * 0.20, s * 0.92, s * 0.62), s * 0.05, outline=c, width=lw)
        d.line((s * 0.73, s * 0.62, s * 0.73, s * 0.76), fill=c, width=lw)
        d.line((s * 0.62, s * 0.78, s * 0.84, s * 0.78), fill=c, width=lw)
        d.line((s * 0.14, s * 0.70, s * 0.40, s * 0.70), fill=c, width=lw)
    elif kind == "swipe":
        for i in range(3):
            x = s * (0.30 + i * 0.2)
            d.ellipse((x - s * 0.07, s * 0.42 - s * 0.07 - (s * 0.04 if i == 1 else 0), x + s * 0.07, s * 0.42 + s * 0.07 - (s * 0.04 if i == 1 else 0)), fill=c)
        d.line((s * 0.22, s * 0.70, s * 0.78, s * 0.70), fill=c, width=lw)
        d.polygon([(s * 0.16, s * 0.70), (s * 0.28, s * 0.62), (s * 0.28, s * 0.78)], fill=c)
    elif kind == "spring":
        pts = []
        for i in range(60):
            u = i / 59
            pts.append((s * (0.12 + 0.76 * u), s * (0.80 - 0.62 * ui.spring(u))))
        d.line(pts, fill=c, width=lw, joint="curve")
        d.line((s * 0.12, s * 0.84, s * 0.88, s * 0.84), fill=(200, 205, 214), width=lw // 2)
    elif kind == "grid":
        for r in range(2):
            for q in range(3):
                x, y = s * (0.10 + q * 0.28), s * (0.24 + r * 0.30)
                d.rounded_rectangle((x, y, x + s * 0.22, y + s * 0.22), s * 0.04, outline=c, width=lw)
    elif kind == "shield":
        d.polygon([(s * 0.5, s * 0.10), (s * 0.84, s * 0.22), (s * 0.80, s * 0.56), (s * 0.5, s * 0.88), (s * 0.20, s * 0.56), (s * 0.16, s * 0.22)], outline=c, width=lw)
        d.line([(s * 0.34, s * 0.50), (s * 0.46, s * 0.62), (s * 0.68, s * 0.38)], fill=c, width=lw, joint="curve")
    elif kind == "code":
        d.line([(s * 0.36, s * 0.26), (s * 0.14, s * 0.50), (s * 0.36, s * 0.74)], fill=c, width=lw, joint="curve")
        d.line([(s * 0.64, s * 0.26), (s * 0.86, s * 0.50), (s * 0.64, s * 0.74)], fill=c, width=lw, joint="curve")
        d.line([(s * 0.56, s * 0.20), (s * 0.44, s * 0.80)], fill=c, width=lw)
    return img.resize((size, size), Image.LANCZOS)


FEATURES = [
    ("displays", "Its own desktops", "Every display switches on its own."),
    ("swipe", "Natural gestures", "Three- and four-finger swipes."),
    ("spring", "Spring animations", "Smooth slides that start instantly."),
    ("grid", "Overview", "See and rearrange every desktop."),
    ("shield", "Never lose a window", "Quit or crash - windows come back."),
    ("code", "Free & open source", "MIT licensed. No admin rights."),
]
ICONS = {k: feature_icon(k) for k, _, _ in FEATURES}


def features(frame, t):
    t0, t1 = 35.6, 41.4
    if not t0 - 0.1 <= t <= t1:
        return
    caption(frame, "Everything you need. Nothing you don't.", None, t, t0 + 0.1, t1)
    cw, ch, gx, gy = 500, 200, 34, 34
    x0 = (W - (3 * cw + 2 * gx)) / 2
    y0 = 300
    for i, (icon, title, sub) in enumerate(FEATURES):
        ts = t0 + 0.35 + i * 0.16
        vis = window(t, ts, t1, 0.6, 0.45)
        if vis <= 0:
            continue
        col, row = i % 3, i // 3
        x = x0 + col * (cw + gx)
        y = y0 + row * (ch + gy) + (1 - ease_out((t - ts) / 0.7)) * 26
        sh, pad = ui.soft_shadow((cw, ch), 26, 22, 34)
        frame.alpha_composite(ui._alpha(sh, vis), (int(x - pad), int(y - pad + 10)))
        frame.alpha_composite(ui._alpha(ui.rounded((cw, ch), 26, (255, 255, 255, 255)), vis), (int(x), int(y)))
        put(frame, ICONS[icon], x + 36, y + 58, vis, anchor="left")
        put(frame, text_img(title, 32, 600), x + 36, y + 122, vis, anchor="left")
        put(frame, text_img(sub, 24, 400, INK2), x + 36, y + 160, vis, anchor="left")


def end_card(frame, t):
    t0 = 41.6
    if t < t0:
        return
    put(frame, LOGO_S, W / 2, 360, clamp((t - t0) / 0.5), 0.9 + 0.1 * spring(clamp((t - t0) / 0.8)))
    reveal(frame, "SplitDesk", 116, W / 2, 520, t - t0 - 0.1, clamp((t - t0 - 0.1) / 0.5), 650)
    reveal(frame, "Free and open source for Windows 10 and 11", 36, W / 2, 624, t - t0 - 0.4, clamp((t - t0 - 0.4) / 0.5), 400, INK2)
    vis = clamp((t - t0 - 0.75) / 0.5)
    if vis > 0:
        label = text_img("github.com/ChandanYdv0402/SplitDesk", 30, 600, WHITE)
        pw, ph = label.width + 70, 68
        y = 728 + (1 - ease_out((t - t0 - 0.75) / 0.6)) * 14
        put(frame, ui.rounded((pw, ph), ph / 2, ACCENT + (255,)), W / 2, y, vis)
        put(frame, label, W / 2, y, vis)


def intro(frame, t):
    reveal(frame, "Two displays.", 84, W / 2, 480, t - 0.4, window(t, 0.4, 4.3, 0.8, 0.5), 650)
    reveal(frame, "One set of desktops.", 84, W / 2, 590, t - 1.5, window(t, 1.5, 4.3, 0.8, 0.5), 650, INK3)


# ------------------------------------------------------------------ render
def render(t):
    frame = ui.STAGE[int(t * FPS) % 3].copy()
    intro(frame, t)
    da = devices_alpha(t)
    cam = camera(t)
    if da > 0:
        rise = devices_rise(t)
        lap = to_frame(LAP, cam)
        mon = to_frame(MON, cam)
        ui.draw_monitor(frame, mon[0], mon[1] + rise, mon[2], mon[3], screen("R", t), da)
        ui.draw_laptop(frame, lap[0], lap[1] + rise, lap[2], lap[3], screen("L", t), da)
        dots_vis = da * (1 - smooth((cam[0] - 1.0) / 0.12))
        ldp, mdp = to_frame_pt(LAP_DOTS, cam), to_frame_pt(MON_DOTS, cam)
        ui.page_dots(frame, ldp[0], ldp[1] + rise, 4, dots_position("L", t), dots_vis)
        ui.page_dots(frame, mdp[0], mdp[1] + rise, 4, dots_position("R", t), dots_vis)
        gestures(frame, cam, t, da * (1 - smooth((cam[0] - 1.0) / 0.12)))
        stays_put(frame, cam, t)
    caption(frame, "On Windows, every screen switches at once.", "Swipe on the laptop, and the monitor changes too.", t, 5.0, 9.6)
    title_card(frame, t)
    caption(frame, "Swipe on one display.", "The other one stays put.", t, 14.4, 17.9)
    caption(frame, "Point at a display, then swipe.", "Every screen keeps its own desktops.", t, 18.2, 20.8)
    caption(frame, "Or use the keyboard.", None, t, 21.0, 24.4)
    kv = window(t, 21.2, 24.4)
    if kv > 0:
        press = 0.0
        if KEY_PRESS - 0.08 <= t <= KEY_PRESS + 0.3:
            press = smooth((t - KEY_PRESS + 0.08) / 0.08) if t < KEY_PRESS else 1 - smooth((t - KEY_PRESS) / 0.3)
        ui.keycap_row(frame, W / 2, 196, ["Ctrl", "Alt", "\u2192"], kv, press, 0.95)
    caption(frame, "Swipe up to see everything.", "An overview on every display at once.", t, 25.2, 28.7)
    caption(frame, "Drag desktops to rearrange them.", None, t, 29.3, 31.0, bottom=True)
    caption(frame, "Drop windows onto any desktop.", None, t, 31.7, 33.6, bottom=True)
    features(frame, t)
    end_card(frame, t)
    fade = smooth(t / 0.5) * (1 - smooth((t - (DURATION - 0.8)) / 0.8))
    out = frame.convert("RGB")
    if fade < 0.999:
        out = Image.eval(out, lambda c: int(255 - (255 - c) * fade))   # fade from / to the light stage
    return out


# ------------------------------------------------------------------ music
BPM = 116
BEAT = 60 / BPM
BAR = 4 * BEAT
DROP = 10.0
END = 41.6


def soundtrack():
    n = int((DURATION + 3) * SR)
    music = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    chords = [[53, 57, 60, 64], [57, 60, 64, 67], [50, 57, 60, 65], [46, 53, 57, 62]]   # Fmaj7 Am7 Dm7 Bbmaj7
    roots = [41, 45, 38, 46]
    bars = int(DURATION / BAR) + 1
    for bar in range(bars):
        t0 = bar * BAR
        if t0 > DURATION - 1:
            break
        ch = chords[bar % 4]
        stabs = [(0, 3.4, 0.9)] if (t0 < DROP or t0 >= END) else [(0, 1.3, 0.8), (1.5, 0.5, 0.5), (2.5, 1.2, 0.65), (3.5, 0.45, 0.4)]
        for beat, length, vel in stabs:
            for i, m in enumerate(ch):
                ui.place(music, t0 + beat * BEAT + i * 0.005, ui.tone_epiano(m, length + 0.8, vel * 0.055), 1.0, -0.3 + 0.6 * i / 3)
        # pluck motif (from 2 s, brighter after the drop)
        if t0 >= BAR:
            motif = [0, 2, 1, 3, 2, 1, 3, 2] if bar % 2 == 0 else [3, 2, 1, 2, 0, 1, 2, 3]
            for i, idx in enumerate(motif):
                if (t0 < DROP and i % 2) or t0 >= END + BAR:
                    continue
                m = ch[idx] + 12
                ui.place(music, t0 + i * BEAT / 2, ui.tone_pluck(m, 0.9, 0.05 if t0 < DROP else 0.065), 1.0, 0.35 if i % 2 else -0.35)
        # pad
        tt = np.arange(int((BAR + 0.6) * SR)) / SR
        pad = sum(np.sin(2 * np.pi * ui.hz(m) * tt * (1 + dd)) for m in ch for dd in (-0.0015, 0.0015))
        pad = pad * np.minimum(1, tt / 0.5) * np.minimum(1, np.maximum(0, (BAR + 0.6 - tt) / 0.5))
        ui.place(music, t0, (pad * 0.012).astype(np.float32), 1.0, 0.0)
        # bass + drums after the drop
        if DROP <= t0 < END:
            r = roots[bar % 4]
            for step, length in [(0, 0.45), (1.5, 0.25), (2.0, 0.45), (3.5, 0.25)]:
                tt = np.arange(int(length * SR)) / SR
                s = np.sin(2 * np.pi * ui.hz(r) * tt) + 0.2 * np.sin(4 * np.pi * ui.hz(r) * tt)
                env = (1 - np.exp(-tt * 300)) * np.minimum(1, (length - tt) / 0.04)
                ui.place(music, t0 + step * BEAT, (np.tanh(s * 1.3) * env * 0.17).astype(np.float32))
            for b in range(4):
                if b in (0, 2) or (t0 >= 25 and b in (1, 3)):
                    ui.place(drums, t0 + b * BEAT, ui.kick() * (0.40 if b in (0, 2) else 0.22))
                if b in (1, 3) and t0 >= 14:
                    ui.place(drums, t0 + b * BEAT, ui.clap(int(t0 * 10 + b)) * 0.13, 1.0, 0.05)
            for i in range(16 if t0 >= 25 else 8):
                step = BEAT / (4 if t0 >= 25 else 2)
                ui.place(drums, t0 + i * step + (0.02 if i % 2 else 0), ui.hat(int(t0 * 1000 + i)) * (0.05 if i % 2 else 0.028), 1.0, 0.3)
    # sidechain-ish duck on the kicks
    music = (music * 0.8 + np.stack([ui.reverb(music[:, 0], 2.2, 7), ui.reverb(music[:, 1], 2.2, 8)], axis=1) * 0.35)
    duck = np.ones(n, np.float32)
    for bar in range(bars):
        t0 = bar * BAR
        if DROP <= t0 < END:
            for b in (0, 2):
                s0 = int((t0 + b * BEAT) * SR)
                seg = np.arange(min(n - s0, int(0.4 * SR))) / SR
                duck[s0:s0 + len(seg)] = np.minimum(duck[s0:s0 + len(seg)], 1 - 0.4 * np.exp(-seg / 0.12))
    music *= duck[:, None]
    blend = np.clip(np.arange(n) / SR / DROP, 0, 1) ** 2
    for c in range(2):
        music[:, c] = ui.lowpass(music[:, c], 1500) * (1 - blend) + music[:, c] * blend
    drums = drums + np.stack([ui.reverb(drums[:, 0], 0.7, 4), ui.reverb(drums[:, 1], 0.7, 5)], axis=1) * 0.1
    # transitions + sound effects
    ui.place(fx, DROP - 1.6, ui.swish(1, 1.6), 0.45)
    tt = np.arange(int(2.2 * SR)) / SR
    shimmer = sum(np.sin(2 * np.pi * ui.hz(m) * tt) * np.exp(-tt * 1.8) for m in (77, 81, 84, 88)) * 0.04
    ui.place(fx, DROP, shimmer.astype(np.float32))
    for key, events in SLIDES.items():
        for start, a, b, direction in events:
            ui.place(fx, start - 0.04, ui.swish(int(start * 10), 0.55), 0.3, -0.45 if key == "L" else 0.45)
    ui.place(fx, OV_OPEN - 0.05, ui.swish(91, 0.75), 0.28)
    ui.place(fx, OV_CLOSE - 0.05, ui.swish(92, 0.6), 0.22)
    for tk, pan in [(TILE_DRAG[1], -0.4), (WIN_DRAG[1], 0.4), (KEY_PRESS, 0.0)]:
        ui.place(fx, tk, ui.click(), 0.12, pan)
    ui.place(fx, END - 0.9, ui.swish(93, 0.9), 0.22)
    fx = fx + np.stack([ui.reverb(fx[:, 0], 1.2, 9), ui.reverb(fx[:, 1], 1.2, 10)], axis=1) * 0.2
    mix = (music + drums + fx)[: int(DURATION * SR)]
    t = np.arange(len(mix)) / SR
    mix *= (np.minimum(1, t / 0.6) * np.minimum(1, (DURATION - t) / 1.6))[:, None]
    return ui.master(mix)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        times = [float(a) for a in sys.argv[2:]] or [2.5, 7.0, 11.8, 16.6, 19.6, 22.5, 27.3, 30.2, 32.6, 38.8, 44.0]
        for tt in times:
            render(tt).save(HERE / ("preview-%04.1f.png" % tt))
    else:
        ui.encode(render, DURATION, soundtrack(), [
            (OUT / "SplitDesk-film.mp4", (W, H), 17, 256000),
            (OUT / "SplitDesk-film-720p.mp4", (1280, 720), 25, 160000),
        ])
        render(12.6).save(OUT / "SplitDesk-film-poster.png")
        print("done")
