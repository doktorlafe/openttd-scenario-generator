"""'Lagoon' maps: every town sits on its own small flat island ("Venice" style).

Towns get a hard growth limit (the island), canals cut the bigger islands into
blocks that need bridges, and optional one-tile causeways link neighbours.
Raw materials live on a hilly mainland strip along one edge.
"""
import numpy as np
from .noise import Noise
from .towns import Town, make_name

ISLAND_LEVEL = 0.6   # in OpenTTD height levels; OpenTTD rounds this up to a flat level 1


def generate(width: int, height: int, rng: np.random.Generator, peak: int = 12,
             towns: int | None = None, island_size: float = 1.0, canals: bool = False,
             causeways: float = 0.4, mainland: bool = True, town_size: float = 1.0,
             pop_min: int = 100, pop_max: int = 3000):
    """Return (height_field [0..1], towns)."""
    noise = Noise(rng)
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float64)
    hf = np.zeros((height, width), np.float64)
    lvl = ISLAND_LEVEL / peak
    side = max(width, height)

    # --- mainland strip along the west edge -------------------------------
    land_x0 = 0
    if mainland:
        depth = 0.13 * width
        coast = depth + noise.fbm(ys / side * 6, np.full_like(ys, 3.3), octaves=4) * 0.06 * width
        main = xs < coast
        hills = noise.fbm(xs / side * 8 + 11, ys / side * 8 + 5, octaves=6) * 0.5 + 0.5
        inland = np.clip((coast - xs) / max(depth, 1), 0, 1)
        hf = np.where(main, lvl + (1 - lvl) * np.clip(hills, 0, 1) ** 1.5 * inland, 0.0)
        land_x0 = int(depth + 0.08 * width)

    # --- island seeds -------------------------------------------------------
    r_max = int(np.clip(12 * island_size, 4, 24))
    margin = max(14, r_max + 3)
    spacing = max(24, 2 * r_max + 6)
    if towns is None:
        towns = max(4, int(width * height / (spacing * spacing * 7)))
    seeds: list[tuple[int, int, int]] = []
    for _ in range(towns * 80):
        if len(seeds) >= towns:
            break
        x = int(rng.integers(max(margin, land_x0 + r_max), width - margin))
        y = int(rng.integers(margin, height - margin))
        r = int(rng.integers(max(4, r_max // 2), r_max + 1))
        if all(abs(x - sx) + abs(y - sy) >= max(21, r + sr + 6) and
               np.hypot(x - sx, y - sy) >= r + sr + 4 for sx, sy, sr in seeds):
            seeds.append((x, y, r))

    # --- islands with ragged shores and canals -----------------------------
    shore = noise.fbm(xs / side * 40 + 7, ys / side * 40 + 9, octaves=3)
    for x, y, r in seeds:
        d = np.hypot((xs - x) / 1.0, (ys - y) * rng.uniform(0.75, 1.3)) / r
        isl = d + shore * 0.35 < 1.0
        if canals and r >= 7:
            # canals cut the island into blocks; keep a 3x3 core for the town centre
            for k in (-4, 4, -11, 11):
                if abs(k) >= r - 1:
                    continue
                cv = (np.abs(xs - (x + k)) < 0.5) & (np.abs(ys - y) <= r + 2)
                ch = (np.abs(ys - (y + k)) < 0.5) & (np.abs(xs - x) <= r + 2)
                isl &= ~(cv | ch)
        hf[isl] = lvl
        hf[y - 1:y + 2, x - 1:x + 2] = lvl

    # --- causeways (1-tile land bridges) to the nearest neighbour ----------
    for i, (x, y, r) in enumerate(seeds):
        if rng.random() >= causeways or len(seeds) < 2:
            continue
        others = sorted((abs(x - sx) + abs(y - sy), sx, sy) for j, (sx, sy, _) in enumerate(seeds) if j != i)
        _, tx, ty = others[0]
        for cx in range(min(x, tx), max(x, tx) + 1):
            if hf[y, cx] == 0:
                hf[y, cx] = lvl
        for cy in range(min(y, ty), max(y, ty) + 1):
            if hf[cy, tx] == 0:
                hf[cy, tx] = lvl

    hf[0, :] = hf[-1, :] = hf[:, 0] = hf[:, -1] = 0

    # --- towns: population capped by island area ---------------------------
    used: set[str] = set()
    out = []
    order = sorted(seeds, key=lambda s: -s[2])
    n_cities = max(1, len(order) // 6)
    for i, (x, y, r) in enumerate(order):
        area = int((hf[max(0, y - r - 2):y + r + 3, max(0, x - r - 2):x + r + 3] > 0).sum())
        pop = int(min(pop_max, max(pop_min, area * 8 * town_size)))
        out.append(Town(make_name(rng, used), pop, i < n_cities,
                        round(x / (width - 1), 5), round(y / (height - 1), 5)))
    return hf.astype(np.float32), out
