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
  // The admin client may connect after we start: resend everything periodically.
  while (true) {
    GSAdmin.Send({start = 1});
    foreach (c in chunks) GSAdmin.Send({towns = c});
    GSAdmin.Send({verify_done = 1, mapx = GSMap.GetMapSizeX(), mapy = GSMap.GetMapSizeY(), ntowns = list.Count(), probes = probes, grid = grid});
    this.Sleep(60);
  }
}
