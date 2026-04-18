#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import shapefile

WIND_FIELDS = [
    "USA_WIND",
    "WMO_WIND",
    "TOK_WIND",
    "CMA_WIND",
    "HKO_WIND",
    "KMA_WIND",
    "NEW_WIND",
    "REU_WIND",
    "BOM_WIND",
    "NADI_WIND",
    "WELLINGTON_WIND",
    "DS824_WIND",
    "TD9636_WIND",
    "TD9635_WIND",
    "NEUMANN_WIND",
    "MLC_WIND",
]

PRESSURE_FIELDS = [
    "USA_PRES",
    "WMO_PRES",
    "TOK_PRES",
    "CMA_PRES",
    "HKO_PRES",
    "KMA_PRES",
    "NEW_PRES",
    "REU_PRES",
    "BOM_PRES",
    "NADI_PRES",
    "WELLINGTON_PRES",
    "DS824_PRES",
    "TD9636_PRES",
    "TD9635_PRES",
    "MLC_PRES",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scaffold an ADCIRC event case from IBTrACS and a base mesh case."
    )
    parser.add_argument("--ibtracs-shp", required=True, type=Path)
    parser.add_argument("--sid", required=True)
    parser.add_argument("--base-case", required=True, type=Path)
    parser.add_argument("--tidal-csv", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--build-tidal-script", required=True, type=Path)
    parser.add_argument("--tide-fac-exe", required=True, type=Path)
    return parser.parse_args()


def load_event_records(ibtracs_shp: Path, sid: str) -> list[dict]:
    reader = shapefile.Reader(str(ibtracs_shp), encoding="latin1")
    fields = [field[0] for field in reader.fields[1:]]
    idx = {name: i for i, name in enumerate(fields)}
    rows = []
    for rec in reader.iterRecords():
        if rec[idx["SID"]] != sid:
            continue
        rows.append({name: rec[idx[name]] for name in idx})
    rows.sort(key=lambda row: row["ISO_TIME"])
    if not rows:
        raise ValueError(f"No IBTrACS records found for SID={sid}")
    return rows


def iso_to_dt(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def fmt_lat(lat: float) -> tuple[int, str]:
    return int(round(abs(lat) * 10.0)), ("N" if lat >= 0 else "S")


def fmt_lon(lon: float) -> tuple[int, str]:
    return int(round(abs(lon) * 10.0)), ("E" if lon >= 0 else "W")


def first_nonzero(row: dict, field_names: list[str]) -> int:
    for field in field_names:
        value = row.get(field)
        if value not in (None, 0, ""):
            return int(value)
    return 0


def build_atcf_line(advisory: int, start_dt: datetime, row: dict, storm_name: str) -> str:
    current_dt = iso_to_dt(row["ISO_TIME"])
    fcst_inc = int(round((current_dt - start_dt).total_seconds() / 3600.0))
    ilat, ns = fmt_lat(float(row["LAT"]))
    ilon, ew = fmt_lon(float(row["LON"]))
    vmax = first_nonzero(row, WIND_FIELDS)
    pmin = first_nonzero(row, PRESSURE_FIELDS)
    ivr = 34
    r34 = [
        int(row["USA_R34_NE"] or 0),
        int(row["USA_R34_SE"] or 0),
        int(row["USA_R34_SW"] or 0),
        int(row["USA_R34_NW"] or 0),
    ]
    pback = 1013 if pmin <= 1012 or pmin == 0 else pmin + 1
    rmw = int(row["USA_RMW"] or 0)
    direction = 0
    speed = 0
    name10 = storm_name[:10].ljust(10)
    return (
        f"   {advisory:3d}  {current_dt.year:4d}{current_dt.month:02d}{current_dt.day:02d}{current_dt.hour:02d}"
        f"      BEST  {fcst_inc:3d}  {ilat:3d}{ns} {ilon:5d}{ew}  {vmax:3d}  {pmin:4d}"
        f"      {ivr:3d}       {r34[0]:4d}  {r34[1]:4d}  {r34[2]:4d}  {r34[3]:4d}  {pback:4d}"
        f"        {rmw:3d}                           {direction:3d}  {speed:3d}  {name10}"
    )


def replace_value(lines: list[str], marker: str, value: str) -> None:
    for i, line in enumerate(lines):
        if marker in line:
            comment = line[line.index("!") :] if "!" in line else ""
            lines[i] = f"{value} {comment}".rstrip()
            return
    raise ValueError(f"Marker not found: {marker}")


def main() -> None:
    args = parse_args()
    rows = load_event_records(args.ibtracs_shp, args.sid)

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    storm_name = str(rows[0]["NAME"] or args.sid).upper().replace(" ", "_")
    start_dt = iso_to_dt(rows[0]["ISO_TIME"])
    end_dt = iso_to_dt(rows[-1]["ISO_TIME"])
    runday = (end_dt - start_dt).total_seconds() / 86400.0

    for filename in ["fort.13", "fort.14", "run_adcirc.sh"]:
        shutil.copy2(args.base_case / filename, output_dir / filename)
    optional_files = ["fort.16"]
    for filename in optional_files:
        src = args.base_case / filename
        if src.exists():
            shutil.copy2(src, output_dir / filename)

    subprocess.run(
        [
            "python",
            str(args.build_tidal_script),
            "--template-fort15",
            str(args.base_case / "fort.15"),
            "--tidal-csv",
            str(args.tidal_csv),
            "--output-fort15",
            str(output_dir / "fort.15"),
            "--start-datetime",
            start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "--tide-fac-exe",
            str(args.tide_fac_exe),
            "--runday",
            f"{runday:.6f}",
        ],
        check=True,
    )

    fort15_lines = (output_dir / "fort.15").read_text().splitlines()
    fort15_lines[0] = f"{storm_name[:32]}"
    fort15_lines[1] = f"{args.sid[:24]}"
    replace_value(fort15_lines, "! NWS", "19")
    (output_dir / "fort.15").write_text("\n".join(fort15_lines) + "\n")

    raw_track_path = output_dir / "fort.22.raw_besttrack"
    with raw_track_path.open("w") as f:
        for advisory, row in enumerate(rows, start=1):
            f.write(build_atcf_line(advisory, start_dt, row, storm_name) + "\n")

    metadata = {
        "sid": args.sid,
        "name": rows[0]["NAME"],
        "usa_atcfid": rows[0]["USA_ATCFID"],
        "season": rows[0]["SEASON"],
        "basin": rows[0]["BASIN"],
        "start_utc": rows[0]["ISO_TIME"],
        "end_utc": rows[-1]["ISO_TIME"],
        "runday": runday,
        "max_wind_kt": max(first_nonzero(row, WIND_FIELDS) for row in rows),
        "min_pressure_hpa": min(
            first_nonzero(row, PRESSURE_FIELDS)
            for row in rows
            if first_nonzero(row, PRESSURE_FIELDS) != 0
        ),
        "raw_track_file": "fort.22.raw_besttrack",
        "base_case": str(args.base_case),
    }
    (output_dir / "event_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

    readme = f"""# {storm_name}

Source storm:
- SID: `{args.sid}`
- Name: `{rows[0]['NAME']}`
- Start UTC: `{rows[0]['ISO_TIME']}`
- End UTC: `{rows[-1]['ISO_TIME']}`
- Duration days: `{runday:.3f}`

Files:
- `fort.15`: tide-enabled event template with `NWS=19`
- `fort.22.raw_besttrack`: IBTrACS-derived raw best-track input for ASWIP

Wind preprocessing:
```bash
aswip -n 19 -w fort.22.raw_besttrack
cp NWS_19_fort.22 fort.22
```

Note:
- `aswip` is not yet available in this repository workspace.
- This case is scaffolded and not yet fully runnable until `fort.22` is generated.
"""
    (output_dir / "README.md").write_text(readme)

    prepare_sh = """#!/usr/bin/env bash
set -euo pipefail

ASWIP_BIN="${1:-aswip}"
"${ASWIP_BIN}" -n 19 -w fort.22.raw_besttrack
cp NWS_19_fort.22 fort.22
echo "[INFO] Generated fort.22 from fort.22.raw_besttrack"
"""
    prep_path = output_dir / "prepare_wind.sh"
    prep_path.write_text(prepare_sh)
    prep_path.chmod(0o755)

    print(f"Wrote {output_dir}")


if __name__ == "__main__":
    main()
