#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from netCDF4 import Dataset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Interpolate SRTM15+ topo-bathy onto an ADCIRC fort.14 mesh."
    )
    parser.add_argument("--input-fort14", required=True, type=Path, help="Input fort.14")
    parser.add_argument("--output-fort14", required=True, type=Path, help="Output fort.14")
    parser.add_argument(
        "--dem",
        default=Path("data/SRTM15+.nc"),
        type=Path,
        help="Path to SRTM15+ NetCDF bathymetry",
    )
    parser.add_argument(
        "--min-open-boundary-depth",
        type=float,
        default=None,
        help="If set, clamp open-boundary node depths to at least this value (meters).",
    )
    return parser.parse_args()


def read_fort14(path: Path) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray, list[str], list[str]]:
    lines = path.read_text().splitlines()
    if len(lines) < 3:
        raise RuntimeError(f"{path} is too short to be a fort.14 file.")

    header = lines[:2]
    ne, np_nodes = map(int, lines[1].split()[:2])
    node_start = 2
    node_end = node_start + np_nodes
    elem_end = node_end + ne
    node_lines = lines[node_start:node_end]
    elem_lines = lines[node_end:elem_end]
    tail_lines = lines[elem_end:]

    node_ids = np.empty(np_nodes, dtype=np.int64)
    lon = np.empty(np_nodes, dtype=np.float64)
    lat = np.empty(np_nodes, dtype=np.float64)
    depth = np.empty(np_nodes, dtype=np.float64)

    for idx, line in enumerate(node_lines):
        parts = line.split()
        node_ids[idx] = int(parts[0])
        lon[idx] = float(parts[1])
        lat[idx] = float(parts[2])
        depth[idx] = float(parts[3])

    return header, node_ids, lon, lat, depth, elem_lines, tail_lines


def parse_open_boundary_nodes(tail_lines: list[str]) -> np.ndarray:
    idx = 0
    if not tail_lines:
        return np.empty(0, dtype=np.int64)

    nope = int(tail_lines[idx].split()[0])
    idx += 1
    _neta = int(tail_lines[idx].split()[0])
    idx += 1

    nodes: list[int] = []
    for _ in range(nope):
        count = int(tail_lines[idx].split()[0])
        idx += 1
        for _ in range(count):
            nodes.append(int(tail_lines[idx].split()[0]))
            idx += 1
    return np.asarray(nodes, dtype=np.int64)


def wrap_longitudes(lon: np.ndarray, dem_lon_min: float, dem_lon_max: float) -> np.ndarray:
    wrapped = lon.copy()
    if dem_lon_min >= 0.0:
        wrapped = np.mod(wrapped, 360.0)
    elif np.any(wrapped > 180.0):
        wrapped = ((wrapped + 180.0) % 360.0) - 180.0
    return wrapped


