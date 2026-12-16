"""SplitDesk product film - modern, fast cut (30 s, 1080p, 124 BPM).

Every cut lands on the beat; motion-blurred push / zoom transitions; kinetic type; a camera that
never sits still; overlapping actions; a punchy, side-chained score.

    python film.py            -> ../SplitDesk-film.mp4, ../SplitDesk-film-720p.mp4, ../SplitDesk-film-poster.png
    python film.py --preview  -> preview stills
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui
from ui import (W, H, FPS, SR, K, INK, INK2, INK3, ACCENT, WHITE, clamp, smooth, smoother, ease_out, spring, window,
                lerp, put, text_img, kinetic, letters)

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
BPM = 124
B = 60 / BPM                      # one beat
DURATION = 62 * B                 # 30.0 s
TRANS = 0.42                      # transition length (s)

LAP = (170, 400, 660, 371)
MON = (900, 250, 880, 495)
LAP_DOTS = (500, 880)
MON_DOTS = (1340, 948)
SLIDE = 0.45                      # the app's real slide length


def b(x):
    return x * B


# ============================================================================== shared device scene
def to_frame(rect, cam):
    z, cx, cy = cam
    x, y, w, h = rect
    return ((x - cx) * z + W / 2, (y - cy) * z + H / 2, w * z, h * z)


def to_pt(p, cam):
    z, cx, cy = cam
    return ((p[0] - cx) * z + W / 2, (p[1] - cy) * z + H / 2)


def slide_state(events, tl):
    cur = events[0][1] if events else 0
    for start, a, bb, direction in events:
        if tl >= start + SLIDE:
            cur = bb
        elif tl >= start:
            return ("slide", a, bb, spring((tl - start) / SLIDE), direction)
        else:
            cur = a
            break
    return ("static", cur)


def state_index(s):
    return s[1] if s[0] == "static" else s[1] + (s[2] - s[1]) * s[3]


def screen_from_state(key, s, tray=None):
    if s[0] == "static":
        return ui.desktop_image(key, s[1], tray)
    return ui.slide_image(key, s[1], s[2], s[3], s[4], tray)


def blurred_if_moving(fn, tl, moving_now, samples=9):
    return ui.blur_frames(fn, tl, samples) if moving_now else fn(tl)


def device_scene(frame, cam, scr_l, scr_r, dots_l, dots_r, dots_vis=1.0, rise=0.0, alpha=1.0):
    lap, mon = to_frame(LAP, cam), to_frame(MON, cam)
    ui.draw_monitor(frame, mon[0], mon[1] + rise, mon[2], mon[3], scr_r, alpha)
    ui.draw_laptop(frame, lap[0], lap[1] + rise, lap[2], lap[3], scr_l, alpha)
    dv = dots_vis * alpha * (1 - smooth((cam[0] - 1.0) / 0.1))
    a, c = to_pt(LAP_DOTS, cam), to_pt(MON_DOTS, cam)
    ui.page_dots(frame, a[0], a[1] + rise, 4, dots_l, dv)
    ui.page_dots(frame, c[0], c[1] + rise, 4, dots_r, dv)


def gesture(frame, cam, tl, start, direction, alpha=1.0):
    g = (tl - start) / 0.5
    if -0.5 <= g <= 1.5:
        vis = window(tl, start - 0.2, start + 0.75, 0.18, 0.22) * alpha * (1 - smooth((cam[0] - 1.0) / 0.1))
        p = to_pt((500, 975), cam)
        ui.gesture_chip(frame, p[0], p[1], direction, clamp(g), vis, scale=0.9)


def drift(tl, dur, z0=1.0, z1=1.035, cx0=960, cy0=540, cx1=960, cy1=540):
    u = smoother(tl / dur)
    return (lerp(z0, z1, u), lerp(cx0, cx1, u), lerp(cy0, cy1, u))


def punch(cam, tl, at, amount=0.025, length=0.35):
    """A small, quick push-in on an action."""
    p = (tl - at) / length
    if 0 <= p <= 1:
        k = math.sin(math.pi * p) * amount
        return (cam[0] * (1 + k), cam[1], cam[2])
    return cam


def caption(frame, title, sub, tl, t_in, t_out, highlight=None, bottom=False):
    y = 985 if bottom else 104
    px = 48 if bottom else 64
    out = None if t_out is None else tl - t_out
    kinetic(frame, title, px, W / 2, y, tl - t_in, out, 650, highlight=highlight)
    if sub:
        vis = clamp((tl - t_in - 0.25) / 0.35) * (1 - clamp((tl - t_out) / 0.25) if t_out is not None else 1)
        rise = (1 - ease_out((tl - t_in - 0.25) / 0.5)) * 14
        put(frame, text_img(sub, 30, 400, INK2), W / 2, y + 66 + rise, vis)


def stage(t):
    return ui.STAGE[int(t * FPS) % 3].copy()


# ============================================================================== shots
def shot_hook(t, tl, dur):
    f = stage(t)
    kinetic(f, "You have two screens.", 96, W / 2, 478, tl - 0.05, None, 680)
    kinetic(f, "Windows treats them as one.", 96, W / 2, 596, tl - 0.75, None, 680, color=INK3, highlight=["one"])
    return f


PROBLEM_SLIDE = 1.25


def shot_problem(t, tl, dur):
    f = stage(t)
    cam = drift(tl, dur, 1.0, 1.04)
    cam = punch(cam, tl, PROBLEM_SLIDE, 0.02)
    ev = [(PROBLEM_SLIDE, 0, 1, 1)]
    s = slide_state(ev, tl)
    moving = s[0] == "slide" or slide_state(ev, tl + 0.02)[0] == "slide"
    scr_l = blurred_if_moving(lambda x: screen_from_state("L", slide_state(ev, x), "%d1" % (round(state_index(slide_state(ev, x))) + 1)), tl, moving)
    scr_r = blurred_if_moving(lambda x: screen_from_state("R", slide_state(ev, x)), tl, moving)
    device_scene(f, cam, scr_l, scr_r, state_index(s), state_index(s))
    gesture(f, cam, tl, PROBLEM_SLIDE - 0.25, "left")
    caption(f, "Swipe once. Both screens move.", None, tl, 0.15, None, highlight=["Both"])
    return f


LOGO = ui.logo(190)


def shot_title(t, tl, dur):
    f = stage(t)
    p = ui.spring_out(tl / 0.55)
    put(f, LOGO, W / 2, 392, clamp(tl / 0.15), 0.6 + 0.4 * p)
    letters(f, "SplitDesk", 150, W / 2, 600, tl - 0.18, 700)
    kinetic(f, "Every display. Its own desktops.", 42, W / 2, 728, tl - 0.75, None, 500, color=INK2, stagger=0.045)
    return f


# ---- the demo: one continuous device shot (switching, then the overview)
D_SLIDES = {"L": [(0.9, 0, 1, 1), (4.75, 1, 2, 1)], "R": [(2.55, 0, 1, 1)]}
D_GEST = [(0.65, "left"), (2.3, "left"), (6.55, "up"), (10.75, "down")]
D_KEY = 4.75
OV_OPEN, OV_CLOSE, OV_LEN = 6.8, 11.0, 0.5
TILE_DRAG = (8.15, 9.0)
WIN_DRAG = (9.55, 10.4)
D_CAM = [   # local time, zoom, cx, cy
    (0.0, 1.0, 960, 540), (6.2, 1.03, 960, 540), (6.6, 1.0, 960, 540), (7.75, 1.0, 960, 540),
    (8.05, 1.42, 500, 562), (9.1, 1.42, 500, 562), (9.45, 1.30, 1340, 470), (10.45, 1.30, 1340, 470), (10.8, 1.0, 960, 540),
    (12.0, 1.02, 960, 540),
]
CURSOR = [(0.0, "L", 520, 250), (1.6, "L", 540, 250), (1.85, "L", 805, 230), (1.86, "R", -6, 230), (2.15, "R", 330, 230),
          (3.3, "R", 340, 240), (3.55, "R", -6, 250), (3.56, "L", 805, 250), (3.85, "L", 560, 250), (12.5, "L", 560, 250)]


def d_camera(tl):
    for i in range(len(D_CAM) - 1):
        a, c = D_CAM[i], D_CAM[i + 1]
        if a[0] <= tl <= c[0]:
            u = smoother((tl - a[0]) / (c[0] - a[0]))
            z = lerp(a[1], c[1], u)
            if a[1] > 1.1 and c[1] > 1.1:
                z *= 1 - 0.18 * math.sin(math.pi * u) ** 2
            return (z, lerp(a[2], c[2], u), lerp(a[3], c[3], u))
    return D_CAM[-1][1:] if tl > D_CAM[-1][0] else D_CAM[0][1:]


def ov_t(tl):
    if tl < OV_OPEN:
        return 0.0
    if tl < OV_CLOSE:
        return spring((tl - OV_OPEN) / OV_LEN)
    return 1 - spring((tl - OV_CLOSE) / 0.42)


def in_ov(tl):
    return OV_OPEN - 0.03 <= tl <= OV_CLOSE + 0.45


def d_dots(key, tl):
    v = state_index(slide_state(D_SLIDES[key], tl))
    if key == "L" and tl >= TILE_DRAG[1]:
        v = 2 - smooth((tl - TILE_DRAG[1]) / 0.3)
    return v


def d_tray(tl):
    return "%d%d" % (round(d_dots("L", tl)) + 1, round(d_dots("R", tl)) + 1)


def d_cursor(tl):
    for i in range(len(CURSOR) - 1):
        a, c = CURSOR[i], CURSOR[i + 1]
        if a[0] <= tl < c[0]:
            if a[1] != c[1]:
                return a[1], (a[2], a[3])
            u = smoother((tl - a[0]) / (c[0] - a[0]))
            return a[1], (lerp(a[2], c[2], u), lerp(a[3], c[3], u))
    return "L", (560, 250)


def d_overview_l(tl):
    ov = ov_t(tl)
    order = (0, 1, 2, 3) if tl < TILE_DRAG[1] else (1, 2, 0, 3)
    pos, lifted, cur = None, None, (560, 250)
    if TILE_DRAG[0] <= tl < TILE_DRAG[1]:
        p = smoother((tl - TILE_DRAG[0] - 0.08) / (TILE_DRAG[1] - TILE_DRAG[0] - 0.2))
        s0, s2 = ui.tile_rect(0), ui.tile_rect(2)
        dx = lerp(s0[0], s2[0], p)
        others = [1, 2, 3]
        others.insert(max(0, min(3, int(round((dx - s0[0]) / (ui.TILE_W + ui.TILE_GAP))))), 0)
        pos = {d: ui.tile_rect(i) for i, d in enumerate(others) if d != 0}
        pos[0] = (dx, s0[1], ui.TILE_W, ui.TILE_H)
        lifted = 0
        cur = (dx + ui.TILE_W * 0.55, ui.TILE_TOP + ui.TILE_H * 0.6)
    elif TILE_DRAG[0] - 0.45 <= tl < TILE_DRAG[0]:
        p = smoother((tl - TILE_DRAG[0] + 0.45) / 0.45)
        s0 = ui.tile_rect(0)
        cur = (lerp(560, s0[0] + ui.TILE_W * 0.55, p), lerp(250, ui.TILE_TOP + ui.TILE_H * 0.6, p))
    elif tl >= TILE_DRAG[1]:
        e = ui.tile_rect(2)
        cur = (e[0] + ui.TILE_W * 0.55, ui.TILE_TOP + ui.TILE_H * 0.6)
        if tl > WIN_DRAG[0] - 0.4:
            cur = None
    img = ui.overview_image("L", 2, ov, order, pos, None, lifted, tray=d_tray(tl))
    return ui.draw_cursor(img, (cur[0] * K, cur[1] * K)) if cur else img


def d_overview_r(tl):
    ov = ov_t(tl)
    D = ui.DESKTOPS["R"]
    saved1, saved3 = list(D[1]), list(D[3])
    figma = saved1[1]
    hidden, dragged, high, cur = None, None, None, None
    g = ui.grid_rects(saved1)[1]
    if tl >= WIN_DRAG[1]:
        D[1], D[3] = [saved1[0]], [figma]
    if WIN_DRAG[0] - 0.4 <= tl < WIN_DRAG[0]:
        p = smoother((tl - WIN_DRAG[0] + 0.4) / 0.4)
        cur = (lerp(-6, g[0] + g[2] * 0.5, p), lerp(260, g[1] + g[3] * 0.4, p))
    elif WIN_DRAG[0] <= tl < WIN_DRAG[1]:
        p = smoother((tl - WIN_DRAG[0]) / (WIN_DRAG[1] - WIN_DRAG[0]))
        tgt = ui.tile_rect(3)
        sx, sy = g[0] + g[2] * 0.5, g[1] + g[3] * 0.4
        ex, ey = tgt[0] + ui.TILE_W * 0.5, tgt[1] + ui.TILE_H * 0.5
        cx, cy = lerp(sx, ex, p), lerp(sy, ey, p)
        sc = 1 - 0.7 * smooth(p * 1.3)
        hidden, dragged = 1, (1, (cx - g[2] * sc / 2, cy - g[3] * sc * 0.4, g[2] * sc, g[3] * sc))
        high = 3 if p > 0.5 else None
        cur = (cx, cy)
    elif WIN_DRAG[1] <= tl < WIN_DRAG[1] + 0.5:
        tgt = ui.tile_rect(3)
        cur = (tgt[0] + ui.TILE_W * 0.5, tgt[1] + ui.TILE_H * 0.5)
    img = ui.overview_image("R", 1, ov, (0, 1, 2, 3), None, high, None, hidden, dragged)
    D[1], D[3] = saved1, saved3
    return ui.draw_cursor(img, (cur[0] * K, cur[1] * K)) if cur else img


def d_screen_raw(key, tl):
    if in_ov(tl):
        return d_overview_l(tl) if key == "L" else d_overview_r(tl)
    s = slide_state(D_SLIDES[key], tl)
    img = screen_from_state(key, s, d_tray(tl) if key == "L" else None)
    disp, pos = d_cursor(tl)
    if disp == key and tl < OV_OPEN:
        img = ui.draw_cursor(img, (pos[0] * K, pos[1] * K))
    return img


def d_screen(key, tl):
    if (OV_OPEN - 0.03 <= tl <= OV_OPEN + OV_LEN) or (OV_CLOSE - 0.03 <= tl <= OV_CLOSE + 0.42):
        return ui.blur_frames(lambda x: d_screen_raw(key, x), tl, 4)
    s0, s1 = slide_state(D_SLIDES[key], tl - 0.02), slide_state(D_SLIDES[key], tl + 0.02)
    if s0[0] == "slide" or s1[0] == "slide":
        return ui.blur_frames(lambda x: d_screen_raw(key, x), tl, 9)
    return d_screen_raw(key, tl)


def shot_demo(t, tl, dur):
    f = stage(t)
    cam = d_camera(tl)
    for at in (0.9, 2.55, 4.75):
        cam = punch(cam, tl, at, 0.018)
    device_scene(f, cam, d_screen("L", tl), d_screen("R", tl), d_dots("L", tl), d_dots("R", tl))
    for start, direction in D_GEST:
        gesture(f, cam, tl, start, direction)
    # "stays put" chip on the monitor while the laptop slides
    vis = window(tl, 1.15, 2.1, 0.2, 0.25)
    if vis > 0:
        x, y, w, h = to_frame(MON, cam)
        label = text_img("Stays put", 26, 600, WHITE)
        pw, ph = label.width + 40, 50
        yy = y + h * 0.5 + (1 - ease_out((tl - 1.15) / 0.3)) * 10
        put(f, ui.rounded((pw, ph), ph / 2, (20, 22, 28, 215)), x + w / 2, yy, vis)
        put(f, label, x + w / 2, yy, vis)
    caption(f, "Swipe one screen.", None, tl, 0.1, 1.95)
    caption(f, "The other stays put.", None, tl, 2.0, 3.85, highlight=["stays", "put."])
    caption(f, "Or press", None, tl, 3.9, 6.05)
    kv = window(tl, 4.05, 6.05, 0.3, 0.25)
    if kv > 0:
        press = 0.0
        if D_KEY - 0.08 <= tl <= D_KEY + 0.28:
            press = smooth((tl - D_KEY + 0.08) / 0.08) if tl < D_KEY else 1 - smooth((tl - D_KEY) / 0.28)
        ui.keycap_row(f, W / 2, 198, ["Ctrl", "Alt", "\u2192"], kv, press, 0.95)
    caption(f, "Swipe up. See everything.", None, tl, 6.15, 7.85, highlight=["everything."])
    caption(f, "Drag to rearrange.", None, tl, 8.0, 9.3, bottom=True)
    caption(f, "Drop windows anywhere.", None, tl, 9.4, 10.7, bottom=True)
    caption(f, "Every screen. Its own desktops.", None, tl, 10.85, None)
    return f


FEATURES = [
    ("displays", "Its own desktops", "Every display switches on its own."),
    ("swipe", "Natural gestures", "Three- and four-finger swipes."),
    ("spring", "Spring animations", "Smooth slides that start instantly."),
    ("grid", "Overview", "See and rearrange every desktop."),
    ("shield", "Never lose a window", "Quit or crash - windows come back."),
    ("code", "Free & open source", "MIT licensed. No admin rights."),
]


def _icons():
    import film_icons
    return {k: film_icons.icon(k) for k, _, _ in FEATURES}


ICONS = None


def shot_features(t, tl, dur):
    global ICONS
    if ICONS is None:
        ICONS = _icons()
    f = stage(t)
    kinetic(f, "Everything you need.", 64, W / 2, 168, tl - 0.05, None, 650)
    cw, ch, gx, gy = 500, 200, 34, 34
    x0 = (W - (3 * cw + 2 * gx)) / 2
    y0 = 310
    for i, (icon, title, sub) in enumerate(FEATURES):
        ts = 0.35 + i * B / 2           # one card every half beat
        lt = tl - ts
        if lt <= 0:
            continue
        p = ui.spring_out(lt / 0.5, 0.6)
        col, row = i % 3, i // 3
        x = x0 + col * (cw + gx)
        y = y0 + row * (ch + gy) + (1 - p) * 40
        vis = clamp(lt / 0.15)
        sh, pad = ui.soft_shadow((cw, ch), 26, 22, 34)
        f.alpha_composite(ui._alpha(sh, vis), (int(x - pad), int(y - pad + 10)))
        f.alpha_composite(ui._alpha(ui.rounded((cw, ch), 26, (255, 255, 255, 255)), vis), (int(x), int(y)))
        put(f, ICONS[icon], x + 36, y + 58, vis, anchor="left")
        put(f, text_img(title, 32, 600), x + 36, y + 122, vis, anchor="left")
        put(f, text_img(sub, 24, 400, INK2), x + 36, y + 160, vis, anchor="left")
    return f


LOGO_S = ui.logo(130)


def shot_end(t, tl, dur):
    f = stage(t)
    p = ui.spring_out(tl / 0.5)
    put(f, LOGO_S, W / 2, 356, clamp(tl / 0.12), 0.6 + 0.4 * p)
    letters(f, "SplitDesk", 124, W / 2, 520, tl - 0.12, 700)
    kinetic(f, "Free and open source for Windows 10 and 11", 36, W / 2, 628, tl - 0.55, None, 400, color=INK2, stagger=0.035)
    lt = tl - 0.95
    if lt > 0:
        q = ui.spring_out(lt / 0.5, 0.5)
        label = text_img("github.com/ChandanYdv0402/SplitDesk", 30, 600, WHITE)
        pw, ph = label.width + 70, 68
        put(f, ui.rounded((pw, ph), ph / 2, ACCENT + (255,)), W / 2, 732 + (1 - q) * 18, clamp(lt / 0.15), 0.9 + 0.1 * q)
        put(f, label, W / 2, 732 + (1 - q) * 18, clamp(lt / 0.15))
    return f


SHOTS = [  # start beat, end beat, shot, transition into this shot
    (0, 5, shot_hook, None),
    (5, 12, shot_problem, "push-up"),
    (12, 18, shot_title, "zoom"),
    (18, 42, shot_demo, "push"),
    (42, 52, shot_features, "push"),
    (52, 62, shot_end, "zoom"),
]


def render_shot(i, t):
    s0, s1, fn, _ = SHOTS[i]
    return fn(t, t - b(s0), b(s1 - s0)).convert("RGB")


def render(t):
    for i, (s0, s1, fn, trans) in enumerate(SHOTS):
        if b(s0) <= t < b(s1) or (i == len(SHOTS) - 1 and t >= b(s0)):
            break
    # transitions centred on each cut
    for j in range(1, len(SHOTS)):
        cut = b(SHOTS[j][0])
        kind = SHOTS[j][3]
        if kind and abs(t - cut) < TRANS / 2:
            u = (t - (cut - TRANS / 2)) / TRANS
            a, c = render_shot(j - 1, t), render_shot(j, t)
            if kind == "zoom":
                out = ui.zoom_through(a, c, u)
            elif kind == "push-up":
                out = ui.push(a, c, u, (0, -1))
            else:
                out = ui.push(a, c, u, (-1, 0))
            return finish(out, t)
    return finish(render_shot(i, t), t)


def finish(img, t):
    fade = smooth(t / 0.25) * (1 - smooth((t - (DURATION - 0.7)) / 0.7))
    if fade < 0.999:
        img = Image.eval(img, lambda c: int(255 - (255 - c) * fade))
    return img


# ============================================================================== score (124 BPM)
def soundtrack():
    n = int((DURATION + 3) * SR)
    music = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    chords = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 66]]   # Am7 Fmaj7 C(add9) G6-ish
    roots = [45, 41, 48, 43]
    beats = int(DURATION / B) + 4
    for beat in range(beats):
        t0 = beat * B
        bar, pos = divmod(beat, 4)
        ch = chords[(bar // 1) % 4] if beat >= 12 else chords[(bar // 2) % 4]
        in_groove = 12 <= beat < 56
        # chord stabs (offbeat pluck chords in the groove, pads before)
        if in_groove:
            for off, vel in ((0.5, 0.75), (1.5, 0.0)):
                if vel:
                    for i, m in enumerate(ch):
                        ui.place(music, t0 + off * B, ui.tone_pluck(m + 12, 0.5, vel * 0.04), 1.0, -0.4 + 0.8 * i / 3)
        if pos == 0:
            length = 4 * B + 0.6
            tt = np.arange(int(length * SR)) / SR
            pad = sum(np.sin(2 * np.pi * ui.hz(m) * tt * (1 + d)) for m in ch for d in (-0.0018, 0.0018))
            pad *= np.minimum(1, tt / 0.25) * np.minimum(1, np.maximum(0, (length - tt) / 0.4))
            ui.place(music, t0, (pad * (0.010 if beat < 12 else 0.008)).astype(np.float32))
        # arpeggio
        if beat < 56:
            for k in range(2):
                idx = [0, 2, 1, 3, 2, 1, 3, 2][(beat * 2 + k) % 8]
                vel = 0.045 if beat < 5 else 0.055
                ui.place(music, t0 + k * B / 2, ui.tone_pluck(ch[idx] + 24, 0.45, vel), 1.0, 0.35 if k else -0.35)
        # drums
        if 5 <= beat < 12 and pos in (0, 2):
            ui.place(drums, t0, ui.kick() * 0.30)
        if in_groove:
            ui.place(drums, t0, ui.kick() * 0.46)
            if pos in (1, 3):
                ui.place(drums, t0, ui.clap(beat) * 0.16, 1.0, 0.05)
            ui.place(drums, t0 + B / 2, ui.hat(beat, 0.16, 18) * 0.05, 1.0, -0.25)     # open hat on the off-beat
            for k in range(4):
                ui.place(drums, t0 + k * B / 4 + (0.012 if k % 2 else 0), ui.hat(beat * 4 + k) * (0.03 if k % 2 else 0.018), 1.0, 0.3)
            # bass: off-beat 8ths
            r = roots[bar % 4]
            for off in (0.5,):
                length = B * 0.42
                tt = np.arange(int(length * SR)) / SR
                s = np.sin(2 * np.pi * ui.hz(r) * tt) + 0.3 * np.sin(4 * np.pi * ui.hz(r) * tt)
                env = (1 - np.exp(-tt * 400)) * np.minimum(1, (length - tt) / 0.02)
                ui.place(music, t0 + off * B, (np.tanh(s * 1.6) * env * 0.2).astype(np.float32))
    # side-chain the music on every kick
    duck = np.ones(n, np.float32)
    for beat in range(12, 56):
        s0 = int(beat * B * SR)
        seg = np.arange(min(n - s0, int(0.32 * SR))) / SR
        duck[s0:s0 + len(seg)] = np.minimum(duck[s0:s0 + len(seg)], 1 - 0.5 * np.exp(-seg / 0.09))
    music = music * 0.85 + np.stack([ui.reverb(music[:, 0], 1.8, 7), ui.reverb(music[:, 1], 1.8, 8)], axis=1) * 0.3
    music *= duck[:, None]
    drums = drums + np.stack([ui.reverb(drums[:, 0], 0.5, 4), ui.reverb(drums[:, 1], 0.5, 5)], axis=1) * 0.08
    # transitions: whoosh into every cut, impact on the title and the end
    for j in range(1, len(SHOTS)):
        cut = b(SHOTS[j][0])
        ui.place(fx, cut - 0.38, ui.swish(j * 13, 0.45), 0.35)
    ui.place(fx, b(12) - 1.6, ui.swish(3, 1.6), 0.35)          # riser into the title
    for at in (b(12), b(52)):
        tt = np.arange(int(1.6 * SR)) / SR
        boom = np.sin(2 * np.pi * np.cumsum(42 + 70 * np.exp(-tt * 9)) / SR) * np.exp(-tt * 3.2)
        shimmer = sum(np.sin(2 * np.pi * ui.hz(m) * tt) * np.exp(-tt * 2.4) for m in (81, 84, 88)) * 0.03
        ui.place(fx, at, (boom * 0.42 + shimmer).astype(np.float32))
    # UI sounds
    ui.place(fx, b(5) + PROBLEM_SLIDE - 0.03, ui.swish(31, 0.4), 0.26)
    for key, evs in D_SLIDES.items():
        for start, a, bb, d in evs:
            ui.place(fx, b(18) + start - 0.03, ui.swish(int(start * 10), 0.4), 0.26, -0.45 if key == "L" else 0.45)
    ui.place(fx, b(18) + OV_OPEN - 0.03, ui.swish(91, 0.55), 0.24)
    ui.place(fx, b(18) + OV_CLOSE - 0.03, ui.swish(92, 0.45), 0.2)
    for at, pan in ((TILE_DRAG[1], -0.4), (WIN_DRAG[1], 0.4), (D_KEY, 0.0)):
        ui.place(fx, b(18) + at, ui.click(), 0.12, pan)
    for i in range(6):
        ui.place(fx, b(42) + 0.35 + i * B / 2, ui.click(3000), 0.05, -0.5 + 0.2 * i)
    fx = fx + np.stack([ui.reverb(fx[:, 0], 1.0, 9), ui.reverb(fx[:, 1], 1.0, 10)], axis=1) * 0.18
    mix = (music + drums + fx)[: int(DURATION * SR)]
    t = np.arange(len(mix)) / SR
    mix *= (np.minimum(1, t / 0.2) * np.minimum(1, (DURATION - t) / 1.2))[:, None]
    return ui.master(mix, target_rms_db=-14.5)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        times = [float(a) for a in sys.argv[2:]] or [1.6, 2.42, 4.2, 5.81, 7.3, 9.5, 11.0, 13.6, 15.6, 18.0, 19.0, 19.9, 22.5, 27.0]
        for tt in times:
            render(tt).save(HERE / ("preview-%05.2f.png" % tt))
    else:
        ui.encode(render, DURATION, soundtrack(), [
            (OUT / "SplitDesk-film.mp4", (W, H), 17, 256000),
            (OUT / "SplitDesk-film-720p.mp4", (1280, 720), 25, 160000),
        ])
        render(b(18) - 0.6).save(OUT / "SplitDesk-film-poster.png")
        print("done")
