#!/usr/bin/env python3
"""Filter and merge iGPSPORT-relevant OSM ways to reduce per-tile records.

The script:
- drops buildings, addresses and other features outside the visual-map profile;
- keeps water, forest, rail, relevant multipolygon members and all highways of the
  cycling profile;
- drops footway=sidewalk and footway=crossing;
- merges contiguous ways of the same functional class and name at shared nodes,
  pairing the straightest continuation at each junction;
- in `minor` mode, footway/path/pedestrian/steps share one merge group so that
  all paths and steps can be kept while reducing tile load;
- preserves every node of the retained geometry;
- writes a PBF with a valid header bounding box (required by Mapsforge).

The input should already be clipped to the target area, for example:
    osmosis --read-pbf-fast file=region.osm.pbf \
        --bounding-polygon file=area.poly --write-pbf file=area.pbf
"""

from __future__ import annotations

import argparse
import math
import sys
from collections import Counter, defaultdict

import osmium

HIGHWAYS_SRC = {
    "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
    "tertiary", "tertiary_link", "residential", "unclassified", "service",
    "living_street", "pedestrian", "road", "track", "path", "footway", "cycleway",
    "motorway", "motorway_link", "steps", "bridleway", "byway", "bus_guideway",
    "construction", "raceway", "services", "sidewalk",
}
EFFECTIVE = {
    "motorway": "trunk", "motorway_link": "trunk_link", "steps": "pedestrian",
    "bridleway": "cycleway", "byway": "track", "bus_guideway": "road",
    "construction": "road", "raceway": "road", "services": "service",
    "sidewalk": "footway",
}
NATURALS = {"coastline", "water", "wood", "scrub", "grassland"}
LANDUSES = {"forest", "meadow", "grass"}
LEISURES = {"park"}
RAILWAYS = {"rail", "narrow_gauge", "light_rail"}
WATERWAYS = {"canal", "dam", "drain", "river", "stream"}


def relevant_way(tags: dict[str, str]) -> bool:
    return (
        tags.get("natural") in NATURALS
        or tags.get("landuse") in LANDUSES
        or tags.get("leisure") in LEISURES
        or tags.get("railway") in RAILWAYS
        or tags.get("waterway") in WATERWAYS
    )


def relevant_relation(tags: dict[str, str]) -> bool:
    if tags.get("type") not in ("multipolygon", "boundary"):
        return False
    return (
        tags.get("natural") in (NATURALS | {"wood", "water"})
        or tags.get("landuse") in (LANDUSES | {"forest"})
        or tags.get("leisure") in LEISURES
        or tags.get("waterway") in WATERWAYS
    )


def unit(dx: float, dy: float) -> tuple[float, float]:
    d = math.hypot(dx, dy)
    return (dx / d, dy / d) if d > 0 else (0.0, 0.0)


def read_bbox_from_header(path: str):
    box = osmium.io.Reader(path).header().box()
    if not box.valid():
        return None
    return box.bottom_left.lon, box.bottom_left.lat, box.top_right.lon, box.top_right.lat