def load_dem_subset(dem_path: Path, lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with Dataset(dem_path) as ds:
        dem_lon = np.asarray(ds.variables["lon"][:], dtype=np.float64)
        dem_lat = np.asarray(ds.variables["lat"][:], dtype=np.float64)
        mesh_lon = wrap_longitudes(lon, float(dem_lon[0]), float(dem_lon[-1]))

        dlon = float(dem_lon[1] - dem_lon[0])
        dlat = float(dem_lat[1] - dem_lat[0])
        margin_x = max(abs(dlon), 1.0e-10)
        margin_y = max(abs(dlat), 1.0e-10)

        lon_min = float(mesh_lon.min()) - margin_x
        lon_max = float(mesh_lon.max()) + margin_x
        lat_min = float(lat.min()) - margin_y
        lat_max = float(lat.max()) + margin_y

        i0 = max(0, int(np.searchsorted(dem_lon, lon_min, side="right") - 1))
        i1 = min(len(dem_lon) - 1, int(np.searchsorted(dem_lon, lon_max, side="left")))
        j0 = max(0, int(np.searchsorted(dem_lat, lat_min, side="right") - 1))
        j1 = min(len(dem_lat) - 1, int(np.searchsorted(dem_lat, lat_max, side="left")))

        lon_sub = dem_lon[i0 : i1 + 1]
        lat_sub = dem_lat[j0 : j1 + 1]
        z_sub = ds.variables["z"][j0 : j1 + 1, i0 : i1 + 1]
        if np.ma.isMaskedArray(z_sub):
            z_sub = z_sub.filled(np.nan)
        z_sub = np.asarray(z_sub, dtype=np.float64)

    if len(lon_sub) < 2 or len(lat_sub) < 2:
        raise RuntimeError("DEM subset is too small for bilinear interpolation.")
    return mesh_lon, lon_sub, lat_sub, z_sub


def bilinear_interpolate_regular_grid(
    mesh_lon: np.ndarray,
    mesh_lat: np.ndarray,
    lon_sub: np.ndarray,
    lat_sub: np.ndarray,
    z_sub: np.ndarray,
) -> np.ndarray:
    ix = np.searchsorted(lon_sub, mesh_lon, side="right") - 1
    iy = np.searchsorted(lat_sub, mesh_lat, side="right") - 1
    ix = np.clip(ix, 0, len(lon_sub) - 2)
    iy = np.clip(iy, 0, len(lat_sub) - 2)

    x0 = lon_sub[ix]
    x1 = lon_sub[ix + 1]
    y0 = lat_sub[iy]
    y1 = lat_sub[iy + 1]
    tx = (mesh_lon - x0) / (x1 - x0)
    ty = (mesh_lat - y0) / (y1 - y0)

    z00 = z_sub[iy, ix]
    z10 = z_sub[iy, ix + 1]
    z01 = z_sub[iy + 1, ix]
    z11 = z_sub[iy + 1, ix + 1]

    interp = (
        (1.0 - tx) * (1.0 - ty) * z00
        + tx * (1.0 - ty) * z10
        + (1.0 - tx) * ty * z01
        + tx * ty * z11
    )

    missing = np.isnan(interp)
    if np.any(missing):
        nearest_x = np.where(tx <= 0.5, ix, ix + 1)
        nearest_y = np.where(ty <= 0.5, iy, iy + 1)
        interp[missing] = z_sub[nearest_y[missing], nearest_x[missing]]

    if np.isnan(interp).any():
        nan_count = int(np.isnan(interp).sum())
        raise RuntimeError(f"Interpolation still produced {nan_count} NaN values.")
    return interp


def write_fort14(
    output_path: Path,
    header: list[str],
    node_ids: np.ndarray,
    lon: np.ndarray,
    lat: np.ndarray,
    depth: np.ndarray,
    elem_lines: list[str],
    tail_lines: list[str],
) -> None:
    out_lines = header[:]
    for node_id, x, y, z in zip(node_ids, lon, lat, depth):
        out_lines.append(f"{int(node_id):10d} {x:16.10f} {y:16.10f} {z:16.8f}")
    out_lines.extend(elem_lines)
    out_lines.extend(tail_lines)
    output_path.write_text("\n".join(out_lines) + "\n")


def main() -> None:
    args = parse_args()
    header, node_ids, lon, lat, _depth0, elem_lines, tail_lines = read_fort14(args.input_fort14)
    open_boundary_nodes = parse_open_boundary_nodes(tail_lines)
    open_boundary_mask = np.isin(node_ids, open_boundary_nodes, assume_unique=False)

    mesh_lon, lon_sub, lat_sub, z_sub = load_dem_subset(args.dem, lon, lat)
    topo = bilinear_interpolate_regular_grid(mesh_lon, lat, lon_sub, lat_sub, z_sub)
    depth = -topo

    clamped_open_boundary_count = 0
    if args.min_open_boundary_depth is not None:
        before = depth.copy()
        depth[open_boundary_mask] = np.maximum(
            depth[open_boundary_mask], float(args.min_open_boundary_depth)
        )
        clamped_open_boundary_count = int(
            np.count_nonzero(
                open_boundary_mask
                & (before < float(args.min_open_boundary_depth))
            )
        )

    write_fort14(args.output_fort14, header, node_ids, lon, lat, depth, elem_lines, tail_lines)

    print(f"Input mesh: {args.input_fort14}")
    print(f"Output mesh: {args.output_fort14}")
    print(f"DEM: {args.dem}")
    print(f"Nodes: {len(node_ids)}")
    print(f"Open boundary nodes: {int(open_boundary_mask.sum())}")
    print(f"Interpolated depth range: {depth.min():.3f} to {depth.max():.3f}")
    print(f"Open boundary depth range: {depth[open_boundary_mask].min():.3f} to {depth[open_boundary_mask].max():.3f}")
    print(f"Wet nodes (depth > 0): {int(np.count_nonzero(depth > 0.0))}")
    print(f"Dry/topographic nodes (depth <= 0): {int(np.count_nonzero(depth <= 0.0))}")
    if args.min_open_boundary_depth is not None:
        print(
            "Clamped open-boundary nodes "
            f"(< {args.min_open_boundary_depth:g} m): {clamped_open_boundary_count}"
        )


if __name__ == "__main__":
    main()
