![tests](https://github.com/Akankshakancharidas/f1-Race-Analytics/actions/workflows/tests.yml/badge.svg)
# F1 Race Analytics: validated data pipeline + dashboard

An end-to-end, historical analysis project on 2026 Formula 1 race data:

- **Ingestion** (`ingest.py`): resumable multi-race download through FastF1, with rate-limit handling
- **Validation** (`validate.py`): schema, key, range, sequence and reconciliation checks on every race
- **Integrity** (`integrity.py`): SHA-256 manifest, raw files made read-only, verified before use
- **Analysis** (`analysis.py`): clean laps, tyre stints, fuel-corrected tyre degradation, team pace
- **Dashboard** (`app.py`, Streamlit + Plotly): lap time comparison for two drivers, tyre stints,
  tyre degradation, season pace heatmap, data-quality tab
- **Tests** (`tests/`, pytest, GitHub Actions): 20 tests, including tamper detection

Historical analysis only. No prediction or simulation.

## Setup (Windows, PowerShell)

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python -m fastf1 auth f1tv --authenticate     # one-time sign-in with your F1 TV account
python ingest.py                              # downloads completed 2026 races (resumable)
python ingest.py --verify                     # check files against the SHA-256 manifest
python -m pytest -q                           # run tests
streamlit run app.py
```

**Credentials.** FastF1 needs an F1 TV Access (or higher) account since F1 added authentication
in October 2026. FastF1 stores only a login token (about 4 days), never your password.
You can also provide `F1_USERNAME` / `F1_PASSWORD` as environment variables. Never put credentials
in code or commit them (`.env` is git-ignored).

**Rate limit.** FastF1 allows 500 requests per hour. `ingest.py` stops cleanly if it is hit; just
run it again later. Use `--max-new 6` to download in smaller batches.

**Run ingestion on your own PC**, not a cloud server (F1 blocks cloud IPs). The deployed app
only reads the committed CSVs.

## Method and assumptions

- **Clean lap**: valid time, not lap 1, not a pit-in or pit-out lap, track status "clear" only
  (no yellow, SC, VSC, red), within 107% of the driver's best such lap (adjustable).
- **Fuel correction**: adds 0.03 s per lap of race distance so all laps share one fuel load.
  A rough assumption, not measured (adjustable).
- **Degradation**: straight-line fit of corrected lap time vs tyre age per stint, stints with
  at least 5 clean laps only. Linear wear is a simplification.
- **Gap**: difference in session time at the end of each lap; includes pit stops.
- **Season pace**: per race, each team's median corrected clean lap, as % slower than the fastest team.
  Strategy, tyres, traffic and safety cars still leak in.
- **Not modelled**: track temperature, track evolution, engine modes, tyre management, DRS, traffic.

## Data validation rules (`validate.py`)

ERROR: missing columns, duplicate (driver, lap) rows, lap number below 1, non-positive lap time,
session time going backwards, stint number decreasing, laps for drivers missing from the drivers table.
WARNING: lap time outside 50-250 s, missing lap times, gaps in lap numbers, lap time disagreeing with
the session-time step by more than 0.5 s, tyre age not rising by 1 per lap, pit-in without a following
pit-out, unknown or missing compound.

## Integrity: what it does and does not protect

Each raw file's SHA-256 is recorded in `data/manifest.json` at download time, files are set read-only,
and the app re-checks the hashes for the selected race. This catches accidental corruption and silent
edits to the data. It does **not** stop someone who edits both a file and the manifest, so commit the
manifest to Git and review its diffs.

## Project layout

```
ingest.py  validate.py  integrity.py  analysis.py  app.py
tests/  .github/workflows/tests.yml
data/raw (read-only CSVs + catalog.csv)  data/reports  data/manifest.json  data/cache (not committed)
```

## Deploying

Commit `data/raw`, `data/reports` and `data/manifest.json` (small) and deploy `app.py` on
Streamlit Community Cloud. Do not commit `.venv/`, `.env` or `data/cache/`.
