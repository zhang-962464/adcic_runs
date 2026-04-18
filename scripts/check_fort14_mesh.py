#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Boundary:
    boundary_id: int
    ibtype: int | None
    nodes: list[int]
    kind: str


def parse_count(line: str) -> int:
    token = line.split("=")[0].split()[0]
    return int(token)


def parse_fort14(path: Path) -> tuple[
    str,
    int,
    int,
    list[float],
    list[float],
    list[float],
    list[tuple[int, int, int]],
    list[Boundary],
    list[Boundary],
]:
    with path.open() as f:
        title = f.readline().rstrip("\n")
        ne, nn = map(int, f.readline().split()[:2])

        xs = [0.0] * (nn + 1)
        ys = [0.0] * (nn + 1)
        ds = [0.0] * (nn + 1)
        for _ in range(nn):
            parts = f.readline().split()
            nid = int(parts[0])
            xs[nid] = float(parts[1])
            ys[nid] = float(parts[2])
            ds[nid] = float(parts[3])

        elems: list[tuple[int, int, int]] = [(-1, -1, -1)] * (ne + 1)
        for _ in range(ne):
            parts = f.readline().split()
            eid = int(parts[0])
            elems[eid] = (int(parts[2]), int(parts[3]), int(parts[4]))

        open_boundaries: list[Boundary] = []
        nope = parse_count(f.readline())
        neta = parse_count(f.readline())
        for boundary_id in range(1, nope + 1):
            count = parse_count(f.readline())
            nodes = [parse_count(f.readline()) for _ in range(count)]
            open_boundaries.append(Boundary(boundary_id, None, nodes, "open"))

        land_boundaries: list[Boundary] = []
        nbou = parse_count(f.readline())
        nvel = parse_count(f.readline())
        for boundary_id in range(1, nbou + 1):
            parts = f.readline().split("=")[0].split()
            count = int(parts[0])
            ibtype = int(parts[1])
            nodes = [parse_count(f.readline()) for _ in range(count)]
            land_boundaries.append(Boundary(boundary_id, ibtype, nodes, "land"))

    return title, ne, nn, xs, ys, ds, elems, open_boundaries, land_boundaries


def edge_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def edge_length(a: int, b: int, xs: list[float], ys: list[float]) -> float:
    return math.hypot(xs[a] - xs[b], ys[a] - ys[b])


