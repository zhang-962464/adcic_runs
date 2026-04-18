#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import tempfile
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


@dataclass
class ConstituentFactor:
    name: str
    frequency: float
    factor: float
    eqarg: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an ADCIRC fort.15 with periodic elevation forcing from a tidal boundary CSV."
    )
    parser.add_argument("--template-fort15", required=True, type=Path)
    parser.add_argument(
        "--tidal-csv",
        required=True,
        type=Path,
        help="CSV from extract_hamtide_boundary.py or extract_fort15_tidal_boundary.py",
    )
    parser.add_argument("--output-fort15", required=True, type=Path)
    parser.add_argument("--start-datetime", required=True, help="UTC time, e.g. 2020-01-01T00:00:00Z")
    parser.add_argument("--tide-fac-exe", default=Path("scripts/tide_fac.exe"), type=Path)
    parser.add_argument("--runday", type=float, default=None, help="Override run length in days")
    return parser.parse_args()


def parse_datetime_utc(text: str) -> datetime:
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def read_tide_fac(tide_fac_exe: Path, runday: float, start_dt: datetime) -> Dict[str, ConstituentFactor]:
    with tempfile.TemporaryDirectory(prefix="tide_fac_") as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        local_exe = tmp_dir / tide_fac_exe.name
        shutil.copy2(tide_fac_exe, local_exe)
        local_exe.chmod(0o755)

        cmd = [
            str(local_exe),
            f"{runday}",
            str(start_dt.year),
            str(start_dt.month),
            str(start_dt.day),
            str(start_dt.hour),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=tmp_dir)

        out_path = tmp_dir / "tide_fac.out"
        if not out_path.exists():
            raise RuntimeError("tide_fac did not produce tide_fac.out")

        factors: Dict[str, ConstituentFactor] = {}
        for line in out_path.read_text().splitlines():
            parts = line.split()
            if len(parts) != 4:
                continue
            name = parts[0].upper()
            if name[0].isdigit() or name in {"NAME", "CONST"}:
                continue
            try:
                factors[name] = ConstituentFactor(
                    name=name,
                    frequency=float(parts[1]),
                    factor=float(parts[2]),
                    eqarg=float(parts[3]),
                )
            except ValueError:
                continue
        if not factors:
            raise RuntimeError("Failed to parse any constituent factors from tide_fac.out.")
        return factors


def read_tidal_csv(tidal_csv: Path) -> OrderedDict[str, List[str]]:
    grouped: OrderedDict[str, List[str]] = OrderedDict()
    with tidal_csv.open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["constituent"].upper()
            grouped.setdefault(name, [])
            grouped[name].append(f"{float(row['amplitude_m']):.8f}\t{float(row['phase_deg']):.6f}")
    return grouped


def replace_first_field(line: str, value: str) -> str:
    if "!" in line:
        comment = line[line.index("!") :]
        return f"{value} {comment}"
    return value


def update_runday_line(line: str, runday: float) -> str:
    value = f"{runday:.6f}".rstrip("0").rstrip(".")
    return replace_first_field(line, value)


def build_block(
    grouped: OrderedDict[str, List[str]],
    factors: Dict[str, ConstituentFactor],
) -> List[str]:
    lines: List[str] = []
    for name in grouped:
        if name not in factors:
            raise KeyError(f"Missing {name} in tide_fac output.")
        factor = factors[name]
        lines.append(name)
        lines.append(f"{factor.frequency:.10f} {factor.factor:.5f} {factor.eqarg:.2f}")
    for name, rows in grouped.items():
        lines.append(name)
        lines.extend(rows)
    return lines


def main() -> None:
    args = parse_args()
    start_dt = parse_datetime_utc(args.start_datetime)

    lines = args.template_fort15.read_text().splitlines()
    tidal_groups = read_tidal_csv(args.tidal_csv)

    ntif_idx = next(i for i, line in enumerate(lines) if "! NTIF" in line)
    nbfr_idx = next(i for i, line in enumerate(lines) if "! NBFR" in line)
    anginn_idx = next(i for i, line in enumerate(lines) if "! ANGINN" in line)
    runday_idx = next(i for i, line in enumerate(lines) if "! RND" in line)

    current_runday = float(lines[runday_idx].split()[0])
    runday = args.runday if args.runday is not None else current_runday
    tide_factors = read_tide_fac(args.tide_fac_exe, runday, start_dt)

    lines[runday_idx] = update_runday_line(lines[runday_idx], runday)
    lines[nbfr_idx] = replace_first_field(lines[nbfr_idx], str(len(tidal_groups)))

    tidal_block = build_block(tidal_groups, tide_factors)
    rebuilt = lines[: nbfr_idx + 1] + tidal_block + lines[anginn_idx:]

    args.output_fort15.write_text("\n".join(rebuilt) + "\n")
    print(f"Wrote {args.output_fort15}")


if __name__ == "__main__":
    main()
