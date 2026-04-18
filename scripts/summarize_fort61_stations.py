#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple


@dataclass
class Station:
    name: str
    lon_deg: float
    lat_deg: float


@dataclass
class Fort61Record:
    sim_seconds: float
    time_step: int
    values: List[float]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert ADCIRC fort.61 station output into CSV time series and summary tables."
    )
    parser.add_argument("--fort15", required=True, type=Path, help="fort.15 containing NSTAE station metadata")
    parser.add_argument("--fort61", required=True, type=Path, help="fort.61 station output to summarize")
    parser.add_argument("--reference-fort61", type=Path, help="Optional baseline fort.61 for residual computation")
    parser.add_argument(
        "--reference-fort15",
        type=Path,
        help="Optional fort.15 for the reference run. Defaults to --fort15.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for generated CSV/TSV files. Defaults to fort.61 parent directory.",
    )
    return parser.parse_args()


def iter_nonempty_lines(path: Path) -> Iterable[str]:
    with path.open() as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                yield stripped


def parse_fort15_stations(path: Path) -> List[Station]:
    lines = path.read_text().splitlines()
    nstae_idx = None
    nstae = None
    for idx, line in enumerate(lines):
        if "NSTAE" not in line:
            continue
        prefix = line.split("!", 1)[0].split()
        if not prefix:
            continue
        nstae_idx = idx
        nstae = int(prefix[0])
        break
    if nstae_idx is None or nstae is None:
        raise ValueError(f"Could not locate NSTAE block in {path}")

    stations: List[Station] = []
    for offset in range(1, nstae + 1):
        raw = lines[nstae_idx + offset]
        body, comment = (raw.split("!", 1) + [""])[:2]
        parts = body.split()
        if len(parts) < 2:
            raise ValueError(f"Invalid station line in {path}: {raw}")
        name = comment.strip().replace(" ", "_") or f"station_{offset}"
        stations.append(Station(name=name, lon_deg=float(parts[0]), lat_deg=float(parts[1])))
    return stations


def parse_fort61(path: Path) -> Tuple[int, List[Fort61Record]]:
    lines = iter_nonempty_lines(path)
    try:
        next(lines)  # title/header
        meta = next(lines)
    except StopIteration as exc:
        raise ValueError(f"{path} is too short to be a valid fort.61 file") from exc

    meta_parts = meta.split()
    if len(meta_parts) < 2:
        raise ValueError(f"Invalid fort.61 metadata line in {path}: {meta}")

    expected_records = int(meta_parts[0])
    nstae = int(meta_parts[1])
    records: List[Fort61Record] = []

    for header in lines:
        parts = header.split()
        if len(parts) < 2:
            raise ValueError(f"Invalid fort.61 record header in {path}: {header}")
        sim_seconds = float(parts[0])
        time_step = int(float(parts[1]))
        values: List[float] = []
        for _ in range(nstae):
            try:
                station_line = next(lines)
            except StopIteration as exc:
                raise ValueError(f"Unexpected EOF while reading station values from {path}") from exc
            station_parts = station_line.split()
            if len(station_parts) < 2:
                raise ValueError(f"Invalid fort.61 station value line in {path}: {station_line}")
            values.append(float(station_parts[1]))
        records.append(Fort61Record(sim_seconds=sim_seconds, time_step=time_step, values=values))

    if expected_records != len(records):
        print(
            f"WARNING: {path} metadata says {expected_records} records, but parsed {len(records)}.",
            file=sys.stderr,
        )
    return nstae, records


def write_station_timeseries(path: Path, stations: Sequence[Station], records: Sequence[Fort61Record]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["sim_seconds", "time_hours", "time_days", "time_step"] + [station.name for station in stations]
        )
        for record in records:
            row = [
                record.sim_seconds,
                record.sim_seconds / 3600.0,
                record.sim_seconds / 86400.0,
                record.time_step,
            ]
            row.extend(record.values)
            writer.writerow(row)


