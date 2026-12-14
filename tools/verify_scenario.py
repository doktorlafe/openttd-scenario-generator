"""Load a finished .scn in headless OpenTTD and report actual town tiles vs. the towns JSON."""
import json, math, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from ottd_scengen.openttd_run import Admin, find_openttd, SERVER_GAMESCRIPT, ADMIN_UPDATE_FREQUENCY
import struct

scn, towns_json = Path(sys.argv[1]), Path(sys.argv[2])
use_checker = "--no-checker" not in sys.argv
work = Path(tempfile.mkdtemp(prefix="ottd_verify_"))
if use_checker:
    gs = work / "game" / "ottd_scengen_towns"; gs.mkdir(parents=True)
    for f in ("info.nut", "main.nut"):
        shutil.copy(Path(__file__).parent / "verify_gs" / f, gs / f)
    # probe points: Praděd (highest peak) and Olomouc (lowland) for orientation check
    probes = [("Praded", 50.0833, 17.2306), ("Olomouc", 49.5938, 17.2509)]
    cx, cy, km = 17.25, 49.86, 136
    dlat = km / 111.32; dlon = km / (111.32 * math.cos(math.radians(cy)))
    w, n = cx - dlon / 2, cy + dlat / 2
    # verified: tile X = mirrored image column, tile Y = image row
    rows = ",".join(f'["{nm}", {1 - (lon - w) / dlon:.5f}, {(n - lat) / dlat:.5f}]' for nm, lat, lon in probes)
    (gs / "probes.nut").write_text(f"PROBES <- [{rows}];\n", encoding="utf-8")
pw = os.urandom(6).hex()
(work / "openttd.cfg").write_text(f"[network]\nserver_admin_port = 39601\nallow_insecure_admin_login = true\n"
                                  f"admin_password = {pw}\nserver_game_type = local\n"
                                  + ("[game_scripts]\nScenGenTowns =\n" if use_checker else ""), encoding="utf-8")
exe = find_openttd()
proc = subprocess.Popen([str(exe), "-D", "127.0.0.1:40601", "-c", str(work / "openttd.cfg"), "-x", "-g", str(scn.resolve())],
                        cwd=exe.parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
try:
    a = Admin(39601, pw, timeout=120)
    a.send(ADMIN_UPDATE_FREQUENCY, struct.pack("<HH", 6, 1 << 6))  # console output
    a.sock.settimeout(90)
    for cmd in sys.argv[3:]:
        if not cmd.startswith("--") and not cmd.endswith(".txt"):
            print(f"rcon {cmd}:", a.rcon(cmd)[:40])
    towns, done, console, roads = [], None, [], None
    try:
        while done is None or roads is None:
            t, data = a.recv()
            if t == 121:  # ServerConsole: string origin, string text
                parts = data.split(b"\0"); console.append(parts[1].decode("utf-8", "replace"))
            elif t == SERVER_GAMESCRIPT:
                m = json.loads(data.split(b"\0")[0].decode("utf-8"))
                if m.get("start"):
                    towns = []
                if "towns" in m:
                    towns += [x.split("|") for x in m["towns"].split(";") if x]
                if "roads" in m:
                    roads = m["roads"]
                if m.get("verify_done"):
                    done = m
    except (TimeoutError, OSError) as e:
        print("no GS report:", e)
    for line in console:
        if "--all-console" in sys.argv or any(k in line.lower() for k in ("script", "error", "warning", "fail")):
            print("console:", line)
    if done:
        mx, my = done["mapx"] - 1, done["mapy"] - 1
        exp = {t["name"]: t for t in json.loads(towns_json.read_text(encoding="utf-8"))}
        print(f"map {done['mapx']}x{done['mapy']}, towns in game {done['ntowns']}")
        print(f"probe heights: {done.get('probes')}")
        if roads:
            print("road map around the largest town (# road, = sloped road, h house, s slope, ~ water; digit = height):")
            print("\n".join(roads.strip("|").split("|")))
        if done.get("grid") and "--grid-out" in sys.argv:
            Path(sys.argv[sys.argv.index("--grid-out") + 1]).write_text(done["grid"])
        worst = 0
        for name, x, y, pop in towns:
            if name in exp:
                ex, ey = (1 - exp[name]["y"]) * mx, exp[name]["x"] * my  # OpenTTD default (counter-clockwise)
                d = math.hypot(int(x) - ex, int(y) - ey); worst = max(worst, d)
                print(f"  {name:22s} tile ({x},{y}) expected ({ex:.0f},{ey:.0f}) off {d:4.1f} tiles  pop {pop}")
            else:
                print(f"  {name:22s} tile ({x},{y}) NOT IN JSON  pop {pop}")
        print(f"missing from game: {sorted(set(exp) - {t[0] for t in towns})}")
        print(f"worst offset: {worst:.1f} tiles")
    a.rcon("quit")
finally:
    try: proc.wait(timeout=15)
    except subprocess.TimeoutExpired: proc.kill()
    shutil.rmtree(work, ignore_errors=True)
