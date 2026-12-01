"""Generic artwork for the proof: either the user's own picture or a procedural landscape."""
from __future__ import annotations

import colorsys
import math
import secrets

from PIL import Image, ImageDraw, ImageFilter, ImageOps


def _rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
    return int(r * 255), int(g * 255), int(b * 255)


def generate_landscape(width: int = 1800, height: int = 1200) -> Image.Image:
    """Layered hills under a gradient sky. Random every time, no external assets."""
    rnd = secrets.SystemRandom()
    hue = rnd.random()
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    top, bottom = _rgb(hue + 0.55, 0.45, 0.55), _rgb(hue + 0.08, 0.35, 0.98)
    for y in range(height):
        t = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))

    sun = Image.new("L", (width, height), 0)
    sx, sy, sr = rnd.uniform(0.2, 0.8) * width, rnd.uniform(0.2, 0.4) * height, height * 0.09
    ImageDraw.Draw(sun).ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=235)
    img.paste(Image.new("RGB", img.size, _rgb(hue + 0.1, 0.25, 1.0)), mask=sun.filter(ImageFilter.GaussianBlur(height * 0.02)))

    layers = rnd.randint(4, 6)
    for i in range(layers):
        t = (i + 1) / layers
        base = height * (0.45 + 0.42 * t)
        waves = [(rnd.uniform(0.5, 3.5), rnd.uniform(0, 6.28), rnd.uniform(0.02, 0.07)) for _ in range(3)]
        pts = [(0, height)]
        for x in range(0, width + 10, 10):
            y = base - sum(a * height * math.sin(x / width * f * 6.28 + p) for f, p, a in waves)
            pts.append((x, y))
        pts.append((width, height))
        draw.polygon(pts, fill=_rgb(hue + 0.3 + 0.05 * i, 0.35 + 0.1 * t, 0.85 - 0.55 * t))
    return img.filter(ImageFilter.GaussianBlur(1.2))


def load_cover(path: str, width: int, height: int) -> Image.Image:
    """Load a user picture and crop it to the target aspect ratio."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return ImageOps.fit(img, (width, height), Image.LANCZOS)
