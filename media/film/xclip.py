"""Soundtrack + encode for the 24-second "Windows vs SplitDesk" clip.

The picture comes from docs/clip.html, captured frame by frame with capture_clip.py.
Usage: python xclip.py <frames_dir>
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import ui
from ui import SR, place, kick, hat, clap, swish, click, tone_epiano, tone_pluck, reverb, lowpass, master, encode

DURATION = 24.0
BPM = 120
BEAT = 60 / BPM

# timeline (seconds) - must match docs/assets/clip.js
TITLE_WORDS = (0.35, 0.5)
W_SWIPE = 4.2
PUSH = 8.75
S_SWIPE_L = 10.6
S_SWIPE_M = 14.8
S_OV = 17.5
S_PICK = 19.65
END_LOGO = 20.85


def chord(buf, t0, notes, length, vel, gain=0.16):
    for i, m in enumerate(notes):
        place(buf, t0 + i * 0.012, tone_epiano(m, length, vel), gain, pan=(i - len(notes) / 2) * 0.18)


def score():
    n = int(DURATION * SR)
    music = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    sfx = np.zeros((n, 2), np.float32)

    # chords: two-bar loop, brighter once SplitDesk appears
    progression = [(53, 57, 60, 64), (57, 60, 64, 67), (50, 57, 60, 65), (55, 59, 62, 67)]
    bar = 4 * BEAT
    t = 0.0
    k = 0
    while t < 20.6:
        notes = progression[k % 4]
        vel = 0.75 if t < PUSH else 0.9
        chord(music, t, notes, bar * 1.1, vel)
        place(music, t, tone_pluck(notes[0] - 12, bar, 0.9), 0.20)
        t += bar
        k += 1
    # end chord
    chord(music, END_LOGO, (53, 60, 64, 69, 72), 3.2, 1.0, gain=0.2)
    place(music, END_LOGO, tone_pluck(41, 3.0, 1.0), 0.25)
    # high plucks arpeggio in the SplitDesk part
    arp = (72, 76, 79, 84)
    beat_t = PUSH + 0.5
    i = 0
    while beat_t < 20.4:
        place(music, beat_t, tone_pluck(arp[i % 4], 0.5, 0.5), 0.07, pan=0.3 if i % 2 else -0.3)
        beat_t += BEAT / 2
        i += 1

    # drums: enter after the title, fuller after the push
    beat_t = 2.0
    i = 0
    while beat_t < 20.5:
        place(drums, beat_t, kick(), 0.55 if beat_t > PUSH else 0.42)
        place(drums, beat_t + BEAT / 2, hat(i), 0.10, pan=0.25)
        if beat_t > PUSH and i % 2 == 1:
            place(drums, beat_t, clap(100 + i), 0.16)
        beat_t += BEAT
        i += 1

    # sound effects
    for j, tw in enumerate(TITLE_WORDS):
        place(sfx, tw, click(1800 + 500 * j), 0.18)
    for ts in (W_SWIPE, S_SWIPE_L, S_SWIPE_M):
        place(sfx, ts - 0.32, swish(int(ts * 10), 0.55, rise=True), 0.55)
    # Windows: a low "uh-oh" when the call disappears
    place(sfx, W_SWIPE + 0.3, tone_pluck(43, 0.6, 1.0), 0.28)
    place(sfx, W_SWIPE + 0.42, tone_pluck(42, 0.7, 1.0), 0.24)
    # SplitDesk: a bright confirmation
    for j, m in enumerate((79, 84)):
        place(sfx, S_SWIPE_L + 0.35 + j * 0.09, tone_pluck(m, 0.6, 0.8), 0.13)
    place(sfx, PUSH - 0.1, swish(77, 0.9, rise=True), 0.7)
    place(sfx, S_OV - 0.4, swish(91, 0.7, rise=True), 0.5)
    place(sfx, S_PICK, click(2600), 0.3)
    place(sfx, 20.3, swish(55, 0.8, rise=True), 0.5)
    for j, m in enumerate((84, 88, 91)):
        place(sfx, END_LOGO + 0.05 + j * 0.07, tone_pluck(m, 1.2, 0.7), 0.10)

    # side-chain the music under the kicks
    duck = np.ones(n, np.float32)
    beat_t = 2.0
    while beat_t < 20.5:
        s0 = int(beat_t * SR)
        length = int(0.22 * SR)
        env = 1 - 0.35 * np.exp(-np.arange(length) / SR * 14)
        duck[s0:s0 + length] = np.minimum(duck[s0:s0 + length], env[: max(0, min(length, n - s0))])
        beat_t += BEAT
    music *= duck[:, None]

    wet = np.stack([reverb(music[:, 0], 1.6, 1), reverb(music[:, 1], 1.6, 2)], axis=1)
    mix = music + 0.25 * wet + drums + sfx
    fade_in = np.clip(np.arange(n) / (0.05 * SR), 0, 1)
    fade_out = np.clip((DURATION * SR - np.arange(n)) / (1.2 * SR), 0, 1)
    mix *= (fade_in * fade_out)[:, None]
    return master(mix.astype(np.float32), target_rms_db=-15.0, ceiling_db=-1.5)


def main():
    frames = Path(sys.argv[1])
    out_dir = Path(__file__).resolve().parents[1]
    audio = score()

    def render(t):
        n = min(int(round(t * ui.FPS)), int(DURATION * ui.FPS) - 1)
        return Image.open(frames / f"f{n:04d}.jpg").convert("RGB")

    encode(render, DURATION, audio, [
        (out_dir / "SplitDesk-vs-Windows.mp4", (1920, 1080), 18, 192000),
        (out_dir / "SplitDesk-vs-Windows-720p.mp4", (1280, 720), 21, 160000),
    ])
    Image.open(frames / "f0400.jpg").save(out_dir / "SplitDesk-vs-Windows-poster.jpg", quality=90)
    print("done", flush=True)


if __name__ == "__main__":
    main()
