#!/usr/bin/env python3
"""Render palette-only skill and link badges to assets/badges/*.png.

Shields.io paints its label white (#fff), which is outside the brand palette,
so these badges are drawn here instead. Label text is Warm Ivory #F6EFE6 in
Poppins SemiBold. Logos are Simple Icons, recolored to the same ivory.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(__file__).resolve().parent
FONTS = SRC / "fonts"
ICONS = SRC / "icons"
OUT_DIR = ROOT / "badges"
FONT = FONTS / "Poppins-SemiBold.ttf"

IVORY = "#F6EFE6"
CHROMA = (0, 255, 0)
SCALE = 2  # render at 2x so the PNGs stay sharp when GitHub displays them at 24px

# (filename, label, background hex, simple-icons slug or None)
BADGES = [
    ("python", "Python", "4A1C2C", "python"),
    ("fastapi", "FastAPI", "7A2E4A", "fastapi"),
    ("react", "React", "4A1C2C", "react"),
    ("postgresql", "PostgreSQL", "4A6A8A", "postgresql"),
    ("supabase", "Supabase", "7A2E4A", "supabase"),
    ("rag", "RAG", "B83A6B", None),
    ("pgvector", "pgvector", "4A1C2C", None),
    ("sqlalchemy", "SQLAlchemy", "7A2E4A", None),
    ("streamlit", "Streamlit", "4A1C2C", "streamlit"),
    ("gemini", "Gemini", "7A2E4A", "googlegemini"),
    ("linkedin", "LinkedIn", "4A1C2C", "linkedin"),
    ("upwork", "Upwork", "7A2E4A", "upwork"),
    ("whatsapp", "WhatsApp", "4A1C2C", "whatsapp"),
    ("instagram", "Instagram", "7A2E4A", "instagram"),
    # Text only. The GitHub Pages mark is a wordmark and turns into a smudge at badge size.
    ("portfolio", "Portfolio", "B83A6B", None),
]


def ensure_font() -> None:
    if FONT.exists() and FONT.stat().st_size > 1000:
        return
    raise SystemExit(f"missing {FONT}; run generate_banner.py first so Poppins is downloaded")


def fetch_icon(slug: str) -> str:
    ICONS.mkdir(parents=True, exist_ok=True)
    dest = ICONS / f"{slug}.svg"
    if not dest.exists() or dest.stat().st_size < 50:
        url = f"https://cdn.jsdelivr.net/npm/simple-icons@13.15.0/icons/{slug}.svg"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            dest.write_bytes(response.read())
    svg = dest.read_text()
    if "<svg" not in svg:
        raise SystemExit(f"{dest} is not an SVG")
    return svg


def badge_html(label: str, background: str, svg: str | None) -> str:
    icon = ""
    if svg:
        icon = f'<span class="icon">{svg}</span>'
    return (
        f'<div class="badge" style="background:#{background}">'
        f"{icon}<span class=\"label\">{label}</span></div>"
    )


def build_page() -> str:
    items = []
    for _name, label, background, slug in BADGES:
        svg = fetch_icon(slug) if slug else None
        items.append(badge_html(label, background, svg))
    badges = "\n".join(items)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: "Poppins";
    src: url("{FONT.as_uri()}") format("truetype");
    font-weight: 600;
    font-style: normal;
    font-display: block;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    background: #00ff00;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    padding: 10px;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    height: 24px;
    padding: 0 9px;
    gap: 6px;
    color: {IVORY};
    font-family: "Poppins", sans-serif;
    font-weight: 600;
    font-size: 12px;
    letter-spacing: 0.01em;
    line-height: 1;
    white-space: nowrap;
    -webkit-font-smoothing: antialiased;
    text-rendering: geometricPrecision;
  }}
  .icon {{ display: flex; width: 13px; height: 13px; }}
  .icon svg {{ width: 13px; height: 13px; fill: {IVORY}; display: block; }}
  .icon svg path {{ fill: {IVORY}; }}
</style>
</head>
<body>
{badges}
</body>
</html>
"""


def find_chrome() -> str:
    from shutil import which

    for name in ("google-chrome", "google-chrome-stable", "chromium"):
        found = which(name)
        if found:
            return found
    raise SystemExit("headless Chrome was not found")


def screenshot(html_path: Path, png_path: Path) -> None:
    if png_path.exists():
        png_path.unlink()
    cmd = [
        find_chrome(),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        "--disable-lcd-text",
        f"--force-device-scale-factor={SCALE}",
        "--window-size=640,560",
        "--default-background-color=00000000",
        f"--screenshot={png_path}",
        html_path.as_uri(),
    ]
    proc = subprocess.Popen(cmd, start_new_session=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        if png_path.exists() and png_path.stat().st_size > 1000:
            time.sleep(0.3)
            break
        time.sleep(0.15)
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    if not png_path.exists():
        raise SystemExit("Chrome did not write the badge sheet")


def crop_badges(sheet: Image.Image) -> list[Image.Image]:
    pixels = sheet.convert("RGB")
    width, height = pixels.size
    rows = []
    in_run = False
    start = 0
    for y in range(height):
        hit = any(pixels.getpixel((x, y)) != CHROMA for x in range(0, width, 2))
        if hit and not in_run:
            start = y
            in_run = True
        elif not hit and in_run:
            rows.append((start, y))
            in_run = False
    if in_run:
        rows.append((start, height))
    if len(rows) != len(BADGES):
        raise SystemExit(f"expected {len(BADGES)} badges on the sheet, found {len(rows)}")
    crops = []
    for top, bottom in rows:
        left = 0
        right = width
        # trim chroma from the sides of this row
        for x in range(width):
            if any(pixels.getpixel((x, y)) != CHROMA for y in range(top, bottom)):
                left = x
                break
        for x in range(width - 1, -1, -1):
            if any(pixels.getpixel((x, y)) != CHROMA for y in range(top, bottom)):
                right = x + 1
                break
        crops.append(pixels.crop((left, top, right, bottom)))
    return crops


def main() -> None:
    ensure_font()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    page = SRC / "_badges.html"
    sheet_path = SRC / "_badges_sheet.png"
    page.write_text(build_page())
    screenshot(page, sheet_path)
    sheet = Image.open(sheet_path)
    crops = crop_badges(sheet)
    for (name, _label, _bg, _slug), image in zip(BADGES, crops):
        dest = OUT_DIR / f"{name}.png"
        image.save(dest, "PNG")
        print(f"wrote {dest} ({image.size[0]}×{image.size[1]})")
    page.unlink()
    sheet_path.unlink()


if __name__ == "__main__":
    main()
