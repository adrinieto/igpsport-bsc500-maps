# References and sources

## Official iGPSPORT

- BSC500 map download and package layout (Maps/Router, A0/C/`.rtd`):
  <https://www.igpsport.com/uk/support/product/map?id=1076&name=BSC500&mapVersionId=a959751a-21b5-44a3-b713-bc12ebb208ef>
- BSC500 product page (specs, 32 GB storage):
  <https://www.igpsport.com/uk/product/bsc500>
- Product and map catalog API used by the website (observed 2026-12):
  - `https://prod.en.igpsport.com/service/web/api/Support/ProductSupportList?language=en`
  - `https://prod.en.igpsport.com/service/web/api/Map/MapInfoList?mapVersionId=a959751a-21b5-44a3-b713-bc12ebb208ef&language=en`

## Projects consulted

- [`fernandoglatz/igpsport-map-updater`](https://github.com/fernandoglatz/igpsport-map-updater):
  desktop app that regenerates the main visual map; source of the base tag XML
  (`LICENSES/upstream-fernandoglatz/`, Apache 2.0).
- [`alexmi256/igpsport-mapgen`](https://github.com/alexmi256/igpsport-mapgen):
  V3 map generation with a per-tile record budget and measured device limits
  ([device-limits.md](https://github.com/alexmi256/igpsport-mapgen/blob/main/docs/device-limits.md)).
- [`manujedi/BSC300-Maps`](https://github.com/manujedi/BSC300-Maps):
  community V1 BSC300/BSC300T map generator; useful colour legend observation and
  geocode documentation. Not directly usable on the BSC500.
- [`TKlerx/igpsport-map-updater`](https://github.com/TKlerx/igpsport-map-updater):
  CLI-oriented fork; documents that `.rtd` routing files cannot be regenerated.
- [`tm-cms/MapsforgeMapName`](https://github.com/tm-cms/MapsforgeMapName) and the
  [r/cycling guide](https://www.reddit.com/r/cycling/comments/1plvw40/creating_your_own_maps_for_igpsport_bsc300_and/)
  "Creating Your Own Maps for IGPSPORT BSC300 and iGS630s":
  naming and Osmosis/Mapsforge basics (BSC300/BSC300T/iGS630, V1 only).

## Technical documentation and discussions

- Mapsforge map writer: <https://github.com/mapsforge/mapsforge>
- Mapsforge/iGPSPORT format discussion:
  <https://github.com/mapsforge/mapsforge/discussions/1499>
- Cruise map viewer (desktop, opens Mapsforge `.map` files):
  <https://github.com/devemux86/cruiser/releases>
- Osmosis: <https://github.com/openstreetmap/osmosis>
- Geofabrik extracts:
  - Galicia: <https://download.geofabrik.de/europe/spain/galicia/>
  - Galicia polygon: <https://download.geofabrik.de/europe/spain/galicia.poly>
- OpenStreetMap copyright and ODbL:
  <https://www.openstreetmap.org/copyright>

## Community field report

Rennrad-News forum thread with an early independent BSC500 test of an adapted
`fernandoglatz` workflow (map loaded after a reboot; no long-term stability or
routing validation reported):

- <https://www.rennrad-news.de/forum/threads/bike-navis-von-magene-igpsport-und-xcadey-erfahrungsberichte-und-tipps.208027/post-7106474>
- <https://www.rennrad-news.de/forum/threads/bike-navis-von-magene-igpsport-und-xcadey-erfahrungsberichte-und-tipps.208027/post-7108757>
