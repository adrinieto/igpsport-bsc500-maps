# Tag profiles

This directory contains the two XML files used by the generic build. Both are
needed for every build; pass them to Osmosis:

```bash
--tag-transform file=tags/tag-igpsport-transform-generic.xml
--mapfile-writer file=build.map ... tag-conf-file=tags/tag-igpsport-water-polygons.xml
```

| File | Role |
|---|---|
| `tag-igpsport-water-polygons.xml` | **Which OSM tags are written into the `.map`.** Includes roads, all `path`/`footway`, forest and other landcover, `railway`, and `natural=water` polygons. Deliberately **excludes** `natural=coastline` and raw `waterway` lines. |
| `tag-igpsport-transform-generic.xml` | **What gets rewritten before the tag filter.** Converts `steps` to `pedestrian`, `motorway` to `trunk`, etc. It does **not** rewrite rivers to `natural=coastline`. |

The first file is a filter (whitelist). The second is a rewrite table. That is why
there are two XML files instead of one.

## Why coastline and waterway are absent from the profile

- The BSC500 does not render raw `waterway=river/stream` lines.
- `natural=coastline` invokes Mapsforge's special land/sea polygon construction.
  Using it for rivers, or even for a clipped regional coastline, caused broken
  coastal rendering on the tested device.
- Instead, `scripts/add_water_polygons.py` turns waterways and (optionally) real
  coastlines into thin `natural=water` polygons before the build. Those polygons are
  kept by the profile and drawn as water areas.

## Provenance and licence

The files are derived from the tag mapping of
[`fernandoglatz/igpsport-map-updater`](https://github.com/fernandoglatz/igpsport-map-updater).
The unmodified reference copies are kept in
`LICENSES/upstream-fernandoglatz/` and both the originals and these derivatives are
under the Apache License 2.0 (see `LICENSES/Apache-2.0.txt` and
`LICENSES/NOTICE.md`).

`docs/rendering-and-tags.md` lists the complete OSM-to-map tag mapping.
