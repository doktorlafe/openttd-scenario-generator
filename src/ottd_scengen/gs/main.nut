require("towns.nut");  // defines TOWNS = [[name, pop, city, x, y], ...] and REMOVE_OTHERS

class ScenGenTowns extends GSController {
  constructor() {}
}

function ScenGenTowns::TryFound(tx, ty, size, city, name) {
  local maxx = GSMap.GetMapSizeX() - 2, maxy = GSMap.GetMapSizeY() - 2;
  for (local r = 0; r <= 15; r++) {
    for (local dx = -r; dx <= r; dx++) {
      for (local dy = -r; dy <= r; dy++) {
        if (abs(dx) != r && abs(dy) != r) continue;   // ring only
        local x = tx + dx, y = ty + dy;
        if (x < 1 || y < 1 || x > maxx || y > maxy) continue;
        local tile = GSMap.GetTileIndex(x, y);
        if (!GSTile.IsBuildable(tile) || GSTile.GetSlope(tile) != GSTile.SLOPE_FLAT) continue;
        if (GSTown.FoundTown(tile, size, city, GSTown.ROAD_LAYOUT_ORIGINAL, name)) {
          return GSTile.GetClosestTown(tile);
        }
      }
    }
  }
  return -1;
}

function ScenGenTowns::Start() {
  this.Sleep(1);
  local mx = GSMap.GetMapSizeX() - 1, my = GSMap.GetMapSizeY() - 1;
  local before = GSTownList();
  local ok = 0, failed = [];
  local idx = 0;
  foreach (t in TOWNS) {
    idx++;
    GSAdmin.Send({progress = idx, total = TOWNS.len(), name = t[0]});
    local name = t[0], pop = t[1], city = t[2];
    // same mapping OpenTTD's own town-data importer uses for HM_CLOCKWISE
    local tx = (t[3] * mx).tointeger(), ty = (t[4] * my).tointeger();
    local size = pop >= 2500 ? GSTown.TOWN_SIZE_LARGE : (pop >= 800 ? GSTown.TOWN_SIZE_MEDIUM : GSTown.TOWN_SIZE_SMALL);
    local id = this.TryFound(tx, ty, size, city, name);
    if (id < 0) { failed.append(name); continue; }
    ok++;
    for (local i = 0; i < 40; i++) {
      local deficit = pop - GSTown.GetPopulation(id);
      if (deficit <= 0) break;
      local houses = deficit / 20;
      if (houses < 2) houses = 2;
      if (houses > 60) houses = 60;
      if (!GSTown.ExpandTown(id, houses)) break;
    }
  }
  GSLog.Info("ScenGenTowns: founded " + ok + ", failed " + failed.len());
  local extra = [];
  foreach (id, _ in before) extra.append(GSTown.GetName(id));
  local msg = {done = 1, founded = ok, failed = failed.len(), extra = extra.len()};
  local fl = ""; foreach (n in failed) { if (fl.len() < 600) fl += n + ";"; }
  msg.failed_names <- fl;
  local el = ""; foreach (n in extra) { if (el.len() < 300) el += n + ";"; }
  msg.extra_names <- el;
  while (true) {
    GSAdmin.Send(msg);
    this.Sleep(74);
  }
}
