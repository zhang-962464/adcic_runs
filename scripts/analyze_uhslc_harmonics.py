#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
import pandas as pd


CONSTITUENTS = [
    ("M2", 0.0001405189),
    ("S2", 0.0001454441),
    ("N2", 0.0001378797),
    ("K2", 0.0001458423),
    ("K1", 0.0000729212),
    ("O1", 0.0000675977),
    ("P1", 0.0000725229),
    ("Q1", 0.0000649585),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fit main tidal constituents to downloaded UHSLC hourly records."
    )
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--station-catalog", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser.parse_args()


def load_catalog(path: Path) -> dict[str, dict]:
    with path.open() as f:
        return {row["uhslc_id"]: row for row in csv.DictReader(f)}


def read_station_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, skiprows=[1])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df["sea_level"] = pd.to_numeric(df["sea_level"], errors="coerce")
    df = df.dropna(subset=["time"]).copy()
    return df


def harmonic_fit(df: pd.DataFrame) -> tuple[dict, list[dict]]:
    valid = df.dropna(subset=["sea_level"]).copy()
    t_seconds = (valid["time"] - valid["time"].iloc[0]).dt.total_seconds().to_numpy(dtype=float)
    y = valid["sea_level"].to_numpy(dtype=float)

    columns = [np.ones_like(t_seconds), t_seconds / 86400.0]
    for _, omega in CONSTITUENTS:
        columns.append(np.cos(omega * t_seconds))
        columns.append(np.sin(omega * t_seconds))
    X = np.column_stack(columns)

    coef, residuals, rank, singular_vals = np.linalg.lstsq(X, y, rcond=None)
    fitted = X @ coef
    rmse_mm = float(np.sqrt(np.mean((y - fitted) ** 2)))

    summary = {
        "n_total_rows": int(len(df)),
        "n_valid_rows": int(len(valid)),
        "nan_rows": int(df["sea_level"].isna().sum()),
        "coverage_fraction": float(len(valid) / len(df)) if len(df) else 0.0,
        "start_utc": valid["time"].iloc[0].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_utc": valid["time"].iloc[-1].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mean_sea_level_mm": float(coef[0]),
        "linear_trend_mm_per_day": float(coef[1]),
        "fit_rmse_mm": rmse_mm,
        "design_rank": int(rank),
        "min_singular_value": float(singular_vals[-1]),
    }

    rows: list[dict] = []
    coef_idx = 2
    for name, omega in CONSTITUENTS:
        a = float(coef[coef_idx])
        b = float(coef[coef_idx + 1])
        amplitude_mm = float(np.hypot(a, b))
        phase_deg = float(np.degrees(np.arctan2(b, a)) % 360.0)
        rows.append(
            {
                "constituent": name,
                "omega_rad_s": omega,
                "cos_coeff_mm": a,
                "sin_coeff_mm": b,
                "amplitude_mm": amplitude_mm,
                "amplitude_m": amplitude_mm / 1000.0,
                "phase_deg": phase_deg,
            }
        )
        coef_idx += 2
    return summary, rows


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog(args.station_catalog)

    summary_rows = []
    harmonic_rows = []
    for csv_path in sorted(args.input_dir.glob("uhslc_*_2023.csv")):
        station_id = csv_path.stem.split("_")[1]
        df = read_station_csv(csv_path)
        summary, rows = harmonic_fit(df)
        meta = catalog.get(station_id, {})
        base = {
            "uhslc_id": station_id,
            "station_name": meta.get("station_name", df["station_name"].dropna().iloc[0] if "station_name" in df else ""),
            "latitude": meta.get("latitude", df["latitude"].dropna().iloc[0] if "latitude" in df else ""),
            "longitude": meta.get("longitude", df["longitude"].dropna().iloc[0] if "longitude" in df else ""),
            "last_rq_date": meta.get("last_rq_date", ""),
        }
        summary_rows.append({**base, **summary})
        for row in rows:
            harmonic_rows.append({**base, **row})

    summary_df = pd.DataFrame(summary_rows).sort_values("uhslc_id")
    harmonic_df = pd.DataFrame(harmonic_rows).sort_values(["uhslc_id", "constituent"])

    summary_path = args.output_dir / "uhslc_2023_station_summary.csv"
    harmonics_long_path = args.output_dir / "uhslc_2023_harmonics_long.csv"
    harmonics_wide_path = args.output_dir / "uhslc_2023_harmonics_wide.csv"
    validation_path = args.output_dir / "uhslc_2023_validation_ready.csv"
    markdown_path = args.output_dir / "uhslc_2023_harmonics_summary.md"

    summary_df.to_csv(summary_path, index=False)
    harmonic_df.to_csv(harmonics_long_path, index=False)

    wide = harmonic_df.pivot(
        index=["uhslc_id", "station_name", "latitude", "longitude"],
        columns="constituent",
        values=["amplitude_m", "phase_deg"],
    )
    wide.columns = [f"{metric}_{constituent}" for metric, constituent in wide.columns]
    wide = wide.reset_index().sort_values("uhslc_id")
    wide.to_csv(harmonics_wide_path, index=False)

    validation_df = summary_df.merge(
        wide,
        on=["uhslc_id", "station_name", "latitude", "longitude"],
        how="left",
    )
    validation_df["quality_flag"] = np.where(
        validation_df["coverage_fraction"] >= 0.99,
        "core",
        np.where(validation_df["coverage_fraction"] >= 0.95, "supplemental", "exclude"),
    )
    validation_df = validation_df[
        [
            "uhslc_id",
            "station_name",
            "latitude",
            "longitude",
            "quality_flag",
            "coverage_fraction",
            "fit_rmse_mm",
            "start_utc",
            "end_utc",
            "amplitude_m_M2",
            "phase_deg_M2",
            "amplitude_m_S2",
            "phase_deg_S2",
            "amplitude_m_K1",
            "phase_deg_K1",
            "amplitude_m_O1",
            "phase_deg_O1",
            "amplitude_m_N2",
            "phase_deg_N2",
            "amplitude_m_P1",
            "phase_deg_P1",
        ]
    ].sort_values(["quality_flag", "uhslc_id"], ascending=[True, True])
    validation_df.to_csv(validation_path, index=False)

    lines = [
        "# UHSLC 2023 Harmonic Analysis",
        "",
        "| UHSLC ID | Station | Coverage | RMSE mm | M2 m | K1 m | O1 m |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    lookup = harmonic_df.set_index(["uhslc_id", "constituent"])
    for row in summary_rows:
        sid = row["uhslc_id"]
        lines.append(
            f"| {sid} | {row['station_name']} | {row['coverage_fraction']:.3f} | {row['fit_rmse_mm']:.1f} | "
            f"{lookup.loc[(sid, 'M2'), 'amplitude_m']:.4f} | "
            f"{lookup.loc[(sid, 'K1'), 'amplitude_m']:.4f} | "
            f"{lookup.loc[(sid, 'O1'), 'amplitude_m']:.4f} |"
        )
    markdown_path.write_text("\n".join(lines) + "\n")

    print(f"Wrote {summary_path}")
    print(f"Wrote {harmonics_long_path}")
    print(f"Wrote {harmonics_wide_path}")
    print(f"Wrote {validation_path}")
    print(f"Wrote {markdown_path}")


if __name__ == "__main__":
    main()
