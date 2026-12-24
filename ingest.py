"""Download completed races with FastF1, validate them and record SHA-256 hashes.

Usage (PowerShell, from the project folder, venv active):

    python -m fastf1 auth f1tv --authenticate      # once; token lasts ~4 days
    python ingest.py                               # all completed 2026 races not yet saved
    python ingest.py --max-new 6                   # download at most 6 new races this run
    python ingest.py --rounds 1 2 3                # specific rounds only
    python ingest.py --verify                      # check saved files against the manifest

Sign-in: FastF1 can also read F1_USERNAME / F1_PASSWORD from environment variables.
Never write credentials in code or commit them. FastF1 stores only a login token.

The script is resumable: races already in data/raw are skipped, and if FastF1's
rate limit (500 requests/hour) is hit it stops cleanly so you can run it again later.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

import integrity
import validate

ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "data" / "cache"
RAW_DIR = ROOT / "data" / "raw"
REPORT_DIR = ROOT / "data" / "reports"
MANIFEST = ROOT / "data" / "manifest.json"
CATALOG = RAW_DIR / "catalog.csv"

CATALOG_COLUMNS = ["stem", "year", "round", "event", "date", "laps", "drivers", "errors", "warnings"]


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def make_stem(year: int, rnd: int, event_name: str, session: str) -> str:
    return f"{year}_{rnd:02d}_{slugify(event_name)}_{session.lower()}"


def extract_tables(session) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Turn a loaded FastF1 session into the tidy laps/drivers tables the app expects."""
    laps = session.laps.copy()
    tidy = pd.DataFrame(
        {
            "driver": laps["Driver"],
            "lap_number": laps["LapNumber"].astype(int),
            "lap_time": laps["LapTime"].dt.total_seconds(),
            "time_s": laps["Time"].dt.total_seconds(),   # session time at END of lap
            "stint": laps["Stint"],
            "compound": laps["Compound"].astype("string").str.upper(),
            "tyre_life": laps["TyreLife"],
            "fresh_tyre": laps["FreshTyre"],
            "pit_in": laps["PitInTime"].notna(),
            "pit_out": laps["PitOutTime"].notna(),
            "track_status": laps["TrackStatus"].fillna("").astype(str),
            "position": laps["Position"],
        }
    )
    drivers = session.results[["Abbreviation", "FullName", "TeamName"]].rename(
        columns={"Abbreviation": "driver", "FullName": "name", "TeamName": "team"}
    )
    return tidy, drivers


def save_race(stem: str, laps: pd.DataFrame, drivers: pd.DataFrame) -> list[Path]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths = [RAW_DIR / f"{stem}_laps.csv", RAW_DIR / f"{stem}_drivers.csv"]
    for p, df in zip(paths, (laps, drivers)):
        integrity.make_writable(p)           # allow --force to overwrite read-only files
        df.to_csv(p, index=False)
        integrity.make_read_only(p)          # raw data should not be edited by accident
    integrity.record_files(MANIFEST, ROOT, paths)
    return paths


def update_catalog(row: dict) -> None:
    cat = pd.read_csv(CATALOG) if CATALOG.exists() else pd.DataFrame(columns=CATALOG_COLUMNS)
    cat = cat[cat["stem"] != row["stem"]]
    cat = pd.concat([cat, pd.DataFrame([row])], ignore_index=True).sort_values(["year", "round"])
    integrity.make_writable(CATALOG)
    cat.to_csv(CATALOG, index=False)


def run_verify() -> int:
    results = integrity.verify_manifest(MANIFEST, ROOT)
    if not results:
        print("Manifest is empty: nothing to verify yet.")
        return 0
    bad = [r for r in results if r["status"] != "OK"]
    for r in results:
        print(f"{r['status']:9} {r['file']}")
    print(f"\n{len(results) - len(bad)} OK, {len(bad)} problem(s)")
    return 1 if bad else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--session", default="R")
    parser.add_argument("--rounds", type=int, nargs="*", help="only these round numbers")
    parser.add_argument("--max-new", type=int, default=8, help="max new races to download this run")
    parser.add_argument("--force", action="store_true", help="re-download races already saved")
    parser.add_argument("--verify", action="store_true", help="check files against the manifest and exit")
    args = parser.parse_args()

    if args.verify:
        return run_verify()

    # imported here so --verify works without FastF1 installed
    import fastf1
    from fastf1.exceptions import RateLimitExceededError

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(CACHE_DIR))

    schedule = fastf1.get_event_schedule(args.year, include_testing=False)
    today = pd.Timestamp.now().normalize()
    done_events = schedule[schedule["EventDate"] <= today]
    if args.rounds:
        done_events = done_events[done_events["RoundNumber"].isin(args.rounds)]
    print(f"{len(done_events)} completed event(s) in {args.year}")

    new_count = 0
    for _, ev in done_events.iterrows():
        rnd = int(ev["RoundNumber"])
        stem = make_stem(args.year, rnd, ev["EventName"], args.session)
        if (RAW_DIR / f"{stem}_laps.csv").exists() and not args.force:
            print(f"skip    R{rnd:02d} {ev['EventName']} (already saved)")
            continue
        if new_count >= args.max_new:
            print(f"\nReached --max-new {args.max_new}. Run again later for the rest.")
            break

        print(f"loading R{rnd:02d} {ev['EventName']} ...")
        try:
            session = fastf1.get_session(args.year, rnd, args.session)
            session.load(telemetry=False, weather=False, messages=False)
            laps, drivers = extract_tables(session)
        except RateLimitExceededError:
            print("\nFastF1 rate limit reached (500 requests/hour). Progress is saved; run again later.")
            break
        except Exception as exc:  # keep going: one bad race should not stop the season
            print(f"  FAILED: {type(exc).__name__}: {exc}")
            continue

        report = validate.validate_race(laps, drivers)
        summary = validate.summarize(report)
        report.to_csv(REPORT_DIR / f"{stem}_validation.csv", index=False)
        save_race(stem, laps, drivers)
        update_catalog(
            {
                "stem": stem, "year": args.year, "round": rnd, "event": ev["EventName"],
                "date": pd.Timestamp(ev["EventDate"]).date().isoformat(),
                "laps": len(laps), "drivers": laps["driver"].nunique(),
                "errors": summary["errors"], "warnings": summary["warnings"],
            }
        )
        new_count += 1
        flag = "  <-- check data quality tab" if summary["errors"] else ""
        print(f"  saved {len(laps)} laps | {summary['errors']} error(s), {summary['warnings']} warning(s){flag}")

    print("\nDone. Verify any time with: python ingest.py --verify")
    return 0


if __name__ == "__main__":
    sys.exit(main())
