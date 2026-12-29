#!/usr/bin/env python3
"""Create a rectangular Osmosis .poly file.

Two equivalent ways to define the rectangle:

    # 50 x 50 km around a point
    python scripts/make_poly.py --center 42.70,-8.00 --width-km 50 --height-km 50 \
      --name "My 50 km area" --output my-area.poly

    # explicit bounding box: minLon,minLat,maxLon,maxLat
    python scripts/make_poly.py --bbox="-8.342,42.475,-7.658,42.925" \
      --name "My 50 km area" --output my-area.poly

The .poly file is a four-corner rectangle; the map filename/geocode iGPSPORT
expects is also rectangular. Use --print-bbox-only to print only
"minLon,minLat,maxLon,maxLat" (useful for shell variables).
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path


def parse_bbox(text: str) -> tuple[float, float, float, float]:
    try:
        vals = tuple(float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("bbox must be four numbers: minLon,minLat,maxLon,maxLat")
    if len(vals) != 4 or vals[0] >= vals[2] or vals[1] >= vals[3]:
        raise argparse.ArgumentTypeError("bbox must be minLon,minLat,maxLon,maxLat")
    return vals  # type: ignore[return-value]


def parse_center(text: str) -> tuple[float, float]:
    try:
        lat, lon = (float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("center must be LAT,LON")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise argparse.ArgumentTypeError("center latitude/longitude out of range")
    return lat, lon


def rectangle_around(lat: float, lon: float, width_km: float, height_km: float):
    """Approximate a WGS84 rectangle of the given size around a point."""
    if width_km <= 0 or height_km <= 0:
        raise ValueError("width and height must be positive")
    phi = math.radians(lat)
    m_per_deg_lat = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi) - 0.0023 * math.cos(6 * phi)
    m_per_deg_lon = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi) + 0.118 * math.cos(5 * phi)
    half_lat = (height_km * 500.0) / m_per_deg_lat
    half_lon = (width_km * 500.0) / m_per_deg_lon
    return lon - half_lon, lat - half_lat, lon + half_lon, lat + half_lat


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    shape = ap.add_mutually_exclusive_group(required=True)
    shape.add_argument("--bbox", type=parse_bbox, help="minLon,minLat,maxLon,maxLat in WGS84 degrees")
    shape.add_argument("--center", type=parse_center, help="LAT,LON of the rectangle centre")
    ap.add_argument("--width-km", type=float, default=50.0, help="rectangle width in km (default 50)")
    ap.add_argument("--height-km", type=float, default=50.0, help="rectangle height in km (default 50)")
    ap.add_argument("--name", default="Generated rectangle", help="polygon name (first line)")
    ap.add_argument("--output", type=Path, required=True, help="output .poly file")
    ap.add_argument("--print-bbox-only", action="store_true",
                    help="print only minLon,minLat,maxLon,maxLat (no progress lines)")
    args = ap.parse_args()

    if args.bbox is not None:
        min_lon, min_lat, max_lon, max_lat = args.bbox
    else:
        lat, lon = args.center
        try:
            min_lon, min_lat, max_lon, max_lat = rectangle_around(lat, lon, args.width_km, args.height_km)
        except ValueError as exc:
            ap.error(str(exc))

    corners = [
        (min_lon, min_lat), (max_lon, min_lat), (max_lon, max_lat),
        (min_lon, max_lat), (min_lon, min_lat),
    ]
    lines = [args.name, "1"]
    lines += [f"   {lon:.7f}   {lat:.7f}" for lon, lat in corners]
    lines += ["END", "END"]
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    bbox_text = f"{min_lon:.6f},{min_lat:.6f},{max_lon:.6f},{max_lat:.6f}"
    if args.print_bbox_only:
        print(bbox_text)
    else:
        print(f"{args.output}: rectangle {bbox_text}")


if __name__ == "__main__":
    main()
