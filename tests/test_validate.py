import pandas as pd

import validate


def rules(report):
    return set(report["rule"])


def test_good_data_has_no_errors(laps, drivers):
    report = validate.validate_race(laps, drivers)
    assert validate.summarize(report)["errors"] == 0


def test_duplicate_driver_lap_is_error(laps, drivers):
    dup = laps.iloc[[5]]
    bad = pd.concat([laps, dup], ignore_index=True)
    report = validate.validate_race(bad, drivers)
    assert "duplicate_driver_lap" in rules(report)
    assert validate.summarize(report)["errors"] >= 1


def test_missing_column_is_error(laps, drivers):
    report = validate.validate_race(laps.drop(columns=["compound"]), drivers)
    assert "schema_laps" in rules(report)


def test_nonpositive_lap_time_is_error(laps, drivers):
    laps.loc[3, "lap_time"] = -1.0
    assert "lap_time_nonpositive" in rules(validate.validate_race(laps, drivers))


def test_session_time_going_backwards_is_error(laps, drivers):
    idx = laps[(laps.driver == "VER") & (laps.lap_number == 20)].index[0]
    laps.loc[idx, "time_s"] -= 500
    assert "session_time_not_monotonic" in rules(validate.validate_race(laps, drivers))


def test_unknown_driver_is_error(laps, drivers):
    assert "unknown_driver" in rules(validate.validate_race(laps, drivers.iloc[:2]))


def test_lap_time_that_disagrees_with_session_time_warns(laps, drivers):
    idx = laps[(laps.driver == "SAI") & (laps.lap_number == 25)].index[0]
    laps.loc[idx, "lap_time"] += 5
    report = validate.validate_race(laps, drivers)
    assert "lap_time_vs_session_time" in rules(report)


def test_unknown_compound_warns(laps, drivers):
    laps.loc[7, "compound"] = "PURPLE"
    assert "unknown_compound" in rules(validate.validate_race(laps, drivers))
    
def test_driver_without_laps_warns(laps, drivers):
    extra = pd.concat([drivers, pd.DataFrame({"driver": ["PIA"], "name": ["Oscar Piastri"], "team": ["McLaren"]})])
    assert "driver_without_laps" in rules(validate.validate_race(laps, extra))
