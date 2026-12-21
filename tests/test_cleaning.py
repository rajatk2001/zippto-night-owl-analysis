"""Tests for the cleaning pipeline. Run with: pytest -q."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
import pytest

from src import clean, config, metrics  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def ensure_pipeline_ran():
    """Make sure data/clean and data/outputs are populated before any test runs."""
    if not (config.OUTPUTS / "answers.json").exists():
        clean.clean_orders(verbose=False)
        metrics.run_all()


def test_cleaning_audit_counts_make_sense():
    with open(config.OUTPUTS / "cleaning_audit.json") as fh:
        a = json.load(fh)
    # Every raw row either stays (delivered/refunded/cancelled), is removed
    # as a test/duplicate, or sits in the unknown-city bucket.
    assert a["raw_rows"] == (
        a["delivered_rows"]
        + a["refund_rows"]
        + a["cancelled_rows"]
        + a["test_order_rows_removed"]
        + a["perfect_duplicate_rows_removed"]
        + a["order_id_duplicate_rows_removed"]
    )
    assert a["utc_rows"] + a["ist_rows"] == a["raw_rows"]
    assert a["unknown_city_rows"] == 0


def test_city_normalisation_covers_all_known_variants():
    delivered = pd.read_parquet(config.CLEAN / "orders_delivered.parquet")
    valid = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert set(delivered["city"].unique()).issubset(valid)


def test_night_flag_matches_hour():
    delivered = pd.read_parquet(config.CLEAN / "orders_delivered.parquet")
    delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"], utc=True) \
                                    .dt.tz_convert("Asia/Kolkata")
    delivered["hour_ist_check"] = delivered["created_at_ist"].dt.hour
    assert (delivered["is_night"] == delivered["hour_ist_check"].between(0, 3)).all()
    assert delivered["hour_ist"].eq(delivered["hour_ist_check"]).all()


def test_no_duplicate_order_ids_after_cleaning():
    delivered = pd.read_parquet(config.CLEAN / "orders_delivered.parquet")
    refunds = pd.read_parquet(config.CLEAN / "orders_refunds.parquet")
    assert delivered["order_id"].is_unique
    assert refunds["order_id"].is_unique


def test_answers_are_present_and_well_formed():
    with open(config.OUTPUTS / "answers.json") as fh:
        a = json.load(fh)
    keys = {
        "Q1_delivered_orders_all_16_weeks",
        "Q2_net_gmv_by_city_since_launch",
        "Q3_night_share_pct_since_launch",
        "Q4_aov_since_launch",
        "Q5_on_time_pct_since_launch",
        "Q6_contribution_margin_per_order_since_launch",
        "Q7_city_most_negative_margin_per_night_order",
        "Q8_night_repeat_rate_pct",
        "Q9_refund_rate_pct_since_launch",
        "Q10_duplicate_rows_removed",
        "Q11_raw_utc_rows",
        "Q12_experiment_night_orders_per_assigned_user",
    }
    assert keys.issubset(a.keys())


def test_q6_night_margin_matches_manual_computation():
    """Spot-check: the night margin is the simple average of the enriched frame."""
    enriched = pd.read_parquet(config.CLEAN / "orders_enriched.parquet")
    manual = enriched.loc[enriched["is_night"], "total_margin"].mean()
    with open(config.OUTPUTS / "answers.json") as fh:
        a = json.load(fh)
    assert round(manual, 2) == a["Q6_contribution_margin_per_order_since_launch"]["night"]


def test_q11_utc_rows_matches_raw_source_system():
    raw_path = config.RAW / "orders.csv"
    if not raw_path.exists():
        pytest.skip("Raw source CSV is intentionally not committed; rerun with the original dataset to verify Q11.")
    raw = pd.read_csv(raw_path)
    utc_from_raw = int((raw["source_system"] == "legacy_pos").sum())
    with open(config.OUTPUTS / "answers.json") as fh:
        a = json.load(fh)
    assert utc_from_raw == a["Q11_raw_utc_rows"]
