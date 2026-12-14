import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def plot_load_vs_renewable_trend(trend_df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot total grid load vs. renewable generation over time."""
    labels = trend_df["interval_ts"].dt.strftime("%m-%d")
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ax.plot(labels, trend_df["total_load_mw"], marker="o", markersize=3.5, linewidth=2, color="#1D4ED8", label="Total Load (MW)")
    ax.plot(labels, trend_df["total_renewable_mw"], marker="s", markersize=3.5, linewidth=2, color="#16A34A", label="Renewable MW")
    ax.set_title("Total Load vs. Renewable Generation")
    ax.set_xlabel("Date")
    ax.set_ylabel("Megawatts (MW)")
    ax.tick_params(axis="x", rotation=35)
    ax.legend(fontsize=8)
    plt.tight_layout()
    return fig, ax


def plot_zone_scenario_deficits(zone_df: pd.DataFrame, shocks: list[dict]) -> tuple[plt.Figure, plt.Axes]:
    """Compare deficit MW across zones under grid stress scenarios."""
    cols = ["deficit_mw_" + sc["scenario_name"].lower().replace(" ", "_").replace("+", "and") for sc in shocks]
    avail = [c for c in cols if c in zone_df.columns]
    melted = zone_df.melt(id_vars="zone", value_vars=avail, var_name="scenario", value_name="deficit_mw")

    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    sns.barplot(data=melted, x="zone", y="deficit_mw", hue="scenario", palette="Set2", ax=ax)
    ax.set_title("Projected Deficit (MW) by Zone & Scenario")
    ax.set_xlabel("Grid Zone")
    ax.set_ylabel("Deficit MW")
    ax.tick_params(axis="x", rotation=20)
    plt.tight_layout()
    return fig, ax


def plot_capacity_util_by_zone(df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Show capacity utilization distribution across grid zones."""
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    sns.boxplot(data=df, x="zone", y="capacity_util_pct", hue="zone", palette="pastel", legend=False, ax=ax)
    ax.axhline(90.0, color="#DC2626", linestyle="--", linewidth=1.3, label="Overload (90%)")
    ax.set_title("Capacity Utilization (%) by Zone")
    ax.set_xlabel("Grid Zone")
    ax.set_ylabel("Capacity Utilization (%)")
    ax.tick_params(axis="x", rotation=20)
    ax.legend(fontsize=8)
    plt.tight_layout()
    return fig, ax


def plot_health_vs_reserve(df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot transformer health index against reserve margin colored by overload flag."""
    sample = df.sample(min(len(df), 450), random_state=707)
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    sns.scatterplot(
        data=sample,
        x="transformer_health_idx",
        y="reserve_margin_mw",
        hue="overload_flag",
        alpha=0.72,
        palette="coolwarm",
        ax=ax,
    )
    ax.axhline(0.0, color="#374151", linestyle=":", linewidth=1.2)
    ax.set_title("Health Index vs. Reserve Margin")
    ax.set_xlabel("Transformer Health Index")
    ax.set_ylabel("Reserve Margin (MW)")
    plt.tight_layout()
    return fig, ax


def plot_zone_region_heatmap(df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot heatmap of average net load (MW) across grid zones and regions."""
    piv = pd.pivot_table(df, values="net_load_mw", index="zone", columns="region", aggfunc="mean")
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    sns.heatmap(piv, annot=True, fmt=".0f", cmap="YlGnBu", linewidths=0.4, ax=ax)
    ax.set_title("Avg Net Load (MW): Zone vs. Region")
    ax.set_xlabel("Region")
    ax.set_ylabel("Zone")
    plt.tight_layout()
    return fig, ax


def plot_renewable_share_by_zone(zone_df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot average renewable generation share (%) by zone."""
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    sns.barplot(data=zone_df, x="zone", y="renewable_share_pct", hue="zone", palette="crest", legend=False, ax=ax)
    ax.set_title("Average Renewable Share (%) by Zone")
    ax.set_xlabel("Grid Zone")
    ax.set_ylabel("Renewable Share (%)")
    ax.tick_params(axis="x", rotation=20)
    plt.tight_layout()
    return fig, ax