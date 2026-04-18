#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from collections import OrderedDict
from pathlib import Path

import shapefile


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="List IBTrACS storms intersecting an ADCIRC mesh bounding box."
    )
    parser.add_argument("--ibtracs-shp", required=True, type=Path)
    parser.add_argument("--fort14", required=True, type=Path)
    parser.add_argument("--season", required=True, type=int)
    parser.add_argument("--output-csv", required=True, type=Path)
    return parser.parse_args()


def mesh_bbox(fort14_path: Path) -> tuple[float, float, float, float]:
    with fort14_path.open() as f:
        f.readline()
        _, np_nodes = map(int, f.readline().split()[:2])
        lon_min = float("inf")
        lon_max = float("-inf")
        lat_min = float("inf")
        lat_max = float("-inf")
        for _ in range(np_nodes):
            parts = f.readline().split()
            lon = float(parts[1])
            lat = float(parts[2])
            lon_min = min(lon_min, lon)
            lon_max = max(lon_max, lon)
            lat_min = min(lat_min, lat)
            lat_max = max(lat_max, lat)
    return lon_min, lon_max, lat_min, lat_max


def main() -> None:
    args = parse_args()
    lon_min, lon_max, lat_min, lat_max = mesh_bbox(args.fort14)

    reader = shapefile.Reader(str(args.ibtracs_shp), encoding="latin1")
    fields = [field[0] for field in reader.fields[1:]]
    idx = {name: i for i, name in enumerate(fields)}

    storms: OrderedDict[str, dict] = OrderedDict()
    for rec in reader.iterRecords():
        if rec[idx["SEASON"]] != args.season:
            continue
        lon = rec[idx["LON"]]
        lat = rec[idx["LAT"]]
        if lon is None or lat is None:
            continue
        if not (lon_min <= lon <= lon_max and lat_min <= lat <= lat_max):
            continue

        sid = rec[idx["SID"]]
        storm = storms.setdefault(
            sid,
            {
                "sid": sid,
                "season": rec[idx["SEASON"]],
                "name": rec[idx["NAME"]],
                "basin": rec[idx["BASIN"]],
                "subbasin": rec[idx["SUBBASIN"]],
                "usa_atcfid": rec[idx["USA_ATCFID"]],
                "start": rec[idx["ISO_TIME"]],
                "end": rec[idx["ISO_TIME"]],
                "min_lon": lon,
                "max_lon": lon,
                "min_lat": lat,
                "max_lat": lat,
                "max_wind_kt": rec[idx["USA_WIND"]] or rec[idx["WMO_WIND"]] or 0,
                "min_pres_hpa": rec[idx["USA_PRES"]] or rec[idx["WMO_PRES"]],
                "n_points_in_bbox": 0,
            },
        )

        storm["end"] = rec[idx["ISO_TIME"]]
        storm["min_lon"] = min(storm["min_lon"], lon)
        storm["max_lon"] = max(storm["max_lon"], lon)
        storm["min_lat"] = min(storm["min_lat"], lat)
        storm["max_lat"] = max(storm["max_lat"], lat)
        wind = rec[idx["USA_WIND"]] or rec[idx["WMO_WIND"]] or 0
        storm["max_wind_kt"] = max(storm["max_wind_kt"], wind)
        pres = rec[idx["USA_PRES"]] or rec[idx["WMO_PRES"]]
        if pres is not None:
            storm["min_pres_hpa"] = pres if storm["min_pres_hpa"] is None else min(storm["min_pres_hpa"], pres)
        storm["n_points_in_bbox"] += 1

    rows = sorted(storms.values(), key=lambda row: (-row["max_wind_kt"], row["start"], row["sid"]))
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sid",
                "season",
                "name",
                "basin",
                "subbasin",
                "usa_atcfid",
                "start",
                "end",
                "min_lon",
                "max_lon",
                "min_lat",
                "max_lat",
                "max_wind_kt",
                "min_pres_hpa",
                "n_points_in_bbox",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"bbox_lon={lon_min:.6f},{lon_max:.6f}")
    print(f"bbox_lat={lat_min:.6f},{lat_max:.6f}")
    print(f"storm_count={len(rows)}")
    for row in rows[:10]:
        print(row)
    print(f"Wrote {args.output_csv}")


if __name__ == "__main__":
    main()
