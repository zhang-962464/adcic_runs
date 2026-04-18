#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import subprocess
from pathlib import Path
from urllib.parse import quote


UHSLC_BASE = "https://uhslc.soest.hawaii.edu/erddap/tabledap"


def run_wget(url: str) -> str:
    proc = subprocess.run(
        ["wget", "-qO-", "--no-check-certificate", url],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def fetch_station_catalog(
    bbox: tuple[float, float, float, float],
    output_csv: Path,
) -> list[dict]:
    lon_min, lon_max, lat_min, lat_max = bbox
    query = (
        f"{UHSLC_BASE}/global_hourly_fast.csv?"
        "uhslc_id,station_name,latitude,longitude,last_rq_date"
        "&distinct()"
        f"&longitude>={lon_min}&longitude<={lon_max}"
        f"&latitude>={lat_min}&latitude<={lat_max}"
    )
    text = run_wget(query)
    rows = list(csv.DictReader(text.splitlines()))
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["uhslc_id", "station_name", "latitude", "longitude", "last_rq_date"],
        )
        writer.writeheader()
        for row in rows:
            if row["uhslc_id"]:
                writer.writerow(row)
    return [row for row in rows if row["uhslc_id"]]


def download_station_year(uhslc_id: str, start: str, end: str, output_csv: Path) -> bool:
    query = (
        f"{UHSLC_BASE}/global_hourly_fast.csv?"
        "time,sea_level,uhslc_id,station_name,latitude,longitude"
        f"&uhslc_id={uhslc_id}"
        f"&time>={quote(start, safe='')}"
        f"&time<={quote(end, safe='')}"
    )
    try:
        text = run_wget(query)
    except subprocess.CalledProcessError:
        return False
    lines = text.splitlines()
    if len(lines) <= 2:
        if output_csv.exists():
            output_csv.unlink()
        return False
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    output_csv.write_text(text)
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch UHSLC hourly sea level data.")
    parser.add_argument("--catalog-csv", required=True, type=Path)
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--start", default="2023-01-01T00:00:00Z")
    parser.add_argument("--end", default="2023-12-31T23:00:00Z")
    parser.add_argument("--station-ids", nargs="+", required=True)
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("LON_MIN", "LON_MAX", "LAT_MIN", "LAT_MAX"),
        required=True,
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bbox = tuple(args.bbox)
    rows = fetch_station_catalog(bbox, args.catalog_csv)
    valid_ids = {row["uhslc_id"] for row in rows}
    downloaded = []
    skipped = []
    for station_id in args.station_ids:
        out_path = args.raw_dir / f"uhslc_{station_id}_{args.start[:4]}.csv"
        if station_id not in valid_ids:
            skipped.append((station_id, "outside_bbox_or_missing"))
            continue
        ok = download_station_year(station_id, args.start, args.end, out_path)
        if ok:
            downloaded.append(str(out_path))
        else:
            skipped.append((station_id, "no_rows"))
    print(f"Wrote catalog {args.catalog_csv}")
    print("Downloaded:")
    for item in downloaded:
        print(item)
    print("Skipped:")
    for station_id, reason in skipped:
        print(f"{station_id},{reason}")


if __name__ == "__main__":
    main()
