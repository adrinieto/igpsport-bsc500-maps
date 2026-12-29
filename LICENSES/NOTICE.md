# Third-party notices

## fernandoglatz/igpsport-map-updater

The unmodified base tag profiles in `LICENSES/upstream-fernandoglatz/` were copied from
<https://github.com/fernandoglatz/igpsport-map-updater> (branch `main`, December
2026) and are licensed under the Apache License, Version 2.0 (see
`Apache-2.0.txt`).

The two XML files in `tags/` are modified versions of those files, distributed
under the same Apache License, Version 2.0:

- `tag-igpsport-water-polygons.xml`: added forest/landcover, railway and native
  path/footway entries; removed `natural=coastline` and `waterway` entries.
- `tag-igpsport-transform-generic.xml`: removed the `footway -> cycleway`,
  `path -> cycleway` and `sidewalk -> cycleway` translations; kept the other
  upstream translations.

Both files carry a short modification notice in their XML header. Full mapping is
documented in `docs/rendering-and-tags.md` and `tags/README.md`.

## Osmosis and Mapsforge

Osmosis (<https://github.com/openstreetmap/osmosis>) and Mapsforge
(<https://github.com/mapsforge/mapsforge>) are separate projects under their own
licences (LGPL/Apache as stated by their distributions). They are downloaded by
`scripts/setup_tools.sh` and are not included in this repository.

## OpenStreetMap

OSM data is (c) OpenStreetMap contributors and available under the Open Database
License (ODbL): <https://www.openstreetmap.org/copyright>. Any `.map` file built
with this pipeline and redistributed must keep the OSM attribution.

## iGPSPORT

iGPSPORT and its device names are trademarks of their owner. This is an unofficial
community project, not affiliated with or endorsed by iGPSPORT. Official maps and
`.rtd` files are not redistributed here.
