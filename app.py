"""F1 race dashboard: lap time comparison, tyre stints, tyre degradation.

Run:
    streamlit run app.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analysis as an
import integrity
import validate

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "raw"
REPORT_DIR = ROOT / "data" / "reports"
MANIFEST = ROOT / "data" / "manifest.json"

COMPOUND_COLOURS = {
    "SOFT": "#E8002D",
    "MEDIUM": "#FFD12E",
    "HARD": "#F0F0F0",
    "INTERMEDIATE": "#39B54A",
    "WET": "#2E86DE",
    "UNKNOWN": "#8A8A8A",
}
DRIVER_COLOURS = ("#1F77B4", "#FF7F0E")  # driver A, driver B

st.set_page_config(page_title="F1 Race Dashboard", page_icon="🏁", layout="wide")


@st.cache_data
def load_data(stem: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    laps = pd.read_csv(DATA_DIR / f"{stem}_laps.csv")
    drivers = pd.read_csv(DATA_DIR / f"{stem}_drivers.csv")
    return laps, drivers


@st.cache_data
def load_catalog() -> pd.DataFrame:
    path = DATA_DIR / "catalog.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def fmt_time(seconds: float) -> str:
    if pd.isna(seconds):
        return "-"
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:06.3f}"


# ---------------------------------------------------------------- data ---
catalog = load_catalog()
if catalog.empty:
    st.title("🏁 F1 Race Dashboard")
    st.error("No data found. Run `python ingest.py` first to download races (see README).")
    st.stop()

catalog = catalog.sort_values(["year", "round"], ascending=[False, True])
race_label = {
    r.stem: f"R{int(r.round):02d} {r.event} ({r.date})" for r in catalog.itertuples()
}
st.sidebar.header("Controls")
stem = st.sidebar.selectbox("Race", list(race_label), format_func=race_label.get)
laps_raw, drivers = load_data(stem)
names = dict(zip(drivers["driver"], drivers["name"]))
teams = dict(zip(drivers["driver"], drivers["team"]))
driver_codes = sorted(laps_raw["driver"].unique())
dns = sorted(set(drivers["driver"]) - set(driver_codes))
if dns:
    st.sidebar.caption("No laps recorded (likely did not start): " + ", ".join(dns))


def label(code: str) -> str:
    return f"{code} - {names.get(code, code)}"

def pick(preferred, avoid=None):
    """First preferred driver who has laps in this race, else the first driver available."""
    for c in preferred:
        if c in driver_codes and c != avoid:
            return c
    return next(c for c in driver_codes if c != avoid)


# ------------------------------------------------------------- sidebar ---
default_a = "NOR" if "NOR" in driver_codes else driver_codes[0]
default_b = "PIA" if "PIA" in driver_codes else driver_codes[1]
driver_a = st.sidebar.selectbox(
    "Driver A", driver_codes, index=driver_codes.index(default_a), format_func=label
)
driver_b = st.sidebar.selectbox(
    "Driver B", driver_codes, index=driver_codes.index(default_b), format_func=label
)
st.sidebar.subheader("Assumptions (adjustable)")
fuel_rate = st.sidebar.slider(
    "Fuel correction (s per lap)", 0.0, 0.08, an.DEFAULT_FUEL_RATE, 0.005,
    help="Cars get lighter and faster as fuel burns. This adds the benefit back "
         "so tyre wear is visible. 0.03 is a rough, commonly used value, "
         "not measured for this race.",
)
outlier_ratio = st.sidebar.slider(
    "Outlier threshold (x driver's best lap)", 1.02, 1.20, an.DEFAULT_OUTLIER_RATIO, 0.01,
    help="Clean laps slower than this multiple of the driver's best are dropped.",
)
min_laps = st.sidebar.slider(
    "Min clean laps per stint", 3, 12, an.DEFAULT_MIN_LAPS,
    help="Stints with fewer clean laps are not fitted (slope would be unreliable).",
)

st.title("🏁 F1 Race Dashboard")
st.caption(f"Historical analysis only  |  Data: FastF1  |  {race_label[stem]}")

if driver_a == driver_b:
    st.warning("Pick two different drivers.")
    st.stop()

df = an.prepare(laps_raw, outlier_ratio, fuel_rate)
sel = (driver_a, driver_b)
colour = dict(zip(sel, DRIVER_COLOURS))

# ------------------------------------------------------------- summary ---
cols = st.columns(2)
for col, d in zip(cols, sel):
    dd = df[(df["driver"] == d) & df["is_clean"]]
    with col:
        st.subheader(label(d))
        st.caption(teams.get(d, ""))
        c1, c2, c3 = st.columns(3)
        c1.metric("Best clean lap", fmt_time(dd["lap_time"].min()))
        c2.metric("Median clean lap", fmt_time(dd["lap_time"].median()))
        c3.metric("Clean laps", len(dd))

tab_laps, tab_stints, tab_deg, tab_season, tab_quality, tab_notes = st.tabs(
    ["Lap times", "Tyre stints", "Tyre degradation", "Season pace", "Data quality", "Assumptions"]
)

# ------------------------------------------------------------ lap times ---
with tab_laps:
    fig = go.Figure()
    for d in sel:
        g = df[(df["driver"] == d) & df["is_clean"]].sort_values("lap_number")
        fig.add_trace(
            go.Scatter(
                x=g["lap_number"], y=g["lap_time"], mode="lines+markers", name=d,
                line=dict(color=colour[d]), marker=dict(size=5),
                hovertemplate="Lap %{x}<br>%{y:.3f}s<extra>" + d + "</extra>",
            )
        )
        for lap in an.pit_laps(df, d):
            fig.add_vline(x=lap, line_dash="dot", line_color=colour[d], opacity=0.6,
                          annotation_text=f"{d} pit", annotation_position="top",
                          annotation_font_size=10)
    fig.update_layout(
        title="Clean lap times (pit, lap 1, non-green and outlier laps removed)",
        xaxis_title="Lap", yaxis_title="Lap time (s)", hovermode="x unified",
        legend=dict(orientation="h", y=1.1), height=450,
    )
    st.plotly_chart(fig, width="stretch")

    gap = an.gap_series(df, driver_a, driver_b)
    figg = go.Figure(
        go.Scatter(x=gap["lap_number"], y=gap["gap_s"], mode="lines",
                   line=dict(color="#555555"),
                   hovertemplate="Lap %{x}<br>%{y:+.2f}s<extra></extra>")
    )
    figg.add_hline(y=0, line_color="#999999")
    figg.update_layout(
        title=f"Gap: {driver_a} to {driver_b} at end of each lap "
              f"(positive = {driver_a} behind {driver_b})",
        xaxis_title="Lap", yaxis_title="Gap (s)", height=330,
    )
    st.plotly_chart(figg, width="stretch")
    st.caption("The gap uses session time, so it includes pit stops and is only "
               "meaningful while both cars are on the same lap.")

# ---------------------------------------------------------------- stints ---
with tab_stints:
    show_all = st.checkbox("Show all drivers", value=False)
    stints = an.stint_table(df)
    shown = stints if show_all else stints[stints["driver"].isin(sel)]
    order = list(dict.fromkeys(
        df.sort_values("lap_number").groupby("driver")["position"].last()
        .sort_values(ascending=False).index
    )) if show_all else list(sel)[::-1]

    figs = go.Figure()
    for compound, g in shown.groupby("compound"):
        figs.add_trace(
            go.Bar(
                y=g["driver"], x=g["laps"], base=g["start_lap"] - 1, orientation="h",
                name=compound, marker=dict(color=COMPOUND_COLOURS.get(compound, "#8A8A8A"),
                                           line=dict(color="#333333", width=1)),
                customdata=g[["stint", "start_lap", "end_lap", "tyre_age_at_start"]],
                hovertemplate=("Stint %{customdata[0]}<br>Laps %{customdata[1]}-%{customdata[2]}"
                               "<br>Tyre age at start: %{customdata[3]}<extra>" + compound + "</extra>"),
            )
        )
    figs.update_layout(
        barmode="overlay", title="Tyre stints by compound",
        xaxis_title="Lap", yaxis=dict(categoryorder="array", categoryarray=order),
        height=max(260, 70 * len(order)), legend=dict(orientation="h", y=1.15),
    )
    st.plotly_chart(figs, width="stretch")
    st.dataframe(
        shown.sort_values(["driver", "stint"]).rename(columns={
            "driver": "Driver", "stint": "Stint", "compound": "Compound",
            "start_lap": "Start lap", "end_lap": "End lap", "laps": "Laps",
            "tyre_age_at_start": "Tyre age at start", "fresh_at_start": "Fresh set"}),
        hide_index=True, width="stretch",
    )

# ----------------------------------------------------------- degradation ---
with tab_deg:
    deg = an.degradation_table(df, min_laps)
    deg_sel = deg[deg["driver"].isin(sel)]
    if deg_sel.empty:
        st.info("No stint has enough clean laps for a fit. Lower 'Min clean laps per stint' "
                "or raise the outlier threshold in the sidebar.")
    else:
        figd = go.Figure()
        clean = df[df["is_clean"] & df["driver"].isin(sel)]
        for _, r in deg_sel.iterrows():
            g = clean[(clean["driver"] == r["driver"]) & (clean["stint"] == r["stint"])]
            c = colour[r["driver"]]
            name = f"{r['driver']} stint {r['stint']} ({r['compound']})"
            figd.add_trace(go.Scatter(
                x=g["tyre_life"], y=g["lap_time_corrected"], mode="markers", name=name,
                marker=dict(color=c, symbol="circle" if r["driver"] == driver_a else "diamond",
                            size=7, opacity=0.8, line=dict(color=COMPOUND_COLOURS.get(r["compound"], "#888"), width=2)),
                legendgroup=name,
            ))
            xs = [g["tyre_life"].min(), g["tyre_life"].max()]
            figd.add_trace(go.Scatter(
                x=xs, y=[r["slope_corrected"] * x + r["intercept"] for x in xs],
                mode="lines", line=dict(color=c, dash="dash"), showlegend=False,
                legendgroup=name, hoverinfo="skip",
            ))
        figd.update_layout(
            title=f"Fuel-corrected lap time vs tyre age (correction {fuel_rate:.3f} s/lap)",
            xaxis_title="Tyre age (laps)", yaxis_title="Corrected lap time (s)", height=480,
            legend=dict(orientation="h", y=-0.2),
        )
        st.plotly_chart(figd, width="stretch")

        table = deg_sel.assign(
            slope_corrected=deg_sel["slope_corrected"].round(3),
            slope_raw=deg_sel["slope_raw"].round(3),
            r_squared=deg_sel["r_squared"].round(2),
        )[["driver", "stint", "compound", "clean_laps", "slope_corrected", "slope_raw", "r_squared"]]
        st.dataframe(
            table.rename(columns={
                "driver": "Driver", "stint": "Stint", "compound": "Compound",
                "clean_laps": "Clean laps", "slope_corrected": "Degradation (s/lap, fuel-corrected)",
                "slope_raw": "Slope (s/lap, uncorrected)", "r_squared": "R²"}),
            hide_index=True, width="stretch",
        )
        st.caption("Positive slope = lap times getting slower as the tyre ages. "
                   "A low R² means the straight-line fit is weak (traffic, track evolution, etc.), "
                   "so treat that slope with caution.")

# ----------------------------------------------------------- season pace ---
with tab_season:
    st.write("Team race pace per race: median fuel-corrected clean lap of each team's drivers, "
             "shown as % slower than the fastest team that race.")
    races = []
    for s_ in catalog.sort_values(["year", "round"]).itertuples():
        l_, d_ = load_data(s_.stem)
        races.append((f"R{int(s_.round):02d} {s_.event}", l_, d_))
    sp = an.season_pace(races, outlier_ratio, fuel_rate)
    if sp.empty:
        st.info("Not enough clean laps to build the season view.")
    else:
        pivot = sp.pivot(index="team", columns="race", values="gap_pct")
        pivot = pivot[[r[0] for r in races if r[0] in pivot.columns]]
        pivot = pivot.loc[pivot.mean(axis=1).sort_values().index]
        figp = go.Figure(go.Heatmap(
            z=pivot.values, x=pivot.columns, y=pivot.index, colorscale="RdYlGn_r",
            colorbar=dict(title="% slower"), hovertemplate="%{y}<br>%{x}<br>%{z:.2f}% slower<extra></extra>",
            zmin=0, zmax=min(5, float(sp["gap_pct"].max())),
        ))
        figp.update_layout(height=max(320, 40 * len(pivot)), yaxis=dict(autorange="reversed"),
                           xaxis=dict(tickangle=-45), title=f"Race pace gap to fastest team ({len(races)} races)")
        st.plotly_chart(figp, width="stretch")
        st.caption("Strategy, tyre choice, traffic and safety cars still leak into this number. "
                   "Read it as a first-order picture, not a measurement of car performance.")

# -------------------------------------------------------- data quality ---
with tab_quality:
    st.subheader("Integrity check (SHA-256)")
    files = [DATA_DIR / f"{stem}_laps.csv", DATA_DIR / f"{stem}_drivers.csv"]
    checks = integrity.verify_manifest(MANIFEST, ROOT, only=files)
    if all(c["status"] == "OK" for c in checks):
        st.success("Both data files match the hashes recorded when they were downloaded.")
    else:
        st.error("Integrity problem: a file changed, is missing, or was never recorded. "
                 "Re-download it or investigate before trusting the charts.")
    st.dataframe(pd.DataFrame(checks), hide_index=True, width="stretch")

    st.subheader("Validation report")
    report = validate.validate_race(laps_raw, drivers)
    summ = validate.summarize(report)
    c1, c2 = st.columns(2)
    c1.metric("Errors", summ["errors"])
    c2.metric("Warnings", summ["warnings"])
    if report.empty:
        st.success("All validation rules passed.")
    else:
        st.dataframe(report, hide_index=True, width="stretch")
    st.caption("ERROR = structurally wrong data. WARNING = unusual but may be genuine "
               "(for example a red-flag lap). Rules live in validate.py.")

# ------------------------------------------------------------ assumptions ---
with tab_notes:
    st.markdown(f"""
**Scope.** Historical analysis of one race from FastF1 data. No prediction or simulation.

**Clean laps.** A lap is used only if it has a valid time, is not lap 1, is not a pit-in or
pit-out lap, has track status "clear" only (no yellow, SC, VSC or red flag), and is within
**{outlier_ratio:.2f}x** of that driver's best such lap.

**Lap time chart.** Shows clean laps only. Dotted vertical lines mark pit-in laps. Traffic is not modelled,
so a slower lap can mean running behind another car, not lower pace.

**Gap chart.** Difference in session time at the end of each lap. Includes pit stops and is only
meaningful while both drivers are on the same lap.

**Stints.** A stint is the run between two pit stops (FastF1 `Stint`). Tyre age at start comes from `TyreLife`.

**Degradation.** Straight-line fit of lap time against tyre age for each stint with at least
**{min_laps}** clean laps. Linear wear is a simplification.

**Fuel correction.** Adds **{fuel_rate:.3f} s per lap of race distance** to every lap, putting all laps
on the same fuel load. This is a rough assumption, not measured for this race.

**Not modelled.** Track temperature, track evolution, engine modes, driver tyre management,
DRS/slipstream and traffic. The slope reflects all of these together, not tyre wear alone.
""")
