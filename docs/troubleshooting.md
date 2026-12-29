# Troubleshooting and lessons learned

This file records the non-obvious failures found while building real maps. Most of
them cost more time than the mapping itself.

## 1. A rewritten PBF without a header bbox makes the map writer consume huge memory

**Symptom:** the build reads all nodes and ways, then dies with
`OutOfMemoryError: Java heap space` while writing the z13 subfile, even with 3 GB,
11 GB, or more heap. A smaller region may build fine while a larger region fails
unexpectedly.

**Cause:** our intermediate PBFs are written with pyosmium `SimpleWriter`. By
default they had no bounding box in the PBF header (`header.box()` was
`(invalid invalid)`), whereas the original Geofabrik PBF has a valid box. Mapsforge's
writer went pathological on the headerless PBF.

**Fix:** every pyosmium-written PBF must get a valid header:

```python
header = osmium.io.Header()
header.add_box(osmium.osm.Box(
    osmium.osm.Location(min_lon, min_lat),
    osmium.osm.Location(max_lon, max_lat),
))
header.set("generator", "your pipeline")
writer = osmium.SimpleWriter(output, header=header, overwrite=True)
```

After the fix, a build that had failed with 11.4 GB of heap finished in ~15 s and
reported ~360 MB estimated memory.

`merge_ways.py` and `add_water_polygons.py` handle this for you. Both accept
`--bbox` because an Osmosis-clipped input often has no header box either.
`rename_map.py` only reads a `.map` header to name the map; it does not write PBFs.

Check the header:

```bash
python - <<'PY'
import osmium
print(osmium.io.Reader('work/area.pbf').header().box())
PY
```

## 2. `type=hd` fails with synthetic nodes; use `type=ram`

Our water polygons add synthetic OSM nodes with IDs around `10^11`, well above the
32-bit signed range. The Mapsforge writer in disk mode (`type=hd`) failed at its
final index step with a misleading message:

```text
Cannot begin reading in Add stage, must call complete first
```

`type=ram` built the same PBF successfully (given enough memory). Always use
`type=ram` with the current `add_water_polygons.py` output. A 16 GB Windows PC
handled Galicia with a ~10 GB heap.

## 3. The process is killed even when the heap limit is not reached

On a memory-constrained Linux host, Java processes can be killed by the host (exit
code 137) before Java throws an OOM. This is not a map error. Check `free -m` and try
on a machine with more free RAM, reduce the area, or use the provided Windows
package.

A full Galicia build (PBF ~60 MB, 618k way appearances at z14, 17,046 water polygons
from 14,653 waterway + 2,650 coastline lines, about 796k new nodes with current script) needed more RAM than a 2 GB container could provide; the same PBF
built on a 16 GB Windows machine.

## 4. `OutOfMemoryError` when building with `type=ram` and a small heap

The writer may need more heap than `-Xmx2g` for a region like Galicia. Give it as
much as the machine can spare. The Windows package's `build.bat` automatically
chooses 70% of total physical RAM (capped at 10 GB). Do not confuse a Java heap
limit with the PBF size: the 60 MB Galicia PBF needed multiple GB of heap.

## 5. `--read-pbf` (non-fast) says "No valid bounding box found in input data"

Osmosis's clipping task can write a PBF without header bbox. Use
`--read-pbf-fast` (as in the pipeline) or pass the bbox for tasks that accept it.
The scripts in this repo read the bbox from the PBF header or accept `--bbox`.

## 6. Missing paths or streets in dense city tiles

**Symptom:** some paths/streets disappear, especially at the centre of a large city.
The map file itself is valid.

**Cause:** per-tile load too high. See
[tile budget and merging](tile-budget-and-merging.md). Count records **and**
points. In Santiago, only counting records suggested the tile was safe (2,053 <
2,300), while the weighted score was 2,437; adding a few more water polygons then
pushed it to 2,465 and paths disappeared on the device.

**What to do:**

1. Run `ValidateMap`; find the highest score tile.
2. Use `merge_ways.py --mode minor` (default).
3. If still over, consider `--overloaded-tile x,y --max-anonymous-steps N` on that
   tile only.
4. Reduce added water polygons or widths if they are the extra load.
5. Rebuild and retest.

Do not fix this by deleting all footways: it solves the number but defeats the
purpose of the map.

## 7. Coastline gaps / white or green cut-outs near the sea

**Symptom:** in Cruiser (or on the device) coastal regions show white gaps,
fragmented green polygons, or missing roads; the rest of the map is fine.

**Causes, in order of discovery:**

1. Mapping **rivers** to `natural=coastline` makes Mapsforge's land/sea
   reconstruction fail. This is not a blue-line style; it is geometry processing.
2. Even the **official coastline lines**, clipped to a regional polygon, can leave
   incomplete contours that Mapsforge cannot close into land/sea. In Galicia,
   removing `natural=coastline` was the only test that rendered the coast cleanly.
3. Wide water buffers can cover paths near rivers.

**Final approach in this repo:**

- No `natural=coastline` in the profile (`tag-igpsport-water-polygons.xml`).
- Waterways become thin `natural=water` polygons.
- Real coastlines optionally become a thin `natural=water` band
  (`--coast-width 8`, or 0 for inland).
- Widths are total metres: river 7, canal 5, stream 3, coast 8. Larger values are
  visibly too thick and cover nearby paths.

**Trade-off:** the sea is not filled blue and there is no true coastline stroke;
the coast band is an approximation. A few minor coastal artifacts can still occur.
This was accepted for the Galicia map because it renders the coast correctly enough
to navigate. Removing `coastline` is expected to be more reliable than trying to
repair the extract's coastline.

## 8. The `.rtd` file that ends in E does not open in Cruiser

`Router/ES0000E.rtd` (and the N/R/S/W files) are proprietary routing data, not
Mapsforge maps. Cruiser only opens `.map` files. The letter suffixes are not
documented. Keep all five `.rtd` files and do not try to open or convert them.

## 9. A map copied from macOS/Linux does not show

iGPSPORT warns that map files downloaded on macOS/Linux can be corrupted; the
community has also seen maps copied to the device from those systems fail to appear.
On Windows the build works; if copying from macOS/Linux, verify the copy checksum
and use a tool known to write device-compatible files. Always copy the `.map`
yourself after a checksum match and reboot the device once after replacing the main
map.

## 10. The map does not appear after installation

Check:

- filename is exactly `[CC][RRRR][YYMMDD][GEOCODE].map` (no `(1)`, no suffix);
- only one main `ES0000...` is present in `iGPSPORT/Maps`; the official national
  main and a custom regional main with the same code cannot coexist;
- the file is inside `iGPSPORT/Maps` (not a subfolder);
- overview (`XX00A0...`) and contours (`XX0000C.map`) are still present if they were
  there before;
- device powered off during copying and rebooted after; if needed, reboot once more.

## 11. Routing does not use the new paths

Expected. Routing comes from the official `.rtd` graph, which is not regenerated.
New roads appear visually but are unknown to recalculation; old roads can remain in
the router even if removed from OSM. Plan with an external fresh-OSM router and send
a track if you need new roads; on-device rerouting still uses the old graph.

## 12. Entity IDs / file names

- The final `.map` filename encodes the bounding box, not the polygon shape or area
  name. Always generate it with `rename_map.py` after the build.
- Use the OSM data date (`YYMMDD`) in the filename; do not use the build date.
- For a sub-area, keep the official country/region prefix (for Spain, `ES0000`) if
  you want to keep using the official router files.
