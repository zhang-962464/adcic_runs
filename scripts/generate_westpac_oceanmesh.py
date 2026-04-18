#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as tri
import meshio
import numpy as np
import oceanmesh as om


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a West Pacific mesh with python oceanmesh."
    )
    parser.add_argument(
        "--shoreline",
        type=Path,
        default=Path("tools/oceanmesh/tests/GSHHS_i_L1.shp"),
        help="Input shoreline shapefile.",
    )
    parser.add_argument(
        "--outdir",
        type=Path,
        required=True,
        help="Directory for generated outputs.",
    )
    parser.add_argument("--lon-min", type=float, default=99.0)
    parser.add_argument("--lon-max", type=float, default=143.0)
    parser.add_argument("--lat-min", type=float, default=5.0)
    parser.add_argument("--lat-max", type=float, default=44.0)
    parser.add_argument(
        "--min-edge-length",
        type=float,
        default=0.08,
        help="Minimum target edge length in degrees.",
    )
    parser.add_argument(
        "--max-edge-length",
        type=float,
        default=0.70,
        help="Maximum target edge length in degrees.",
    )
    parser.add_argument(
        "--rate",
        type=float,
        default=0.12,
        help="Distance sizing growth rate.",
    )
    parser.add_argument(
        "--gradation",
        type=float,
        default=0.15,
        help="Post-sizing gradation limiter.",
    )
    parser.add_argument(
        "--max-iter",
        type=int,
        default=45,
        help="Maximum oceanmesh iteration count.",
    )
    parser.add_argument(
        "--laplacian-iters",
        type=int,
        default=15,
        help="Postprocess laplacian smoothing iterations.",
    )
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


def quality_stats(points: np.ndarray, cells: np.ndarray) -> dict[str, float]:
    quality = om.simp_qual(points, cells)
    return {
        "min": float(np.min(quality)),
        "p05": float(np.quantile(quality, 0.05)),
        "mean": float(np.mean(quality)),
        "median": float(np.median(quality)),
        "max": float(np.max(quality)),
    }


def main() -> None:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)

    bbox = (args.lon_min, args.lon_max, args.lat_min, args.lat_max)
    region = om.Region(extent=bbox, crs=4326)
    shoreline = om.Shoreline(str(args.shoreline), region, args.min_edge_length)
    shoreline.plot(file_name=str(args.outdir / "shoreline.png"), show=False)

    sdf = om.signed_distance_function(shoreline)

    edge_dist = om.distance_sizing_function(
        shoreline,
        rate=args.rate,
        max_edge_length=args.max_edge_length,
    )
    edge_feat = om.feature_sizing_function(
        shoreline,
        sdf,
        min_edge_length=args.min_edge_length,
        max_edge_length=args.max_edge_length,
        crs=4326,
    )
    edge = om.compute_minimum([edge_dist, edge_feat])
    edge = om.enforce_mesh_gradation(edge, gradation=args.gradation)

    points, cells = om.generate_mesh(
        sdf,
        edge,
        max_iter=args.max_iter,
        seed=args.seed,
    )

    points, cells = om.make_mesh_boundaries_traversable(points, cells)
    points, cells = om.delete_faces_connected_to_one_face(points, cells)
    points, cells = om.delete_boundary_faces(points, cells, min_qual=0.15)
    points, cells = om.laplacian2(points, cells, max_iter=args.laplacian_iters)

    np.savez_compressed(args.outdir / "mesh_raw.npz", points=points, cells=cells)
    meshio.write_points_cells(
        args.outdir / "mesh.vtk",
        points,
        [("triangle", cells)],
        file_format="vtk",
    )

    fig, ax = plt.subplots(figsize=(10, 8))
    ax.set_title("West Pacific OceanMesh")
    ax.set_aspect("equal")
    triang = tri.Triangulation(points[:, 0], points[:, 1], cells)
    ax.triplot(triang, "-", lw=0.15, color="0.2")
    ax.set_xlim(args.lon_min, args.lon_max)
    ax.set_ylim(args.lat_min, args.lat_max)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    fig.tight_layout()
    fig.savefig(args.outdir / "mesh.png", dpi=220)
    plt.close(fig)

    summary = {
        "bbox": {
            "lon_min": args.lon_min,
            "lon_max": args.lon_max,
            "lat_min": args.lat_min,
            "lat_max": args.lat_max,
        },
        "shoreline": str(args.shoreline),
        "min_edge_length_deg": args.min_edge_length,
        "max_edge_length_deg": args.max_edge_length,
        "rate": args.rate,
        "gradation": args.gradation,
        "max_iter": args.max_iter,
        "laplacian_iters": args.laplacian_iters,
        "seed": args.seed,
        "num_points": int(points.shape[0]),
        "num_cells": int(cells.shape[0]),
        "point_bounds": {
            "lon_min": float(points[:, 0].min()),
            "lon_max": float(points[:, 0].max()),
            "lat_min": float(points[:, 1].min()),
            "lat_max": float(points[:, 1].max()),
        },
        "quality": quality_stats(points, cells),
    }
    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    print(f"Wrote mesh to {args.outdir}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
