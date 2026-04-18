#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
from netCDF4 import Dataset


@dataclass
class BoundaryNode:
    boundary_id: int
    boundary_local_index: int
    node_id: int
    lon: float
    lat: float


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
        f.readline()  # NETA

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


def bilinear_or_nearest(
    field: np.ndarray,
    lons: np.ndarray,
    lats: np.ndarray,
    lon: float,
    lat: float,
) -> float:
    if lon < lons[0] or lon > lons[-1] or lat < lats[0] or lat > lats[-1]:
        raise ValueError(f"Point ({lon}, {lat}) outside HAMTIDE domain.")

    ix_hi = int(np.searchsorted(lons, lon, side="right"))
    iy_hi = int(np.searchsorted(lats, lat, side="right"))
    ix_hi = min(max(ix_hi, 1), len(lons) - 1)
    iy_hi = min(max(iy_hi, 1), len(lats) - 1)
    ix_lo = ix_hi - 1
    iy_lo = iy_hi - 1

    x0 = float(lons[ix_lo])
    x1 = float(lons[ix_hi])
    y0 = float(lats[iy_lo])
    y1 = float(lats[iy_hi])

    q11 = float(field[iy_lo, ix_lo])
    q21 = float(field[iy_lo, ix_hi])
    q12 = float(field[iy_hi, ix_lo])
    q22 = float(field[iy_hi, ix_hi])

    values = np.array([q11, q21, q12, q22], dtype=float)
    if np.all(np.isfinite(values)):
        tx = 0.0 if x1 == x0 else (lon - x0) / (x1 - x0)
        ty = 0.0 if y1 == y0 else (lat - y0) / (y1 - y0)
        return (
            q11 * (1.0 - tx) * (1.0 - ty)
            + q21 * tx * (1.0 - ty)
            + q12 * (1.0 - tx) * ty
            + q22 * tx * ty
        )

    corners = [
        (x0, y0, q11),
        (x1, y0, q21),
        (x0, y1, q12),
        (x1, y1, q22),
    ]
    finite_corners = [corner for corner in corners if math.isfinite(corner[2])]
    if not finite_corners:
        # Some open-boundary nodes lie very close to the coastline where the
        # surrounding 2x2 HAMTIDE cell can be entirely masked. Fall back to the
        # nearest valid point in the constituent grid instead of aborting the
        # whole extraction.
        valid_mask = np.isfinite(field)
        valid_iy, valid_ix = np.where(valid_mask)
        if valid_ix.size == 0:
            raise ValueError(f"No valid HAMTIDE values available for point ({lon}, {lat}).")
        valid_lons = lons[valid_ix]
        valid_lats = lats[valid_iy]
        distances = np.hypot(valid_lons - lon, valid_lats - lat)
        nearest = int(np.argmin(distances))
        return float(field[valid_iy[nearest], valid_ix[nearest]])

    weights = []
    weighted = []
    for cx, cy, cv in finite_corners:
        distance = math.hypot(lon - cx, lat - cy)
        if distance == 0.0:
            return cv
        weight = 1.0 / distance
        weights.append(weight)
        weighted.append(weight * cv)
    return float(sum(weighted) / sum(weights))


def load_constituent_dataset(nc_path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    with Dataset(nc_path) as ds:
        lons = np.array(ds.variables["LON"][:], dtype=float)
        lats = np.array(ds.variables["LAT"][:], dtype=float)
        re = np.ma.filled(ds.variables["RE"][:], np.nan).astype(float)
        im = np.ma.filled(ds.variables["IM"][:], np.nan).astype(float)
    return lons, lats, re, im


def constituent_label(file_stem: str) -> str:
    root = file_stem.split(".")[0]
    return "2N2" if root.lower() == "2n" else root.upper()


def write_rows(
    boundary_nodes: Iterable[BoundaryNode],
    raw_dir: Path,
    constituents: List[str],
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

        for constituent in constituents:
            nc_path = raw_dir / f"{constituent}.hamtide11a.nc"
            if not nc_path.exists():
                raise FileNotFoundError(f"Missing HAMTIDE file: {nc_path}")

            lons, lats, re_field, im_field = load_constituent_dataset(nc_path)
            label = constituent_label(nc_path.stem)
            for node in boundary_nodes:
                re_cm = bilinear_or_nearest(re_field, lons, lats, node.lon, node.lat)
                im_cm = bilinear_or_nearest(im_field, lons, lats, node.lon, node.lat)
                amplitude_m = math.hypot(re_cm, im_cm) / 100.0
                phase_deg = math.degrees(math.atan2(im_cm, re_cm)) % 360.0
                writer.writerow(
                    [
                        node.boundary_id,
                        node.boundary_local_index,
                        node.node_id,
                        f"{node.lon:.8f}",
                        f"{node.lat:.8f}",
                        label,
                        f"{re_cm:.6f}",
                        f"{im_cm:.6f}",
                        f"{amplitude_m:.8f}",
                        f"{phase_deg:.6f}",
                    ]
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract HAMTIDE harmonic constants on ADCIRC open boundary nodes."
    )
    parser.add_argument("--fort14", required=True, type=Path, help="Path to fort.14")
    parser.add_argument(
        "--hamtide-dir",
        required=True,
        type=Path,
        help="Directory containing constituent files like m2.hamtide11a.nc",
    )
    parser.add_argument("--output-csv", required=True, type=Path, help="Output CSV path")
    parser.add_argument(
        "--constituents",
        nargs="+",
        default=["m2", "s2", "n2", "k2", "k1", "o1", "p1", "q1"],
        help="HAMTIDE constituent codes",
    )
    args = parser.parse_args()

    boundary_nodes = parse_fort14_open_boundaries(args.fort14)
    write_rows(boundary_nodes, args.hamtide_dir, args.constituents, args.output_csv)
    print(f"Wrote {args.output_csv}")


if __name__ == "__main__":
    main()
