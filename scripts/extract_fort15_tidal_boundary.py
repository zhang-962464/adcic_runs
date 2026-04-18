#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import math
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass
class BoundaryNode:
    boundary_id: int
    boundary_local_index: int
    node_id: int
    lon: float
    lat: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract ADCIRC periodic elevation boundary forcing from fort.15 into CSV."
    )
    parser.add_argument("--fort14", required=True, type=Path, help="Path to fort.14")
    parser.add_argument("--source-fort15", required=True, type=Path, help="Source fort.15 with NBFR data")
    parser.add_argument("--output-csv", required=True, type=Path, help="Output CSV path")
    return parser.parse_args()


def parse_fort14_open_boundaries(fort14_path: Path) -> List[BoundaryNode]:
    with fort14_path.open() as f:
        f.readline()
        ne, np_nodes = map(int, f.readline().split()[:2])

        node_coords: Dict[int, Tuple[float, float]] = {}
        for _ in range(np_nodes):
            parts = f.readline().split()
            node_id = int(parts[0])
            node_coords[node_id] = (float(parts[1]), float(parts[2]))

        for _ in range(ne):
            f.readline()

        nope = int(f.readline().split("=")[0])
        f.readline()

        boundary_nodes: List[BoundaryNode] = []
        for boundary_id in range(1, nope + 1):
            count = int(f.readline().split("=")[0])
            for boundary_local_index in range(1, count + 1):
                node_id = int(f.readline().split()[0])
                lon, lat = node_coords[node_id]
                boundary_nodes.append(
                    BoundaryNode(
                        boundary_id=boundary_id,
                        boundary_local_index=boundary_local_index,
                        node_id=node_id,
                        lon=lon,
                        lat=lat,
                    )
                )

    return boundary_nodes


def parse_nbfr(line: str) -> int:
    token = line.split()[0]
    return int(token)


def read_tidal_groups(source_fort15: Path, total_boundary_nodes: int) -> OrderedDict[str, List[Tuple[float, float]]]:
    lines = source_fort15.read_text().splitlines()
    nbfr_idx = next(i for i, line in enumerate(lines) if "! NBFR" in line)
    nbfr = parse_nbfr(lines[nbfr_idx])

    cursor = nbfr_idx + 1
    names: List[str] = []
    for _ in range(nbfr):
        names.append(lines[cursor].split()[0].upper())
        cursor += 2

    groups: OrderedDict[str, List[Tuple[float, float]]] = OrderedDict()
    for name in names:
        current_name = lines[cursor].split()[0].upper()
        if current_name != name:
            raise ValueError(
                f"Expected constituent header {name} at line {cursor + 1}, found {lines[cursor]!r}"
            )
        cursor += 1

        rows: List[Tuple[float, float]] = []
        for _ in range(total_boundary_nodes):
            parts = lines[cursor].split()
            if len(parts) < 2:
                raise ValueError(f"Invalid tidal row at line {cursor + 1}: {lines[cursor]!r}")
            rows.append((float(parts[0]), float(parts[1])))
            cursor += 1
        groups[name] = rows

    return groups


def write_rows(
    boundary_nodes: List[BoundaryNode],
    tidal_groups: OrderedDict[str, List[Tuple[float, float]]],
    output_csv: Path,
) -> None:
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "boundary_id",
                "boundary_local_index",
                "node_id",
                "lon_deg",
                "lat_deg",
                "constituent",
                "re_cm",
                "im_cm",
                "amplitude_m",
                "phase_deg",
            ]
        )

        for constituent, rows in tidal_groups.items():
            if len(rows) != len(boundary_nodes):
                raise ValueError(
                    f"Constituent {constituent} has {len(rows)} rows, expected {len(boundary_nodes)}"
                )
            for node, (amplitude_m, phase_deg) in zip(boundary_nodes, rows):
                phase_rad = math.radians(phase_deg)
                re_cm = amplitude_m * 100.0 * math.cos(phase_rad)
                im_cm = amplitude_m * 100.0 * math.sin(phase_rad)
                writer.writerow(
                    [
                        node.boundary_id,
                        node.boundary_local_index,
                        node.node_id,
                        f"{node.lon:.8f}",
                        f"{node.lat:.8f}",
                        constituent,
                        f"{re_cm:.6f}",
                        f"{im_cm:.6f}",
                        f"{amplitude_m:.8f}",
                        f"{phase_deg:.6f}",
                    ]
                )


def main() -> None:
    args = parse_args()
    boundary_nodes = parse_fort14_open_boundaries(args.fort14)
    tidal_groups = read_tidal_groups(args.source_fort15, len(boundary_nodes))
    write_rows(boundary_nodes, tidal_groups, args.output_csv)
    print(f"Wrote {args.output_csv}")


if __name__ == "__main__":
    main()
