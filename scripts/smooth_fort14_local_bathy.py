#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import defaultdict, deque
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Locally smooth ADCIRC fort.14 bathymetry around seed nodes."
    )
    parser.add_argument("--input-fort14", required=True, type=Path)
    parser.add_argument("--output-fort14", required=True, type=Path)
    parser.add_argument(
        "--seed-node",
        action="append",
        type=int,
        dest="seed_nodes",
        required=True,
        help="Seed node to include in the smoothing patch. Repeat as needed.",
    )
    parser.add_argument("--hops", type=int, default=2, help="Graph-hop radius from the seed nodes.")
    parser.add_argument("--iterations", type=int, default=6, help="Number of smoothing iterations.")
    parser.add_argument(
        "--preserve-open-boundary",
        action="store_true",
        help="Do not modify open-boundary node depths inside the patch.",
    )
    parser.add_argument(
        "--preserve-node",
        action="append",
        type=int,
        dest="preserve_nodes",
        default=[],
        help="Node whose depth must remain fixed during smoothing. Repeat as needed.",
    )
    return parser.parse_args()


def bfs_patch(adjacency: dict[int, set[int]], seeds: set[int], hops: int) -> set[int]:
    patch = set(seeds)
    frontier = deque((node, 0) for node in seeds)
    visited = set(seeds)
    while frontier:
        node, dist = frontier.popleft()
        if dist >= hops:
            continue
        for neighbor in adjacency[node]:
            if neighbor in visited:
                continue
            visited.add(neighbor)
            patch.add(neighbor)
            frontier.append((neighbor, dist + 1))
    return patch


def main() -> None:
    args = parse_args()

    lines = args.input_fort14.read_text().splitlines()
    if len(lines) < 3:
        raise RuntimeError(f"{args.input_fort14} is too short to be a fort.14 file.")

    header = lines[:2]
    ne, np = map(int, lines[1].split()[:2])
    node_start = 2
    node_end = node_start + np
    elem_end = node_end + ne
    node_lines = lines[node_start:node_end]
    elem_lines = lines[node_end:elem_end]
    tail_lines = lines[elem_end:]

    coords: dict[int, tuple[float, float, float]] = {}
    adjacency: dict[int, set[int]] = defaultdict(set)
    node_meta: dict[int, tuple[int, float, float]] = {}

    for line in node_lines:
        parts = line.split()
        node_id = int(parts[0])
        x = float(parts[1])
        y = float(parts[2])
        depth = float(parts[3])
        coords[node_id] = (x, y, depth)
        node_meta[node_id] = (node_id, x, y)

    for line in elem_lines:
        parts = line.split()
        n1, n2, n3 = map(int, parts[2:5])
        adjacency[n1].update((n2, n3))
        adjacency[n2].update((n1, n3))
        adjacency[n3].update((n1, n2))

    seeds = set(args.seed_nodes)
    missing = seeds - coords.keys()
    if missing:
        raise KeyError(f"Seed nodes not found in fort.14: {sorted(missing)}")

    patch = bfs_patch(adjacency, seeds, args.hops)
    open_boundary_nodes: set[int] = set()

    if args.preserve_open_boundary:
        idx = 0
        nope = int(tail_lines[idx].split()[0])
        idx += 2  # skip MNOPE and NETA lines
        for _ in range(nope):
            count = int(tail_lines[idx].split()[0])
            idx += 1
            for _ in range(count):
                node_id = int(tail_lines[idx].split()[0])
                if node_id in patch:
                    open_boundary_nodes.add(node_id)
                idx += 1

    fixed_nodes = set(args.preserve_nodes)
    if args.preserve_open_boundary:
        fixed_nodes |= open_boundary_nodes

    values = {node_id: depth for node_id, (_, _, depth) in coords.items()}
    original_values = {node_id: values[node_id] for node_id in patch}

    for _ in range(args.iterations):
        updated = values.copy()
        for node_id in patch:
            if node_id in fixed_nodes:
                continue
            neighbors = [neighbor for neighbor in adjacency[node_id] if neighbor in patch]
            if not neighbors:
                continue
            updated[node_id] = (
                values[node_id] + sum(values[neighbor] for neighbor in neighbors)
            ) / (len(neighbors) + 1)
        values = updated

    out_lines = header[:]
    for line in node_lines:
        parts = line.split()
        node_id = int(parts[0])
        x = float(parts[1])
        y = float(parts[2])
        depth = values[node_id]
        out_lines.append(f"{node_id:10d} {x:16.10f} {y:16.10f} {depth:16.8f}")
    out_lines.extend(elem_lines)
    out_lines.extend(tail_lines)
    args.output_fort14.write_text("\n".join(out_lines) + "\n")

    changed_nodes = [
        node_id
        for node_id in sorted(patch)
        if abs(values[node_id] - original_values[node_id]) > 1.0e-9
    ]
    print(f"Patch size: {len(patch)}")
    print(f"Changed nodes: {len(changed_nodes)}")
    if fixed_nodes:
        print(f"Preserved nodes: {len(fixed_nodes)}")
    for node_id in changed_nodes:
        print(
            f"{node_id} {original_values[node_id]:.6f} -> {values[node_id]:.6f}"
        )


if __name__ == "__main__":
    main()
