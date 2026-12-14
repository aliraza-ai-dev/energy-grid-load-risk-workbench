from pathlib import Path
from src.grid_metrics import summarize_grid_kpis
from src.grid_prep import (
    audit_and_merge_grid,
    clean_and_engineer_grid,
    load_grid_raw,
    prepare_grid_sources,
)


def test_grid_pipeline_end_to_end(tmp_path: Path):
    paths = prepare_grid_sources(tmp_path, seed=707)
    subs_raw, tel_raw, shocks = load_grid_raw(paths)
    merged, audit = audit_and_merge_grid(subs_raw, tel_raw)
    clean_df, audit = clean_and_engineer_grid(merged, shocks, audit)

    assert len(clean_df) > 0
    assert audit["remaining_nans"] == 0
    assert (clean_df["load_mw"] >= 0).all()
    assert (clean_df["rated_capacity_mw"] > 0).all()

    kpis = summarize_grid_kpis(clean_df, shocks, "Normal Grid")
    assert kpis["unique_substations"] == 60