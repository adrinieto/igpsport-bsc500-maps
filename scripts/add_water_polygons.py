#!/usr/bin/env python3
"""Create thin natural=water polygons from waterway lines and real coastlines.

Why: iGPSPORT BSC500 does not render waterway=river lines and using
natural=coastline for rivers breaks Mapsforge land/sea reconstruction.
Buffered water polygons render as water areas on top of landcover and avoid
the special coastline processing. Real coastlines are optionally buffered into
a thin blue coastal band (coast width 0 disables it).

Input must be a filtered/merged PBF with a valid header bbox, or pass --bbox.
"""

from __future__ import annotations

import argparse
import math
import sys

import osmium
from shapely.geometry import LineString, MultiPolygon, Polygon


def read_bbox(path: str):
    box = osmium.io.Reader(path).header().box()
    if not box.valid():
        return None
    return box.bottom_left.lon, box.bottom_left.lat, box.top_right.lon, box.top_right.lat


def parse_bbox(text: str):
    try:
        vals = tuple(float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("bbox must be four numbers: minLon,minLat,maxLon,maxLat")
    if len(vals) != 4 or vals[0] >= vals[2] or vals[1] >= vals[3]:
        raise argparse.ArgumentTypeError("bbox must be minLon,minLat,maxLon,maxLat")
    return vals


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--bbox", type=parse_bbox, default=None,
                    help="minLon,minLat,maxLon,maxLat for output header; defaults to input header")
    ap.add_argument("--river-width", type=float, default=7.0, help="total river width in metres (default 7)")
    ap.add_argument("--canal-width", type=float, default=5.0, help="total canal width in metres (default 5)")
    ap.add_argument("--stream-width", type=float, default=3.0, help="total stream width in metres (default 3)")
    ap.add_argument("--coast-width", type=float, default=8.0,
                    help="total coastal water-band width in metres; 0 disables it (default 8)")
    ap.add_argument("--simplify-m", type=float, default=1.5, help="polygon simplification tolerance in metres")
    args = ap.parse_args()

    bbox = args.bbox or read_bbox(args.input)
    if bbox is None:
        ap.error("Input PBF has no valid header bbox; pass --bbox minLon,minLat,maxLon,maxLat")
    center_lat = (bbox[1] + bbox[3]) / 2.0
    m_per_deg_lat = 110540.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))

    widths = {
        "river": args.river_width / 2.0,
        "canal": args.canal_width / 2.0,
        "stream": args.stream_width / 2.0,
    }
    coast_half = args.coast_width / 2.0

    def to_m(lon: float, lat: float) -> tuple[float, float]:
        return lon * m_per_deg_lon, lat * m_per_deg_lat

    def to_deg(x: float, y: float) -> tuple[float, float]:
        return x / m_per_deg_lon, y / m_per_deg_lat

    node_base = way_base = 100_000_000_000
    nodes: list[tuple[int, float, float]] = []
    ways: list[tuple[int, list[int], dict[str, str]]] = []
    water_lines = coast_lines = added = failed = 0

    for obj in osmium.FileProcessor(args.input).with_locations():
        if not obj.is_way():
            continue
        tags = dict(obj.tags)
        ww = tags.get("waterway")
        is_coast = tags.get("natural") == "coastline"
        if ww in widths:
            half_width = widths[ww]
            water_lines += 1
        elif is_coast and coast_half > 0:
            half_width = coast_half
            coast_lines += 1
        else:
            continue

        locs = [n.location for n in obj.nodes]
        if len(locs) < 2 or not all(l.valid() for l in locs):
            failed += 1
            continue
        try:
            line = LineString([to_m(l.lon, l.lat) for l in locs])
            geom = line.buffer(half_width, cap_style=1, join_style=1, resolution=2)
            geom = geom.simplify(args.simplify_m, preserve_topology=True)
        except Exception:
            failed += 1
            continue

        polygons = [geom] if isinstance(geom, Polygon) else (
            [p for p in geom.geoms if isinstance(p, Polygon)] if isinstance(geom, MultiPolygon) else []
        )
        for poly in polygons:
            if poly.is_empty or poly.area <= 0.1:
                continue
            coords = [to_deg(x, y) for x, y in poly.exterior.coords]
            if len(coords) > 1 and coords[0] == coords[-1]:
                coords = coords[:-1]  # Shapely repeats the first coordinate to close the ring
            ids = []
            for lon, lat in coords:
                ids.append(node_base)
                nodes.append((node_base, lon, lat))
                node_base += 1
            ids.append(ids[0])  # close the OSM area explicitly
            added += 1
            ways.append((way_base + added, ids, {"natural": "water"}))

    print(f"waterway lines: {water_lines} | coastline lines: {coast_lines} | "
          f"water polygons added: {added} | failed: {failed} | new nodes: {len(nodes)}")

    min_lon, min_lat, max_lon, max_lat = bbox
    header = osmium.io.Header()
    header.add_box(osmium.osm.Box(osmium.osm.Location(min_lon, min_lat), osmium.osm.Location(max_lon, max_lat)))
    header.set("generator", "igpsport-bsc500-maps add_water_polygons.py")
    writer = osmium.SimpleWriter(args.output, header=header, overwrite=True)

    for obj in osmium.FileProcessor(args.input):
        if obj.is_node():
            writer.add_node(obj)
    for nid, lon, lat in nodes:
        writer.add_node(osmium.osm.mutable.Node(id=nid, location=osmium.osm.Location(lon, lat), version=1))
    for obj in osmium.FileProcessor(args.input):
        if obj.is_way():
            writer.add_way(obj)
    for wid, ids, tags in ways:
        writer.add_way(osmium.osm.mutable.Way(id=wid, nodes=ids, tags=tags, version=1))
    for obj in osmium.FileProcessor(args.input):
        if obj.is_relation():
            writer.add_relation(obj)
    writer.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
