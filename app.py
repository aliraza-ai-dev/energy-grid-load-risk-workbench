from pathlib import Path
import seaborn as sns
import streamlit as st
from src.grid_charts import (
    plot_capacity_util_by_zone,
    plot_health_vs_reserve,
    plot_load_vs_renewable_trend,
    plot_renewable_share_by_zone,
    plot_zone_region_heatmap,
    plot_zone_scenario_deficits,
)
from src.grid_metrics import (
    build_interval_trend,
    build_substation_watchlist,
    build_zone_summary,
    summarize_grid_kpis,
)
from src.grid_prep import (
    audit_and_merge_grid,
    clean_and_engineer_grid,
    load_grid_raw,
    prepare_grid_sources,
)

st.set_page_config(page_title="Energy Grid & Load Balancing Risk Workbench", layout="wide")
sns.set_theme(style="whitegrid")


@st.cache_data
def get_grid_data():
    base_dir = Path(__file__).resolve().parent
    paths = prepare_grid_sources(base_dir / "data", seed=707)
    subs_raw, tel_raw, shocks = load_grid_raw(paths)
    merged, audit = audit_and_merge_grid(subs_raw, tel_raw)
    clean_df, audit = clean_and_engineer_grid(merged, shocks, audit)
    return clean_df, shocks, audit


df, shocks, audit = get_grid_data()

st.title("Energy Grid & Renewable Generation / Load Balancing Risk Workbench")
st.caption("Energy & Power Systems Analytics • Multi-Source Data (CSV + SQLite + JSON)")

st.sidebar.header("Grid & Stress Controls")
zones = sorted(df["zone"].unique())
regions = sorted(df["region"].unique())
scenario_names = [sc["scenario_name"] for sc in shocks]

sel_zones = st.sidebar.multiselect("Grid Zone", zones, default=zones)
sel_regions = st.sidebar.multiselect("Grid Region", regions, default=regions)
active_scenario = st.sidebar.selectbox("Stress Scenario", scenario_names, index=0)
min_health = st.sidebar.slider("Watchlist Min Transformer Health", min_value=0.0, max_value=0.95, value=0.0, step=0.05)
only_overloads = st.sidebar.checkbox("Only Overload Intervals (>=90% Cap)", value=False)

sub = df[df["zone"].isin(sel_zones) & df["region"].isin(sel_regions)]
if only_overloads:
    sub = sub[sub["overload_flag"] == 1]

if sub.empty:
    st.warning("No telemetry intervals match the current filter selection.")
    st.stop()

kpis = summarize_grid_kpis(sub, shocks, active_scenario)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Avg Net Load", f"{kpis['avg_net_load_mw']:,.1f} MW")
c2.metric("Renewable Share", f"{kpis['renewable_share_pct']:.1f}%")
c3.metric("Overload Rate", f"{kpis['overload_rate_pct']:.2f}%")
c4.metric("Median Reserve", f"{kpis['median_reserve_mw']:,.1f} MW")
c5.metric(f"Deficit ({active_scenario})", f"{kpis['active_deficit_mw']:,.1f} MW")

tab_ov, tab_vis, tab_tbl, tab_code = st.tabs([
    "Overview",
    "Visual Analytics (6 Charts)",
    "Grid Tables & Audit",
    "Source Code",
])

with tab_ov:
    st.subheader("Problem")
    st.write(
        "Power grids balance fluctuating demand and variable renewable generation across substations and zones while "
        "operating under capacity and reserve limits. Relying on static averages hides overload intervals, low "
        "reserve margins, and deficit exposure during heatwaves or renewable drops."
    )
    st.subheader("Solution")
    st.write(
        "This workbench ingests substation master CSV data, SQLite interval telemetry, and JSON grid stress scenarios, "
        "computes net load, reserve margin, rolling load, and scenario deficits, and offers interactive filtering."
    )
    st.subheader("Process")
    st.markdown(
        "- **1. Multi-Source Load & Audit (`src/grid_prep.py`):** Load substation CSV, SQLite telemetry, and JSON stress scenarios; audit duplicates, invalid capacities, negative loads, and missing values; deduplicate substations before merging.\n"
        "- **2. Clean & Engineer Grid Metrics:** Sanitize invalid values, impute missing fields by group/substation median, and compute net load, renewable share, capacity utilization, reserve margin, rolling load, Z-scores, and scenario deficits.\n"
        "- **3. Visualize, Rank & Inspect:** Explore 6 visual charts, zone stress summaries, zone-region heatmaps, substation watchlists, audit JSON, and source code."
    )

with tab_vis:
    trend_df = build_interval_trend(sub)
    zone_df = build_zone_summary(sub, shocks)

    r1_l, r1_r = st.columns(2)
    with r1_l:
        fig, _ = plot_load_vs_renewable_trend(trend_df)
        st.pyplot(fig)
    with r1_r:
        fig, _ = plot_zone_scenario_deficits(zone_df, shocks)
        st.pyplot(fig)

    r2_l, r2_r = st.columns(2)
    with r2_l:
        fig, _ = plot_capacity_util_by_zone(sub)
        st.pyplot(fig)
    with r2_r:
        fig, _ = plot_health_vs_reserve(sub)
        st.pyplot(fig)

    r3_l, r3_r = st.columns(2)
    with r3_l:
        fig, _ = plot_zone_region_heatmap(sub)
        st.pyplot(fig)
    with r3_r:
        fig, _ = plot_renewable_share_by_zone(zone_df)
        st.pyplot(fig)

with tab_tbl:
    st.subheader("Grid Zone Summary & Stress Deficits")
    st.dataframe(build_zone_summary(sub, shocks), use_container_width=True)

    st.subheader("Substation Risk Watchlist")
    st.dataframe(build_substation_watchlist(sub, min_health=min_health), use_container_width=True)

    st.subheader("Data Quality Audit")
    st.json(audit)

with tab_code:
    selected_mod = st.selectbox(
        "Inspect module",
        ["src/grid_prep.py", "src/grid_metrics.py", "src/grid_charts.py"],
    )
    mod_path = Path(__file__).resolve().parent / selected_mod
    st.code(mod_path.read_text(encoding="utf-8"), language="python")