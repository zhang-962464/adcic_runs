#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Boundary:
    header: str
    nodes: list[int]
    kind: str


def parse_count(line: str) -> int:
    return int(line.split("=")[0].split()[0])


def parse_fort14(path: Path) -> tuple[str, int, int, list[str], list[str], list[Boundary], list[Boundary]]:
    with path.open() as f:
        title = f.readline().rstrip("\n")
        ne, nn = map(int, f.readline().split()[:2])

        node_lines = [f.readline().rstrip("\n") for _ in range(nn)]
        elem_lines = [f.readline().rstrip("\n") for _ in range(ne)]

        open_boundaries: list[Boundary] = []
        nope_line = f.readline().rstrip("\n")
        neta_line = f.readline().rstrip("\n")
        nope = parse_count(nope_line)
        for bid in range(1, nope + 1):
            header = f.readline().rstrip("\n")
            count = parse_count(header)
            nodes = [parse_count(f.readline().rstrip("\n")) for _ in range(count)]
            open_boundaries.append(Boundary(header, nodes, "open"))

        land_boundaries: list[Boundary] = []
        nbou_line = f.readline().rstrip("\n")
        nvel_line = f.readline().rstrip("\n")
        nbou = parse_count(nbou_line)
        for bid in range(1, nbou + 1):
            header = f.readline().rstrip("\n")
            count = parse_count(header)
            nodes = [parse_count(f.readline().rstrip("\n")) for _ in range(count)]
            land_boundaries.append(Boundary(header, nodes, "land"))

    return title, ne, nn, node_lines, elem_lines, open_boundaries, land_boundaries


def rewrite_land_header(boundary_id: int, ibtype: int, count: int) -> str:
    return f"{count} {ibtype} = Number of nodes for land boundary {boundary_id}"


def write_fort14(
    path: Path,
    title: str,
    ne: int,
    nn: int,
    node_lines: list[str],
    elem_lines: list[str],
    open_boundaries: list[Boundary],
    land_boundaries: list[Boundary],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        f.write(f"{title}\n")
        f.write(f"{ne}  {nn}\n")
        for line in node_lines:
            f.write(f"{line}\n")
        for line in elem_lines:
            f.write(f"{line}\n")

        f.write(f"{len(open_boundaries)} = Number of open boundaries\n")
        f.write(f"{sum(len(b.nodes) for b in open_boundaries)} = Total number of open boundary nodes\n")
        for boundary_id, boundary in enumerate(open_boundaries, start=1):
            f.write(f"{len(boundary.nodes)} = Number of nodes for open boundary {boundary_id}\n")
            for nid in boundary.nodes:
                f.write(f"{nid}\n")

        f.write(f"{len(land_boundaries)} = Number of land boundaries\n")
        f.write(f"{sum(len(b.nodes) for b in land_boundaries)} = Total number of land boundary nodes\n")
        for boundary_id, boundary in enumerate(land_boundaries, start=1):
            header_parts = boundary.header.split("=")[0].split()
            ibtype = int(header_parts[1])
            f.write(f"{rewrite_land_header(boundary_id, ibtype, len(boundary.nodes))}\n")
            for nid in boundary.nodes:
                f.write(f"{nid}\n")


def insert_after_pair(nodes: list[int], start: int, end: int, insert_nodes: list[int]) -> list[int]:
    for idx in range(len(nodes) - 1):
        if nodes[idx] == start and nodes[idx + 1] == end:
            return nodes[: idx + 1] + insert_nodes + nodes[idx + 1 :]
    raise ValueError(f"Pair {start}->{end} not found in boundary chain")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repair boundary chain gaps in after_sms_fix fort.14")
    parser.add_argument("--input", required=True, type=Path, help="Input fort.14")
    parser.add_argument("--output", required=True, type=Path, help="Output repaired fort.14")
    args = parser.parse_args()

    title, ne, nn, node_lines, elem_lines, open_boundaries, land_boundaries = parse_fort14(args.input)

    # land boundary 5 has two jump edges that skip true exterior nodes.
    lb5 = land_boundaries[4]
    lb5.nodes = insert_after_pair(lb5.nodes, 221251, 222172, [221556, 221859, 222169, 222168])
    lb5.nodes = insert_after_pair(lb5.nodes, 23919, 23682, [23681])

    # Add the missing closed island chain as a new ibtype=1 land boundary.
    missing_loop = [
        57867,
        58782,
        59696,
        60637,
        61611,
        62668,
        63744,
        62670,
        61615,
        60639,
        59698,
        58784,
        57867,
    ]
    land_boundaries.append(
        Boundary(
            header="13 1 = Number of nodes for land boundary 66",
            nodes=missing_loop,
            kind="land",
        )
    )

    write_fort14(args.output, title, ne, nn, node_lines, elem_lines, open_boundaries, land_boundaries)


if __name__ == "__main__":
    main()
