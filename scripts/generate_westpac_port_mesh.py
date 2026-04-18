#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

# Directly calling the conda env python does not always populate PROJ/GDAL data paths.
_PREFIX = Path(sys.prefix)
os.environ.setdefault("PROJ_LIB", str(_PREFIX / "share" / "proj"))
os.environ.setdefault("PROJ_DATA", str(_PREFIX / "share" / "proj"))
os.environ.setdefault("GDAL_DATA", str(_PREFIX / "share" / "gdal"))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.path as mpath
import matplotlib.tri as mtri
import numpy as np
import oceanmesh as om
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, box
from shapely.ops import transform as shapely_transform


R_EARTH_M = 6_378_137.0


@dataclass
class BoundaryTemplate:
    name: str
    kind: str
    ibtype: int | None
    node_ids: list[int]
    coords: list[tuple[float, float]]
    closed: bool


@dataclass
class BoundaryRun:
    label: str
    kind: str
    ibtype: int | None
    node_ids: list[int]


def log(message: str) -> None:
    print(f"[generate_westpac_port_mesh] {message}", flush=True)


def km_to_deg(km: float) -> float:
    return km / 111.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a West Pacific oceanmesh case with optional port-point refinement, "
            "reconstruct ADCIRC boundaries from a template mesh, and export fort.14."
        )
    )
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--scheme-label", required=True)
    parser.add_argument(
        "--mesh-archive",
        type=Path,
        default=None,
        help="Optional existing mesh_clean.npz archive. When provided, skip oceanmesh generation and only rebuild boundaries/fort.14 outputs.",
    )
    parser.add_argument(
        "--shoreline",
        type=Path,
        default=Path("tools/oceanmesh/tests/GSHHS_i_L1.shp"),
    )
    parser.add_argument(
        "--template-fort14",
        type=Path,
        default=Path("data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14"),
    )
    parser.add_argument(
        "--port-source",
        type=Path,
        default=Path("data/port/westpac/WestPacific_Top100_Buffer_20km.shp"),
    )
    parser.add_argument("--lon-min", type=float, default=99.0)
    parser.add_argument("--lon-max", type=float, default=143.0)
    parser.add_argument("--lat-min", type=float, default=4.5)
    parser.add_argument("--lat-max", type=float, default=44.0)
    parser.add_argument("--shoreline-edge-km", type=float, default=2.0)
    parser.add_argument("--max-edge-km", type=float, default=60.0)
    parser.add_argument("--port-edge-km", type=float, default=None)
    parser.add_argument("--port-transition-km", type=float, default=10.0)
    parser.add_argument(
        "--port-refine-mode",
        choices=["point", "polygon_matlab"],
        default="point",
        help="Port refinement mode. 'point' uses point-based radial sizing; 'polygon_matlab' emulates MATLAB polygon buffer refinement.",
    )
    parser.add_argument(
        "--port-grade",
        type=float,
        default=None,
        help="Refinement growth grade. Defaults to 0.07 for polygon_matlab mode; point mode derives it from transition width unless explicitly set.",
    )
    parser.add_argument("--rate", type=float, default=0.12)
    parser.add_argument("--gradation", type=float, default=0.10)
    parser.add_argument("--distance-coarsen", type=float, default=2.0)
    parser.add_argument(
        "--shoreline-minimum-area-mult",
        type=float,
        default=4.0,
        help="Passed to oceanmesh.Shoreline minimum_area_mult.",
    )
    parser.add_argument("--disable-feature-sizing", action="store_true")
    parser.add_argument("--max-iter", type=int, default=60)
    parser.add_argument("--laplacian-iters", type=int, default=12)
    parser.add_argument("--min-clean-qual", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--min-run-edges", type=int, default=3)
    parser.add_argument(
        "--closed-island-max-nodes",
        type=int,
        default=None,
        help=(
            "Optional closed-island cleanup: fill closed mesh cycles when the cycle "
            "node count is at or below this threshold and all other specified "
            "closed-island cleanup filters also pass."
        ),
    )
    parser.add_argument(
        "--closed-island-max-area-km2",
        type=float,
        default=None,
        help=(
            "Optional closed-island cleanup: fill closed mesh cycles when the "
            "approximate enclosed area in km^2 is at or below this threshold and "
            "all other specified closed-island cleanup filters also pass."
        ),
    )
    parser.add_argument(
        "--closed-island-max-open-distance-km",
        type=float,
        default=None,
        help=(
            "Optional closed-island cleanup: fill closed mesh cycles when the "
            "nearest-node distance to any open boundary is at or below this threshold "
            "and all other specified closed-island cleanup filters also pass."
        ),
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="Python logging level for oceanmesh internals, e.g. INFO or DEBUG.",
    )
    return parser.parse_args()


def parse_count(line: str) -> int:
    return int(line.split("=")[0].split()[0])


def parse_template_boundaries(path: Path) -> list[BoundaryTemplate]:
    with path.open() as f:
        f.readline()
        ne, nn = map(int, f.readline().split()[:2])
        coords: dict[int, tuple[float, float]] = {}
        for _ in range(nn):
            parts = f.readline().split()
            nid = int(parts[0])
            coords[nid] = (float(parts[1]), float(parts[2]))

        for _ in range(ne):
            f.readline()

        templates: list[BoundaryTemplate] = []

        nope = parse_count(f.readline())
        f.readline()  # total open boundary nodes
        for boundary_id in range(1, nope + 1):
            count = parse_count(f.readline())
            node_ids = [parse_count(f.readline()) for _ in range(count)]
            templates.append(
                BoundaryTemplate(
                    name=f"open_{boundary_id}",
                    kind="open",
                    ibtype=None,
                    node_ids=node_ids,
                    coords=[coords[nid] for nid in node_ids],
                    closed=node_ids[0] == node_ids[-1],
                )
            )

        nbou = parse_count(f.readline())
        f.readline()  # total land boundary nodes
        for boundary_id in range(1, nbou + 1):
            header = f.readline().split("=")[0].split()
            count = int(header[0])
            ibtype = int(header[1])
            node_ids = [parse_count(f.readline()) for _ in range(count)]
            templates.append(
                BoundaryTemplate(
                    name=f"land_{boundary_id}",
                    kind="land",
                    ibtype=ibtype,
                    node_ids=node_ids,
                    coords=[coords[nid] for nid in node_ids],
                    closed=node_ids[0] == node_ids[-1],
                )
            )

    return templates


def build_port_points(port_source: Path, outdir: Path, bbox: tuple[float, float, float, float]) -> Path:
    log(f"Reading port source: {port_source}")
    gdf = gpd.read_file(port_source)
    if "Longitude" not in gdf.columns or "Latitude" not in gdf.columns:
        raise KeyError(
            f"{port_source} is missing Longitude/Latitude columns needed to rebuild WGS84 points."
        )

    points = gpd.GeoDataFrame(
        gdf.drop(columns="geometry", errors="ignore").copy(),
        geometry=gpd.points_from_xy(gdf["Longitude"], gdf["Latitude"]),
        crs="EPSG:4326",
    )

    lon_min, lon_max, lat_min, lat_max = bbox
    keep = (
        (points["Longitude"] >= lon_min)
        & (points["Longitude"] <= lon_max)
        & (points["Latitude"] >= lat_min)
        & (points["Latitude"] <= lat_max)
    )
    points = points.loc[keep].copy()
    if points.empty:
        raise RuntimeError(f"No port points remain inside bbox={bbox}")

    out_path = outdir / "port_points_wgs84.geojson"
    points.to_file(out_path, driver="GeoJSON")
    log(f"Wrote {len(points)} rebuilt WGS84 port points to {out_path}")
    return out_path


def _looks_like_lonlat_bounds(bounds: tuple[float, float, float, float]) -> bool:
    xmin, ymin, xmax, ymax = bounds
    return max(abs(xmin), abs(xmax)) <= 360.0 and max(abs(ymin), abs(ymax)) <= 90.0


def _scale_port_geom_to_wgs84(geom):
    scale = 180.0 / (math.pi * R_EARTH_M)

    def _transform(x, y, z=None):
        x2 = np.asarray(x, dtype=float) * scale
        y2 = np.asarray(y, dtype=float) * scale
        if z is None:
            return x2, y2
        return x2, y2, z

    return shapely_transform(_transform, geom)


def build_port_polygons(port_source: Path, outdir: Path, bbox: tuple[float, float, float, float]) -> Path:
    log(f"Reading port polygon source: {port_source}")
    gdf = gpd.read_file(port_source)
    if gdf.empty:
        raise RuntimeError(f"No polygons found in {port_source}")

    if not _looks_like_lonlat_bounds(tuple(map(float, gdf.total_bounds))):
        gdf = gdf.copy()
        gdf["geometry"] = gdf.geometry.apply(_scale_port_geom_to_wgs84)

    gdf = gdf.set_crs("EPSG:4326", allow_override=True)
    clip_box = box(bbox[0], bbox[2], bbox[1], bbox[3])
    gdf = gdf.loc[gdf.geometry.intersects(clip_box)].copy()
    gdf["geometry"] = gdf.geometry.intersection(clip_box)
    gdf = gdf.loc[~gdf.geometry.is_empty].copy()
    if gdf.empty:
        raise RuntimeError(f"No port polygons remain inside bbox={bbox}")

    out_path = outdir / "port_polygons_wgs84.geojson"
    gdf.to_file(out_path, driver="GeoJSON")
    log(f"Wrote {len(gdf)} rebuilt WGS84 port polygons to {out_path}")
    return out_path


def apply_polygon_port_refinement(
    edge: om.Grid,
    port_polygons_path: Path,
    port_edge_deg: float,
    shoreline_edge_deg: float,
    port_grade: float,
) -> om.Grid:
    if shoreline_edge_deg <= port_edge_deg:
        raise ValueError(
            "port edge size must be finer than shoreline edge size for polygon_matlab refinement."
        )

    gdf = gpd.read_file(port_polygons_path)
    if gdf.empty:
        raise RuntimeError(f"No port polygons available in {port_polygons_path}")
    log(
        "Applying polygon_matlab refinement with "
        f"{len(gdf)} polygons and port_grade={port_grade:.3f}"
    )

    xg, yg = edge.create_grid()
    grid_points = np.column_stack((xg.ravel(), yg.ravel()))
    log(
        "Port refinement grid prepared: "
        f"shape={xg.shape}, samples={len(grid_points):,}"
    )
    in_port = np.zeros(len(grid_points), dtype=bool)
    edge_vertices: list[np.ndarray] = []

    for geom in gdf.geometry:
        if geom.is_empty:
            continue
        polys = [geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", []))
        for poly in polys:
            if poly.is_empty or poly.exterior is None:
                continue
            coords = np.asarray(poly.exterior.coords, dtype=float)
            if len(coords) < 3:
                continue
            edge_vertices.append(coords[:, :2])
            path = mpath.Path(coords[:, :2])
            in_port |= path.contains_points(grid_points)

    if not edge_vertices:
        raise RuntimeError(f"Port polygons in {port_polygons_path} produced no usable exterior vertices.")
    log(
        "Port polygon masking complete: "
        f"inside_samples={int(in_port.sum()):,}, "
        f"edge_vertices={sum(len(v) for v in edge_vertices):,}"
    )

    tree = cKDTree(np.vstack(edge_vertices))
    try:
        dist_deg, _ = tree.query(grid_points, k=1, workers=-1)
    except TypeError:
        dist_deg, _ = tree.query(grid_points, k=1)
    log("Nearest-distance query to port polygon boundaries complete")
    dist_m = dist_deg.reshape(xg.shape) * 111_000.0

    port_size_deg = port_edge_deg + (port_grade * dist_m) / 111_000.0
    in_port_grid = in_port.reshape(xg.shape)
    port_size_deg[in_port_grid] = port_edge_deg

    vals = np.asarray(edge.values, dtype=float)
    vals = np.minimum(vals, port_size_deg)

    threshold_deg = 0.5 / 111_000.0
    g_factor = 1.0 + port_grade
    nr, nc = vals.shape
    for _ in range(120):
        vl = np.concatenate([np.full((nr, 1), np.inf), vals[:, :-1]], axis=1)
        vr = np.concatenate([vals[:, 1:], np.full((nr, 1), np.inf)], axis=1)
        vu = np.concatenate([np.full((1, nc), np.inf), vals[:-1, :]], axis=0)
        vd = np.concatenate([vals[1:, :], np.full((1, nc), np.inf)], axis=0)
        vals_new = np.minimum(vals, np.minimum(np.minimum(vl, vr), np.minimum(vu, vd)) * g_factor)
        if float(np.nanmax(np.abs(vals_new - vals))) < threshold_deg:
            vals = vals_new
            break
        vals = vals_new
    log("Polygon refinement smoothing complete")

    refine_floor_deg = min(shoreline_edge_deg, port_edge_deg)
    vals = np.maximum(vals, refine_floor_deg)

    edge.values = vals
    pos = vals[np.isfinite(vals) & (vals > 0)]
    edge.hmin = float(np.min(pos))
    edge.build_interpolant()
    log("Polygon refinement interpolant rebuild complete")
    return edge


def build_mesh(
    shoreline_path: Path,
    port_points_path: Path | None,
    port_polygons_path: Path | None,
    bbox: tuple[float, float, float, float],
    shoreline_edge_deg: float,
    max_edge_deg: float,
    port_edge_deg: float | None,
    port_transition_deg: float,
    port_refine_mode: str,
    port_grade: float | None,
    rate: float,
    gradation: float,
    distance_coarsen: float,
    shoreline_minimum_area_mult: float,
    disable_feature_sizing: bool,
    max_iter: int,
    laplacian_iters: int,
    min_clean_qual: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    log("Building shoreline and sizing functions")
    region = om.Region(extent=bbox, crs=4326)
    shoreline = om.Shoreline(
        str(shoreline_path),
        region,
        shoreline_edge_deg,
        minimum_area_mult=shoreline_minimum_area_mult,
    )
    sdf = om.signed_distance_function(shoreline)

    edge_dist = om.distance_sizing_function(
        shoreline,
        rate=rate,
        max_edge_length=max_edge_deg,
        coarsen=distance_coarsen,
    )
    edge_functions = [edge_dist]

    if not disable_feature_sizing:
        edge_feat = om.feature_sizing_function(
            shoreline,
            sdf,
            min_edge_length=shoreline_edge_deg,
            max_edge_length=max_edge_deg,
            crs=4326,
        )
        edge_functions.append(edge_feat)

    if port_edge_deg is not None:
        if port_refine_mode == "point":
            if port_points_path is None:
                raise RuntimeError("point port refinement requested but no port points were prepared.")
            if shoreline_edge_deg <= port_edge_deg:
                raise ValueError(
                    "port edge size must be finer than shoreline edge size for port refinement."
                )
            port_rate = (
                port_grade
                if port_grade is not None
                else (shoreline_edge_deg - port_edge_deg) / max(port_transition_deg, 1.0e-12)
            )
            edge_port = om.distance_sizing_from_point_function(
                str(port_points_path),
                bbox=bbox,
                min_edge_length=port_edge_deg,
                rate=port_rate,
                max_edge_length=shoreline_edge_deg,
                crs="EPSG:4326",
            )
            edge_functions.append(edge_port)

    edge = om.compute_minimum(edge_functions)
    if port_edge_deg is not None and port_refine_mode == "polygon_matlab":
        if port_polygons_path is None:
            raise RuntimeError(
                "polygon_matlab port refinement requested but no port polygons were prepared."
            )
        edge = apply_polygon_port_refinement(
            edge=edge,
            port_polygons_path=port_polygons_path,
            port_edge_deg=port_edge_deg,
            shoreline_edge_deg=shoreline_edge_deg,
            port_grade=0.07 if port_grade is None else port_grade,
        )
    edge = om.enforce_mesh_gradation(edge, gradation=gradation)
    log("Edge sizing and gradation complete")

    log("Running oceanmesh.generate_mesh")
    points, cells = om.generate_mesh(
        sdf,
        edge,
        max_iter=max_iter,
        seed=seed,
    )

    log(f"Initial mesh: {len(points)} points, {len(cells)} cells")
    log("Cleaning mesh")
    points, cells = om.mesh_clean(
        points,
        cells,
        min_element_qual=min_clean_qual,
        max_iter=laplacian_iters,
        tol=0.01,
        min_percent_disconnected_area=0.01,
    )
    points, cells = om.make_mesh_boundaries_traversable(points, cells)
    points, cells = om.delete_boundary_faces(points, cells, min_qual=min_clean_qual)
    points, cells = om.delete_faces_connected_to_one_face(points, cells)
    points, cells, _ = om.fix_mesh(points, cells, delete_unused=True)
    log(f"Clean mesh: {len(points)} points, {len(cells)} cells")
    return points, cells


def boundary_edges(cells: np.ndarray) -> np.ndarray:
    return om.edges.get_boundary_edges(cells)


def boundary_degree_counts(edges: np.ndarray) -> dict[int, int]:
    counts: Counter[int] = Counter()
    for u, v in edges:
        counts[int(u)] += 1
        counts[int(v)] += 1
    return dict(sorted(Counter(counts.values()).items()))


def delete_unused_points(points: np.ndarray, cells: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    used = np.unique(np.asarray(cells, dtype=int).reshape(-1))
    mapping = np.full(len(points), -1, dtype=int)
    mapping[used] = np.arange(len(used), dtype=int)
    return np.asarray(points, dtype=float)[used], mapping[np.asarray(cells, dtype=int)]


def split_nonmanifold_boundary_nodes(
    points: np.ndarray, cells: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    points = np.asarray(points, dtype=float)
    cells = np.asarray(cells, dtype=int).copy()

    split_nodes = 0
    split_components = 0
    while True:
        edges = np.asarray(boundary_edges(cells), dtype=int)
        adjacency: defaultdict[int, list[int]] = defaultdict(list)
        for u, v in edges:
            adjacency[int(u)].append(int(v))
            adjacency[int(v)].append(int(u))

        bad_nodes = [int(nid) for nid, neis in adjacency.items() if len(neis) > 2]
        if not bad_nodes:
            break

        dup_sources: list[int] = []
        replacements: list[tuple[list[int], int, int]] = []
        for nid in bad_nodes:
            incident_cells = [int(idx) for idx in np.flatnonzero(np.any(cells == nid, axis=1))]
            if not incident_cells:
                continue

            edge_to_cells: defaultdict[tuple[int, int], list[int]] = defaultdict(list)
            for cell_idx in incident_cells:
                tri = [int(v) for v in cells[cell_idx]]
                others = [v for v in tri if v != nid]
                for other in others:
                    edge_to_cells[tuple(sorted((nid, other)))].append(cell_idx)

            cell_graph: defaultdict[int, set[int]] = defaultdict(set)
            for cell_idx in incident_cells:
                cell_graph[cell_idx]
            for shared_cells in edge_to_cells.values():
                for a in shared_cells:
                    for b in shared_cells:
                        if a != b:
                            cell_graph[a].add(b)

            components: list[list[int]] = []
            seen: set[int] = set()
            for start in incident_cells:
                if start in seen:
                    continue
                stack = [start]
                component: list[int] = []
                seen.add(start)
                while stack:
                    cur = stack.pop()
                    component.append(cur)
                    for nxt in cell_graph[cur]:
                        if nxt not in seen:
                            seen.add(nxt)
                            stack.append(nxt)
                components.append(sorted(component))

            if len(components) <= 1:
                continue

            components.sort(key=lambda comp: (-len(comp), comp[0]))
            for component in components[1:]:
                dup_idx = len(points) + len(dup_sources)
                dup_sources.append(nid)
                replacements.append((component, nid, dup_idx))
            split_nodes += 1
            split_components += len(components) - 1

        if not replacements:
            break

        points = np.vstack([points, points[np.asarray(dup_sources, dtype=int)]])
        for component, nid, dup_idx in replacements:
            component_idx = np.asarray(component, dtype=int)
            subcells = cells[component_idx].copy()
            subcells[subcells == int(nid)] = int(dup_idx)
            cells[component_idx] = subcells

    if split_components:
        points, cells = delete_unused_points(points, cells)
        log(
            "Split non-manifold boundary nodes in mesh topology: "
            f"{split_nodes} source nodes, {split_components} duplicate components"
        )
    return points, cells


def extract_boundary_cycles(points: np.ndarray, cells: np.ndarray) -> tuple[np.ndarray, list[list[int]]]:
    log("Extracting boundary cycles")
    edges = np.asarray(boundary_edges(cells), dtype=int).copy()
    adjacency: defaultdict[int, list[int]] = defaultdict(list)
    for u, v in edges:
        u = int(u)
        v = int(v)
        adjacency[u].append(v)
        adjacency[v].append(u)

    bad = {nid: len(neis) for nid, neis in adjacency.items() if len(neis) != 2}
    if bad:
        raise RuntimeError(f"Boundary graph is not manifold after repair: {bad}")

    edge_set = {tuple(sorted((int(u), int(v)))) for u, v in edges}
    visited_edges: set[tuple[int, int]] = set()
    cycles: list[list[int]] = []

    for start in sorted(adjacency):
        for nxt in adjacency[start]:
            edge_key = tuple(sorted((start, nxt)))
            if edge_key in visited_edges:
                continue

            cycle = [start, nxt]
            visited_edges.add(edge_key)
            prev = start
            cur = nxt
            while True:
                if cur == cycle[0] and len(cycle) > 2:
                    break
                neighbors = adjacency[cur]
                next_node = neighbors[0] if neighbors[1] == prev else neighbors[1]
                edge_key = tuple(sorted((cur, next_node)))
                if edge_key in visited_edges:
                    if next_node != cycle[0]:
                        raise RuntimeError(
                            f"Unexpected open boundary walk while extracting cycle: {cycle[-3:]}"
                        )
                    cycle.append(next_node)
                    break
                cycle.append(next_node)
                visited_edges.add(edge_key)
                prev, cur = cur, next_node
            cycles.append(cycle)

    return points, cycles


def ring_area(coords: Iterable[tuple[float, float]]) -> float:
    arr = np.asarray(list(coords), dtype=float)
    x = arr[:, 0]
    y = arr[:, 1]
    return 0.5 * float(np.dot(x[:-1], y[1:]) - np.dot(y[:-1], x[1:]))


def ring_area_km2(coords: Iterable[tuple[float, float]]) -> float:
    arr = np.asarray(list(coords), dtype=float)
    if len(arr) == 0:
        return 0.0
    if not np.allclose(arr[0], arr[-1]):
        arr = np.vstack([arr, arr[0]])
    lat0 = float(np.mean(arr[:-1, 1])) if len(arr) > 1 else float(arr[0, 1])
    kmx = 111.32 * math.cos(math.radians(lat0))
    kmy = 111.32
    x = arr[:, 0] * kmx
    y = arr[:, 1] * kmy
    return 0.5 * abs(float(np.dot(x[:-1], y[1:]) - np.dot(y[:-1], x[1:])))


def lonlat_to_km(points: np.ndarray, lat0: float | None = None) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 2:
        raise ValueError("lonlat_to_km expects an (N, 2) array of lon/lat points")
    if lat0 is None:
        lat0 = float(np.mean(pts[:, 1])) if len(pts) else 0.0
    kmx = 111.32 * math.cos(math.radians(lat0))
    kmy = 111.32
    out = pts.copy()
    out[:, 0] *= kmx
    out[:, 1] *= kmy
    return out


def describe_closed_cycle(
    node_ids: list[int],
    points: np.ndarray,
    points_xy_km: np.ndarray,
    open_boundary_tree: cKDTree | None,
) -> dict[str, object]:
    unique_node_ids = node_ids[:-1] if len(node_ids) > 1 and node_ids[0] == node_ids[-1] else node_ids
    cycle_points = np.asarray(points[np.asarray(unique_node_ids, dtype=int)], dtype=float)
    centroid = cycle_points.mean(axis=0)
    min_open_km = math.inf
    nearest_cycle_node = None
    if open_boundary_tree is not None and len(unique_node_ids) > 0:
        distances, _ = open_boundary_tree.query(points_xy_km[np.asarray(unique_node_ids, dtype=int)], k=1)
        min_idx = int(np.argmin(np.asarray(distances)))
        min_open_km = float(np.asarray(distances)[min_idx])
        nearest_cycle_node = int(unique_node_ids[min_idx])
    return {
        "nodes": int(len(node_ids)),
        "area_km2": ring_area_km2((tuple(pt) for pt in cycle_points)),
        "min_open_km": min_open_km,
        "nearest_cycle_node": nearest_cycle_node,
        "centroid_lon": float(centroid[0]),
        "centroid_lat": float(centroid[1]),
    }


def should_filter_closed_cycle(
    meta: dict[str, object],
    max_nodes: int | None,
    max_area_km2: float | None,
    max_open_distance_km: float | None,
) -> bool:
    if max_nodes is None and max_area_km2 is None and max_open_distance_km is None:
        return False
    if max_nodes is not None and int(meta["nodes"]) > max_nodes:
        return False
    if max_area_km2 is not None and float(meta["area_km2"]) > max_area_km2:
        return False
    if max_open_distance_km is not None and float(meta["min_open_km"]) > max_open_distance_km:
        return False
    return True


def point_in_triangle(pt: np.ndarray, tri: np.ndarray, eps: float = 1.0e-12) -> bool:
    a, b, c = tri
    v0 = c - a
    v1 = b - a
    v2 = pt - a
    dot00 = float(np.dot(v0, v0))
    dot01 = float(np.dot(v0, v1))
    dot02 = float(np.dot(v0, v2))
    dot11 = float(np.dot(v1, v1))
    dot12 = float(np.dot(v1, v2))
    denom = dot00 * dot11 - dot01 * dot01
    if abs(denom) <= eps:
        return False
    inv = 1.0 / denom
    u = (dot11 * dot02 - dot01 * dot12) * inv
    v = (dot00 * dot12 - dot01 * dot02) * inv
    return u >= -eps and v >= -eps and (u + v) <= 1.0 + eps


def triangulate_closed_cycle(node_ids: list[int], points: np.ndarray) -> list[tuple[int, int, int]]:
    unique_node_ids = node_ids[:-1] if len(node_ids) > 1 and node_ids[0] == node_ids[-1] else node_ids
    if len(unique_node_ids) < 3:
        return []
    coords = np.asarray(points[np.asarray(unique_node_ids, dtype=int)], dtype=float)
    signed_area = ring_area((tuple(pt) for pt in np.vstack([coords, coords[0]])))
    if abs(signed_area) <= 1.0e-14:
        raise RuntimeError("Cannot triangulate degenerate closed cycle with near-zero area")

    ccw = signed_area > 0.0
    remaining = list(range(len(unique_node_ids)))
    triangles: list[tuple[int, int, int]] = []

    while len(remaining) > 3:
        ear_found = False
        for idx in range(len(remaining)):
            prev_pos = remaining[(idx - 1) % len(remaining)]
            cur_pos = remaining[idx]
            next_pos = remaining[(idx + 1) % len(remaining)]
            prev_pt = coords[prev_pos]
            cur_pt = coords[cur_pos]
            next_pt = coords[next_pos]
            cross = float(
                (cur_pt[0] - prev_pt[0]) * (next_pt[1] - cur_pt[1])
                - (cur_pt[1] - prev_pt[1]) * (next_pt[0] - cur_pt[0])
            )
            if ccw and cross <= 1.0e-12:
                continue
            if not ccw and cross >= -1.0e-12:
                continue
            tri = np.asarray([prev_pt, cur_pt, next_pt], dtype=float)
            contains_vertex = False
            for other_pos in remaining:
                if other_pos in (prev_pos, cur_pos, next_pos):
                    continue
                if point_in_triangle(coords[other_pos], tri):
                    contains_vertex = True
                    break
            if contains_vertex:
                continue
            triangle = (
                int(unique_node_ids[prev_pos]),
                int(unique_node_ids[cur_pos]),
                int(unique_node_ids[next_pos]),
            )
            if not ccw:
                triangle = (triangle[2], triangle[1], triangle[0])
            triangles.append(triangle)
            del remaining[idx]
            ear_found = True
            break
        if not ear_found:
            raise RuntimeError(
                f"Failed to triangulate closed cycle with {len(unique_node_ids)} nodes; "
                "cycle may be self-intersecting."
            )

    final_triangle = tuple(int(unique_node_ids[pos]) for pos in remaining)
    if not ccw:
        final_triangle = (final_triangle[2], final_triangle[1], final_triangle[0])
    triangles.append(final_triangle)
    return triangles


def fill_small_closed_cycles(
    points: np.ndarray,
    cells: np.ndarray,
    cycles: list[list[int]],
    outer_cycle_index: int,
    open_runs: list[BoundaryRun],
    closed_island_max_nodes: int | None = None,
    closed_island_max_area_km2: float | None = None,
    closed_island_max_open_distance_km: float | None = None,
) -> tuple[np.ndarray, list[dict[str, object]]]:
    if (
        closed_island_max_nodes is None
        and closed_island_max_area_km2 is None
        and closed_island_max_open_distance_km is None
    ):
        return cells, []

    closed_cycles = [cycle for idx, cycle in enumerate(cycles) if idx != outer_cycle_index]
    if not closed_cycles:
        return cells, []

    areas = [abs(ring_area([tuple(points[nid]) for nid in cycle])) for cycle in closed_cycles]
    largest_index = int(np.argmax(areas))
    open_node_ids = sorted({int(nid) for run in open_runs for nid in run.node_ids})
    lat0 = float(np.mean(points[:, 1])) if len(points) else 0.0
    points_xy_km = lonlat_to_km(points, lat0=lat0)
    open_boundary_tree = None
    if open_node_ids:
        open_boundary_tree = cKDTree(points_xy_km[np.asarray(open_node_ids, dtype=int)])

    added_cells: list[tuple[int, int, int]] = []
    filled: list[dict[str, object]] = []
    for idx, cycle in enumerate(closed_cycles, start=1):
        if idx - 1 == largest_index:
            continue
        node_ids = [int(nid) for nid in cycle]
        if node_ids[0] != node_ids[-1]:
            node_ids.append(node_ids[0])
        meta = describe_closed_cycle(node_ids, points, points_xy_km, open_boundary_tree)
        if not should_filter_closed_cycle(
            meta,
            max_nodes=closed_island_max_nodes,
            max_area_km2=closed_island_max_area_km2,
            max_open_distance_km=closed_island_max_open_distance_km,
        ):
            continue
        new_triangles = triangulate_closed_cycle(node_ids, points)
        added_cells.extend(new_triangles)
        filled.append(
            {
                "label": f"closed_{idx}",
                "ibtype": 21,
                "triangles_added": len(new_triangles),
                **meta,
            }
        )

    if not added_cells:
        return cells, []

    log(
        "Filled closed land cycles near open boundaries in mesh topology: "
        f"{len(filled)} cycles, {len(added_cells)} triangles added"
    )
    for item in filled[:10]:
        log(
            "  filled "
            f"{item['label']} nodes={item['nodes']} "
            f"area_km2={float(item['area_km2']):.3f} "
            f"min_open_km={float(item['min_open_km']):.3f} "
            f"triangles_added={item['triangles_added']} "
            f"centroid=({float(item['centroid_lon']):.4f}, {float(item['centroid_lat']):.4f})"
        )
    cells_out = np.vstack([np.asarray(cells, dtype=int), np.asarray(added_cells, dtype=int)])
    return cells_out, filled


def compress_runs(labels: list[int]) -> list[tuple[int, int, int]]:
    runs: list[tuple[int, int, int]] = []
    start = 0
    current = labels[0]
    for idx in range(1, len(labels)):
        if labels[idx] != current:
            runs.append((start, idx, current))
            start = idx
            current = labels[idx]
    runs.append((start, len(labels), current))
    if len(runs) > 1 and runs[0][2] == runs[-1][2]:
        merged = (runs[-1][0], runs[0][1], runs[0][2])
        runs = [merged] + runs[1:-1]
    return runs


def cyclic_span_length(size: int, start: int, end: int) -> int:
    span = (end - start) % size
    return size if span == 0 else span


def cyclic_span_indices(size: int, start: int, end: int) -> list[int]:
    span = cyclic_span_length(size, start, end)
    return [int((start + offset) % size) for offset in range(span)]


def smooth_cyclic_labels(labels: list[int], min_run_edges: int) -> list[int]:
    labels = labels[:]
    if not labels:
        return labels
    for _ in range(12):
        changed = False
        runs = compress_runs(labels)
        if all(cyclic_span_length(len(labels), start, end) >= min_run_edges for start, end, _ in runs):
            break
        for start, end, label in runs:
            run_len = cyclic_span_length(len(labels), start, end)
            if run_len >= min_run_edges:
                continue
            left = labels[(start - 1) % len(labels)]
            right = labels[end % len(labels)]
            replacement = left if left == right else left
            for idx in cyclic_span_indices(len(labels), start, end):
                labels[idx] = replacement
            changed = True
        if not changed:
            break
    return labels


def closest_orientation(
    node_ids: list[int],
    points: np.ndarray,
    template_coords: list[tuple[float, float]],
) -> list[int]:
    seq = [int(nid) for nid in node_ids]
    coords = np.asarray(template_coords, dtype=float)
    start = points[seq[0], :]
    end = points[seq[-1], :]
    direct = float(np.linalg.norm(start - coords[0]) + np.linalg.norm(end - coords[-1]))
    flipped = float(np.linalg.norm(start - coords[-1]) + np.linalg.norm(end - coords[0]))
    return seq if direct <= flipped else list(reversed(seq))


def classify_outer_cycle(
    outer_cycle: list[int],
    points: np.ndarray,
    templates: list[BoundaryTemplate],
    min_run_edges: int,
) -> list[BoundaryRun]:
    log("Classifying outer boundary runs against template geometry")
    outer_templates = [tpl for tpl in templates if tpl.kind == "open" or not tpl.closed]
    template_lines = [LineString(tpl.coords) for tpl in outer_templates]
    cycle_nodes = outer_cycle[:-1]
    edge_labels: list[int] = []
    for idx in range(len(cycle_nodes)):
        a = cycle_nodes[idx]
        b = cycle_nodes[(idx + 1) % len(cycle_nodes)]
        midpoint = Point(
            0.5 * (points[a, 0] + points[b, 0]),
            0.5 * (points[a, 1] + points[b, 1]),
        )
        distances = [midpoint.distance(line) for line in template_lines]
        edge_labels.append(int(np.argmin(distances)))

    runs = []
    seen_labels: set[int] = set()
    last_labels = edge_labels
    for smooth_edges in sorted({min_run_edges, 5, 10, 20, 50, 100}):
        candidate_labels = smooth_cyclic_labels(edge_labels.copy(), min_run_edges=smooth_edges)
        candidate_runs = compress_runs(candidate_labels)
        candidate_seen = {label for _, _, label in candidate_runs}
        if len(candidate_runs) == len(outer_templates) and len(candidate_seen) == len(outer_templates):
            runs = candidate_runs
            seen_labels = candidate_seen
            last_labels = candidate_labels
            break
        runs = candidate_runs
        seen_labels = candidate_seen
        last_labels = candidate_labels

    if len(runs) != len(outer_templates) or len(seen_labels) != len(outer_templates):
        raise RuntimeError(
            "Failed to split outer cycle into the expected boundary runs. "
            f"runs={[(s, e, outer_templates[label].name) for s, e, label in runs]} "
            f"expected={len(outer_templates)}"
        )

    boundary_runs: list[BoundaryRun] = []
    for start, end, label in runs:
        tpl = outer_templates[label]
        node_ids = [cycle_nodes[idx] for idx in cyclic_span_indices(len(cycle_nodes), start, end)]
        node_ids.append(cycle_nodes[end % len(cycle_nodes)])
        node_ids = closest_orientation(node_ids, points, tpl.coords)
        boundary_runs.append(
            BoundaryRun(
                label=tpl.name,
                kind=tpl.kind,
                ibtype=tpl.ibtype,
                node_ids=node_ids,
            )
        )

    boundary_runs.sort(
        key=lambda run: (
            0 if run.kind == "open" else 1,
            int(run.label.split("_")[1]),
        )
    )
    return boundary_runs


def build_closed_land_runs(
    cycles: list[list[int]],
    outer_cycle_index: int,
    points: np.ndarray,
) -> list[BoundaryRun]:
    log("Building closed land boundary runs")
    closed_cycles = [cycle for idx, cycle in enumerate(cycles) if idx != outer_cycle_index]
    if not closed_cycles:
        return []

    areas = [abs(ring_area([tuple(points[nid]) for nid in cycle])) for cycle in closed_cycles]
    largest_index = int(np.argmax(areas))

    runs: list[BoundaryRun] = []
    for idx, cycle in enumerate(closed_cycles, start=1):
        node_ids = [int(nid) for nid in cycle]
        if node_ids[0] != node_ids[-1]:
            node_ids.append(node_ids[0])
        ibtype = 0 if idx - 1 == largest_index else 21
        runs.append(
            BoundaryRun(
                label=f"closed_{idx}",
                kind="land",
                ibtype=ibtype,
                node_ids=node_ids,
            )
        )
    runs.sort(key=lambda run: (0 if run.ibtype == 0 else 1, len(run.node_ids)))
    return runs


def write_fort14(
    output_path: Path,
    title: str,
    points: np.ndarray,
    cells: np.ndarray,
    open_runs: list[BoundaryRun],
    land_runs: list[BoundaryRun],
) -> None:
    log(f"Writing fort.14 to {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w") as f:
        f.write(f"{title}\n")
        f.write(f"{len(cells)} {len(points)}\n")
        for idx, (x, y) in enumerate(points, start=1):
            f.write(f"{idx:10d} {x:16.10f} {y:16.10f} {0.0:16.8f}\n")
        for idx, (a, b, c) in enumerate(cells, start=1):
            f.write(f"{idx:10d} 3 {a + 1:10d} {b + 1:10d} {c + 1:10d}\n")

        f.write(f"{len(open_runs)} = Number of open boundaries\n")
        f.write(f"{sum(len(run.node_ids) for run in open_runs)} = Total number of open boundary nodes\n")
        for boundary_id, run in enumerate(open_runs, start=1):
            f.write(f"{len(run.node_ids)} = Number of nodes for open boundary {boundary_id}\n")
            for nid in run.node_ids:
                f.write(f"{nid + 1}\n")

        f.write(f"{len(land_runs)} = Number of land boundaries\n")
        f.write(f"{sum(len(run.node_ids) for run in land_runs)} = Total number of land boundary nodes\n")
        for boundary_id, run in enumerate(land_runs, start=1):
            ibtype = 21 if run.ibtype is None else int(run.ibtype)
            f.write(f"{len(run.node_ids)} {ibtype} = Number of nodes for land boundary {boundary_id}\n")
            for nid in run.node_ids:
                f.write(f"{nid + 1}\n")


def quality_stats(points: np.ndarray, cells: np.ndarray) -> dict[str, float]:
    quality = om.simp_qual(points, cells)
    return {
        "min": float(np.min(quality)),
        "p05": float(np.quantile(quality, 0.05)),
        "mean": float(np.mean(quality)),
        "median": float(np.median(quality)),
        "max": float(np.max(quality)),
    }


def save_mesh_plot(points: np.ndarray, cells: np.ndarray, output_path: Path, title: str) -> None:
    triang = mtri.Triangulation(points[:, 0], points[:, 1], cells)
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.set_title(title)
    ax.set_aspect("equal")
    ax.triplot(triang, "-", lw=0.15, color="0.2")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    args.outdir.mkdir(parents=True, exist_ok=True)
    log(f"Output directory: {args.outdir}")

    bbox = (args.lon_min, args.lon_max, args.lat_min, args.lat_max)
    shoreline_edge_deg = km_to_deg(args.shoreline_edge_km)
    max_edge_deg = km_to_deg(args.max_edge_km)
    port_edge_deg = None if args.port_edge_km is None else km_to_deg(args.port_edge_km)
    port_transition_deg = km_to_deg(args.port_transition_km)

    templates = parse_template_boundaries(args.template_fort14)
    log(f"Loaded {len(templates)} template boundaries from {args.template_fort14}")
    port_points_path = None
    port_polygons_path = None
    if args.mesh_archive is None:
        if port_edge_deg is not None:
            if args.port_refine_mode == "point":
                port_points_path = build_port_points(args.port_source, args.outdir, bbox)
            elif args.port_refine_mode == "polygon_matlab":
                port_polygons_path = build_port_polygons(args.port_source, args.outdir, bbox)

        points, cells = build_mesh(
            shoreline_path=args.shoreline,
            port_points_path=port_points_path,
            port_polygons_path=port_polygons_path,
            bbox=bbox,
            shoreline_edge_deg=shoreline_edge_deg,
            max_edge_deg=max_edge_deg,
            port_edge_deg=port_edge_deg,
            port_transition_deg=port_transition_deg,
            port_refine_mode=args.port_refine_mode,
            port_grade=args.port_grade,
            rate=args.rate,
            gradation=args.gradation,
            distance_coarsen=args.distance_coarsen,
            shoreline_minimum_area_mult=args.shoreline_minimum_area_mult,
            disable_feature_sizing=args.disable_feature_sizing,
            max_iter=args.max_iter,
            laplacian_iters=args.laplacian_iters,
            min_clean_qual=args.min_clean_qual,
            seed=args.seed,
        )

        np.savez_compressed(args.outdir / "mesh_clean.npz", points=points, cells=cells)
        log(f"Saved clean mesh archive to {args.outdir / 'mesh_clean.npz'}")
    else:
        log(f"Loading clean mesh archive from {args.mesh_archive}")
        archive = np.load(args.mesh_archive)
        points = np.asarray(archive["points"], dtype=float)
        cells = np.asarray(archive["cells"], dtype=int)
        log(f"Loaded clean mesh archive: {len(points):,} points, {len(cells):,} cells")

    points, cells = split_nonmanifold_boundary_nodes(points, cells)
    log(f"Boundary-manifold mesh: {len(points):,} points, {len(cells):,} cells")
    np.savez_compressed(args.outdir / "mesh_clean.npz", points=points, cells=cells)
    log(f"Saved clean mesh archive to {args.outdir / 'mesh_clean.npz'}")

    points, cycles = extract_boundary_cycles(points, cells)
    areas = [abs(ring_area([tuple(points[nid]) for nid in cycle])) for cycle in cycles]
    outer_cycle_index = int(np.argmax(areas))
    outer_cycle = cycles[outer_cycle_index]
    log(f"Found {len(cycles)} boundary cycles; outer cycle index is {outer_cycle_index}")

    outer_runs = classify_outer_cycle(
        outer_cycle=outer_cycle,
        points=points,
        templates=templates,
        min_run_edges=args.min_run_edges,
    )
    open_runs = [run for run in outer_runs if run.kind == "open"]
    filled_closed_cycles: list[dict[str, object]] = []
    cells, filled_closed_cycles = fill_small_closed_cycles(
        points=points,
        cells=cells,
        cycles=cycles,
        outer_cycle_index=outer_cycle_index,
        open_runs=open_runs,
        closed_island_max_nodes=args.closed_island_max_nodes,
        closed_island_max_area_km2=args.closed_island_max_area_km2,
        closed_island_max_open_distance_km=args.closed_island_max_open_distance_km,
    )
    if filled_closed_cycles:
        points, cells, _ = om.fix_mesh(points, cells, delete_unused=True)
        points, cells = split_nonmanifold_boundary_nodes(points, cells)
        log(f"Post-fill mesh: {len(points):,} points, {len(cells):,} cells")
        np.savez_compressed(args.outdir / "mesh_clean.npz", points=points, cells=cells)
        log(f"Saved clean mesh archive to {args.outdir / 'mesh_clean.npz'}")

        points, cycles = extract_boundary_cycles(points, cells)
        areas = [abs(ring_area([tuple(points[nid]) for nid in cycle])) for cycle in cycles]
        outer_cycle_index = int(np.argmax(areas))
        outer_cycle = cycles[outer_cycle_index]
        log(
            "Re-extracted boundary cycles after closed-island fill: "
            f"{len(cycles)} cycles; outer cycle index is {outer_cycle_index}"
        )
        outer_runs = classify_outer_cycle(
            outer_cycle=outer_cycle,
            points=points,
            templates=templates,
            min_run_edges=args.min_run_edges,
        )
        open_runs = [run for run in outer_runs if run.kind == "open"]

    land_runs = [run for run in outer_runs if run.kind == "land"]
    closed_land_runs = build_closed_land_runs(
        cycles=cycles,
        outer_cycle_index=outer_cycle_index,
        points=points,
    )
    land_runs.extend(closed_land_runs)

    fort14_zero = args.outdir / "fort.14.zero_bathy"
    write_fort14(
        output_path=fort14_zero,
        title=args.scheme_label,
        points=points,
        cells=cells,
        open_runs=open_runs,
        land_runs=land_runs,
    )

    save_mesh_plot(points, cells, args.outdir / "mesh.png", args.scheme_label)

    edge_counts = boundary_degree_counts(boundary_edges(cells))
    summary = {
        "scheme_label": args.scheme_label,
        "bbox": {
            "lon_min": args.lon_min,
            "lon_max": args.lon_max,
            "lat_min": args.lat_min,
            "lat_max": args.lat_max,
        },
        "shoreline": str(args.shoreline),
        "template_fort14": str(args.template_fort14),
        "mesh_archive": None if args.mesh_archive is None else str(args.mesh_archive),
        "port_source": None if port_points_path is None else str(args.port_source),
        "port_points_wgs84": None if port_points_path is None else str(port_points_path),
        "port_polygons_wgs84": None if port_polygons_path is None else str(port_polygons_path),
        "port_refine_mode": args.port_refine_mode if port_edge_deg is not None else None,
        "port_grade": args.port_grade,
        "shoreline_edge_km": args.shoreline_edge_km,
        "port_edge_km": args.port_edge_km,
        "port_transition_km": args.port_transition_km,
        "max_edge_km": args.max_edge_km,
        "distance_coarsen": args.distance_coarsen,
        "disable_feature_sizing": args.disable_feature_sizing,
        "shoreline_edge_deg": shoreline_edge_deg,
        "port_edge_deg": port_edge_deg,
        "max_edge_deg": max_edge_deg,
        "num_points": int(points.shape[0]),
        "num_cells": int(cells.shape[0]),
        "point_bounds": {
            "lon_min": float(points[:, 0].min()),
            "lon_max": float(points[:, 0].max()),
            "lat_min": float(points[:, 1].min()),
            "lat_max": float(points[:, 1].max()),
        },
        "quality": quality_stats(points, cells),
        "boundary_cycles": len(cycles),
        "outer_cycle_index": outer_cycle_index,
        "boundary_degree_counts": edge_counts,
        "open_boundaries": [
            {"label": run.label, "nodes": len(run.node_ids)} for run in open_runs
        ],
        "land_boundaries": [
            {"label": run.label, "nodes": len(run.node_ids), "ibtype": run.ibtype}
            for run in land_runs
        ],
        "closed_island_fill": {
            "max_nodes": args.closed_island_max_nodes,
            "max_area_km2": args.closed_island_max_area_km2,
            "max_open_distance_km": args.closed_island_max_open_distance_km,
            "filled_count": len(filled_closed_cycles),
            "filled_boundaries": filled_closed_cycles,
        },
        "fort14_zero_bathy": str(fort14_zero),
    }
    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
