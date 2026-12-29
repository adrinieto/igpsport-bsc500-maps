# Tested builds and results

All device tests below were done on a real **iGPSPORT BSC500, firmware 1.08.005**, with
OpenStreetMap data from **2026-12-27** (Geofabrik Galicia extract). The PC used for
the final Windows builds had 16 GB of RAM. These are community/experimental results,
not a statement from iGPSPORT.

## Maps

Built maps are **not distributed with this repository**. The files, sizes and hashes
below are records of local validation builds; they are not download links. Build the
map for your area with [the pipeline](pipeline.md).

### Santiago de Compostela, 30 km (historical inland test, not distributed)

The first working map was a 30 km Santiago build made with an **inland-only** profile
(not included in this repository): forest, railway, all `path`, `footway` without
sidewalk/crossing, `steps`, and rivers converted to `natural=coastline`. It was used
for local tests and is not part of the public release.

- Validation at zoom 14: 1,190 tiles, 75,620 way appearances, max **2,053 records**
  per tile; the densest tile has 19,210 points and score **2,437**.
- Device test: worked on the test BSC500; all expected features were present.
- The same area with the repository's generic rectangular pipeline (water polygons,
  no `coastline`) was also built and validated locally: 2,052 records maximum and
  score 2,438 in that tile. It has not been separately tested on the device.

### Galicia (generic coastal-safe build)

- File: `ES00002612272ZL2AM01X020.map`
- Size: 50,639,730 bytes
- SHA-256: `f76baa7da757af4abb010ebd68e1b09f2ab5f0962501b9a29e14464e7f3be641`
- Profile: `tags/tag-igpsport-water-polygons.xml` with
  `tags/tag-igpsport-transform-generic.xml`.
- No `natural=coastline`. Waterways and the real coast are thin `natural=water`
  polygons: river 7 m, canal 5 m, stream 3 m, coastal band 8 m total width.
- Validation at zoom 13: 106,065 ways, max 536 records, max score 727.
- Validation at zoom 14: 20,440 tiles (9,774 with data), 618,597 way appearances;
  max **2,052 records** per tile, max score **2,438** (the same Santiago tile). Only
  that tile exceeds 2,300 score; no tile exceeds 2,530.
- `natural=coastline`: absent. `natural=water`: 62,164 tag appearances.
- Device test: works; a few minor coastal artifacts remain, accepted by the tester.

## Iterations and what each one taught

| Attempt | Approach | Outcome |
|---|---|---|
| Roads + basic water | roads, water; no footways, no rail | worked; rivers and railway missing |
| + railway, line water | rail added; rivers as `natural=water` lines | rail visible; line water not rendered |
| + river as coastline | rivers converted to `natural=coastline` | rail and rivers visible inland |
| + forest and paths | forest/green, paths added | forest over river; paths revealed tile-load problems |
| + merging and tuning | all paths/footways/steps, minor-way merge | worked inland; found PBF header bug and tile budget |
| Galicia with river-coastline | same trick applied to a coastal region | broke the coast in Cruiser |
| Galicia with real coastline | real coastline kept; water polygons for rivers | coast still broken (incomplete land/sea reconstruction) |
| Galicia without coastline | no `coastline`; thick river polygons | coast OK; rivers too thick and no coastal edge |
| **Galicia generic final** | no `coastline`; thin river polygons + thin coast band | **works**; minor coastal artifacts |

Version labels used during early experiments were internal and are intentionally not
part of this repository.

## Key lessons

- **Per-tile load** is `ways + POIs + points/50`, not just the number of ways.
  Merging ways reduces load without deleting paths.
- **PBF header bbox** must be valid on every rewritten PBF. Missing header caused
  multi-GB memory blow-ups.
- **`type=hd`** fails with synthetic nodes above 2^31; use `type=ram`.
- **`natural=coastline`** is not a free blue stroke: Mapsforge uses it to build
  land/sea polygons. For the BSC500, avoid it and use thin `natural=water` polygons.
- **Routing `.rtd`** is untouched. Recalculation uses the official graph and does not
  know new roads.
- **The BSC500 theme** is fixed; colours/widths are firmware decisions and no
  official legend is published.

## Known limitations

- No `.rtd`, overview (`A0`) or contour (`C`) generation.
- Visual maps only. Keep the official `A0`, `C`, and `Router/*.rtd` files if those
  matter.
- The coastal band can leave minor artifacts; the sea is not filled blue.
- The BSC500 tile limit is empirical. A score of 2,438 was accepted after device
  testing, but marginally heavier maps lost paths.
- Only BSC500 firmware 1.08.005 was tested. Other V3 devices are expected to share
  the map format but are untested here.
