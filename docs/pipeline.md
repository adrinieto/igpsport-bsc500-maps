# Building a custom map: generic pipeline

The pipeline turns an OpenStreetMap extract clipped to an area of your choice into a
Mapsforge `.map` that the BSC500 displays. It only changes the visual map; the
device's routing (`Router/*.rtd`), overview (`A0`) and contour (`C`) files stay
untouched.

The commands below were tested on Linux with Java 21 and Python 3.12, and the same
build commands work on 64-bit Windows with a bundled JRE. The output is a plain
Mapsforge map; no files are written to a device by these scripts.

## 0. Prerequisites

- Java 21 (only the runtime is needed to build maps; a JDK is needed to compile the
  validator).
- Python 3.11+ with `osmium` (pyosmium) and `shapely`.
- `curl` and `unzip` for `scripts/setup_tools.sh`.
- Enough RAM. The Galicia full-region build (about 60 MB PBF, 618k way appearances at z14) needed
  several GB with `type=ram`; a 16 GB PC handled it with a 10 GB heap. A small
  50 x 50 km inland area builds comfortably in under 2 GB.

Bootstrap the Java tools and Python environment:

```bash
# from the repository root
bash scripts/setup_tools.sh

python3 -m venv .venv
. .venv/bin/activate
pip install osmium shapely
```

This creates:

```text
tools/osmosis-0.49.2/
tools/mapsforge-map-writer-0.27.0-jar-with-dependencies.jar
tools/reader/mapsforge-map-{reader,map,core}-0.25.0.jar
```

The `tools/` directory is ignored by git.

## 1. Choose an area and create its polygon

Use the helper to create a rectangular polygon either from a centre point and
size in kilometres, or from an explicit bounding box:

```bash
# 50 x 50 km around a point (WGS84); works for any latitude
python scripts/make_poly.py --center 42.70,-8.00 --width-km 50 --height-km 50 \
  --name "My 50 km area" --output my-area.poly

# equivalent explicit bbox: minLon,minLat,maxLon,maxLat
python scripts/make_poly.py --bbox="-8.305114,42.474951,-7.694886,42.925049" \
  --name "My 50 km area" --output my-area.poly
```

Both forms write a four-corner Osmosis `.poly` file. `examples/50km-area.poly` and
`examples/galicia.poly` are rectangular examples. This is the standard clipping
shape for this repository: it is simple, and the iGPSPORT filename/geocode encodes a
rectangular bbox anyway. A larger rectangle includes the corner areas too, so choose
a bbox that covers only what you need. If you have an administrative `.poly` you may
still pass it to Osmosis, but the tested workflow uses rectangles.

Set variables used by the following steps:

```bash
export AREA=my-area
export POLY=my-area.poly
export BBOX="-8.305114,42.474951,-7.694886,42.925049"   # minLon,minLat,maxLon,maxLat
```

To get the bbox automatically from the centre/size form:

```bash
export BBOX="$(python scripts/make_poly.py --center 42.70,-8.00 --width-km 50 --height-km 50 \
  --name "My 50 km area" --output "$POLY" --print-bbox-only)"
```

The example centre above lies inside the Galicia extract, so it can be used directly
with the download command in the next section. The Galicia region itself uses
`examples/galicia.poly` and bbox `-9.779014,41.80443,-6.727066,44.14855`; a polygon's
bbox is the bounding box of its vertex list, **not** the bbox of the larger Geofabrik
extract.

## 2. Download and clip OSM data

Choose the smallest Geofabrik extract that contains your point or area (for the
example centre, the Galicia extract). Save it under `download/` (ignored by git).

```bash
mkdir -p download work output
export PBF_URL="https://download.geofabrik.de/europe/spain/galicia/galicia-latest.osm.pbf"
curl -L -o download/extract.osm.pbf "$PBF_URL"
```

Clip with Osmosis:

```bash
java -Xmx1536m -cp "tools/osmosis-0.49.2/lib/*" \
  org.openstreetmap.osmosis.core.Osmosis \
  --read-pbf-fast file="download/extract.osm.pbf" \
  --bounding-polygon file="$POLY" \
  --write-pbf file="work/${AREA}_clip.pbf"
```

> The clipped PBF written by Osmosis may have no bounding box in its header. The
> next step therefore receives the area bbox explicitly with `--bbox`. If you use
> the original Geofabrik PBF without clipping, the script reads the PBF header
> instead.

## 3. Filter and merge ways

`merge_ways.py` keeps the visual-map features (roads, paths, water/forest, railway
and relevant multipolygon members), drops buildings/addresses/POIs, removes
`footway=sidewalk` and `footway=crossing`, and merges continuous same-class,
same-name ways. Keeping fewer way records per tile is essential on the BSC500; see
[tile budget and merging](tile-budget-and-merging.md).

```bash
python scripts/merge_ways.py \
  work/${AREA}_clip.pbf work/${AREA}_merged.pbf \
  --bbox="$BBOX" --mode minor
```

- `--mode minor` (default) merges `footway`, `path`, `pedestrian` and `steps` as
  one minor-path group. This keeps all paths/steps while reducing records.
- `--mode exact` only merges identical `highway` classes; use it if you need the
  visual distinction between footways, paths and pedestrian ways.
- All `highway=path` ways are kept. `highway=steps` is mapped to `pedestrian` by
  the transform later.
- `--overloaded-tile x,y --max-anonymous-steps N` is an optional last-resort knob
  for a particular zoom-14 tile (comma-separated x,y; get it from `ValidateMap` or
  from a viewer). It caps anonymous steps in that tile; named or bicycle-accessible
  steps are always kept.

