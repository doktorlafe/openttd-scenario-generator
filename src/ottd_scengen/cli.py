import argparse
import sys
from pathlib import Path
import numpy as np
from . import lagoon, terrain, towns as towns_mod, export, real, openttd_run

VALID = {64, 128, 256, 512, 1024, 2048, 4096}


def parse_size(s: str):
    parts = s.lower().split("x")
    if len(parts) == 1:
        parts = parts * 2
    w, h = (int(p) for p in parts)
    if w not in VALID or h not in VALID:
        raise argparse.ArgumentTypeError(f"sizes must be one of {sorted(VALID)}")
    return w, h


def build_parser():
    p = argparse.ArgumentParser(prog="ottd-scengen",
                                description="Generate heightmap PNG + town JSON for vanilla OpenTTD (14+).")
    p.add_argument("--size", type=parse_size, default=(512, 512), help="WxH or N, powers of 2, 64..4096")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--preset", choices=sorted(terrain.PRESETS) + ["lagoon"], default="continent")
    p.add_argument("--land", type=float, default=None, help="land fraction 0..1 (overrides preset)")
    p.add_argument("--mountains", type=float, default=None, help="mountain weight 0..1 (overrides preset)")
    p.add_argument("--towns", type=int, default=None, help="number of towns (default ~ area/6000)")
    p.add_argument("--city-ratio", type=float, default=0.15)
    p.add_argument("--out", type=Path, default=Path("out"))
    p.add_argument("--name", default="scenario", help="output file prefix")
    p.add_argument("--region", default=None, help="real-world region (e.g. olomoucky) instead of procedural")
    p.add_argument("--town-scale", type=float, default=0.04, help="region: game pop = real pop * scale")
    p.add_argument("--town-size", type=float, default=1.0,
                   help="multiplier for in-game town sizes (0.25 very small, 0.5 small, 1 medium, 2 large, 4 very large)")
    p.add_argument("--town-max", type=int, default=3000, help="largest in-game town target population")
    p.add_argument("--town-min", type=int, default=100, help="smallest in-game town target population")
    p.add_argument("--scenario", action="store_true",
                   help="also build a finished .scn by running OpenTTD headless (puts it in Documents/OpenTTD/scenario)")
    p.add_argument("--openttd", default=None, help="path to openttd.exe (autodetected)")
    p.add_argument("--peak", type=int, default=None, help="heightmap 'highest peak' in OpenTTD height levels")
    p.add_argument("--year", type=int, default=1950, help="scenario start year")
    p.add_argument("--climate", type=int, default=0, help="0 temperate, 1 sub-arctic, 2 sub-tropical, 3 toyland")
    p.add_argument("--island-size", type=float, default=1.0, help="lagoon: island radius multiplier")
    p.add_argument("--canals", action="store_true", help="lagoon: cut (dry) channels through islands - OpenTTD does not flood them")
    p.add_argument("--causeways", type=float, default=0.4, help="lagoon: chance 0..1 of a land bridge per island")
    p.add_argument("--no-mainland", action="store_true", help="lagoon: no hilly mainland strip")
    p.add_argument("--town-layout", choices=["original", "better", "2x2", "3x3", "random"], default=None,
                   help="road layout of the towns in the built .scn")
    p.add_argument("--preview", action="store_true", help="also write a coloured preview PNG")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:
            pass
    args = build_parser().parse_args(argv)
    seed = args.seed if args.seed is not None else int(np.random.SeedSequence().entropy % 2**31)
    if args.region:
        return run_region(args)
    rng = np.random.default_rng(seed)
    w, h = args.size
    if args.preset == "lagoon":
        args.peak = args.peak or 12
        hf, towns = lagoon.generate(w, h, rng, peak=args.peak, towns=args.towns, island_size=args.island_size,
                                    canals=args.canals, causeways=args.causeways,
                                    mainland=not args.no_mainland, town_size=args.town_size,
                                    pop_min=args.town_min, pop_max=args.town_max)
    else:
        hf = terrain.generate(w, h, terrain.PRESETS[args.preset], rng, args.land, args.mountains)
        n = args.towns if args.towns is not None else max(4, w * h // 6000)
        towns = towns_mod.place_towns(hf, n, rng, city_ratio=args.city_ratio, size=args.town_size,
                                      pop_min=args.town_min, pop_max=args.town_max)

    args.out.mkdir(parents=True, exist_ok=True)
    stem = f"{args.name}_{args.preset}_{w}x{h}_s{seed}"
    export.write_heightmap(hf, args.out / f"{stem}.png")
    export.write_towns(towns, args.out / f"{stem}_towns.json")
    if args.preview:
        export.write_preview(hf, towns, args.out / f"{stem}_preview.png", scale=max(1, 1024 // max(w, h)))
    if args.scenario:
        make_scn(args, args.out / f"{stem}.png", towns, (w, h), stem, args.peak or 20, seed)
    land = float((hf > 0).mean())
    print(f"seed={seed} size={w}x{h} preset={args.preset} land={land:.0%} towns={len(towns)}")
    print(f"written to {args.out.resolve()}/{stem}*")
    return 0


def make_scn(args, png, towns, size, stem, peak, seed):
    scn = openttd_run.personal_dir() / "scenario" / f"{stem}.scn"
    res = openttd_run.build_scenario(png, towns, scn, size_xy=size, peak=peak, year=args.year,
                                     climate=args.climate, seed=seed,
                                     town_layout=None if args.town_layout is None else
                                     ["original", "better", "2x2", "3x3", "random"].index(args.town_layout), openttd=args.openttd)
    if res.get("failed_names"):
        print("  not placed:", res["failed_names"])
    if res.get("extra_names"):
        print("  extra random town(s) OpenTTD created:", res["extra_names"])
    print(f"scenario: {scn}")


def run_region(args):
    reg = real.load_region(args.region)
    w, h = args.size
    bbox = real.square_bbox(*reg["center"], reg["km"])
    reg["bbox"] = bbox
    print(f"downloading/caching elevation tiles for {reg['title']} ...")
    elev = real.elevation_grid(bbox, w, h)
    hf = real.to_height_field(elev, reg["floor_m"], reg["peak_m"])
    towns = real.region_towns(reg, args.town_scale * args.town_size, cap=args.town_max, city_pop=20000,
                              floor=args.town_min)
    args.out.mkdir(parents=True, exist_ok=True)
    stem = f"{args.region}_{w}x{h}"
    export.write_heightmap(hf, args.out / f"{stem}.png")
    export.write_towns(towns, args.out / f"{stem}_towns.json")
    if args.preview:
        export.write_preview(hf, towns, args.out / f"{stem}_preview.png", scale=max(1, 1024 // max(w, h)))
    if args.scenario:
        make_scn(args, args.out / f"{stem}.png", towns, (w, h), stem, args.peak or 30, 1)
    print(f"region={args.region} size={w}x{h} {reg['km']} km wide (~{reg['km'] * 1000 / w:.0f} m/tile) "
          f"elev {elev.min():.0f}-{elev.max():.0f} m towns={len(towns)}")
    print(f"written to {args.out.resolve()}/{stem}*")
    return 0


if __name__ == "__main__":
    sys.exit(main())
