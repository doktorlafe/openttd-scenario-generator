import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from .terrain import to_gray
from .towns import Town, towns_to_json_obj

STOPS = [(0.0, (60, 130, 70)), (0.25, (110, 160, 80)), (0.5, (170, 160, 100)),
         (0.75, (130, 110, 90)), (0.9, (200, 200, 200)), (1.0, (255, 255, 255))]


def write_heightmap(hf, path: Path):
    Image.fromarray(to_gray(hf), mode="L").save(path)


def write_towns(towns: list[Town], path: Path):
    path.write_text(json.dumps(towns_to_json_obj(towns), ensure_ascii=False, indent=2), encoding="utf-8")


def write_preview(hf: np.ndarray, towns: list[Town], path: Path, scale: int = 1):
    h, w = hf.shape
    img = np.zeros((h, w, 3), dtype=np.float64)
    xs = [s[0] for s in STOPS]
    for c in range(3):
        img[..., c] = np.interp(hf, xs, [s[1][c] for s in STOPS])
    img[hf <= 0] = (40, 80, 160)
    im = Image.fromarray(img.astype(np.uint8), "RGB")
    if scale != 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    d = ImageDraw.Draw(im)
    for t in towns:
        px, py = t.x * (w - 1) * scale, t.y * (h - 1) * scale
        r = 4 if t.city else 2
        d.ellipse([px - r, py - r, px + r, py + r], fill=(220, 30, 30) if t.city else (250, 220, 40),
                  outline=(0, 0, 0))
    im.save(path)