## 4. Create water and coast polygons

The BSC500 does not render `waterway=river` lines, and using `natural=coastline` for
rivers or coastlines breaks Mapsforge's land/sea reconstruction on this device. Both
watercourses and, optionally, the real coastline are converted to thin
`natural=water` polygons:

```bash
python scripts/add_water_polygons.py \
  work/${AREA}_merged.pbf work/${AREA}_water.pbf \
  --bbox="$BBOX" \
  --river-width 7 --canal-width 5 --stream-width 3 \
  --coast-width 8
```

Widths are **total** widths in metres. Use `--coast-width 0` for inland extracts;
the default band only affects existing `natural=coastline` lines. The script also
adds a valid PBF header bbox.

The number of polygons and nodes depends on the local data. In the tested Galicia
build: 14,653 waterway lines + 2,650 coastline lines -> 17,046 `natural=water`
polygons (about 796k new nodes with the current script; the published Galicia map was
built before a duplicate-endpoint fix and used about 813k).

## 5. Build the `.map`

```bash
java -Xms256m -Xmx1536m -XX:+UseSerialGC \
  -cp "tools/osmosis-0.49.2/lib/*:tools/mapsforge-map-writer-0.27.0-jar-with-dependencies.jar" \
  org.openstreetmap.osmosis.core.Osmosis \
  --read-pbf-fast file="work/${AREA}_water.pbf" \
  --bounding-polygon file="$POLY" \
  --tag-transform file="tags/tag-igpsport-transform-generic.xml" \
  --mapfile-writer file="work/${AREA}.map" type=ram \
  zoom-interval-conf=13,13,13,14,14,14 threads=1 \
  tag-conf-file="tags/tag-igpsport-water-polygons.xml"
```

Notes:

- Use `type=ram`. `type=hd` fails at its final index step for our generated water
  nodes (synthetic IDs above 2^31); `ram` works with enough heap.
- On a small-RAM container, a full-region build can be killed by the host even if
  the Java heap limit is not reached; build on a machine with enough free RAM or
  reduce the area.
- On Windows, replace `:` in classpaths with `;` and quote paths. This applies to
  both the build command above and the validator command in step 7.

## 6. Rename for iGPSPORT

The iGPSPORT filename encodes the map's bounding box. `rename_map.py` reads the map
header, computes the Geocode and copies it into `scheduled-maps/` (or another
folder):

```bash
python scripts/rename_map.py \
  --map work/${AREA}.map --country ES --region 0000 --date 261227 \
  --output-dir scheduled-maps
```

Check the printed bbox and geocode. The date must be the OSM extract date, not the
build date. The tested Galicia map is `ES00002612272ZL2AM01X020.map`; your area's
geocode will differ.

`RRRR=0000` is the main-map region code. Keep the official router prefix when you
want the device to keep using its existing `.rtd` files.

## 7. Validate before copying

Compile and run the validator:

```bash
CP="tools/reader/mapsforge-map-reader-0.25.0.jar:tools/reader/mapsforge-map-0.25.0.jar:tools/reader/mapsforge-core-0.25.0.jar:tools/osmosis-0.49.2/lib/slf4j-api-1.7.32.jar"
javac -cp "$CP" -d tools/reader scripts/ValidateMap.java
java -Xmx1g -cp "tools/reader:$CP" ValidateMap scheduled-maps/ES00002612273052BH00G00H.map \
  --tile 7803,6027
```

What to look at:

- `fileVersion=3`, zooms 13 and 14, no `natural=coastline` (if using this pipeline),
  and the expected `natural=water` count.
- `maxWaysInTile` and `maxScore` at zoom 14. The load model is
  `score = ways + POIs + points/50`; see [tile budget](tile-budget-and-merging.md).
- `overRecords2300` and `overScore2300`; ideally both zero on every populated tile.
  The reference “safe” threshold from third-party experiments is around 2,300-2,400
  and is firmware-dependent.
- Use `--tags` to dump the tag dictionary; use `--tile x,y` to inspect one tile.

## 8. Install on the BSC500

1. Back up the entire `iGPSPORT` folder from the device.
2. In `iGPSPORT/Maps`, remove the **main** official map with the same
   country/region prefix (for Spain: `ES00002606202ZL2AM09F07E.map`). Keep the
   overview `ES00A0...`, contours `ES0000C.map`, and all `Router/*.rtd` files.
3. Copy the custom main map into `iGPSPORT/Maps` under its final filename.
4. Eject safely, disconnect, power on. If the map does not appear at first, reboot
   once.
5. Check that the map shows the expected area and that the device still calculates
   routes with the official router. Recalculate tests are essential when the new
   map contains roads that did not exist in the official router graph.

The visual map is independent from routing: a new road can be drawn without being
known to the router. Conversely, the official router may still route along roads
that the new map omits.

## Known limitations

- No routing graph (`.rtd`) or overview (`A0`) or contours (`C`) are generated.
- Only areas covered by your polygon have detailed visual coverage. If you use the
  national `ES0000` prefix, the official national main map must be removed and the
  rest of the country loses detailed main-map coverage.
- `natural=coastline` is intentionally absent for coastal areas in this approach.
  A thin water band approximates the coast; small coastal artifacts are possible.
- Forest areas can still paint over line features; the tested workaround is the
  water-polygon approach used here.
- The BSC500 theme is fixed. Which tags produce which exact colours/widths is not
  officially documented.
- Tested only on BSC500 firmware 1.08.005, with the OSM data of 2026-12-27.
