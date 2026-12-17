"""Capture docs/clip.html frame by frame with headless Microsoft Edge.

Usage: python capture_clip.py <frames_dir>     then: python xclip.py <frames_dir>
"""
import sys
import time
from pathlib import Path

import cdp

FPS = 30


def main():
    frames = Path(sys.argv[1])
    frames.mkdir(parents=True, exist_ok=True)
    page = (Path(__file__).resolve().parents[2] / "docs" / "clip.html").as_uri() + "?capture"
    browser = cdp.Browser(1920, 1080, profile=str(frames.parent / "edge-capture-profile"))
    browser.ws.sock.settimeout(30)
    browser.goto(page, wait=1.0)
    for _ in range(100):
        if browser.js("window.__ready === true"):
            break
        time.sleep(0.1)
    total = int(round(browser.js("window.__duration") * FPS))
    for n in range(total):
        browser.js(f"window.__seek({n / FPS:.5f})", await_promise=True)
        browser.shot(str(frames / f"f{n:04d}.jpg"), fmt="jpeg", quality=95)
        if n % 120 == 0:
            print("frame", n, "/", total, flush=True)
    browser.close()


if __name__ == "__main__":
    main()
