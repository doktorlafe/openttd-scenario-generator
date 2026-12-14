"""Refresh town lat/lon in a region JSON from OpenStreetMap Nominatim (1 req/s, per usage policy)."""
import json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path

path = Path(sys.argv[1])
state = sys.argv[2] if len(sys.argv) > 2 else "Olomoucký kraj"
reg = json.loads(path.read_text(encoding="utf-8"))
for t in reg["towns"]:
    q = urllib.parse.urlencode({"city": t["name"], "state": state, "country": "Czechia",
                                "format": "jsonv2", "limit": 1})
    req = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?{q}",
                                 headers={"User-Agent": "ottd-scengen/0.1"})
    res = json.loads(urllib.request.urlopen(req, timeout=30).read())
    time.sleep(1.1)
    if not res:
        print(f"!! not found: {t['name']}")
        continue
    lat, lon = float(res[0]["lat"]), float(res[0]["lon"])
    d = math.hypot((lat - t["lat"]) * 111.32, (lon - t["lon"]) * 111.32 * math.cos(math.radians(lat)))
    print(f"{t['name']:22s} moved {d:5.2f} km  ({res[0]['display_name'][:60]})")
    t["lat"], t["lon"] = round(lat, 5), round(lon, 5)
path.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
