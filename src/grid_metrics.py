import pandas as pd


def _sc_col(scenario_name: str) -> str:
    return "deficit_mw_" + scenario_name.lower().replace(" ", "_").replace("+", "and")


def summarize_grid_kpis(df: pd.DataFrame, shocks: list[dict], active_scenario: str) -> dict:
    """Compute grid load, renewable share, overload rate, reserve margin, and scenario deficit KPIs."""
    col = _sc_col(active_scenario)
    total_deficit = float(df[col].sum()) if col in df.columns else 0.0

    return {
        "rows": int(len(df)),
        "unique_substations": int(df["substation_id"].nunique()),
        "avg_net_load_mw": round(float(df["net_load_mw"].mean()), 1),
        "renewable_share_pct": round(float(df["renewable_share_pct"].mean()), 1),
        "overload_rate_pct": round(float(df["overload_flag"].mean() * 100.0), 2),
        "median_reserve_mw": round(float(df["reserve_margin_mw"].median()), 1),
        "active_deficit_mw": round(total_deficit, 1),
    }


def build_zone_summary(df: pd.DataFrame, shocks: list[dict]) -> pd.DataFrame:
    """Summarize load, renewable share, health index, overload rate, and scenario deficit by zone."""
    summary = (
        df.groupby("zone", as_index=False)
        .agg(
            substations=("substation_id", "nunique"),
            avg_load_mw=("load_mw", "mean"),
            avg_renewable_mw=("renewable_mw", "mean"),
            renewable_share_pct=("renewable_share_pct", "mean"),
            avg_health_idx=("transformer_health_idx", "mean"),
            overload_rate=("overload_flag", "mean"),
        )
        .sort_values("avg_load_mw", ascending=False)
        .reset_index(drop=True)
    )

    for sc in shocks:
        col = _sc_col(sc["scenario_name"])
        if col in df.columns:
            sc_df = df.groupby("zone", as_index=False)[col].sum()
            summary = summary.merge(sc_df, on="zone", how="left")

    return summary.round({
        "avg_load_mw": 1,
        "avg_renewable_mw": 1,
        "renewable_share_pct": 1,
        "avg_health_idx": 3,
        "overload_rate": 4,
    })


def build_interval_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Build interval trend of total load, renewable generation, net load, and overload share."""
    return (
        df.groupby("interval_ts", as_index=False)
        .agg(
            total_load_mw=("load_mw", "sum"),
            total_renewable_mw=("renewable_mw", "sum"),
            total_net_load_mw=("net_load_mw", "sum"),
            overload_share=("overload_flag", "mean"),
        )
        .sort_values("interval_ts")
        .reset_index(drop=True)
        .round({"total_load_mw": 1, "total_renewable_mw": 1, "total_net_load_mw": 1, "overload_share": 4})
    )


def build_substation_watchlist(df: pd.DataFrame, min_health: float = 0.0) -> pd.DataFrame:
    """Rank substations by overload frequency, low transformer health, and net load Z-score."""
    w = (
        df.groupby(["substation_id", "zone", "region"], as_index=False)
        .agg(
            health_idx=("transformer_health_idx", "mean"),
            avg_net_load_mw=("net_load_mw", "mean"),
            z_net_load=("z_net_load", "mean"),
            median_reserve_mw=("reserve_margin_mw", "median"),
            overload_events=("overload_flag", "sum"),
        )
    )
    if min_health > 0:
        w = w[w["health_idx"] >= min_health]
    return (
        w.sort_values(["overload_events", "z_net_load"], ascending=[False, False])
        .reset_index(drop=True)
        .round({"health_idx": 3, "avg_net_load_mw": 1, "z_net_load": 2, "median_reserve_mw": 1})
    )