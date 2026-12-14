from pathlib import Path
import json
import sqlite3
import numpy as np
import pandas as pd


def prepare_grid_sources(data_dir: Path, seed: int = 707) -> dict[str, Path]:
    """Generate multi-source energy grid files (CSV master, SQLite telemetry, JSON stress shocks)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    csv_path = data_dir / "substations_master.csv"
    db_path = data_dir / "hourly_grid_telemetry.db"
    json_path = data_dir / "grid_stress_scenarios.json"

    n_subs = 60
    zones = ["Urban Core", "Industrial Belt", "Suburban Metro", "Renewable Corridor"]
    zone_caps = {
        "Urban Core": 220.0,
        "Industrial Belt": 300.0,
        "Suburban Metro": 160.0,
        "Renewable Corridor": 190.0,
    }

    chosen_zones = rng.choice(zones, size=n_subs, p=[0.28, 0.27, 0.25, 0.20])
    rated_cap = np.array([round(zone_caps[z] * float(rng.uniform(0.85, 1.20)), 1) for z in chosen_zones])
    base_reserve = np.round(rated_cap * rng.uniform(0.10, 0.20, size=n_subs), 1)

    subs = pd.DataFrame({
        "substation_id": [f"SUB-{i:03d}" for i in range(1, n_subs + 1)],
        "zone": chosen_zones,
        "region": rng.choice(["North Grid", "Central Grid", "South Grid", "Coastal Grid"], size=n_subs),
        "rated_capacity_mw": rated_cap,
        "base_reserve_mw": base_reserve,
        "transformer_health_idx": np.round(rng.normal(loc=0.78, scale=0.14, size=n_subs), 3),
    })

    subs.loc[rng.choice(n_subs, size=6, replace=False), "transformer_health_idx"] = np.nan
    subs.loc[rng.choice(n_subs, size=3, replace=False), "rated_capacity_mw"] = -50.0
    subs = pd.concat([subs, subs.iloc[[0, 9, 25]]], ignore_index=True)
    subs.to_csv(csv_path, index=False)

    timestamps = pd.date_range("2026-10-01 00:00:00", periods=24, freq="D")
    rows = []
    for _, srow in subs.drop_duplicates("substation_id").iterrows():
        cap = max(50.0, float(abs(srow["rated_capacity_mw"])))
        ren_bias = 0.42 if srow["zone"] == "Renewable Corridor" else 0.18
        for _, ts in enumerate(timestamps):
            raw_load = float(rng.normal(cap * 0.72, cap * 0.14))
            if rng.random() < 0.02:
                load = -15.0
            elif rng.random() < 0.03:
                load = np.nan
            else:
                load = round(max(10.0, raw_load), 1)

            if pd.notna(load):
                ren_scale = max(0.5, abs(float(load)) * 0.10)
                ren = round(max(0.0, float(rng.normal(max(0.0, float(load)) * ren_bias, ren_scale))), 1)
            else:
                ren = np.nan

            volt = round(float(rng.normal(132.0, 3.2)), 2)
            freq = round(float(rng.normal(50.0, 0.08)), 3)
            overload = int((pd.notna(load) and float(load) > cap * 0.90))
            rows.append((srow["substation_id"], ts.strftime("%Y-%m-%d %H:%M:%S"), load, ren, volt, freq, overload))

    tel_df = pd.DataFrame(
        rows,
        columns=["substation_id", "interval_ts", "load_mw", "renewable_mw", "voltage_kv", "frequency_hz", "overload_flag"],
    )
    tel_df = pd.concat([tel_df, tel_df.iloc[[1, 18, 55]]], ignore_index=True)

    with sqlite3.connect(db_path) as conn:
        tel_df.to_sql("hourly_grid_telemetry", conn, if_exists="replace", index=False)

    scenarios = [
        {"scenario_name": "Normal Grid", "load_mult": 1.00, "renewable_mult": 1.00, "reserve_add_mw": 0.0},
        {"scenario_name": "Heatwave Peak", "load_mult": 1.25, "renewable_mult": 0.85, "reserve_add_mw": 10.0},
        {"scenario_name": "Renewable Drop + Line Trip", "load_mult": 1.35, "renewable_mult": 0.45, "reserve_add_mw": 20.0},
    ]
    json_path.write_text(json.dumps(scenarios, indent=2), encoding="utf-8")

    return {"csv": csv_path, "db": db_path, "json": json_path}


def load_grid_raw(paths: dict[str, Path]) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Load substation master CSV, SQLite telemetry, and JSON stress scenarios."""
    subs_raw = pd.read_csv(paths["csv"])
    with sqlite3.connect(paths["db"]) as conn:
        tel_raw = pd.read_sql("SELECT * FROM hourly_grid_telemetry", conn)
    scenarios = json.loads(paths["json"].read_text(encoding="utf-8"))
    return subs_raw, tel_raw, scenarios


