"""
Grades the renders from render_hero.py and saves them for the web.

    python web/tools/grade_hero.py RENDER_DIR
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "static" / "img"

for shape, size in (("wide", (2304, 1296)), ("tall", (1080, 2000))):
    back = Image.open(Path(sys.argv[1]) / f"{shape}-back.png").convert("RGB").resize(size, Image.LANCZOS)
    # A soft bloom from the lamps, as a lens would give.
    bright = back.point(lambda v: max(0, v - 215) * 5).filter(ImageFilter.GaussianBlur(size[1] / 40))
    back = ImageChops.screen(back, bright.point(lambda v: int(v * 0.6)))
    # Fine grain keeps the blurred sky from banding.
    pixels = np.asarray(ImageEnhance.Color(back).enhance(1.08), dtype=float)
    pixels = pixels + np.random.default_rng(1).normal(0, 1.6, pixels.shape[:2])[..., None]
    Image.fromarray(pixels.clip(0, 255).astype(np.uint8)).save(OUT / f"scene-{shape}-back.webp", quality=88, method=6)

    front = Image.open(Path(sys.argv[1]) / f"{shape}-tapper.png").convert("RGBA").resize(size, Image.LANCZOS)
    alpha = front.getchannel("A")
    front = ImageEnhance.Brightness(ImageEnhance.Color(front.convert("RGB")).enhance(1.35)).enhance(1.08)
    front.putalpha(alpha)
    front.save(OUT / f"scene-{shape}-tapper.webp", quality=86, method=6)
