# Custom maps for iGPSPORT BSC500 (V3 maps)

Build detailed, up-to-date visual maps for the iGPSPORT **BSC500** from
OpenStreetMap, while keeping the official routing files and without touching the
device from the build scripts.

This repository documents the full process learned while producing a generic
**50 x 50 km inland area** and **the whole of Galicia** (Spain). It provides generic,
configurable scripts so another area can be built from any rectangular bounding box.
Measurements from the earlier test builds are in [docs/results.md](docs/results.md).

> **Unofficial and experimental.** Not affiliated with or endorsed by iGPSPORT.
> Tested on a BSC500 with firmware 1.08.005. Use at your own risk; always back up
> the device first.

## What it can and cannot do

- **Can:** replace the visual map that is drawn on the BSC500: streets, paths,
  cycleways, footways, steps, railway, water, forest and other landcover.
- **Cannot:** regenerate the routing graph (`Router/*.rtd`), overview (`XX00A0...`)
  or contours (`XX0000C.map`). On-device route recalculation keeps using the
  official `.rtd` files: new roads are visible but unknown to recalculation.
- **Not supported:** V1/V2 devices (BSC300/BSC300T/iGS630/iGS630S) and V4 `.imap`
  devices (BiNavi Ultra).

## Maps and binaries

**No prebuilt maps or Windows builder packages are published.** This repository
contains source code and documentation only; build the map for your own area with
the pipeline below. The `.map`, PBF, JRE and other binaries are ignored by Git.

Maps mentioned in [docs/results.md](docs/results.md) are local test artifacts, kept
there as validation records and not distributed through this repository. No release
assets are planned.

## Quick start

Requirements: Java 21, Python 3.11+ (`osmium`, `shapely`), `curl`, `unzip`.

```bash
# 1. download Osmosis, Mapsforge writer and reader jars into tools/
bash scripts/setup_tools.sh
python3 -m venv .venv && . .venv/bin/activate
pip install osmium shapely

# 2. define a 50 x 50 km rectangle around a point (WGS84)
export AREA=my-area
export BBOX="$(python scripts/make_poly.py --center 42.70,-8.00 \
  --width-km 50 --height-km 50 --name "My 50 km area" \
  --output ${AREA}.poly --print-bbox-only)"
export POLY=${AREA}.poly

# 3. download the smallest Geofabrik PBF containing your point and clip it
#    (example URL: Galicia; replace with the extract for your area)
mkdir -p download work output
export PBF_URL="https://download.geofabrik.de/europe/spain/galicia/galicia-latest.osm.pbf"
curl -L -o download/extract.osm.pbf "$PBF_URL"
java -Xmx1536m -cp "tools/osmosis-0.49.2/lib/*" \
  org.openstreetmap.osmosis.core.Osmosis \
  --read-pbf-fast file=download/extract.osm.pbf \
  --bounding-polygon file="$POLY" --write-pbf file=work/${AREA}_clip.pbf

# 4. filter + merge ways (valid header bbox is written by the script)
python scripts/merge_ways.py work/${AREA}_clip.pbf work/${AREA}_merged.pbf \
  --bbox="$BBOX" --mode minor

# 5. rivers/coast become thin natural=water polygons (0 disables the coast band)
python scripts/add_water_polygons.py work/${AREA}_merged.pbf work/${AREA}_water.pbf \
  --bbox="$BBOX" --river-width 7 --canal-width 5 --stream-width 3 --coast-width 0

# 6. build the map
java -Xms256m -Xmx1536m -cp "tools/osmosis-0.49.2/lib/*:tools/mapsforge-map-writer-0.27.0-jar-with-dependencies.jar" \
  org.openstreetmap.osmosis.core.Osmosis \
  --read-pbf-fast file=work/${AREA}_water.pbf --bounding-polygon file="$POLY" \
  --tag-transform file=tags/tag-igpsport-transform-generic.xml \
  --mapfile-writer file=work/${AREA}.map type=ram \
  zoom-interval-conf=13,13,13,14,14,14 threads=1 \
  tag-conf-file=tags/tag-igpsport-water-polygons.xml

# 7. rename for iGPSPORT (date = YYMMDD of the OSM extract)
python scripts/rename_map.py --map work/${AREA}.map --country ES --region 0000 \
  --date 261227 --output-dir scheduled-maps
```