def triangle_area(n1: int, n2: int, n3: int, xs: list[float], ys: list[float]) -> float:
    return abs(
        0.5
        * (
            xs[n1] * (ys[n2] - ys[n3])
            + xs[n2] * (ys[n3] - ys[n1])
            + xs[n3] * (ys[n1] - ys[n2])
        )
    )


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check ADCIRC fort.14 mesh quality beyond angle/edge tests.")
    parser.add_argument("--fort14", required=True, type=Path, help="Path to fort.14")
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for CSV and Markdown reports")
    parser.add_argument("--depth-jump-ratio", type=float, default=8.0, help="Flag edge if max(depth)/min(depth) exceeds this")
    parser.add_argument("--depth-jump-diff", type=float, default=200.0, help="Flag edge if absolute depth difference also exceeds this")
    parser.add_argument("--area-ratio-threshold", type=float, default=20.0, help="Flag neighboring elements if area ratio exceeds this")
    parser.add_argument("--shallow-threshold", type=float, default=100.0, help="Flag shallow nodes/edges below this depth")
    parser.add_argument("--top-n", type=int, default=20, help="Top issues shown in stdout/markdown summary")
    args = parser.parse_args()

    title, ne, nn, xs, ys, ds, elems, open_boundaries, land_boundaries = parse_fort14(args.fort14)

    open_nodes_total = sum(len(b.nodes) for b in open_boundaries)
    land_nodes_total = sum(len(b.nodes) for b in land_boundaries)

    edge_counts: Counter[tuple[int, int]] = Counter()
    edge_to_elems: defaultdict[tuple[int, int], list[int]] = defaultdict(list)
    node_neighbors: list[set[int]] = [set() for _ in range(nn + 1)]
    elem_areas = [0.0] * (ne + 1)

    for eid in range(1, ne + 1):
        n1, n2, n3 = elems[eid]
        elem_areas[eid] = triangle_area(n1, n2, n3, xs, ys)
        for a, b in ((n1, n2), (n2, n3), (n3, n1)):
            key = edge_key(a, b)
            edge_counts[key] += 1
            edge_to_elems[key].append(eid)
            node_neighbors[a].add(b)
            node_neighbors[b].add(a)

    exterior_edges = {edge for edge, count in edge_counts.items() if count == 1}

    boundary_rows: list[dict[str, object]] = []
    repeated_boundary_nodes: list[dict[str, object]] = []
    duplicate_consecutive_nodes: list[dict[str, object]] = []
    boundary_edges_not_exterior: list[dict[str, object]] = []
    boundary_edge_set: set[tuple[int, int]] = set()
    boundary_node_usage: defaultdict[int, list[tuple[str, int, int]]] = defaultdict(list)

    for collection in (open_boundaries, land_boundaries):
        for boundary in collection:
            nodes = boundary.nodes
            for local_index, node_id in enumerate(nodes, start=1):
                boundary_node_usage[node_id].append((boundary.kind, boundary.boundary_id, local_index))
            for idx in range(len(nodes) - 1):
                a = nodes[idx]
                b = nodes[idx + 1]
                key = edge_key(a, b)
                boundary_edge_set.add(key)
                if a == b:
                    duplicate_consecutive_nodes.append(
                        {
                            "kind": boundary.kind,
                            "boundary_id": boundary.boundary_id,
                            "local_index": idx + 1,
                            "node_id": a,
                        }
                    )
                elif key not in exterior_edges:
                    boundary_edges_not_exterior.append(
                        {
                            "kind": boundary.kind,
                            "boundary_id": boundary.boundary_id,
                            "local_index_a": idx + 1,
                            "local_index_b": idx + 2,
                            "node_a": a,
                            "node_b": b,
                            "edge_length_deg": f"{edge_length(a, b, xs, ys):.8f}",
                            "edge_use_count": edge_counts[key],
                        }
                    )
            boundary_rows.append(
                {
                    "kind": boundary.kind,
                    "boundary_id": boundary.boundary_id,
                    "ibtype": "" if boundary.ibtype is None else boundary.ibtype,
                    "node_count": len(boundary.nodes),
                    "first_node": boundary.nodes[0] if boundary.nodes else "",
                    "last_node": boundary.nodes[-1] if boundary.nodes else "",
                }
            )

    for node_id, uses in boundary_node_usage.items():
        if len(uses) > 1:
            repeated_boundary_nodes.append(
                {
                    "node_id": node_id,
                    "lon": f"{xs[node_id]:.8f}",
                    "lat": f"{ys[node_id]:.8f}",
                    "depth_m": f"{ds[node_id]:.6f}",
                    "use_count": len(uses),
                    "uses": "; ".join(f"{kind}:{bid}:{idx}" for kind, bid, idx in uses),
                }
            )

    uncovered_exterior_edges: list[dict[str, object]] = []
    shallow_uncovered_nodes: dict[int, dict[str, object]] = {}
    for a, b in sorted(exterior_edges):
        if (a, b) in boundary_edge_set:
            continue
        avg_depth = 0.5 * (ds[a] + ds[b])
        length = edge_length(a, b, xs, ys)
        uncovered_exterior_edges.append(
            {
                "node_a": a,
                "node_b": b,
                "lon_a": f"{xs[a]:.8f}",
                "lat_a": f"{ys[a]:.8f}",
                "depth_a_m": f"{ds[a]:.6f}",
                "lon_b": f"{xs[b]:.8f}",
                "lat_b": f"{ys[b]:.8f}",
                "depth_b_m": f"{ds[b]:.6f}",
                "avg_depth_m": f"{avg_depth:.6f}",
                "edge_length_deg": f"{length:.8f}",
                "adjacent_elem": edge_to_elems[(a, b)][0],
            }
        )
        for node_id in (a, b):
            if ds[node_id] <= args.shallow_threshold and node_id not in shallow_uncovered_nodes:
                shallow_uncovered_nodes[node_id] = {
                    "node_id": node_id,
                    "lon": f"{xs[node_id]:.8f}",
                    "lat": f"{ys[node_id]:.8f}",
                    "depth_m": f"{ds[node_id]:.6f}",
                    "neighbor_count": len(node_neighbors[node_id]),
                }

    extreme_depth_jumps: list[dict[str, object]] = []
    extreme_area_ratios: list[dict[str, object]] = []
    for edge, elem_ids in edge_to_elems.items():
        a, b = edge
        dmin = min(ds[a], ds[b])
        dmax = max(ds[a], ds[b])
        if dmin > 0.0:
            ratio = dmax / dmin
        else:
            ratio = math.inf
        ddiff = dmax - dmin
        if ratio >= args.depth_jump_ratio and ddiff >= args.depth_jump_diff:
            extreme_depth_jumps.append(
                {
                    "node_a": a,
                    "node_b": b,
                    "depth_a_m": f"{ds[a]:.6f}",
                    "depth_b_m": f"{ds[b]:.6f}",
                    "depth_ratio": f"{ratio:.3f}",
                    "depth_diff_m": f"{ddiff:.6f}",
                    "edge_length_deg": f"{edge_length(a, b, xs, ys):.8f}",
                    "adjacent_elems": " ".join(str(eid) for eid in elem_ids),
                }
            )
        if len(elem_ids) == 2:
            e1, e2 = elem_ids
            amin = min(elem_areas[e1], elem_areas[e2])
            amax = max(elem_areas[e1], elem_areas[e2])
            if amin > 0.0:
                area_ratio = amax / amin
                if area_ratio >= args.area_ratio_threshold:
                    extreme_area_ratios.append(
                        {
                            "node_a": a,
                            "node_b": b,
                            "elem_left": e1,
                            "elem_right": e2,
                            "area_left_deg2": f"{elem_areas[e1]:.10e}",
                            "area_right_deg2": f"{elem_areas[e2]:.10e}",
                            "area_ratio": f"{area_ratio:.3f}",
                            "edge_length_deg": f"{edge_length(a, b, xs, ys):.8f}",
                        }
                    )

    repeated_boundary_nodes.sort(key=lambda row: (-int(row["use_count"]), int(row["node_id"])))
    uncovered_exterior_edges.sort(key=lambda row: (float(row["avg_depth_m"]), float(row["edge_length_deg"])))
    boundary_edges_not_exterior.sort(key=lambda row: (-int(row["edge_use_count"]), row["kind"], int(row["boundary_id"])))
    extreme_depth_jumps.sort(key=lambda row: (-float(row["depth_ratio"]), -float(row["depth_diff_m"])))
    extreme_area_ratios.sort(key=lambda row: -float(row["area_ratio"]))
    shallow_uncovered_nodes_rows = sorted(shallow_uncovered_nodes.values(), key=lambda row: float(row["depth_m"]))

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "boundary_summary.csv", boundary_rows, ["kind", "boundary_id", "ibtype", "node_count", "first_node", "last_node"])
    write_csv(output_dir / "repeated_boundary_nodes.csv", repeated_boundary_nodes, ["node_id", "lon", "lat", "depth_m", "use_count", "uses"])
    write_csv(output_dir / "duplicate_consecutive_boundary_nodes.csv", duplicate_consecutive_nodes, ["kind", "boundary_id", "local_index", "node_id"])
    write_csv(output_dir / "boundary_edges_not_exterior.csv", boundary_edges_not_exterior, ["kind", "boundary_id", "local_index_a", "local_index_b", "node_a", "node_b", "edge_length_deg", "edge_use_count"])
    write_csv(output_dir / "uncovered_exterior_edges.csv", uncovered_exterior_edges, ["node_a", "node_b", "lon_a", "lat_a", "depth_a_m", "lon_b", "lat_b", "depth_b_m", "avg_depth_m", "edge_length_deg", "adjacent_elem"])
    write_csv(output_dir / "shallow_uncovered_nodes.csv", shallow_uncovered_nodes_rows, ["node_id", "lon", "lat", "depth_m", "neighbor_count"])
    write_csv(output_dir / "extreme_depth_jump_edges.csv", extreme_depth_jumps, ["node_a", "node_b", "depth_a_m", "depth_b_m", "depth_ratio", "depth_diff_m", "edge_length_deg", "adjacent_elems"])
    write_csv(output_dir / "extreme_area_ratio_edges.csv", extreme_area_ratios, ["node_a", "node_b", "elem_left", "elem_right", "area_left_deg2", "area_right_deg2", "area_ratio", "edge_length_deg"])

    summary_lines = [
        f"# fort.14 QC Summary",
        "",
        f"- Mesh: `{args.fort14}`",
        f"- Title: `{title}`",
        f"- Elements: `{ne}`",
        f"- Nodes: `{nn}`",
        f"- Open boundaries: `{len(open_boundaries)}` with `{open_nodes_total}` nodes",
        f"- Land boundaries: `{len(land_boundaries)}` with `{land_nodes_total}` nodes",
        f"- Exterior edges from element connectivity: `{len(exterior_edges)}`",
        f"- Repeated boundary nodes: `{len(repeated_boundary_nodes)}`",
        f"- Duplicate consecutive boundary nodes: `{len(duplicate_consecutive_nodes)}`",
        f"- Boundary edges not on exterior: `{len(boundary_edges_not_exterior)}`",
        f"- Exterior edges not covered by any boundary chain: `{len(uncovered_exterior_edges)}`",
        f"- Shallow nodes on uncovered exterior edges (<= {args.shallow_threshold:g} m): `{len(shallow_uncovered_nodes_rows)}`",
        f"- Extreme depth-jump edges: `{len(extreme_depth_jumps)}`",
        f"- Extreme adjacent area-ratio edges: `{len(extreme_area_ratios)}`",
        "",
        "## Top Uncovered Exterior Edges",
    ]
    for row in uncovered_exterior_edges[: args.top_n]:
        summary_lines.append(
            f"- edge `{row['node_a']}-{row['node_b']}` elem `{row['adjacent_elem']}` "
            f"avg_depth=`{row['avg_depth_m']} m` len=`{row['edge_length_deg']} deg`"
        )
    summary_lines.append("")
    summary_lines.append("## Top Repeated Boundary Nodes")
    for row in repeated_boundary_nodes[: args.top_n]:
        summary_lines.append(f"- node `{row['node_id']}` uses=`{row['uses']}` depth=`{row['depth_m']} m`")
    summary_lines.append("")
    summary_lines.append("## Top Depth-Jump Edges")
    for row in extreme_depth_jumps[: args.top_n]:
        summary_lines.append(
            f"- edge `{row['node_a']}-{row['node_b']}` ratio=`{row['depth_ratio']}` "
            f"diff=`{row['depth_diff_m']} m` elems=`{row['adjacent_elems']}`"
        )
    summary_lines.append("")
    summary_lines.append("## Top Area-Ratio Edges")
    for row in extreme_area_ratios[: args.top_n]:
        summary_lines.append(
            f"- edge `{row['node_a']}-{row['node_b']}` elems=`{row['elem_left']}/{row['elem_right']}` "
            f"area_ratio=`{row['area_ratio']}`"
        )

    summary_path = output_dir / "summary.md"
    summary_path.write_text("\n".join(summary_lines) + "\n")

    print("\n".join(summary_lines))
    print(f"\nWrote detailed CSVs to {output_dir}")


if __name__ == "__main__":
    main()
