"""Pure analysis functions for the dashboard (no Streamlit here, so they are easy to test).

Expected input columns (created by prep_data.py):
    driver, lap_number, lap_time, time_s, stint, compound, tyre_life,
    fresh_tyre, pit_in, pit_out, track_status, position
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_FUEL_RATE = 0.03      # seconds per lap of fuel burn (assumption, adjustable)
DEFAULT_OUTLIER_RATIO = 1.07  # laps slower than 107% of the driver's best are dropped
DEFAULT_MIN_LAPS = 5          # minimum clean laps for a degradation fit


def add_clean_flags(laps: pd.DataFrame, outlier_ratio: float = DEFAULT_OUTLIER_RATIO) -> pd.DataFrame:
    """Flag pit laps, green-flag laps and 'clean' laps.

    A clean lap: valid time, not lap 1, not a pit-in/pit-out lap, track status
    '1' only (no yellow, SC, VSC, red), and within `outlier_ratio` of that
    driver's best candidate lap.
    """
    df = laps.copy()
    df["pit_in"] = df["pit_in"].astype(bool)
    df["pit_out"] = df["pit_out"].astype(bool)
    df["is_pit_lap"] = df["pit_in"] | df["pit_out"]

    status = df["track_status"].fillna("").astype(str)
    df["is_green"] = status.apply(lambda s: s != "" and set(s) <= {"1"})

    candidate = (
        df["lap_time"].notna()
        & ~df["is_pit_lap"]
        & df["is_green"]
        & (df["lap_number"] > 1)
    )
    best = df["lap_time"].where(candidate).groupby(df["driver"]).transform("min")
    df["is_clean"] = candidate & (df["lap_time"] <= outlier_ratio * best)
    return df


def add_fuel_correction(df: pd.DataFrame, fuel_rate: float = DEFAULT_FUEL_RATE) -> pd.DataFrame:
    """Add `lap_time_corrected`.

    The car gets lighter every lap, which makes it faster and hides tyre wear.
    Adding back `fuel_rate` seconds per lap of race distance puts every lap on
    the same (full) fuel load, so a rising line really means tyre degradation.
    """
    out = df.copy()
    out["lap_time_corrected"] = out["lap_time"] + fuel_rate * out["lap_number"]
    return out


def prepare(laps: pd.DataFrame, outlier_ratio: float, fuel_rate: float) -> pd.DataFrame:
    return add_fuel_correction(add_clean_flags(laps, outlier_ratio), fuel_rate)


def stint_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per driver stint: compound, first/last lap, length, tyre age at start."""
    rows = []
    valid = df[df["stint"].notna()]
    for (driver, stint), g in valid.groupby(["driver", "stint"]):
        g = g.sort_values("lap_number")
        compound = g["compound"].dropna()
        rows.append(
            {
                "driver": driver,
                "stint": int(stint),
                "compound": compound.mode().iat[0] if not compound.empty else "UNKNOWN",
                "start_lap": int(g["lap_number"].min()),
                "end_lap": int(g["lap_number"].max()),
                "laps": int(g["lap_number"].max() - g["lap_number"].min() + 1),
                "tyre_age_at_start": g["tyre_life"].iloc[0],
                "fresh_at_start": g["fresh_tyre"].iloc[0],
            }
        )
    return pd.DataFrame(rows)


def degradation_table(df: pd.DataFrame, min_laps: int = DEFAULT_MIN_LAPS) -> pd.DataFrame:
    """Straight-line fit of lap time vs tyre age for every driver stint.

    slope_corrected  : seconds lost per lap of tyre age, fuel-corrected
    slope_raw        : same fit without fuel correction (for comparison)
    Stints with fewer than `min_laps` clean laps are skipped.
    """
    rows = []
    clean = df[df["is_clean"] & df["tyre_life"].notna() & df["stint"].notna()]
    for (driver, stint), g in clean.groupby(["driver", "stint"]):
        if len(g) < min_laps or g["tyre_life"].nunique() < 2:
            continue
        x = g["tyre_life"].to_numpy(dtype=float)
        y_corr = g["lap_time_corrected"].to_numpy(dtype=float)
        y_raw = g["lap_time"].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x, y_corr, 1)
        raw_slope = np.polyfit(x, y_raw, 1)[0]
        fitted = slope * x + intercept
        ss_res = float(np.sum((y_corr - fitted) ** 2))
        ss_tot = float(np.sum((y_corr - y_corr.mean()) ** 2))
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
        compound = g["compound"].dropna()
        rows.append(
            {
                "driver": driver,
                "stint": int(stint),
                "compound": compound.mode().iat[0] if not compound.empty else "UNKNOWN",
                "clean_laps": len(g),
                "slope_corrected": slope,
                "slope_raw": raw_slope,
                "r_squared": r2,
                "intercept": intercept,
            }
        )
    return pd.DataFrame(rows)


def gap_series(df: pd.DataFrame, driver_a: str, driver_b: str) -> pd.DataFrame:
    """Gap of driver A to driver B at the end of each lap, from session time.

    Positive = A is behind B. Only laps where both drivers have a time are used.
    """
    a = df[df["driver"] == driver_a][["lap_number", "time_s"]].dropna()
    b = df[df["driver"] == driver_b][["lap_number", "time_s"]].dropna()
    m = a.merge(b, on="lap_number", suffixes=("_a", "_b"))
    m["gap_s"] = m["time_s_a"] - m["time_s_b"]
    return m[["lap_number", "gap_s"]]


def pit_laps(df: pd.DataFrame, driver: str) -> list[int]:
    return sorted(df[(df["driver"] == driver) & df["pit_in"]]["lap_number"].astype(int).tolist())


def season_pace(races: list[tuple[str, pd.DataFrame, pd.DataFrame]],
                outlier_ratio: float = DEFAULT_OUTLIER_RATIO,
                fuel_rate: float = DEFAULT_FUEL_RATE) -> pd.DataFrame:
    """Team race pace per race, as % gap to the fastest team that race.

    `races` is a list of (label, laps_df, drivers_df). For each race: clean laps ->
    each driver's median fuel-corrected lap -> each team's median of its drivers ->
    gap to the fastest team. Strategy, tyres, traffic and safety cars still leak in,
    so read it as a first-order picture, not a car-performance measurement.
    """
    rows = []
    for label, laps, drivers in races:
        df = prepare(laps, outlier_ratio, fuel_rate)
        clean = df[df["is_clean"]]
        if clean.empty:
            continue
        med = clean.groupby("driver")["lap_time_corrected"].median().rename("median_lap").reset_index()
        med = med.merge(drivers[["driver", "team"]], on="driver", how="left").dropna(subset=["team"])
        team = med.groupby("team")["median_lap"].median()
        gap = (team / team.min() - 1) * 100
        rows += [{"race": label, "team": t, "gap_pct": g} for t, g in gap.items()]
    return pd.DataFrame(rows, columns=["race", "team", "gap_pct"])
