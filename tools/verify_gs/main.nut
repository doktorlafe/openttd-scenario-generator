require("probes.nut");
// Verification build of ScenGenTowns: reports every town's tile and the height at probe tiles.
class ScenGenTowns extends GSController { constructor() {} }
function ScenGenTowns::Load(version, data) {}
function ScenGenTowns::Save() { return {}; }
function ScenGenTowns::Start() {
  this.Sleep(1);
  local list = GSTownList(), chunks = [], out = "";
  foreach (id, _ in list) {
    local t = GSTown.GetLocation(id);
    local s = GSTown.GetName(id) + "|" + GSMap.GetTileX(t) + "|" + GSMap.GetTileY(t) + "|" + GSTown.GetPopulation(id) + ";";
    if (out.len() + s.len() > 1200) { chunks.append(out); out = ""; }
    out += s;
  }
  if (out.len() > 0) chunks.append(out);
  // Probe heights: report max tile height at given relative positions (set in probes.nut if present).
  local probes = "";
  foreach (p in PROBES) {
    local tile = GSMap.GetTileIndex((p[1] * (GSMap.GetMapSizeX() - 1)).tointeger(), (p[2] * (GSMap.GetMapSizeY() - 1)).tointeger());
    probes += p[0] + "|" + GSTile.GetMaxHeight(tile) + ";";
  }
  local grid = "", G = 16;
  for (local j = 0; j < G; j++) for (local i = 0; i < G; i++) {
    local tile = GSMap.GetTileIndex(((i + 0.5) * GSMap.GetMapSizeX() / G).tointeger(), ((j + 0.5) * GSMap.GetMapSizeY() / G).tointeger());
    grid += GSTile.GetMaxHeight(tile) + ",";
  }
  // ASCII road map (17x17) around the most populous town, to check the road layout.
  local best = -1, bp = -1;
  foreach (id, _ in list) if (GSTown.GetPopulation(id) > bp) { bp = GSTown.GetPopulation(id); best = id; }
  local roads = "";
  if (best >= 0) {
    local c = GSTown.GetLocation(best), cx = GSMap.GetTileX(c), cy = GSMap.GetTileY(c);
    for (local y = cy - 10; y <= cy + 10; y++) {
      for (local x = cx - 10; x <= cx + 10; x++) {
        local t = GSMap.GetTileIndex(x, y);
        local ch = GSRoad.IsRoadTile(t) ? "#" : (GSTile.IsWaterTile(t) ? "~" : (GSTile.IsBuildable(t) ? "." : "h"));
        if (ch != "~" && GSTile.GetSlope(t) != GSTile.SLOPE_FLAT) ch = (ch == "#") ? "=" : "s";
        roads += ch + GSTile.GetMinHeight(t);
      }
      roads += "|";
    }
  }
  // The admin client may connect after we start: resend everything periodically.
  while (true) {
    GSAdmin.Send({start = 1});
    foreach (c in chunks) GSAdmin.Send({towns = c});
    GSAdmin.Send({verify_done = 1, mapx = GSMap.GetMapSizeX(), mapy = GSMap.GetMapSizeY(), ntowns = list.Count(), probes = probes, grid = grid});
    GSAdmin.Send({roads = roads});
    this.Sleep(60);
  }
}
