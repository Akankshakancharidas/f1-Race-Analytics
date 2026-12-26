"""Data validation for one race. Pure pandas, no network.

Each check appends a row to a report: rule, severity (ERROR/WARNING), driver, detail, count.
ERROR   = the data is structurally wrong and results should not be trusted.
WARNING = unusual, worth a look (may be genuine, e.g. a red-flag lap).
"""
from __future__ import annotations

import pandas as pd

REQUIRED_LAP_COLUMNS = [
    "driver", "lap_number", "lap_time", "time_s", "stint", "compound",
    "tyre_life", "fresh_tyre", "pit_in", "pit_out", "track_status", "position",
]
REQUIRED_DRIVER_COLUMNS = ["driver", "name", "team"]
KNOWN_COMPOUNDS = {"SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"}

LAP_TIME_MIN, LAP_TIME_MAX = 50.0, 250.0   # seconds; outside this is suspicious
TIME_RECONCILE_TOL = 0.5                   # s: session-time step vs lap time


def _row(rule, severity, detail, driver="", count=1):
    return {"rule": rule, "severity": severity, "driver": driver, "detail": detail, "count": int(count)}


def validate_race(laps: pd.DataFrame, drivers: pd.DataFrame) -> pd.DataFrame:
    issues: list[dict] = []

    # 1. schema -----------------------------------------------------------
    missing = [c for c in REQUIRED_LAP_COLUMNS if c not in laps.columns]
    missing_d = [c for c in REQUIRED_DRIVER_COLUMNS if c not in drivers.columns]
    if missing:
        issues.append(_row("schema_laps", "ERROR", f"missing columns: {missing}", count=len(missing)))
    if missing_d:
        issues.append(_row("schema_drivers", "ERROR", f"missing columns: {missing_d}", count=len(missing_d)))
    if missing or missing_d:
        return pd.DataFrame(issues)  # later checks need these columns

    if laps.empty:
        return pd.DataFrame([_row("empty", "ERROR", "no lap rows")])

    # 2. keys -------------------------------------------------------------
    dup = laps.duplicated(["driver", "lap_number"], keep=False)
    if dup.any():
        issues.append(_row("duplicate_driver_lap", "ERROR",
                           "repeated (driver, lap_number) rows", count=dup.sum()))
    if (laps["lap_number"] < 1).any():
        issues.append(_row("lap_number_range", "ERROR", "lap_number below 1",
                           count=(laps["lap_number"] < 1).sum()))
    if drivers["driver"].duplicated().any():
        issues.append(_row("duplicate_driver_code", "ERROR", "driver code repeated in drivers table",
                           count=drivers["driver"].duplicated().sum()))
    unknown = sorted(set(laps["driver"]) - set(drivers["driver"]))
    if unknown:
        issues.append(_row("unknown_driver", "ERROR", f"in laps but not in drivers table: {unknown}",
                           count=len(unknown)))
    unknown = sorted(set(laps["driver"]) - set(drivers["driver"]))
    no_laps = sorted(set(drivers["driver"]) - set(laps["driver"]))
    if no_laps:
        issues.append(_row("driver_without_laps", "WARNING",
                       f"in results but no laps (did not start?): {no_laps}", count=len(no_laps)))

    laps = laps.sort_values(["driver", "lap_number"])

    laps = laps.sort_values(["driver", "lap_number"])

    # 3. value ranges -----------------------------------------------------
    lt = laps["lap_time"]
    if (lt <= 0).any():
        issues.append(_row("lap_time_nonpositive", "ERROR", "lap_time <= 0", count=(lt <= 0).sum()))
    odd = laps[(lt > 0) & ((lt < LAP_TIME_MIN) | (lt > LAP_TIME_MAX))]
    if len(odd):
        issues.append(_row("lap_time_range", "WARNING",
                           f"lap_time outside {LAP_TIME_MIN:.0f}-{LAP_TIME_MAX:.0f}s", count=len(odd)))
    n_missing = lt.isna().sum()
    if n_missing:
        issues.append(_row("lap_time_missing", "WARNING",
                           "laps without a time (normal for a few laps, e.g. lap 1 or red flags)", count=n_missing))

    # 4. per-driver sequence checks --------------------------------------
    for d, g in laps.groupby("driver"):
        nums = g["lap_number"].to_numpy()
        expected = set(range(int(nums.min()), int(nums.max()) + 1))
        gaps = sorted(expected - set(nums))
        if gaps:
            issues.append(_row("lap_number_gaps", "WARNING", f"missing lap numbers {gaps[:5]}", d, len(gaps)))

        t = g["time_s"].dropna()
        if (t.diff().dropna() < 0).any():
            issues.append(_row("session_time_not_monotonic", "ERROR",
                               "time_s decreases between consecutive laps", d,
                               (t.diff().dropna() < 0).sum()))

        # reconcile: step in session time should equal the lap time
        both = g.dropna(subset=["time_s", "lap_time"]).copy()
        step = g["time_s"].diff().reindex(both.index)
        consecutive = g["lap_number"].diff().reindex(both.index) == 1
        bad = both[consecutive & ((step - both["lap_time"]).abs() > TIME_RECONCILE_TOL)]
        if len(bad):
            issues.append(_row("lap_time_vs_session_time", "WARNING",
                               f"lap_time differs from session-time step by > {TIME_RECONCILE_TOL}s", d, len(bad)))

        s = g["stint"].dropna()
        if (s.diff().dropna() < 0).any():
            issues.append(_row("stint_decreasing", "ERROR", "stint number decreases", d,
                               (s.diff().dropna() < 0).sum()))

        # tyre age should rise by 1 within a stint
        for stint, gs in g.dropna(subset=["tyre_life"]).groupby("stint"):
            if (gs["tyre_life"].diff().dropna() != 1).any():
                issues.append(_row("tyre_life_step", "WARNING",
                                   f"tyre_life does not rise by 1 each lap in stint {int(stint)}", d,
                                   (gs["tyre_life"].diff().dropna() != 1).sum()))

        # each pit-in lap should be followed by a pit-out lap
        pit_in_laps = set(g.loc[g["pit_in"].astype(bool), "lap_number"])
        pit_out_laps = set(g.loc[g["pit_out"].astype(bool), "lap_number"])
        orphan = [l for l in pit_in_laps if (l + 1) not in pit_out_laps and l != nums.max()]
        if orphan:
            issues.append(_row("pit_in_without_pit_out", "WARNING",
                               f"pit-in on laps {sorted(orphan)[:5]} has no pit-out on the next lap", d, len(orphan)))

    # 5. categorical ------------------------------------------------------
    comp = laps["compound"].dropna().astype(str).str.upper()
    bad_comp = comp[~comp.isin(KNOWN_COMPOUNDS)]
    if len(bad_comp):
        issues.append(_row("unknown_compound", "WARNING",
                           f"unrecognised compound values: {sorted(bad_comp.unique())[:5]}", count=len(bad_comp)))
    if laps["compound"].isna().any():
        issues.append(_row("compound_missing", "WARNING", "laps without a compound",
                           count=laps["compound"].isna().sum()))

    # 6. race-level consistency ------------------------------------------
    laps_per_driver = laps.groupby("driver")["lap_number"].max()
    race_laps = laps_per_driver.max()
    if (laps_per_driver > race_laps).any():  # cannot happen by construction; kept as a guard
        issues.append(_row("lap_count", "ERROR", "driver has more laps than the race leader"))
    if len(laps_per_driver) < 10:
        issues.append(_row("few_drivers", "WARNING", f"only {len(laps_per_driver)} drivers have laps",
                           count=len(laps_per_driver)))

    cols = ["rule", "severity", "driver", "detail", "count"]
    return pd.DataFrame(issues, columns=cols)


def summarize(report: pd.DataFrame) -> dict:
    if report.empty:
        return {"errors": 0, "warnings": 0}
    return {
        "errors": int((report["severity"] == "ERROR").sum()),
        "warnings": int((report["severity"] == "WARNING").sum()),
    }
