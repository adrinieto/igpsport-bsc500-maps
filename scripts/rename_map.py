#!/usr/bin/env python3
"""Copy a generated Mapsforge .map to an iGPSPORT-compatible filename.

Reads the map header bounding box, encodes the zoom-13 tile rectangle as a
12-character base36 GEOCODE and builds:

    [CC][RRRR][YYMMDD][GEOCODE].map

Example:
    python scripts/rename_map.py --map output/area.map --country ES \
        --region 0000 --date 261227 --output-dir scheduled-maps
"""

from __future__ import annotations

import argparse
import math
import shutil
import struct
from pathlib import Path

BASE36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ZOOM = 13
N = 1 << ZOOM


def b36(value: int) -> str:
    value = max(value, 0)
    out = []
    for _ in range(3):
        out.append(BASE36[value % 36])
        value //= 36
    return "".join(reversed(out))


def lon_to_tile(lon: float) -> int:
    return int((lon + 180.0) / 360.0 * N)


def lat_to_tile(lat: float) -> int:
    rad = math.radians(lat)
    return int((1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * N)


def read_bbox(path: Path) -> tuple[float, float, float, float]:
    header = path.read_bytes()[:60]
    if not header.startswith(b"mapsforge binary OSM"):
        raise SystemExit(f"Not a Mapsforge .map file: {path}")
    # 20-byte magic + 24-byte header (header size, version, file size, date) + 4x int32 bbox
    min_lat, min_lon, max_lat, max_lon = (v / 1e6 for v in struct.unpack(">iiii", header[44:60]))
    return min_lat, min_lon, max_lat, max_lon


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--map", type=Path, required=True, help="generated .map file")
    ap.add_argument("--country", required=True, help="two-letter country code, e.g. ES")
    ap.add_argument("--region", default="0000", help="four-character region code, e.g. 0000")
    ap.add_argument("--date", required=True, help="OSM data date in YYMMDD format")
    ap.add_argument("--output-dir", type=Path, default=Path("."), help="where to copy the renamed file")
    args = ap.parse_args()

    if len(args.country) != 2 or len(args.region) != 4 or len(args.date) != 6:
        ap.error("country must be 2 chars, region 4 chars, date 6 chars (YYMMDD)")

    min_lat, min_lon, max_lat, max_lon = read_bbox(args.map)
    x_start = lon_to_tile(min_lon)
    y_start = lat_to_tile(max_lat)
    x_end = lon_to_tile(max_lon)
    y_end = lat_to_tile(min_lat)
    geocode = b36(x_start) + b36(y_start) + b36(x_end - x_start) + b36(y_end - y_start)

    name = f"{args.country}{args.region}{args.date}{geocode}.map"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    target = args.output_dir / name
    shutil.copyfile(args.map, target)

    print(f"bbox: {min_lat:.6f},{min_lon:.6f},{max_lat:.6f},{max_lon:.6f}")
    print(f"geocode: {geocode}")
    print(f"output: {target}")


if __name__ == "__main__":
    main()
