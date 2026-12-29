# iGPSPORT map format (BSC500 / V3 family)

## Scope

This project generates **visual Mapsforge maps** for the iGPSPORT **V3** map family.
It was tested on a real **BSC500 with firmware 1.08.005**. The V3 family also includes
BiNavi, BiNavi Air and iGS800; compatibility with those devices is expected from
shared packages and third-party tools but is **not tested here**.

| Family | Devices | Package shape |
|---|---|---|
| V1 | BSC300, BSC300T, iGS630 | one `.map` main file; no overview, contours or router files |
| V2 | iGS630S | main map + five router `.rtd` files |
| **V3** | **BSC500**, BiNavi, BiNavi Air, iGS800 | main map + overview + optional contours + five router `.rtd` files |
| V4 | BiNavi Ultra | different `.imap` format; unsupported |

V3 is **iGPSPORT's map generation**, not the Mapsforge container version. The maps
produced here use Mapsforge file-format specification version 3.

## Official V3 package

An official package (for example `ES00.zip` for Spain) contains:

```text
ES00/
  Maps/
    ES00002606202ZL2AM09F07E.map   main detailed map (zoom 13-14)
    ES00A026062006Q05500L00H.map   overview (zoom 9-11), region code 00A0
    ES0000C.map                    optional contours/elevation
  Router/
    ES0000E.rtd
    ES0000N.rtd
    ES0000R.rtd
    ES0000S.rtd
    ES0000W.rtd
```

| File | Role | Regenerated here? |
|---|---|---|
| `XX0000<date><geocode>.map` | detailed visual map | **yes** |
| `XX00A0<date><geocode>.map` | zoomed-out overview | no; keep official |
| `XX0000C.map` | contours / elevation | no; keep official |
| `Router/XX0000{E,N,R,S,W}.rtd` | offline routing graph | **no**; keep official |

The five `.rtd` files are proprietary routing data. Their letters `E/N/R/S/W` are
**not documented**; they have very different sizes and are not redundant copies.
Keep all five. Cruiser and other Mapsforge viewers cannot open `.rtd` files.

### File naming

```text
[CC][RRRR][YYMMDD][GEOCODE].map
```

Example: `ES00002612272ZL2AM01X020.map` is `ES` + `0000` + `261227` + `2ZL2AM01X020`.

- `CC`: ISO country code.
- `RRRR`: region/product code (`0000` main, `00A0` overview).
- `YYMMDD`: OSM data date.
- `GEOCODE`: 12 Base36 characters, four groups of three:
  `xStart`, `yStart`, `xSpan - 1`, `ySpan - 1` on the zoom-13 Web Mercator tile grid
  (8192 tiles per axis). The `GEOCODE` describes the map bounding box.

A custom map that should use the device's existing router must keep the same
country/region prefix as the official router files (`ES0000` for Spain). Do not
invent a new region code for a sub-area unless you are prepared to lose routing.

## What must not coexist

Two files with `ES0000` main-map codes that cover overlapping tiles compete in the
device's map lookup. A custom map must replace the official main file, not sit next
to it. The official overview `A0`, contours `C` and `Router/*.rtd` stay in place.

Consequences of a regional custom map using `ES0000`:

- the custom area has detailed visual coverage;
- outside that area there is no detailed **main** coverage;
- the official overview still covers the whole country at overview zooms;
- routing remains the official national graph.

## Official catalogs and API

iGPSPORT's public map pages use unauthenticated JSON endpoints (observed 2026-12):

- Products and `mapVersionId`:
  `https://prod.en.igpsport.com/service/web/api/Support/ProductSupportList?language=en`
- Map list for BSC500's V3 catalog (`mapVersionId=a959751a-21b5-44a3-b713-bc12ebb208ef`):
  `https://prod.en.igpsport.com/service/web/api/Map/MapInfoList?mapVersionId=a959751a-21b5-44a3-b713-bc12ebb208ef&language=en`

The public page is
<https://www.igpsport.com/uk/support/product/map?id=1076&name=BSC500&mapVersionId=a959751a-21b5-44a3-b713-bc12ebb208ef>.

iGPSPORT warns that downloading official map packages on Linux or macOS may corrupt
them and recommends Windows.

## Header details

Official V3 maps observed in 2026:

- older writer string `mapsforge-map-writer-0.16.Q`;
- most have map-format header version `0x00000003`; an Andorra sample had
  `0x80000003` (the high bit set). Its meaning is not documented;
- standard Mapsforge readers reject `0x80000003` ("unsupported file version").

Maps produced by this project use a normal Mapsforge header with version
`0x00000003` and the map writer identified as `mapsforge-map-writer-0.27.0`. They load
and render on the tested BSC500.

## Related documents

- [Pipeline](pipeline.md)
- [Rendering and tag mapping](rendering-and-tags.md)
- [Tile budget and way merging](tile-budget-and-merging.md)
- [Troubleshooting](troubleshooting.md)
