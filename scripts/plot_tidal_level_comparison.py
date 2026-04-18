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
        description="Plot direct water-level comparisons between UHSLC observations and HAMTIDE reconstructions."
    )
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--harmonics-long", required=True, type=Path)
    parser.add_argument("--validation-ready", required=True, type=Path)
    parser.add_argument("--hamtide-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--hours", type=int, default=24 * 14)
    parser.add_argument("--max-lag-hours", type=int, default=12)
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

    finite_mask = np.isfinite(field)
    if not np.any(finite_mask):
        raise ValueError(f"No valid HAMTIDE values around point ({lon}, {lat}).")
    iy_idx, ix_idx = np.where(finite_mask)
    distances = (lons[ix_idx] - lon) ** 2 + (lats[iy_idx] - lat) ** 2
    nearest = int(np.argmin(distances))
    return float(field[iy_idx[nearest], ix_idx[nearest]])


def load_hamtide_coeffs(hamtide_dir: Path, lon: float, lat: float) -> dict[str, tuple[float, float]]:
    coeffs: dict[str, tuple[float, float]] = {}
    for name, _ in CONSTITUENTS:
        nc_path = hamtide_dir / f"{name.lower()}.hamtide11a.nc"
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


def reconstruct_signal(t_seconds: np.ndarray, coeffs: dict[str, tuple[float, float]]) -> np.ndarray:
    out = np.zeros_like(t_seconds, dtype=float)
    for name, omega in CONSTITUENTS:
        a_mm, b_mm = coeffs[name]
        out += a_mm * np.cos(omega * t_seconds) + b_mm * np.sin(omega * t_seconds)
    return out / 1000.0


def best_lag_and_bias(obs: np.ndarray, model: np.ndarray, max_lag: int) -> tuple[int, float, float]:
    best = None
    for lag in range(-max_lag, max_lag + 1):
        if lag < 0:
            obs_seg = obs[-lag:]
            mod_seg = model[: len(obs_seg)]
        elif lag > 0:
            obs_seg = obs[:-lag]
            mod_seg = model[lag:]
        else:
            obs_seg = obs
            mod_seg = model
        if len(obs_seg) < 24:
            continue
        bias = float(np.nanmean(obs_seg - mod_seg))
        adj = mod_seg + bias
        rmse = float(np.sqrt(np.nanmean((obs_seg - adj) ** 2)))
        corr = float(np.corrcoef(obs_seg, adj)[0, 1])
        score = (rmse, -corr)
        if best is None or score < best[0]:
            best = (score, lag, bias, rmse, corr)
    if best is None:
        raise ValueError("Failed to compute lag/bias.")
    _, lag, bias, rmse, corr = best
    return lag, bias, corr


def station_slug(name: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_")


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    validation_df = pd.read_csv(args.validation_ready)
    validation_df = validation_df[validation_df["quality_flag"].isin(["core", "supplemental"])].copy()
    harmonics_df = pd.read_csv(args.harmonics_long)
    summary_rows = []

    for station in validation_df.itertuples(index=False):
        station_id = str(station.uhslc_id)
        raw_path = args.raw_dir / f"uhslc_{station_id}_2023.csv"
        raw_df = pd.read_csv(raw_path, skiprows=[1])
        raw_df["time"] = pd.to_datetime(raw_df["time"], utc=True)
        raw_df["sea_level"] = pd.to_numeric(raw_df["sea_level"], errors="coerce") / 1000.0
        raw_df = raw_df.dropna(subset=["time", "sea_level"]).iloc[: args.hours].copy()

        t_seconds = (raw_df["time"] - pd.Timestamp("2023-01-01T00:00:00Z")).dt.total_seconds().to_numpy(dtype=float)
        obs_series = raw_df["sea_level"].to_numpy(dtype=float, copy=True)

        obs_coeffs: dict[str, tuple[float, float]] = {}
        station_harmonics = harmonics_df[harmonics_df["uhslc_id"].astype(str) == station_id]
        for row in station_harmonics.itertuples(index=False):
            obs_coeffs[row.constituent] = (float(row.cos_coeff_mm), float(row.sin_coeff_mm))

        hamtide_coeffs = load_hamtide_coeffs(args.hamtide_dir, float(station.longitude), float(station.latitude))
        hamtide_series = reconstruct_signal(t_seconds, hamtide_coeffs)
        obs_fit = reconstruct_signal(t_seconds, obs_coeffs)

        obs_anom = obs_series - np.nanmean(obs_series)
        hamtide_anom = hamtide_series - np.nanmean(hamtide_series)
        obs_fit_anom = obs_fit - np.nanmean(obs_fit)

        lag, bias, corr = best_lag_and_bias(obs_anom, hamtide_anom, args.max_lag_hours)
        shifted = np.roll(hamtide_anom, lag) + bias
        if lag < 0:
            shifted[lag:] = np.nan
        elif lag > 0:
            shifted[:lag] = np.nan

        valid = np.isfinite(shifted)
        rmse = float(np.sqrt(np.nanmean((obs_anom[valid] - shifted[valid]) ** 2)))

        fig, ax = plt.subplots(figsize=(12, 5), constrained_layout=True)
        ax.plot(raw_df["time"], obs_anom, color="#111111", linewidth=1.5, label="Observed water level")
        ax.plot(raw_df["time"], shifted, color="#d1492e", linewidth=1.4, label="HAMTIDE aligned water level")
        ax.plot(raw_df["time"], obs_fit_anom, color="#6f7f8f", linewidth=1.0, alpha=0.9, label="Observed harmonic fit")
        ax.set_title(
            f"{station.station_name} ({station_id}) | lag={lag:+d} h | bias={bias:+.3f} m | corr={corr:.3f} | rmse={rmse:.3f} m"
        )
        ax.set_ylabel("Water level anomaly (m)")
        ax.grid(alpha=0.25)
        ax.legend(loc="upper right")

        output_path = args.output_dir / f"water_level_direct_{station_id}_{station_slug(station.station_name)}.png"
        fig.savefig(output_path, dpi=180)
        plt.close(fig)

        summary_rows.append(
            {
                "uhslc_id": station_id,
                "station_name": station.station_name,
                "quality_flag": station.quality_flag,
                "n_points": int(valid.sum()),
                "applied_lag_hours": lag,
                "applied_bias_m": bias,
                "aligned_corr": corr,
                "aligned_rmse_m": rmse,
            }
        )

    pd.DataFrame(summary_rows).to_csv(args.output_dir / "water_level_direct_summary.csv", index=False)
    print(f"Wrote direct water-level plots to {args.output_dir}")


if __name__ == "__main__":
    main()
