# OpenTTD Scenario Generator

*[English version](README.md)*

Generátor scénářů pro **vanilla OpenTTD (14+)**, bez NewGRF a bez modů.

- **Skutečná místa:** terén z veřejných výškových dat (AWS Terrain Tiles) a obce z OpenStreetMap, na přesných souřadnicích.
- **Smyšlená krajina:** procedurální kontinenty, souostroví, vysočiny nebo nížiny.
- **Hotový scénář `.scn`:** program spustí OpenTTD na pozadí. Hra vygeneruje svět s průmyslem, Game Script postaví města na přesných místech a výsledek se uloží jako scénář.

**Webová verze** (bez instalace, vyrobí heightmapu a soubor s městy): https://doktorlafe.github.io/openttd-scenario-generator/

## Instalace (Windows, Python 3.10+)
```
git clone https://github.com/doktorlafe/openttd-scenario-generator
cd openttd-scenario-generator
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[test]"
```

## Použití
```
# hotový scénář Olomouckého kraje -> Dokumenty\OpenTTD\scenario\olomoucky_1024x1024.scn
ottd-scengen --region olomoucky --size 1024 --scenario --preview

# smyšlená krajina
ottd-scengen --size 512 --seed 42 --preset archipelago --towns 30 --scenario
```

| volba | význam |
|---|---|
| `--size` | `N` nebo `ŠxV`, mocniny 2 od 64 do 4096 |
| `--preset` | `continent`, `archipelago`, `highlands`, `lowland` |
| `--seed`, `--land`, `--mountains`, `--towns`, `--city-ratio` | ladění smyšlené krajiny |
| `--town-size` | velikost měst: 0.25 velmi malá, 0.5 malá, 1 střední, 2 velká, 4 velmi velká |
| `--town-max`, `--town-min` | největší a nejmenší cílový počet obyvatel ve hře (výchozí 3000 a 100) |
| `--region` | skutečný region ze složky `src/ottd_scengen/regions/` (zatím `olomoucky`) |
| `--scenario` | vyrobí hotový `.scn` přes OpenTTD na pozadí |
| `--peak` | výška nejvyššího vrcholu ve výškových úrovních OpenTTD |
| `--year`, `--climate` | počáteční rok, klima (0 mírné, 1 subarktické, 2 subtropické, 3 toyland) |
| `--openttd` | cesta k `openttd.exe`, pokud ji program nenajde sám |
| `--preview` | barevný náhled s městy |

Bez `--scenario` program vyrobí jen heightmapu (`*.png`) a soubor s městy (`*_towns.json`). Ty se načtou ručně:
1. Dej je do `Dokumenty\OpenTTD\scenario\heightmap\`.
2. Scenario Editor → **Load heightmap**, **Rotation: Clockwise**, města i průmysl nastav na *None*. V OpenTTD 15.3 a starších import měst při rotaci Counter clockwise shodí hru ([#15486](https://github.com/OpenTTD/OpenTTD/issues/15486)).
3. **Town generation** → **Load town data** → vyber `*_towns.json`.
4. **Save scenario**.

### Jak funguje `--scenario`
1. Spustí `openttd.exe -D` s dočasnou konfigurací. Admin port poslouchá jen na `127.0.0.1` a heslo je náhodné.
2. Hra vygeneruje svět z heightmapy včetně průmyslu.
3. Game Script `ScenGenTowns` založí každé město na jeho políčku (případně na nejbližším vhodném) a nechá ho dorůst na cílovou populaci.
4. Program přes admin port uloží hru, ukončí OpenTTD a uložený soubor přesune jako `.scn` do `Dokumenty\OpenTTD\scenario\`.

Kontrola hotového scénáře: načte ho v OpenTTD bez okna a vypíše skutečné polohy měst a jejich odchylku od zadání.
```
python tools/verify_scenario.py "%USERPROFILE%\Documents\OpenTTD\scenario\olomoucky_1024x1024.scn" out\olomoucky_1024x1024_towns.json
```

Poznámka k souřadnicím: OpenTTD v souboru s městy chápe `x` jako polohu shora dolů (řádky heightmapy) a `y` jako polohu zleva doprava (sloupce). Generátor to tak zapisuje. Ověřeno měřením přímo ve hře.

Omezení: OpenTTD při generování vždy vytvoří aspoň jedno náhodné město navíc. Program vypíše jeho jméno a ve Scenario Editoru ho můžeš smazat.

### Nový region
Přidej `src/ottd_scengen/regions/<jmeno>.json`, jako vzor poslouží `olomoucky.json`. Souřadnice obcí pak zpřesní:
```
python tools/geocode_region.py src/ottd_scengen/regions/<jmeno>.json "<Název kraje>"
```

## Data
- Výšková data: [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (Mapzen, různé zdroje včetně SRTM).
- Obce: © přispěvatelé [OpenStreetMap](https://www.openstreetmap.org/copyright), licence ODbL.

## Licence
MIT

### Lagunové mapy („Benátky“)

`--preset lagoon` dá každé město na vlastní malý plochý ostrov (výška 1), takže města nemají kam
růst. Některé sousedy spojuje hráz široká jedno pole a suroviny jsou na kopcovité pevnině na
západě. Najdeš ji i na webu. Hodí se k ní `--town-layout 2x2`. Při ručním načtení heightmapy
nastav „Height of highest peak“ na 12.

```
ottd-scengen --preset lagoon --size 512 --scenario --town-layout 2x2
```

Volby: `--island-size 1.5` (větší ostrovy), `--canals` (suché průplavy: OpenTTD je nezaplaví), `--causeways 0..1`, `--no-mainland`.

## TODO – nápady na nevšední mapy

- [ ] **Fjordy**: dlouhé úzké zálivy, města na úzkých rovných terasách u vody, za nimi strmé skály; železnice potřebuje vysoké mosty nebo tunely.
- [ ] **Kaňon**: jedna velká řeka v hlubokém údolí, města na plošinách na obou stranách; hra se točí kolem mostů přes kaňon.
- [ ] **Horské kapsy**: města v malých rovných kotlinách mezi horami, propojených jen průsmyky.
- [ ] **Atol**: úzký prstenec pevniny kolem laguny; železnice po prstenci, lodě přes lagunu.
- [ ] **Terasy**: svah rozdělený na schody, každé město v jiné výšce, takže záleží na stoupání.
- [ ] **Dvě pevniny**: suroviny na jedné, města na druhé, mezi nimi úzký průliv (jeden obří most, nebo lodě).
- [ ] **Města u řeky**: dlouhá řeka přes mapu s městy na březích; řeka musí být spojená s mořem, aby ji OpenTTD zaplavilo.
- [ ] Laguna: opravdové vodní kanály uvnitř ostrovů (průplavy z heightmapy zůstávají suché; kanály by musel stavět Game Script).