def audit_and_merge_grid(subs_raw: pd.DataFrame, tel_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Audit raw issues across sources and merge telemetry with substation master attributes."""
    audit = {
        "subs_raw_rows": int(len(subs_raw)),
        "telemetry_raw_rows": int(len(tel_raw)),
        "subs_duplicates": int(subs_raw.duplicated().sum()),
        "telemetry_duplicates": int(tel_raw.duplicated().sum()),
        "invalid_rated_capacity": int((subs_raw["rated_capacity_mw"] <= 0).sum()),
        "missing_health_idx": int(subs_raw["transformer_health_idx"].isna().sum()),
        "negative_load_mw": int((tel_raw["load_mw"] < 0).sum()),
        "missing_load_mw": int(tel_raw["load_mw"].isna().sum()),
    }

    subs_clean = subs_raw.drop_duplicates(subset=["substation_id"], keep="first").copy()
    tel_clean = tel_raw.drop_duplicates().copy()

    merged = pd.merge(tel_clean, subs_clean, on="substation_id", how="left")
    audit["merged_rows"] = int(len(merged))
    return merged, audit


def clean_and_engineer_grid(
    merged_df: pd.DataFrame,
    scenarios: list[dict],
    audit: dict,
) -> tuple[pd.DataFrame, dict]:
    """Sanitize invalid/missing fields and engineer net load, reserve margin, rolling & stress metrics."""
    df = (
        merged_df.assign(
            interval_ts=lambda d: pd.to_datetime(d["interval_ts"]),
            rated_capacity_mw=lambda d: d["rated_capacity_mw"].where(d["rated_capacity_mw"] > 0, np.nan),
            load_mw=lambda d: d["load_mw"].where(d["load_mw"] >= 0, np.nan),
            renewable_mw=lambda d: d["renewable_mw"].where(d["renewable_mw"] >= 0, np.nan),
            transformer_health_idx=lambda d: d["transformer_health_idx"].clip(0.0, 1.0),
        )
        .sort_values(["substation_id", "interval_ts"])
        .reset_index(drop=True)
    )

    df["rated_capacity_mw"] = (
        df["rated_capacity_mw"]
        .fillna(df.groupby("zone")["rated_capacity_mw"].transform("median"))
        .fillna(180.0)
        .round(1)
    )
    df["transformer_health_idx"] = (
        df["transformer_health_idx"]
        .fillna(df.groupby("zone")["transformer_health_idx"].transform("median"))
        .fillna(0.75)
        .round(3)
    )
    df["load_mw"] = (
        df["load_mw"]
        .fillna(df.groupby("substation_id")["load_mw"].transform("median"))
        .fillna(df["rated_capacity_mw"] * 0.7)
        .round(1)
    )
    df["renewable_mw"] = (
        df["renewable_mw"]
        .fillna(df.groupby("substation_id")["renewable_mw"].transform("median"))
        .fillna(0.0)
        .round(1)
    )

    g = df.groupby("substation_id")
    df["load_6p_avg"] = g["load_mw"].transform(lambda s: s.rolling(6, min_periods=1).mean()).round(2)
    df["load_6p_std"] = g["load_mw"].transform(lambda s: s.rolling(6, min_periods=1).std().fillna(0.0)).round(2)

    df = df.assign(
        net_load_mw=lambda d: (d["load_mw"] - d["renewable_mw"]).clip(lower=0.0).round(2),
        renewable_share_pct=lambda d: np.where(
            d["load_mw"] > 0,
            (d["renewable_mw"] / d["load_mw"] * 100.0).clip(0.0, 100.0),
            0.0,
        ).round(1),
        capacity_util_pct=lambda d: np.where(
            d["rated_capacity_mw"] > 0,
            (d["load_mw"] / d["rated_capacity_mw"] * 100.0),
            0.0,
        ).round(1),
        reserve_margin_mw=lambda d: (d["rated_capacity_mw"] - d["net_load_mw"] - d["base_reserve_mw"]).round(2),
    )

    net_mean = df["net_load_mw"].mean()
    net_std = df["net_load_mw"].std() if df["net_load_mw"].std() > 0 else 1.0
    df["z_net_load"] = ((df["net_load_mw"] - net_mean) / net_std).round(2)
    df["overload_flag"] = (df["capacity_util_pct"] >= 90.0).astype(int)

    for sc in scenarios:
        col_name = "deficit_mw_" + sc["scenario_name"].lower().replace(" ", "_").replace("+", "and")
        stressed_net = np.maximum(0.0, df["load_mw"] * sc["load_mult"] - df["renewable_mw"] * sc["renewable_mult"])
        available_cap = np.maximum(0.0, df["rated_capacity_mw"] - df["base_reserve_mw"] - sc["reserve_add_mw"])
        df[col_name] = np.maximum(0.0, stressed_net - available_cap).round(2)

    audit["clean_rows"] = int(len(df))
    audit["remaining_nans"] = int(df.isna().sum().sum())
    return df, audit