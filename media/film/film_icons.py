"""Line icons for the feature cards (drawn at 4x and downsampled)."""
from PIL import Image, ImageDraw

import ui

ACCENT = ui.ACCENT


def icon(kind, size=64):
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
            lift = s * 0.04 if i == 1 else 0
            d.ellipse((x - s * 0.07, s * 0.35 - lift, x + s * 0.07, s * 0.49 - lift), fill=c)
        d.line((s * 0.22, s * 0.70, s * 0.78, s * 0.70), fill=c, width=lw)
        d.polygon([(s * 0.16, s * 0.70), (s * 0.28, s * 0.62), (s * 0.28, s * 0.78)], fill=c)
    elif kind == "spring":
        pts = [(s * (0.12 + 0.76 * (i / 59)), s * (0.80 - 0.62 * ui.spring(i / 59))) for i in range(60)]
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
