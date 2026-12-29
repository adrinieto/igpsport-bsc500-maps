# Rendering and tag mapping

The BSC500 uses a **fixed firmware theme**. A `.map` file can contain OSM data and
tags, but it cannot define colours, line widths or drawing order. iGPSPORT does not
publish a legend for the BSC500 theme. The only public community legend found is for
the older BSC300 and is only a rough reference:

| Feature (BSC300 observation) | Appearance |
|---|---|
| `trunk`, `primary` + links | thick yellow line |
| `secondary`, `tertiary` + links | thinner yellow line |
| `cycleway`, `living_street`, `pedestrian`, `track` | thin white line |
| `residential`, `road`, `unclassified`, `service` | medium grey line |

Do not assume the BSC500 uses exactly the same colours. On our test BSC500, the
theme drew streets, railway, forest and the water polygons described below.

## Profile used by this project

The generic profile is `tags/tag-igpsport-water-polygons.xml` with
`tags/tag-igpsport-transform-generic.xml`.

### Roads and paths

| OSM source | Stored / rendered as | Zoom |
|---|---|---:|
| `highway=trunk`, `trunk_link`, `primary`, `primary_link`, `secondary`, `secondary_link`, `tertiary`, `tertiary_link` | same | 13 |
| `highway=motorway` / `motorway_link` | `trunk` / `trunk_link` | 13 |
| `highway=residential`, `unclassified`, `service`, `living_street`, `pedestrian`, `road`, `track`, `cycleway` | same | 14 |
| `highway=path`, `highway=footway` | same (native tags) | 14 |
| `highway=steps` | `pedestrian` | 14 |
| `highway=bridleway` | `cycleway` | 14 |
| `highway=byway` | `track` | 14 |
| `highway=construction`, `raceway`, `bus_guideway` | `road` | 14 |
| `highway=services` | `service` | 14 |
| `footway=sidewalk`, `footway=crossing` | dropped | — |

All `highway=path` ways are retained. `highway=footway` is retained except for
sidewalks and crossings. Road/path names (`name`) are preserved and shown according
to the device's road-name setting.

### Water, rivers and coast

This is the most device-specific part.

| OSM source | Device behaviour |
|---|---|
| `waterway=river`, `stream`, `canal` as raw lines | **not drawn** by the BSC500 theme |
| `natural=water` on a **line** | treated as an area; not useful for a line |
| `natural=water` as a **polygon** | drawn as water area (blue) |
| `natural=coastline` | special Mapsforge coastline; used to build land/sea polygons |
| `natural=coastline` on rivers | **breaks** land/sea construction on the BSC500/Cruiser |
| `natural=coastline` on the real coast | still produced gaps/artifacts in the tested region |

Final approach:

1. **Never put `natural=coastline` in the `.map`.** The profile
   `tag-igpsport-water-polygons.xml` excludes both `coastline` and `waterway` lines.
2. Convert `waterway=river/stream/canal` lines into thin `natural=water` polygons
   with `add_water_polygons.py`. These are rendered as water areas on top of
   landcover.
3. For coastal areas, optionally convert the **real** `natural=coastline` lines into
   a thin `natural=water` band (`--coast-width`, default 8 m). This draws a blue
   coastal edge without invoking Mapsforge's coastline processing.

Widths are configurable (total widths): river 7 m, canal 5 m, stream 3 m, coast 8 m
by default. Wider values look closer to filled water but can cover nearby paths and
increase tile load. Values around 24 m for rivers were visibly too thick in testing.

Why not `natural=coastline` for rivers? In Mapsforge that tag is not just a blue
line: it is input for constructing sea/land polygons. Marking thousands of river
ways as coastline produced broken white/green coastal regions. Removing
`natural=coastline` made the coast usable; a few minor artifacts may remain with
the thin coast band.

### Railway

| OSM source | Stored as |
|---|---|
| `railway=rail`, `narrow_gauge`, `light_rail` | same |

Tested on the BSC500: `railway=rail` is drawn. The official V3 Estonia map contains
`railway=rail`, which supports this result. Railway stations are **not** included.

### Forest and other green areas

| OSM source | Zoom |
|---|---:|
| `natural=wood`, `landuse=forest` | 13 |
| `natural=scrub`, `natural=grassland`, `landuse=meadow`, `landuse=grass`, `leisure=park` | 14 |

These are painted as green fills. `natural=wood` and `landuse=forest` are present in
the official V3 Andorra map, so the theme knows them. Fills are drawn after stroke
features in the theme; with the water-polygon approach water areas remain visible
over forest in testing.

### Not included

Buildings, addresses, POIs, shops, amenities, administrative boundaries, route
relations, `surface`, `smoothness`, `tracktype`, `access`, contour/DEM data and
place labels are not part of the generated `.map`. Road/path `name` tags are kept.

## Tag files

This repository uses exactly two XML files, both in `tags/`:

| File | Purpose |
|---|---|
| `tags/tag-igpsport-water-polygons.xml` | tag whitelist: roads, paths, forest, railway, `natural=water`; **no `coastline`, no raw `waterway` lines** |
| `tags/tag-igpsport-transform-generic.xml` | rewrite rules applied before the whitelist (steps -> pedestrian, motorway -> trunk, etc.; no river-to-coastline) |

The unmodified reference XML from `fernandoglatz/igpsport-map-updater` is kept for
attribution in `LICENSES/upstream-fernandoglatz/` (Apache 2.0). An earlier
inland-only profile used `natural=coastline` for rivers; it is intentionally not
included because it fails near the coast. See [tags/README.md](../tags/README.md).
