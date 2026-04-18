#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from netCDF4 import Dataset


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
        description="Plot UHSLC observations against harmonic reconstructions and HAMTIDE coefficients."
    )
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--harmonics-long", required=True, type=Path)
    parser.add_argument("--validation-ready", required=True, type=Path)
    parser.add_argument("--hamtide-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--hours", type=int, default=24 * 14)
    return parser.parse_args()


def bilinear_or_nearest(
    field: np.ndarray,
    lons: np.ndarray,
    lats: np.ndarray,
    lon: float,
    lat: float,
) -> float:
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
        finite_mask = np.isfinite(field)
        if not np.any(finite_mask):
            raise ValueError(f"No valid HAMTIDE values around point ({lon}, {lat}).")
        iy_idx, ix_idx = np.where(finite_mask)
        distances = (lons[ix_idx] - lon) ** 2 + (lats[iy_idx] - lat) ** 2
        nearest = int(np.argmin(distances))
        return float(field[iy_idx[nearest], ix_idx[nearest]])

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


def load_hamtide_coeffs(hamtide_dir: Path, lon: float, lat: float) -> dict[str, tuple[float, float]]:
    coeffs: dict[str, tuple[float, float]] = {}
    for name, _omega in CONSTITUENTS:
        file_code = "2n" if name == "2N2" else name.lower()
        nc_path = hamtide_dir / f"{file_code}.hamtide11a.nc"
        with Dataset(nc_path) as ds:
            lons = np.array(ds.variables["LON"][:], dtype=float)
            lats = np.array(ds.variables["LAT"][:], dtype=float)
            re = np.ma.filled(ds.variables["RE"][:], np.nan).astype(float)
            im = np.ma.filled(ds.variables["IM"][:], np.nan).astype(float)
        coeffs[name] = (
            bilinear_or_nearest(re, lons, lats, lon, lat) * 10.0,
            bilinear_or_nearest(im, lons, lats, lon, lat) * 10.0,
        )
    return coeffs


def reconstruct_signal(
    t_seconds: np.ndarray,
    coeffs: dict[str, tuple[float, float]],
) -> np.ndarray:
    signal = np.zeros_like(t_seconds, dtype=float)
    for name, omega in CONSTITUENTS:
        a_mm, b_mm = coeffs[name]
        signal += a_mm * np.cos(omega * t_seconds) + b_mm * np.sin(omega * t_seconds)
    return signal / 1000.0


def station_slug(name: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_")


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    validation_df = pd.read_csv(args.validation_ready)
    validation_df = validation_df[validation_df["quality_flag"].isin(["core", "supplemental"])].copy()

    harmonics_df = pd.read_csv(args.harmonics_long)
    comparison_rows = []

    for station in validation_df.itertuples(index=False):
        station_id = str(station.uhslc_id)
        raw_path = args.raw_dir / f"uhslc_{station_id}_2023.csv"
        raw_df = pd.read_csv(raw_path, skiprows=[1])
        raw_df["time"] = pd.to_datetime(raw_df["time"], utc=True)
        raw_df["sea_level"] = pd.to_numeric(raw_df["sea_level"], errors="coerce") / 1000.0
        raw_df = raw_df.dropna(subset=["time", "sea_level"]).copy()
        raw_df = raw_df.iloc[: args.hours].copy()

        t_seconds = (raw_df["time"] - pd.Timestamp("2023-01-01T00:00:00Z")).dt.total_seconds().to_numpy(dtype=float)

        obs_coeffs: dict[str, tuple[float, float]] = {}
        station_harmonics = harmonics_df[harmonics_df["uhslc_id"].astype(str) == station_id]
        for row in station_harmonics.itertuples(index=False):
            obs_coeffs[row.constituent] = (float(row.cos_coeff_mm), float(row.sin_coeff_mm))

        hamtide_coeffs = load_hamtide_coeffs(args.hamtide_dir, float(station.longitude), float(station.latitude))

        obs_fit = reconstruct_signal(t_seconds, obs_coeffs)
        hamtide_fit = reconstruct_signal(t_seconds, hamtide_coeffs)
        obs_series = raw_df["sea_level"].to_numpy(dtype=float, copy=True)

        obs_series -= np.nanmean(obs_series)
        obs_fit -= np.nanmean(obs_fit)
        hamtide_fit -= np.nanmean(hamtide_fit)

        fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True, constrained_layout=True)

        axes[0].plot(raw_df["time"], obs_series, color="0.65", linewidth=1.0, label="UHSLC observed hourly")
        axes[0].plot(raw_df["time"], obs_fit, color="#111111", linewidth=1.5, label="UHSLC harmonic reconstruction")
        axes[0].plot(raw_df["time"], hamtide_fit, color="#c53b2c", linewidth=1.4, label="HAMTIDE reconstruction")
        axes[0].set_ylabel("Sea level anomaly (m)")
        axes[0].set_title(
            f"{station.station_name} ({station_id}) | quality={station.quality_flag} | first {len(raw_df)} hourly samples of 2023"
        )
        axes[0].grid(alpha=0.25)
        axes[0].legend(loc="upper right")

        compare_df = pd.DataFrame(
            {
                "constituent": [name for name, _ in CONSTITUENTS],
                "obs_amp_m": [math.hypot(*obs_coeffs[name]) / 1000.0 for name, _ in CONSTITUENTS],
                "hamtide_amp_m": [math.hypot(*hamtide_coeffs[name]) / 1000.0 for name, _ in CONSTITUENTS],
            }
        )
        x = np.arange(len(compare_df))
        width = 0.38
        axes[1].bar(x - width / 2, compare_df["obs_amp_m"], width=width, color="#111111", label="UHSLC")
        axes[1].bar(x + width / 2, compare_df["hamtide_amp_m"], width=width, color="#c53b2c", label="HAMTIDE")
        axes[1].set_xticks(x)
        axes[1].set_xticklabels(compare_df["constituent"])
        axes[1].set_ylabel("Amplitude (m)")
        axes[1].grid(axis="y", alpha=0.25)
        axes[1].legend(loc="upper right")

        output_path = args.output_dir / f"uhslc_vs_hamtide_{station_id}_{station_slug(station.station_name)}.png"
        fig.savefig(output_path, dpi=180)
        plt.close(fig)

        for name, _ in CONSTITUENTS:
            obs_a_mm, obs_b_mm = obs_coeffs[name]
            ham_a_mm, ham_b_mm = hamtide_coeffs[name]
            comparison_rows.append(
                {
                    "uhslc_id": station_id,
                    "station_name": station.station_name,
                    "quality_flag": station.quality_flag,
                    "constituent": name,
                    "obs_amplitude_m": math.hypot(obs_a_mm, obs_b_mm) / 1000.0,
                    "hamtide_amplitude_m": math.hypot(ham_a_mm, ham_b_mm) / 1000.0,
                    "obs_phase_deg": math.degrees(math.atan2(obs_b_mm, obs_a_mm)) % 360.0,
                    "hamtide_phase_deg": math.degrees(math.atan2(ham_b_mm, ham_a_mm)) % 360.0,
                    "amplitude_diff_m": math.hypot(ham_a_mm, ham_b_mm) / 1000.0 - math.hypot(obs_a_mm, obs_b_mm) / 1000.0,
                }
            )

    comparison_df = pd.DataFrame(comparison_rows)
    comparison_df.to_csv(args.output_dir / "uhslc_vs_hamtide_constituent_comparison.csv", index=False)
    print(f"Wrote plots and comparison table to {args.output_dir}")


if __name__ == "__main__":
    main()