def parse_bbox(text: str) -> tuple[float, float, float, float]:
    vals = tuple(float(v) for v in text.split(","))
    if len(vals) != 4:
        raise argparse.ArgumentTypeError("bbox must be minLon,minLat,maxLon,maxLat")
    if vals[0] >= vals[2] or vals[1] >= vals[3]:
        raise argparse.ArgumentTypeError("bbox min values must be lower than max values")
    return vals  # type: ignore[return-value]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="clipped OSM .pbf file")
    ap.add_argument("output", help="output merged .pbf file")
    ap.add_argument("--mode", choices=("exact", "minor"), default="minor",
                    help="exact: merge only same highway class; minor: group footway/path/pedestrian/steps (default)")
    ap.add_argument("--bbox", type=parse_bbox, default=None,
                    help="minLon,minLat,maxLon,maxLat for the output header; defaults to the input PBF header")
    ap.add_argument("--overloaded-tile", default="",
                    help="optional z14 tile x,y where anonymous steps are capped (comma-separated)")
    ap.add_argument("--max-anonymous-steps", type=int, default=0,
                    help="number of anonymous steps to keep in --overloaded-tile (default 0)")
    args = ap.parse_args()

    bbox = args.bbox
    if bbox is None:
        bbox = read_bbox_from_header(args.input)
    if bbox is None:
        ap.error("Input PBF has no valid header bbox; pass --bbox minLon,minLat,maxLon,maxLat")

    limit_tile = None
    if args.overloaded_tile:
        try:
            limit_tile = tuple(int(v) for v in args.overloaded_tile.split(","))
        except ValueError:
            limit_tile = ()
        if len(limit_tile) != 2:
            ap.error("--overloaded-tile must be x,y (two integers)")

    # Pass 1: relevant relations and their members.
    rel_keep: set[int] = set()
    rel_way_members: set[int] = set()
    rel_node_members: set[int] = set()
    for obj in osmium.FileProcessor(args.input):
        if not obj.is_relation():
            continue
        tags = dict(obj.tags)
        if not relevant_relation(tags):
            continue
        rel_keep.add(obj.id)
        for member in obj.members:
            if member.type == "w" and member.ref > 0:
                rel_way_members.add(member.ref)
            elif member.type == "n" and member.ref > 0:
                rel_node_members.add(member.ref)

    # Pass 2: decide which ways to keep and collect metadata for merging.
    candidates: list[dict] = []
    kept_original: set[int] = set()
    needed_nodes: set[int] = set(rel_node_members)
    dropped = Counter()
    steps_kept_in_limit_tile = 0

    for obj in osmium.FileProcessor(args.input).with_locations():
        if not obj.is_way():
            continue
        tags = dict(obj.tags)
        hw = tags.get("highway")

        if hw == "footway" and tags.get("footway") in ("sidewalk", "crossing"):
            dropped["sidewalk_crossing"] += 1
            continue

        if limit_tile is not None and hw == "steps":
            is_special = bool(tags.get("name", "").strip()) or tags.get("bicycle") in (
                "yes", "designated", "permissive") or tags.get("foot") == "designated"
            if not is_special:
                touches_tile = False
                for node in obj.nodes:
                    loc = node.location
                    if loc.valid():
                        tile = (int((loc.lon + 180.0) / 360.0 * (1 << 14)),
                                int((1.0 - math.log(math.tan(math.radians(loc.lat)) + 1.0 / math.cos(math.radians(loc.lat))) / math.pi) / 2.0 * (1 << 14)))
                        if tile == limit_tile:
                            touches_tile = True
                            break
                if touches_tile:
                    if steps_kept_in_limit_tile >= args.max_anonymous_steps:
                        dropped["anonymous_steps_in_overloaded_tile"] += 1
                        continue
                    steps_kept_in_limit_tile += 1

        is_highway = hw in HIGHWAYS_SRC
        if not is_highway:
            if obj.id in rel_way_members or relevant_way(tags):
                kept_original.add(obj.id)
                for node in obj.nodes:
                    needed_nodes.add(node.ref)
            else:
                dropped["outside_profile"] += 1
            continue

        nodes = tuple(node.ref for node in obj.nodes)
        locs = [node.location for node in obj.nodes]
        if len(nodes) < 2 or nodes[0] == nodes[-1] or not all(loc.valid() for loc in locs):
            kept_original.add(obj.id)
            needed_nodes.update(nodes)
            continue

        eff = EFFECTIVE.get(hw, hw)
        name = tags.get("name", "").strip()
        group = eff
        if args.mode == "minor" and eff in ("footway", "path", "pedestrian"):
            group = "minor_path"
        first, second, last, prev = locs[0], locs[1], locs[-1], locs[-2]
        v0 = unit((second.lon - first.lon) * math.cos(math.radians(first.lat)), second.lat - first.lat)
        v1 = unit((prev.lon - last.lon) * math.cos(math.radians(last.lat)), prev.lat - last.lat)
        candidates.append({
            "id": obj.id, "key": (group, name), "eff": eff, "tags": tags, "nodes": nodes,
            "ends": ((nodes[0], v0), (nodes[-1], v1)),
        })

    # Pair same-group way ends at each node, preferring the straightest continuation.
    ends: dict[tuple, list[tuple[int, int, float, float]]] = defaultdict(list)
    for idx, way in enumerate(candidates):
        for end, (node_id, vec) in enumerate(way["ends"]):
            ends[(node_id, way["key"])].append((idx, end, vec[0], vec[1]))

    pair: dict[tuple[int, int], tuple[int, int]] = {}
    for entries in ends.values():
        if len(entries) < 2:
            continue
        options = []
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                a, b = entries[i], entries[j]
                if a[0] == b[0]:
                    continue
                options.append((a[2] * b[2] + a[3] * b[3], i, j))
        options.sort()
        used: set[int] = set()
        for _, i, j in options:
            if i in used or j in used:
                continue
            used.add(i)
            used.add(j)
            a, b = entries[i], entries[j]
            pair[(a[0], a[1])] = (b[0], b[1])
            pair[(b[0], b[1])] = (a[0], a[1])

    # Build merged chains.
    visited = [False] * len(candidates)
    chains: list[dict] = []

    def walk(start_idx: int, start_end: int) -> None:
        seq: list[int] = []
        tags = None
        eff = None
        idx, end = start_idx, start_end
        while not visited[idx]:
            visited[idx] = True
            way = candidates[idx]
            if tags is None:
                tags = dict(way["tags"])
                tags["highway"] = way["eff"]
                eff = way["eff"]
            part = way["nodes"] if end == 0 else tuple(reversed(way["nodes"]))
            if seq:
                seq.extend(part[1:] if seq[-1] == part[0] else part)
            else:
                seq.extend(part)
            nxt = pair.get((idx, 1 - end))
            if nxt is None:
                break
            idx, end = nxt
        chains.append({"nodes": tuple(seq), "tags": tags, "eff": eff})

    for idx in range(len(candidates)):
        for end in (0, 1):
            if (idx, end) not in pair and not visited[idx]:
                walk(idx, end)
    for idx in range(len(candidates)):
        if not visited[idx]:
            walk(idx, 0)

    for chain in chains:
        needed_nodes.update(chain["nodes"])

    # Pass 3: write nodes, original ways, merged chains, and relations.
    min_lon, min_lat, max_lon, max_lat = bbox
    header = osmium.io.Header()
    header.add_box(osmium.osm.Box(osmium.osm.Location(min_lon, min_lat), osmium.osm.Location(max_lon, max_lat)))
    header.set("generator", "igpsport-bsc500-maps merge_ways.py")
    writer = osmium.SimpleWriter(args.output, header=header, overwrite=True)

    node_in = node_out = 0
    for obj in osmium.FileProcessor(args.input):
        if not obj.is_node():
            continue
        node_in += 1
        if obj.id in needed_nodes:
            writer.add_node(obj)
            node_out += 1

    orig_out = 0
    for obj in osmium.FileProcessor(args.input):
        if obj.is_way() and obj.id in kept_original:
            writer.add_way(obj)
            orig_out += 1

    next_id = 10**13
    for chain in chains:
        writer.add_way(osmium.osm.mutable.Way(id=next_id, nodes=chain["nodes"], tags=chain["tags"], version=1))
        next_id += 1

    rel_out = 0
    for obj in osmium.FileProcessor(args.input):
        if obj.is_relation() and obj.id in rel_keep:
            writer.add_relation(obj)
            rel_out += 1
    writer.close()

    print("mode:", args.mode)
    print("dropped:", dict(dropped))
    print(f"mergeable ways: {len(candidates)} -> chains: {len(chains)} (removed {len(candidates) - len(chains)})")
    print(f"original ways kept: {orig_out} | relations: {rel_out}")
    print(f"nodes: {node_in} -> {node_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
