"""Check ingest.extract_tables against a fake FastF1-style session (no network)."""
import pandas as pd

import ingest
import validate


class FakeSession:
    def __init__(self):
        n = 3
        self.laps = pd.DataFrame({
            "Driver": ["VER"] * n,
            "LapNumber": [1.0, 2.0, 3.0],
            "LapTime": pd.to_timedelta([None, 95.5, 96.1], unit="s"),
            "Time": pd.to_timedelta([100.0, 195.5, 291.6], unit="s"),
            "Stint": [1.0, 1.0, 1.0],
            "Compound": ["soft", "SOFT", "SOFT"],
            "TyreLife": [1.0, 2.0, 3.0],
            "FreshTyre": [True] * n,
            "PitInTime": pd.to_timedelta([None] * n, unit="s"),
            "PitOutTime": pd.to_timedelta([None] * n, unit="s"),
            "TrackStatus": ["1", "1", None],
            "Position": [1.0, 1.0, 1.0],
        })
        self.results = pd.DataFrame({"Abbreviation": ["VER"], "FullName": ["Max Verstappen"],
                                     "TeamName": ["Red Bull Racing"]})


def test_extract_tables_schema_and_values():
    laps, drivers = ingest.extract_tables(FakeSession())
    assert list(laps.columns) == validate.REQUIRED_LAP_COLUMNS
    assert laps["lap_time"].iloc[1] == 95.5
    assert pd.isna(laps["lap_time"].iloc[0])
    assert laps["compound"].tolist() == ["SOFT", "SOFT", "SOFT"]   # upper-cased
    assert laps["track_status"].iloc[2] == ""                      # NaN -> empty string
    assert drivers.loc[0, "team"] == "Red Bull Racing"


def test_make_stem():
    assert ingest.make_stem(2026, 3, "Japanese Grand Prix", "R") == "2026_03_japanese_grand_prix_r"
