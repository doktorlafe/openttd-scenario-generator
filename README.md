# OpenTTD Scenario Generator

*[Česká verze](README.cs.md)*

<img width="1236" height="1203" alt="image" src="https://github.com/user-attachments/assets/9e6bc46e-9e77-4744-856e-dc00b954acab" />
<img width="2353" height="1216" alt="image" src="https://github.com/user-attachments/assets/39973360-895f-4763-9393-2084f6f60eac" />



A scenario generator for **vanilla OpenTTD (14+)**, with no NewGRFs or mods.

- **Real places:** terrain from public elevation data (AWS Terrain Tiles) and settlements from OpenStreetMap / Wikidata, placed at their exact coordinates.
- **Imaginary land:** procedural continents, archipelagos, highlands or lowlands.
- **Finished `.scn` scenario:** the program runs OpenTTD headless. The game generates the world with industries, a Game Script founds the towns at their exact spots, and the result is saved as a scenario.

**Web version** (no install, produces a heightmap and a town file): https://doktorlafe.github.io/openttd-scenario-generator/

## Install (Windows, Python 3.10+)
```
git clone https://github.com/doktorlafe/openttd-scenario-generator
cd openttd-scenario-generator
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[test]"
```

## Usage
```
# finished scenario of the Olomouc Region -> Documents\OpenTTD\scenario\olomoucky_1024x1024.scn
ottd-scengen --region olomoucky --size 1024 --scenario --preview

# imaginary land
ottd-scengen --size 512 --seed 42 --preset archipelago --towns 30 --scenario
```

| option | meaning |
|---|---|
| `--size` | `N` or `WxH`, powers of 2 from 64 to 4096 |
| `--preset` | `continent`, `archipelago`, `highlands`, `lowland` |
| `--seed`, `--land`, `--mountains`, `--towns`, `--city-ratio` | tune the imaginary land |
| `--town-size` | town size: 0.25 very small, 0.5 small, 1 medium, 2 large, 4 very large |
| `--town-max`, `--town-min` | largest and smallest in-game target population (default 3000 and 100) |
| `--region` | a real region from `src/ottd_scengen/regions/` (currently `olomoucky`) |
| `--scenario` | build a finished `.scn` with OpenTTD running in the background |
| `--peak` | height of the highest peak in OpenTTD height levels |
| `--year`, `--climate` | start year, climate (0 temperate, 1 sub-arctic, 2 sub-tropical, 3 toyland) |
| `--openttd` | path to `openttd.exe` if it is not found automatically |
| `--preview` | coloured preview with towns |

Without `--scenario` the program only produces a heightmap (`*.png`) and a town file (`*_towns.json`). Load them by hand:
1. Put them into `Documents\OpenTTD\scenario\heightmap\`.
2. Scenario Editor → **Load heightmap**, **Rotation: Clockwise**, towns and industries set to *None*. In OpenTTD 15.3 and older, importing towns with Counter clockwise rotation crashes the game ([#15486](https://github.com/OpenTTD/OpenTTD/issues/15486)).
3. **Town generation** → **Load town data** → pick `*_towns.json`.
4. **Save scenario**.

### How `--scenario` works
1. Starts `openttd.exe -D` with a temporary config. The admin port listens on `127.0.0.1` only, with a random password.
2. The game generates the world from the heightmap, including industries.
3. The `ScenGenTowns` Game Script founds every town on its tile (or the nearest suitable one) and grows it towards its target population.
4. Over the admin port the program saves the game, shuts OpenTTD down and moves the save as `.scn` into `Documents\OpenTTD\scenario\`.

To check a finished scenario: it is loaded in headless OpenTTD and the real town positions and their offset from the target are printed.
```
python tools/verify_scenario.py "%USERPROFILE%\Documents\OpenTTD\scenario\olomoucky_1024x1024.scn" out\olomoucky_1024x1024_towns.json
```

A note on coordinates: in the town file, OpenTTD reads `x` as the position from top to bottom (heightmap rows) and `y` as the position from left to right (columns). The generator writes them that way; this was verified by measuring inside the game.

Town rules in OpenTTD 15: at least 20 tiles between towns, 12 tiles from the map edge, names up to 31 characters. Both the generator and the web page follow them.

Limitations: when generating, OpenTTD always creates at least one extra random town. The program prints its name, and you can delete it in the Scenario Editor.

### Adding a region
Add `src/ottd_scengen/regions/<name>.json`, using `olomoucky.json` as a template. Then refine the settlement coordinates:
```
python tools/geocode_region.py src/ottd_scengen/regions/<name>.json "<Region name>"
```

## Data
- Elevation: [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (Mapzen, multiple sources including SRTM).
- Settlements: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL), [Wikidata](https://www.wikidata.org/) (CC0).

## License
MIT

### Lagoon maps ("Venice")

`--preset lagoon` puts every town on its own small flat island (height 1), so towns can't sprawl.
A few one-tile causeways link neighbours, and the raw materials sit on a hilly mainland strip in
the west. Also available on the web page. Pair it with `--town-layout 2x2`. When loading the
heightmap by hand, set "Height of highest peak" to 12.

```
ottd-scengen --preset lagoon --size 512 --scenario --town-layout 2x2
```

Options: `--island-size 1.5` (bigger islands), `--canals` (dry channels: OpenTTD does not flood them), `--causeways 0..1`, `--no-mainland`.

## TODO – ideas for unusual maps

- [ ] **Fjords**: long narrow inlets, towns on narrow flat ledges by the water, steep cliffs behind them; railways need high bridges or tunnels.
- [ ] **Canyon**: one big river in a deep valley, towns on plateaus on both sides; the game is about bridging the canyon.
- [ ] **Mountain pockets**: towns in small flat basins surrounded by mountains, linked only by passes.
- [ ] **Atoll**: a narrow ring of land around a lagoon; rail along the ring, ships across the lagoon.
- [ ] **Terraces**: a hillside cut into steps, every town at a different height, so gradients matter.
- [ ] **Two continents**: raw materials on one, towns on the other, a narrow strait between them (one giant bridge or ships).
- [ ] **River towns**: a long river across the map with towns along its banks; the river must connect to the sea so OpenTTD floods it.
- [ ] Lagoon: real water canals inside islands (heightmap channels stay dry; would need the Game Script to build canals).
