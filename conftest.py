import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def make_laps(codes=("VER", "LEC", "SAI"), n_laps=57, deg=0.05, fuel=0.03, seed=1):
    """Synthetic race in the same schema as ingest.py output.

    True tyre degradation is `deg` s/lap and fuel benefit is `fuel` s/lap, so tests can
    check that the analysis recovers them.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for k, d in enumerate(codes):
        t, stint, comp, age = 0.0, 1, "SOFT", 0
        for lap in range(1, n_laps + 1):
            pit_out = (lap - 1) in (18, 39)
            if pit_out:
                stint += 1
                comp = "MEDIUM" if stint == 2 else "HARD"
                age = 0
            age += 1
            lt = 95 + deg * age - fuel * lap + k * 0.3 + rng.normal(0, 0.05)
            if lap == 1:
                lt += 6
            pit_in = lap in (18, 39)
            lt += 3 if pit_in else 0
            lt += 18 if pit_out else 0
            t += lt
            rows.append(dict(driver=d, lap_number=lap, lap_time=lt, time_s=t, stint=stint,
                             compound=comp, tyre_life=age, fresh_tyre=True, pit_in=pit_in,
                             pit_out=pit_out, track_status="1", position=k + 1))
    return pd.DataFrame(rows)


def make_drivers(codes=("VER", "LEC", "SAI")):
    teams = ["Red Bull", "Ferrari", "Ferrari"]
    return pd.DataFrame({"driver": list(codes), "name": [f"Driver {c}" for c in codes],
                         "team": teams[: len(codes)]})


@pytest.fixture
def laps():
    return make_laps()


@pytest.fixture
def drivers():
    return make_drivers()