The Quick start builds a generic inland example; its output has not been tested on a
device. Tested builds and their validation live in [docs/results.md](docs/results.md).

The complete walkthrough, validation and device installation steps are in
[docs/pipeline.md](docs/pipeline.md).

## Repository layout

```text
scripts/
  make_poly.py              bbox -> rectangular Osmosis .poly (4 corners)
  merge_ways.py             filter, merge ways, write valid PBF header bbox
  add_water_polygons.py     waterway/coast lines -> thin natural=water polygons
  rename_map.py             .map header bbox -> iGPSPORT filename/geocode
  ValidateMap.java          tile load, points, weighted score, tag inventory
  setup_tools.sh            download Java tools into tools/ (gitignored)
tags/
  tag-igpsport-water-polygons.xml      tag whitelist (no coastline/waterway)
  tag-igpsport-transform-generic.xml   rewrite rules before the whitelist
  README.md                             explains the two files and their provenance
docs/                       format, pipeline, rendering, budget, troubleshooting
examples/                   50km-area.poly, galicia.poly
LICENSES/                   Apache 2.0 notice for derived XML
```

## Documentation

| Document | Contents |
|---|---|
| [docs/pipeline.md](docs/pipeline.md) | full generic build guide and device installation |
| [docs/map-format.md](docs/map-format.md) | BSC500/V3 package structure, naming, `.rtd`, official catalogs |
| [docs/rendering-and-tags.md](docs/rendering-and-tags.md) | what the fixed theme draws, tag mapping, rivers/coast |
| [docs/tile-budget-and-merging.md](docs/tile-budget-and-merging.md) | per-tile load model, merge algorithm, limits |
| [docs/troubleshooting.md](docs/troubleshooting.md) | PBF header bug, memory, `type=hd`, coast artifacts, missing paths |
| [docs/results.md](docs/results.md) | tested builds, hashes, version history and limitations |
| [docs/references.md](docs/references.md) | sources and related projects |
| [tags/README.md](tags/README.md) | the two XML profiles and their provenance |

## A few things that matter

- **The PBF header bbox is critical.** A headerless PBF written by pyosmium made
  Mapsforge consume >11 GB of heap. Every PBF rewrite must include a valid bbox.
- **Use `type=ram`.** The disk writer (`type=hd`) fails with the synthetic high node
  IDs used for water polygons.
- **Per-tile load is `ways + points/50`.** A tile under 2,300 *records* can still be
  over 2,300 *score*. Merge ways first; prune only as a last resort.
- **Never map rivers to `natural=coastline` for coastal areas.** It breaks land/sea
  reconstruction. Use thin `natural=water` polygons; optionally add a thin coast
  band and accept minor coastal artifacts.
- **Keep the official `Router/*.rtd`, overview and contours.** Routing, overview and
  elevation are not regenerated.

## Credits and licence

- Base XML derived from
  [`fernandoglatz/igpsport-map-updater`](https://github.com/fernandoglatz/igpsport-map-updater),
  Apache License 2.0; see `LICENSES/Apache-2.0.txt`.
- Research references: [`alexmi256/igpsport-mapgen`](https://github.com/alexmi256/igpsport-mapgen),
  [`manujedi/BSC300-Maps`](https://github.com/manujedi/BSC300-Maps).
- Code in `scripts/` is released under the MIT License (`LICENSE`).
- The XML tag profiles are derived from the Apache-2.0 upstream files; see
  [LICENSES/NOTICE.md](LICENSES/NOTICE.md).
- Map data © OpenStreetMap contributors, ODbL.
