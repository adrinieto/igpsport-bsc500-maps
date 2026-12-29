# Tile budget and way merging

## Why per-tile load matters

The BSC500 firmware stops drawing some features when a zoom-14 tile contains too many
map records. Third-party measurements on the BiNavi Air (same V3 map family)
identified a practical load model:

```text
score = ways + POIs + points / 50
```

**Source of the reference numbers:** the load formula and the threshold table in
this document come from
[`alexmi256/igpsport-mapgen` — `docs/device-limits.md`](https://github.com/alexmi256/igpsport-mapgen/blob/main/docs/device-limits.md)
(consulted December 2026). Those experiments were run on a **BiNavi Air**, not on a
BSC500. The numbers are therefore a reference, not an iGPSPORT specification.

**Our measurements:** the Santiago and Galicia tables and all validation figures
below were produced during this project. They come from our own map files, counted
with `ValidateMap.java` (ways, points and weighted score per tile), plus real-device
tests on a BSC500 with firmware 1.08.005. The 2,300 target and 2,530 danger line are
engineering choices derived from the third-party table and our observations; they
are not documented firmware limits.

- Each line or polygon (`way`) in a tile counts as one record.
- Each coordinate in those ways contributes a small amount (`points / 50`).
- The same way counts once in **every tile it touches**.
- A vertex-heavy way is heavier than a short one, but separate ways are the main
  driver in dense cities.

Observed behaviour from the V3 experiments:

| records | points | result |
|---:|---:|---|
| 2,323 | 8,500 | everything drawn |
| 2,350 | 8,600 | everything drawn |
| 2,400 | 9,038 | some paths missing |
| 2,444 | 9,503 | most paths and some area fills missing |
| 2,350 | 17,976 | paths, roads and fills missing |
| 1,972 | 22,902 | everything drawn |

So the threshold is **not a hard 2,300**: it depends on records, points, feature
types and firmware. A safe design target is to keep `score` below about 2,300 on
every dense tile, and never exceed the measured failure range ~2,530.

## Santiago 30 km measurements

The “red tile” is zoom-14 tile `x=7803, y=6027` (centre/east Santiago, Spain). It
exposes the problem clearly:

| Configuration | records | points | score |
|---|---:|---:|---:|
| all footways including sidewalks | 4,015 | — | — |
| sidewalk removed | 3,402 | — | — |
| sidewalk + crossing removed | 2,977 | — | — |
| no footways | 1,981 | — | — |
| exact merge, all steps | 2,419 | — | — |
| exact merge, anonymous steps dropped in this tile | 2,085 | — | — |
| **minor merge, all paths/footways/steps** | **2,053** | **19,210** | **2,437** |
| add water polygons over forest (discarded experiment) | 2,075 | 19,512 | 2,465 |
| same experiment with narrower water and no anonymous steps | 2,055 | 18,869 | 2,432 |
| **Galicia final (includes this tile)** | **2,052** | **19,306** | **2,438** |

The final generic Santiago and Galicia score (2,438) is slightly above 2,300, but
the map worked on the tested BSC500; a slightly heavier water-overlay experiment
(2,465) lost paths. Treat 2,300 as a target, and 2,530 as a danger line.

## What caused the load in Santiago

Tile `7803,6027` at zoom 14 had:

- 997 footways after removing sidewalks/crossings;
- 466 residential, 310 pedestrian, 260 service, 210 path, 148 tertiary, 104 primary;
- 247 non-highway ways (water, forest, etc.).

Most of the 997 footways were anonymous; only 36 had a `name`. Sidewalk tagging is
incomplete in OSM, so many ordinary sidewalks remain as anonymous `highway=footway`.
Adding every footway pushed the tile far over the limit.

## The merging algorithm

`scripts/merge_ways.py` reduces the record count **without deleting paths**:

1. Load each candidate way with its node sequence and endpoint directions (local
   planar approximation using WGS84 coordinates).
2. Group ways by `(class, name)`. In the default `minor` mode, `footway`, `path`,
   `pedestrian` and `steps` share one group. In `exact` mode each highway class is
   its own group. `motorway -> trunk`, `steps -> pedestrian`, etc. are normalised
   first.
3. At each node and group, greedily pair way ends whose directions point most
   nearly opposite (the straightest continuation). Each end is paired at most once.
4. Traverse the resulting pair graph into chains. A chain is written as one OSM way
   with all its nodes in order; the shared joint node is not duplicated.
5. Rebuild a new PBF with a valid header bbox. Synthetic way IDs start at `10^13`.

Everything is visual: the OSM way topology is not used by the map renderer, and the
device's routing uses separate `.rtd` files. Nodes are never simplified, so geometry
is preserved.

### Effect

| Dataset | mode | mergeable ways | chains | records removed |
|---|---|---:|---:|---:|
| Santiago 30 km | exact | 63,029 | 45,094 | 17,935 |
| Santiago 30 km | minor (generic test) | 63,029 | 43,781 | 19,248 |
| Galicia | minor | 472,639 | 354,305 | 118,334 |

At tile `7803,6027`, minor merging alone brought the exact-merge count of 2,419
down to 2,053 while retaining every `path` and every `steps` way.

Trade-off: in `minor` mode a merged chain has one `highway` tag, taken from the
first way of the chain. If the theme styles `footway`, `path` and `pedestrian`
differently, some segments will use the style of another minor class. Use
`--mode exact` if this matters and you can afford the extra records.

## Last-resort pruning

If a tile is still too heavy after merging, `merge_ways.py` supports:

```bash
python scripts/merge_ways.py input.pbf output.pbf --bbox="$BBOX" \
  --overloaded-tile 7803,6027 --max-anonymous-steps 0
```

This removes anonymous pedestrian `steps` only in the given zoom-14 tile (named or
bicycle/foot-designated steps are kept). In Santiago, exact merging plus this
pruning dropped the red tile from 2,419 to 2,085 records, but it removed more steps
than necessary. Prefer minor merging and leave this knob off unless validation shows
real saturation.

## Measuring a map

Use `scripts/ValidateMap.java` (see [Pipeline](pipeline.md)). It reports per zoom:

- number of tiles and tiles with data;
- total ways/POIs and maximum ways in a tile;
- maximum score (`ways + POIs + points/50`);
- count of tiles over 2,300 records and over 2,300 score;
- the top five score tiles with coordinates.

`--tile x,y` prints the record count, point count and score for one zoom-14 tile.
`--tags` dumps the map tag dictionary.

## Building a Region with a Different Density

For a different area, repeat the pipeline and inspect the top score tiles. If a
city centre exceeds the target:

1. Try `--mode minor` first.
2. Increase map coverage granularity or split the area into multiple maps if a
   single `.map` is impractical; avoid overlapping main maps.
3. Use `--overloaded-tile` only as a last resort.
4. Re-run the validator; never judge by file size alone.
