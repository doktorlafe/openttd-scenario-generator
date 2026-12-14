"""Real-world terrain from public AWS Terrain Tiles (Terrarium encoding, no API key)."""
import io
import json
import math
import urllib.request
from pathlib import Path
from importlib import resources
import numpy as np
from PIL import Image
from .towns import Town

TILE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
CACHE = Path.home() / ".cache" / "ottd-scengen" / "tiles"


def _tile(z, x, y) -> np.ndarray:
    path = CACHE / str(z) / str(x) / f"{y}.png"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": "ottd-scengen"})
        with urllib.request.urlopen(req, timeout=60) as r:
            path.write_bytes(r.read())
    rgb = np.asarray(Image.open(io.BytesIO(path.read_bytes())).convert("RGB"), dtype=np.float64)
    return rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768


def _merc(lon, lat, z):
    n = 2 ** z * 256
    x = (lon + 180) / 360 * n
    y = (1 - np.log(np.tan(np.radians(lat)) + 1 / np.cos(np.radians(lat))) / math.pi) / 2 * n
    return x, y


def elevation_grid(bbox, width, height, z=10) -> np.ndarray:
    """bbox = (west, south, east, north). Returns metres, shape (height, width), row 0 = north."""
    w, s, e, n = bbox
    lons = np.linspace(w, e, width)
    lats = np.linspace(n, s, height)
    LON, LAT = np.meshgrid(lons, lats)
    px, py = _merc(LON, LAT, z)
    tx0, ty0 = int(px.min() // 256), int(py.min() // 256)
    tx1, ty1 = int(px.max() // 256), int(py.max() // 256)
    mosaic = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256))
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            mosaic[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = _tile(z, tx, ty)
    fx, fy = px - tx0 * 256 - 0.5, py - ty0 * 256 - 0.5
    x0 = np.clip(np.floor(fx).astype(int), 0, mosaic.shape[1] - 2)
    y0 = np.clip(np.floor(fy).astype(int), 0, mosaic.shape[0] - 2)
    ax, ay = np.clip(fx - x0, 0, 1), np.clip(fy - y0, 0, 1)
    m = mosaic
    top = m[y0, x0] * (1 - ax) + m[y0, x0 + 1] * ax
    bot = m[y0 + 1, x0] * (1 - ax) + m[y0 + 1, x0 + 1] * ax
    return top * (1 - ay) + bot * ay


def to_height_field(elev: np.ndarray, floor_m: float, peak_m: float) -> np.ndarray:
    """Map metres to (0,1]; nothing becomes sea (min 1/255) except the 1-tile border."""
    hf = np.clip((elev - floor_m) / (peak_m - floor_m), 0, 1)
    hf = np.maximum(hf, 1.0 / 255)
    hf[0, :] = hf[-1, :] = hf[:, 0] = hf[:, -1] = 0
    return hf.astype(np.float32)


def load_region(name: str) -> dict:
    return json.loads(resources.files("ottd_scengen.regions").joinpath(f"{name}.json").read_text(encoding="utf-8"))


def available_regions() -> list[str]:
    return sorted(p.name[:-5] for p in resources.files("ottd_scengen.regions").iterdir() if p.name.endswith(".json"))


def region_towns(region: dict, scale: float, cap: int, city_pop: int, floor: int = 100) -> list[Town]:
    w, s, e, n = region["bbox"]
    out = []
    for t in region["towns"]:
        x = (t["lon"] - w) / (e - w)
        y = (n - t["lat"]) / (n - s)
        if 0 <= x <= 1 and 0 <= y <= 1:
            out.append(Town(t["name"].split(",")[0].strip()[:31], int(min(cap, max(floor, t["pop"] * scale))), t["pop"] >= city_pop,
                            round(x, 5), round(y, 5)))
    return out


def square_bbox(center_lon, center_lat, km):
    dlat = km / 111.32
    dlon = km / (111.32 * math.cos(math.radians(center_lat)))
    return (center_lon - dlon / 2, center_lat - dlat / 2, center_lon + dlon / 2, center_lat + dlat / 2)
