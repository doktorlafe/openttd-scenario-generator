"""Town placement and Czech-style name generation."""
from dataclasses import dataclass, asdict
import numpy as np

PREFIX = ["Bystr", "Hor", "Dol", "Kamen", "Lip", "Br", "Most", "Pod", "Star", "Nov", "Vys", "Bel",
          "Cern", "Hrad", "Rokyt", "Lhot", "Ostr", "Zahor", "Slav", "Kunz", "Trh", "Mlyn", "Les", "Jav"]
SUFFIX = ["ice", "ov", "any", "ín", "ec", "ná", "nice", "kov", "ovice", "any", "ovec", "ín", "ěšov"]
ADJ = ["Horní ", "Dolní ", "Nové ", "Staré ", "Velké ", "Malé "]


@dataclass
class Town:
    name: str
    population: int
    city: bool
    x: float
    y: float


def make_name(rng, used):
    for _ in range(100):
        n = rng.choice(PREFIX) + rng.choice(SUFFIX)
        if rng.random() < 0.12:
            n = rng.choice(ADJ) + n
        if n not in used:
            used.add(n)
            return n
    n = f"{rng.choice(PREFIX)}{len(used)}"
    used.add(n)
    return n


def place_towns(hf: np.ndarray, count: int, rng: np.random.Generator,
                city_ratio: float = 0.15, margin: int = 12, size: float = 1.0,
                pop_min: int = 80, pop_max: int = 100000) -> list[Town]:
    h, w = hf.shape
    if count <= 0:
        return []
    gy, gx = np.gradient(hf.astype(np.float64))
    slope = np.hypot(gx, gy) * 255
    land = hf > 0
    # suitability: land, low slope, prefer lower altitude, bonus near coast
    from_sea = _coast_bonus(land)
    score = land * np.exp(-slope / 3.0) * (1.2 - hf) * (1 + from_sea)
    score[:margin, :] = score[-margin:, :] = 0
    score[:, :margin] = score[:, -margin:] = 0
    flat = score.ravel()
    if flat.sum() <= 0:
        return []
    min_dist = max(6.0, 0.6 * np.sqrt(h * w / count))
    taken: list[tuple[int, int]] = []
    probs = flat / flat.sum()
    cand = rng.choice(flat.size, size=min(flat.size, count * 60), replace=False, p=probs)
    for dist in (min_dist, min_dist * 0.6, min_dist * 0.35):
        for idx in cand:
            if len(taken) >= count:
                break
            y, x = divmod(int(idx), w)
            if all((x - tx) ** 2 + (y - ty) ** 2 >= dist * dist and abs(x - tx) + abs(y - ty) >= 21
                   for tx, ty in taken):
                taken.append((x, y))
        if len(taken) >= count:
            break

    # sort by suitability; best spots become the biggest towns
    hinter = _box_mean(land.astype(np.float64), max(8, min(h, w) // 16))
    taken.sort(key=lambda p: -(score[p[1], p[0]] * hinter[p[1], p[0]] ** 2))
    n_cities = max(1, round(len(taken) * city_ratio)) if city_ratio > 0 else 0
    used: set[str] = set()
    towns = []
    for i, (x, y) in enumerate(taken):
        is_city = i < n_cities
        pop = int(rng.integers(1500, 4000)) if is_city else int(rng.lognormal(6.0, 0.6))
        pop = int(min(pop_max, max(pop_min, pop * size)))
        towns.append(Town(make_name(rng, used), pop, is_city,
                          round(x / (w - 1), 5), round(y / (h - 1), 5)))
    return towns


def _box_mean(a: np.ndarray, r: int) -> np.ndarray:
    """Mean of `a` over a (2r+1)^2 window, via summed-area table."""
    pad = np.pad(a, r + 1, mode="constant")
    c = pad.cumsum(0).cumsum(1)
    k = 2 * r + 1
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s[: a.shape[0], : a.shape[1]] / (k * k)


def _coast_bonus(land: np.ndarray, radius: int = 6) -> np.ndarray:
    """1 near the coast (within radius tiles of water), decaying to 0 inland."""
    sea = ~land
    near = sea.copy()
    out = np.zeros(land.shape, dtype=np.float64)
    for r in range(1, radius + 1):
        grown = near.copy()
        grown[1:, :] |= near[:-1, :]; grown[:-1, :] |= near[1:, :]
        grown[:, 1:] |= near[:, :-1]; grown[:, :-1] |= near[:, 1:]
        out[grown & ~near & land] = 1 - (r - 1) / radius
        near = grown
    return out


def towns_to_json_obj(towns: list[Town]):
    """OpenTTD's town-data JSON: verified in-game, its "x" runs down the heightmap's rows and
    its "y" along the columns, i.e. swapped relative to image x/y used internally here."""
    return [{"name": t.name, "population": t.population, "city": t.city, "x": t.y, "y": t.x} for t in towns]
