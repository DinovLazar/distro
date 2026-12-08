#!/usr/bin/env python3
"""Draws the frames of Wisp's boot screen (D-7.05-1): the Wisp mark with its
blue dot breathing, for Plymouth's two-step plugin (throbber-0001.png ...).

Run from the repo root (needs Pillow, a dev tool only, never in the image):
    python3 design/boot/src/plymouth-frames.py
It writes system_files/usr/share/plymouth/themes/wisp/throbber-*.png and
design/boot/preview.png. The geometry is design/logo/wisp-mark-on-dark.svg's.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "system_files/usr/share/plymouth/themes/wisp"
SIZE = 128          # the mark's size on screen, in pixels
SS = 4              # drawn 4 times larger, then scaled down for smooth edges
FRAMES = 48         # Plymouth plays a throbber at about 30 frames a second: 1.6 s a breath
LOW = 0.18          # the dot's faintest point
CHEVRON = (0xF1, 0xF2, 0xF6)
DOT = (0x4F, 0x6B, 0xFF)


def frame(alpha: float) -> Image.Image:
    s = SIZE * SS / 512           # the SVG's viewBox is 512 wide
    img = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(118 * s, 132 * s), (262 * s, 256 * s), (118 * s, 380 * s)]
    w = 66 * s
    d.line(pts, fill=CHEVRON + (255,), width=round(w), joint="curve")
    for x, y in (pts[0], pts[2]):  # round line caps
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=CHEVRON + (255,))
    dot = Image.new("RGBA", img.size, (0, 0, 0, 0))
    r = 44 * s
    ImageDraw.Draw(dot).ellipse((374 * s - r, 376 * s - r, 374 * s + r, 376 * s + r),
                                fill=DOT + (round(255 * alpha),))
    img = Image.alpha_composite(img, dot)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("throbber-*.png"):
        old.unlink()
    frames = []
    for i in range(FRAMES):
        # Full at the start of each breath, faintest halfway, eased both ways
        t = i / FRAMES
        alpha = LOW + (1 - LOW) * (0.5 + 0.5 * math.cos(2 * math.pi * t))
        im = frame(alpha)
        im.save(OUT / f"throbber-{i + 1:04d}.png", optimize=True)
        frames.append(im)
    # A preview strip on black: full, halfway, faintest
    strip = Image.new("RGB", (SIZE * 3 + 80, SIZE + 40), (0, 0, 0))
    for n, i in enumerate((0, FRAMES // 4, FRAMES // 2)):
        strip.paste(frames[i], (20 + n * (SIZE + 20), 20), frames[i])
    strip.save(ROOT / "design/boot/preview.png", optimize=True)
    print(f"{FRAMES} frames in {OUT}")


if __name__ == "__main__":
    main()
