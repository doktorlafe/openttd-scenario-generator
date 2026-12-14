"""Terrain presets producing a normalised height field in [0, 1] with sea at 0."""
from dataclasses import dataclass
import numpy as np
from .noise import Noise


@dataclass(frozen=True)
class Preset:
    scale: float          # number of noise cells across the longer map side
    land_ratio: float     # target fraction of land tiles
    mountains: float      # weight of ridged mountain noise 0..1
    falloff: float        # strength of edge falloff (0 = none)
    warp: float           # domain warp strength
    relief: float         # exponent applied to land heights (>1 flatter lowlands)


PRESETS = {
    "continent":   Preset(scale=3.0, land_ratio=0.55, mountains=0.45, falloff=1.0, warp=0.7, relief=1.6),
    "archipelago": Preset(scale=6.0, land_ratio=0.30, mountains=0.30, falloff=0.6, warp=0.9, relief=1.4),
    "highlands":   Preset(scale=4.0, land_ratio=0.85, mountains=0.80, falloff=0.3, warp=0.6, relief=1.1),
    "lowland":     Preset(scale=3.0, land_ratio=0.80, mountains=0.10, falloff=0.3, warp=0.5, relief=2.4),
}


def generate(width: int, height: int, preset: Preset, rng: np.random.Generator,
             land_ratio: float | None = None, mountains: float | None = None) -> np.ndarray:
    """Return float32 array (height, width) in [0, 1]; 0 = sea, >0 = land."""
    land_ratio = preset.land_ratio if land_ratio is None else land_ratio
    mountains = preset.mountains if mountains is None else mountains
    noise = Noise(rng)
    side = max(width, height)
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float64)
    x = xs / side * preset.scale
    y = ys / side * preset.scale

    base = noise.warped(x, y, strength=preset.warp, octaves=7)
    ridges = noise.fbm(x * 1.7 + 31.0, y * 1.7 + 17.0, octaves=6, ridged=True)
    mask = noise.fbm(x * 0.6 + 71.0, y * 0.6 + 43.0, octaves=3)   # where mountains appear
    mountain_w = np.clip((mask + 0.1) * 2.5, 0, 1) * mountains
    h = base + mountain_w * (ridges * 0.5 + 0.5)

    if preset.falloff > 0:
        nx = xs / (width - 1) * 2 - 1
        ny = ys / (height - 1) * 2 - 1
        d = np.maximum(np.abs(nx), np.abs(ny))
        h -= preset.falloff * np.clip((d - 0.6) / 0.4, 0, 1) ** 2 * 1.5

    # Sea level chosen so that `land_ratio` of the map is land.
    sea = np.quantile(h, 1.0 - np.clip(land_ratio, 0.0, 1.0))
    land = np.clip(h - sea, 0, None)
    top = land.max()
    if top > 0:
        land /= top
    land = land ** preset.relief
    # Guarantee land never quantises to sea level.
    land = np.where(h > sea, np.maximum(land, 1.5 / 255), 0.0)
    # OpenTTD map edges are always water/void; keep a one-tile sea border.
    land[0, :] = land[-1, :] = land[:, 0] = land[:, -1] = 0
    return land.astype(np.float32)


def to_gray(height_field: np.ndarray) -> np.ndarray:
    return np.clip(np.round(height_field * 255), 0, 255).astype(np.uint8)
