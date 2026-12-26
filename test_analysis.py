import pandas as pd
import pytest

import analysis as an
from tests.conftest import make_laps, make_drivers


def test_clean_flags_exclude_lap1_and_pit_laps(laps):
    df = an.add_clean_flags(laps)
    ver = df[df.driver == "VER"].set_index("lap_number")
    assert not ver.loc[1, "is_clean"]            # standing start
    assert not ver.loc[18, "is_clean"]           # pit-in lap
    assert not ver.loc[19, "is_clean"]           # pit-out lap
    assert ver.loc[10, "is_clean"]


def test_non_green_laps_are_excluded(laps):
    laps.loc[(laps.driver == "VER") & (laps.lap_number == 10), "track_status"] = "4"  # safety car
    df = an.add_clean_flags(laps)
    row = df[(df.driver == "VER") & (df.lap_number == 10)].iloc[0]
    assert not row["is_clean"]


def test_outlier_threshold_removes_slow_lap(laps):
    laps.loc[(laps.driver == "LEC") & (laps.lap_number == 30), "lap_time"] += 15
    df = an.add_clean_flags(laps, outlier_ratio=1.07)
    row = df[(df.driver == "LEC") & (df.lap_number == 30)].iloc[0]
    assert not row["is_clean"]


def test_degradation_slope_recovers_true_value(laps):
    df = an.prepare(laps, 1.07, 0.03)
    deg = an.degradation_table(df, min_laps=5)
    assert len(deg) > 0
    assert deg["slope_corrected"].between(0.04, 0.06).all()      # true value 0.05
    assert deg["slope_raw"].between(0.01, 0.03).all()            # 0.05 - 0.03 fuel benefit


def test_short_stints_are_skipped(laps):
    df = an.prepare(laps, 1.07, 0.03)
    assert an.degradation_table(df, min_laps=100).empty


def test_stint_table_laps_and_compounds(laps):
    st = an.stint_table(laps)
    ver = st[st.driver == "VER"].sort_values("stint")
    assert list(ver["compound"]) == ["SOFT", "MEDIUM", "HARD"]
    assert ver["laps"].sum() == 57


def test_gap_sign_and_size(laps):
    # LEC is 0.3 s/lap slower than VER in the synthetic data -> positive and growing
    gap = an.gap_series(laps, "LEC", "VER")
    assert gap["gap_s"].iloc[-1] > gap["gap_s"].iloc[0]
    assert gap["gap_s"].iloc[-1] > 0


def test_season_pace_orders_teams(drivers):
    races = [(f"R{i}", make_laps(seed=i), drivers) for i in range(1, 4)]
    sp = an.season_pace(races)
    assert set(sp["race"]) == {"R1", "R2", "R3"}
    best = sp.groupby("race")["gap_pct"].min()
    assert (best == 0).all()                                      # fastest team has 0% gap
    red_bull = sp[sp.team == "Red Bull"]["gap_pct"]
    ferrari = sp[sp.team == "Ferrari"]["gap_pct"]
    assert red_bull.mean() < ferrari.mean()