def write_station_summary(path: Path, stations: Sequence[Station], records: Sequence[Fort61Record]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(
            [
                "station",
                "lon_deg",
                "lat_deg",
                "max_water_level_m",
                "max_time_hours",
                "min_water_level_m",
                "min_time_hours",
                "final_water_level_m",
            ]
        )
        for idx, station in enumerate(stations):
            series = [record.values[idx] for record in records]
            max_idx = max(range(len(series)), key=series.__getitem__)
            min_idx = min(range(len(series)), key=series.__getitem__)
            writer.writerow(
                [
                    station.name,
                    f"{station.lon_deg:.3f}",
                    f"{station.lat_deg:.3f}",
                    f"{series[max_idx]:.6f}",
                    f"{records[max_idx].sim_seconds / 3600.0:.3f}",
                    f"{series[min_idx]:.6f}",
                    f"{records[min_idx].sim_seconds / 3600.0:.3f}",
                    f"{series[-1]:.6f}",
                ]
            )


def align_residual_records(
    primary: Sequence[Fort61Record], reference: Sequence[Fort61Record]
) -> List[Fort61Record]:
    reference_by_time = {round(record.sim_seconds, 6): record for record in reference}
    residual_records: List[Fort61Record] = []
    for record in primary:
        key = round(record.sim_seconds, 6)
        ref = reference_by_time.get(key)
        if ref is None:
            continue
        if len(ref.values) != len(record.values):
            raise ValueError("Reference fort.61 has a different station count.")
        residual_records.append(
            Fort61Record(
                sim_seconds=record.sim_seconds,
                time_step=record.time_step,
                values=[value - ref_value for value, ref_value in zip(record.values, ref.values)],
            )
        )
    return residual_records


def write_residual_summary(path: Path, stations: Sequence[Station], records: Sequence[Fort61Record]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(
            [
                "station",
                "lon_deg",
                "lat_deg",
                "max_residual_m",
                "max_time_hours",
                "min_residual_m",
                "min_time_hours",
                "final_residual_m",
            ]
        )
        for idx, station in enumerate(stations):
            series = [record.values[idx] for record in records]
            max_idx = max(range(len(series)), key=series.__getitem__)
            min_idx = min(range(len(series)), key=series.__getitem__)
            writer.writerow(
                [
                    station.name,
                    f"{station.lon_deg:.3f}",
                    f"{station.lat_deg:.3f}",
                    f"{series[max_idx]:.6f}",
                    f"{records[max_idx].sim_seconds / 3600.0:.3f}",
                    f"{series[min_idx]:.6f}",
                    f"{records[min_idx].sim_seconds / 3600.0:.3f}",
                    f"{series[-1]:.6f}",
                ]
            )


def main() -> None:
    args = parse_args()
    output_dir = args.output_dir or args.fort61.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    stations = parse_fort15_stations(args.fort15)
    nstae, records = parse_fort61(args.fort61)
    if nstae != len(stations):
        raise ValueError(
            f"Station count mismatch: fort.15 has {len(stations)} stations, fort.61 has {nstae}."
        )

    write_station_timeseries(output_dir / "station_water_levels.csv", stations, records)
    write_station_summary(output_dir / "station_water_level_summary.tsv", stations, records)

    if args.reference_fort61:
        reference_fort15 = args.reference_fort15 or args.fort15
        ref_stations = parse_fort15_stations(reference_fort15)
        if [station.name for station in ref_stations] != [station.name for station in stations]:
            raise ValueError("Reference station names/order do not match the primary run.")
        ref_nstae, ref_records = parse_fort61(args.reference_fort61)
        if ref_nstae != len(stations):
            raise ValueError("Reference fort.61 station count does not match the primary run.")
        residual_records = align_residual_records(records, ref_records)
        if not residual_records:
            raise ValueError("No overlapping timestamps between primary and reference fort.61 files.")
        write_station_timeseries(output_dir / "storm_surge_residual.csv", stations, residual_records)
        write_residual_summary(output_dir / "storm_surge_residual_summary.tsv", stations, residual_records)


if __name__ == "__main__":
    main()
