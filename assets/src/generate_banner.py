#!/usr/bin/env python3
"""Render assets/banner.png (1280×400) from assets/src/banner.html.

Uses headless Chrome so the hook is set in Poppins Bold. Poppins is fetched
from Google Fonts on first run and cached in assets/src/fonts/ (SIL OFL).
"""

from __future__ import annotations

import os
import signal
import struct
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(__file__).resolve().parent
HTML = SRC / "banner.html"
FONTS = SRC / "fonts"
OUT = ROOT / "banner.png"

WIDTH, HEIGHT = 1280, 400

POPPINS = {
    "Poppins-Regular.ttf": "https://fonts.gstatic.com/s/poppins/v24/pxiEyp8kv8JHgFVrFJA.ttf",
    "Poppins-Medium.ttf": "https://fonts.gstatic.com/s/poppins/v24/pxiByp8kv8JHgFVrLGT9V1s.ttf",
    "Poppins-Bold.ttf": "https://fonts.gstatic.com/s/poppins/v24/pxiByp8kv8JHgFVrLCz7V1s.ttf",
}

CHROME_CANDIDATES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
)


def ensure_fonts() -> None:
    FONTS.mkdir(parents=True, exist_ok=True)
    for name, url in POPPINS.items():
        dest = FONTS / name
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        print(f"downloading {name}")
        urllib.request.urlretrieve(url, dest)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit(f"{path} is not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def find_chrome() -> str:
    from shutil import which

    for name in CHROME_CANDIDATES:
        found = which(name)
        if found:
            return found
    raise SystemExit("headless Chrome was not found")


def render() -> None:
    chrome = find_chrome()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        "--virtual-time-budget=4000",
        f"--window-size={WIDTH},{HEIGHT}",
        "--default-background-color=00000000",
        f"--screenshot={OUT}",
        HTML.as_uri(),
    ]
    # Headless Chrome sometimes stays up after writing the screenshot.
    proc = subprocess.Popen(cmd, start_new_session=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        if OUT.exists() and OUT.stat().st_size > 1000:
            time.sleep(0.3)
            break
        time.sleep(0.15)
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    width, height = png_size(OUT)
    if (width, height) != (WIDTH, HEIGHT):
        # Chrome occasionally pads the viewport. Crop the top-left to the banner.
        try:
            from PIL import Image
        except ImportError as exc:
            raise SystemExit(
                f"screenshot is {width}×{height}, expected {WIDTH}×{HEIGHT}, and Pillow is not installed"
            ) from exc
        image = Image.open(OUT).convert("RGBA")
        image.crop((0, 0, WIDTH, HEIGHT)).save(OUT, "PNG")
        width, height = png_size(OUT)
    if (width, height) != (WIDTH, HEIGHT):
        raise SystemExit(f"banner is {width}×{height}, expected {WIDTH}×{HEIGHT}")
    print(f"wrote {OUT} ({width}×{height})")


def main() -> None:
    ensure_fonts()
    render()


if __name__ == "__main__":
    main()
