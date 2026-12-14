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
        local layout = GSGameSettings.GetValue("economy.town_layout");   // 0 orig, 1 better, 2 2x2, 3 3x3, 4 random
        if (layout < 0 || layout > 3) layout = GSBase.RandRange(4);
        if (GSTown.FoundTown(tile, size, city, layout, name)) {
          return GSTile.GetClosestTown(tile);
        }
      }
    }
  }
  return -1;
}

function ScenGenTowns::Grow(id, pop) {
  // Population only counts finished houses, so add a cautious batch per round (~1/3 of the gap).
  local deficit = pop - GSTown.GetPopulation(id);
  if (deficit <= 0) return;
  local houses = deficit / 40;
  if (houses < 1) houses = 1;
  if (houses > 120) houses = 120;
  GSTown.ExpandTown(id, houses);
}

function ScenGenTowns::Start() {
  this.Sleep(1);
  local mx = GSMap.GetMapSizeX() - 1, my = GSMap.GetMapSizeY() - 1;
  local before = GSTownList();
  local ok = 0, failed = [], placed = [];
  local idx = 0;
  foreach (t in TOWNS) {
    idx++;
    GSAdmin.Send({progress = idx, total = TOWNS.len(), name = t[0]});
    local name = t[0], pop = t[1], city = t[2];
    // same mapping OpenTTD's own town-data importer uses for the default HM_COUNTER_CLOCKWISE rotation
    local tx = ((1.0 - t[4]) * mx).tointeger(), ty = (t[3] * my).tointeger();
    local size = pop >= 2500 ? GSTown.TOWN_SIZE_LARGE : (pop >= 800 ? GSTown.TOWN_SIZE_MEDIUM : GSTown.TOWN_SIZE_SMALL);
    local id = this.TryFound(tx, ty, size, city, name);
    if (id < 0) { failed.append(name); continue; }
    ok++;
    placed.append([id, pop]);
  }
  // Houses only count once built: let construction finish, then top towns up to their target.
  for (local round = 0; round < 6; round++) {
    if (round > 0) this.Sleep(74 * 25);
    foreach (p in placed) this.Grow(p[0], p[1]);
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
