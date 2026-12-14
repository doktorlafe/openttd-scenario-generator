import json
import numpy as np
from PIL import Image
from ottd_scengen import terrain, towns, cli


def gen(seed=1, size=128, preset="continent"):
    rng = np.random.default_rng(seed)
    hf = terrain.generate(size, size, terrain.PRESETS[preset], rng)
    return hf, towns.place_towns(hf, 10, rng)


def test_deterministic():
    a, ta = gen(7)
    b, tb = gen(7)
    assert np.array_equal(a, b) and ta == tb


def test_range_and_shape():
    for p in terrain.PRESETS:
        hf, _ = gen(3, 128, p)
        assert hf.shape == (128, 128)
        assert hf.min() == 0 and hf.max() <= 1
        g = terrain.to_gray(hf)
        assert g[hf > 0].min() >= 1  # land never at sea level


def test_towns_on_land():
    hf, ts = gen(5, 256)
    assert ts
    for t in ts:
        assert 0 <= t.x <= 1 and 0 <= t.y <= 1
        assert hf[round(t.y * 255), round(t.x * 255)] > 0
    assert len({t.name for t in ts}) == len(ts)


def test_cli(tmp_path):
    assert cli.main(["--size", "128x256", "--seed", "4", "--towns", "6", "--out", str(tmp_path), "--preview"]) == 0
    png = next(p for p in tmp_path.glob("*.png") if "preview" not in p.name)
    im = Image.open(png)
    assert im.mode == "L" and im.size == (128, 256)
    data = json.loads(next(tmp_path.glob("*_towns.json")).read_text(encoding="utf-8"))
    assert all(set(d) == {"name", "population", "city", "x", "y"} for d in data)


def test_town_size_options():
    rng = np.random.default_rng(2)
    hf = terrain.generate(256, 256, terrain.PRESETS["continent"], rng)
    small = towns.place_towns(hf, 8, np.random.default_rng(9), size=0.25, pop_min=50, pop_max=400)
    big = towns.place_towns(hf, 8, np.random.default_rng(9), size=4, pop_min=50, pop_max=400)
    assert all(50 <= t.population <= 400 for t in small + big)
    assert sum(t.population for t in small) < sum(t.population for t in big)


def test_lagoon_towns_on_flat_islands():
    from ottd_scengen import lagoon
    hf, towns = lagoon.generate(256, 256, np.random.default_rng(3), peak=12)
    assert len(towns) >= 4
    lvl = lagoon.ISLAND_LEVEL / 12
    for t in towns:
        c, r = round(t.x * 255), round(t.y * 255)
        assert abs(hf[r, c] - lvl) < 1e-6
        assert 12 <= c <= 243 and 12 <= r <= 243
