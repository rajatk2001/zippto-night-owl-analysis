"""
Business metrics and the 12 answers for Zippto Night Owl.

All metrics are computed on the cleaned delivered frame unless noted.
Night is defined as `hour_ist in {0,1,2,3}` (00:00-04:00 IST).
Since-launch means `created_at_ist >= 2026-09-28 00:00 IST`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

from .config import (
    CITY_ORDER,
    CLEAN,
    GROSS_MARGIN_ON_GOODS,
    LAUNCH_DATE,
    NIGHT_STORE_COST_PER_STORE_PER_NIGHT,
    OUTPUTS,
    PACKAGING_COST_PER_ORDER,
    RAW,
)

LAUNCH_TS = pd.Timestamp(LAUNCH_DATE, tz="Asia/Kolkata")


def load_clean() -> Dict[str, pd.DataFrame]:
    delivered = pd.read_parquet(CLEAN / "orders_delivered.parquet")
    refunds = pd.read_parquet(CLEAN / "orders_refunds.parquet")
    rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")
    delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"], utc=True) \
                                    .dt.tz_convert("Asia/Kolkata")
    refunds["created_at_ist"] = pd.to_datetime(refunds["created_at_ist"], utc=True) \
                                  .dt.tz_convert("Asia/Kolkata")
    return dict(
        delivered=delivered,
        refunds=refunds,
        rider_cost=rider_cost,
        stores=stores,
        customers=customers,
        assignment=assignment,
    )


def since_launch(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[df["created_at_ist"] >= LAUNCH_TS].copy()


# ---------------------------------------------------------------------------
# Unit economics
# ---------------------------------------------------------------------------

def attach_per_order_costs(delivered: pd.DataFrame, rider_cost: pd.DataFrame) -> pd.DataFrame:
    """
    Add net revenue, rider cost, packaging cost, and variable contribution
    per order. Fixed night-store cost is attached separately with
    `apply_night_store_fixed_cost`.
    """
    out = delivered.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left")
    out["net_revenue"] = GROSS_MARGIN_ON_GOODS * (out["gmv"] - out["discount"]) + out["delivery_fee"]
    out["packaging_cost"] = PACKAGING_COST_PER_ORDER
    out["variable_margin"] = out["net_revenue"] - out["rider_cost_per_order"] - out["packaging_cost"]
    return out


def apply_night_store_fixed_cost(
    orders_since_launch: pd.DataFrame,
    stores: pd.DataFrame,
) -> pd.DataFrame:
    """
    Add a per-order share of the fixed night-store cost.

    For every night-enabled store, every night (00:00-04:00 IST) since
    launch, there is a fixed cost of INR 2,300. That cost is split equally
    across the night orders that actually landed in that store-night (so a
    store-night with K orders adds 2300/K per order). A store-night with
    zero orders adds nothing to any order but is kept aside as an
    unassigned cost, reported separately.

    Returns a copy of the orders frame with a new `night_store_cost` column
    (zero for day orders) and a `total_margin` that subtracts it.
    Also writes `data/outputs/night_store_fixed_costs.csv`.
    """
    out = orders_since_launch.copy()
    out["night_store_cost"] = 0.0

    night_stores = stores.loc[stores["night_enabled"]]
    night_store_ids = set(night_stores["store_id"])
    all_nights = sorted({d for d in orders_since_launch["date_ist"].unique()})

    # Build the full grid (store x night) since launch.
    grid = pd.MultiIndex.from_product(
        [sorted(night_store_ids), all_nights],
        names=["store_id", "date_ist"],
    ).to_frame(index=False)
    grid["fixed_cost"] = NIGHT_STORE_COST_PER_STORE_PER_NIGHT

    # Count night orders per store-night.
    nights_mask = out["is_night"] & out["store_id"].isin(night_store_ids)
    night_orders = out.loc[nights_mask]
    counts = night_orders.groupby(["store_id", "date_ist"]).size().rename("n_night_orders").reset_index()

    grid = grid.merge(counts, on=["store_id", "date_ist"], how="left")
    grid["n_night_orders"] = grid["n_night_orders"].fillna(0).astype(int)
    grid["per_order_share"] = np.where(
        grid["n_night_orders"] > 0,
        grid["fixed_cost"] / grid["n_night_orders"],
        0.0,
    )
    grid["unassigned_cost"] = np.where(
        grid["n_night_orders"] == 0,
        grid["fixed_cost"],
        0.0,
    )
    grid["city"] = grid["store_id"].map(dict(zip(stores["store_id"], stores["city"])))
    grid.to_csv(OUTPUTS / "night_store_fixed_costs.csv", index=False)

    # Attach the per-order share back onto the night orders.
    share_map = grid.set_index(["store_id", "date_ist"])["per_order_share"]
    keys = list(zip(night_orders["store_id"], night_orders["date_ist"]))
    out.loc[nights_mask, "night_store_cost"] = [share_map.get(k, 0.0) for k in keys]
    out["total_margin"] = out["variable_margin"] - out["night_store_cost"]
    return out, grid


# ---------------------------------------------------------------------------
# 12 question answers
# ---------------------------------------------------------------------------

def answer_questions(d: Dict[str, pd.DataFrame], audit: dict) -> Dict:
    delivered = d["delivered"]
    refunds = d["refunds"]
    stores = d["stores"]
    rider_cost = d["rider_cost"]

    d_launch = since_launch(delivered)
    r_launch = since_launch(refunds)

    enriched = attach_per_order_costs(d_launch, rider_cost)
    enriched, night_store_grid = apply_night_store_fixed_cost(enriched, stores)

    answers = {}

    # Q1: delivered orders after cleaning, all 16 weeks.
    answers["Q1_delivered_orders_all_16_weeks"] = int(len(delivered))

    # Q2: net GMV by city since launch, ranked.
    gmv_by_city = d_launch.groupby("city")["gmv"].sum()
    refund_by_city = r_launch.groupby("city")["gmv"].sum()
    net_gmv = (gmv_by_city.add(refund_by_city, fill_value=0.0)).sort_values(ascending=False)
    answers["Q2_net_gmv_by_city_since_launch"] = {
        city: round(float(val), 2) for city, val in net_gmv.items()
    }

    # Q3: night order share since launch.
    total_launch = len(d_launch)
    night_launch = int(d_launch["is_night"].sum())
    answers["Q3_night_share_pct_since_launch"] = round(100.0 * night_launch / total_launch, 2)

    # Q4: AOV night vs day since launch.
    aov = d_launch.groupby("is_night")["gmv"].mean()
    answers["Q4_aov_since_launch"] = {
        "day": round(float(aov[False]), 2),
        "night": round(float(aov[True]), 2),
    }

    # Q5: on-time % since launch.
    on_time = d_launch["delivered_minutes"] <= d_launch["promised_minutes"]
    ot_night = on_time[d_launch["is_night"]].mean()
    ot_day = on_time[~d_launch["is_night"]].mean()
    answers["Q5_on_time_pct_since_launch"] = {
        "day": round(100.0 * float(ot_day), 2),
        "night": round(100.0 * float(ot_night), 2),
    }

    # Q6: contribution margin per order night vs day since launch.
    margin_night = enriched.loc[enriched["is_night"], "total_margin"].mean()
    margin_day = enriched.loc[~enriched["is_night"], "total_margin"].mean()
    answers["Q6_contribution_margin_per_order_since_launch"] = {
        "day": round(float(margin_day), 2),
        "night": round(float(margin_night), 2),
    }

    # Q7: city with most negative contribution margin per night order.
    city_night_margin = (
        enriched.loc[enriched["is_night"]].groupby("city")["total_margin"].mean().sort_values()
    )
    answers["Q7_city_most_negative_margin_per_night_order"] = {
        "city": city_night_margin.index[0],
        "margin_inr": round(float(city_night_margin.iloc[0]), 2),
        "all_cities": {c: round(float(v), 2) for c, v in city_night_margin.items()},
    }

    # Q8: night repeat rate.
    night_orders = d_launch.loc[d_launch["is_night"]]
    per_customer = night_orders.groupby("customer_id").size()
    denominator = len(per_customer)
    repeaters = int((per_customer >= 2).sum())
    answers["Q8_night_repeat_rate_pct"] = round(100.0 * repeaters / denominator, 2)
    answers["Q8_night_customers"] = int(denominator)
    answers["Q8_night_repeaters"] = repeaters

    # Q9: refund rate (absolute refund GMV / delivered GMV) night vs day since launch.
    # Refund rows carry negative gmv; the refund rate uses absolute values.
    gmv_night = d_launch.loc[d_launch["is_night"], "gmv"].sum()
    gmv_day = d_launch.loc[~d_launch["is_night"], "gmv"].sum()
    ref_night = r_launch.loc[r_launch["is_night"], "gmv"].sum()
    ref_day = r_launch.loc[~r_launch["is_night"], "gmv"].sum()
    answers["Q9_refund_rate_pct_since_launch"] = {
        "day": round(100.0 * abs(ref_day) / gmv_day, 2),
        "night": round(100.0 * abs(ref_night) / gmv_night, 2),
    }

    # Q10: duplicate rows removed.
    answers["Q10_duplicate_rows_removed"] = int(
        audit["perfect_duplicate_rows_removed"] + audit["order_id_duplicate_rows_removed"]
    )

    # Q11: raw rows stamped in UTC.
    answers["Q11_raw_utc_rows"] = int(audit["utc_rows"])

    # Q12: experiment summary (details in experiment.py; headline only here).
    assign = d["assignment"]
    ids_free = set(assign.loc[assign["experiment_group"] == "free_delivery", "customer_id"])
    ids_ctrl = set(assign.loc[assign["experiment_group"] == "control", "customer_id"])
    night_launch_orders = d_launch.loc[d_launch["is_night"]]
    orders_per_user_free = night_launch_orders["customer_id"].isin(ids_free).sum() / len(ids_free)
    orders_per_user_ctrl = night_launch_orders["customer_id"].isin(ids_ctrl).sum() / len(ids_ctrl)
    lift = (orders_per_user_free - orders_per_user_ctrl) / orders_per_user_ctrl
    answers["Q12_experiment_night_orders_per_assigned_user"] = {
        "free_delivery": round(float(orders_per_user_free), 4),
        "control": round(float(orders_per_user_ctrl), 4),
        "lift_pct": round(100.0 * float(lift), 2),
    }

    # Persist both the answers and the enriched frame.
    enriched.assign(created_at_ist=enriched["created_at_ist"].astype(str)) \
            .to_parquet(CLEAN / "orders_enriched.parquet", index=False)

    with open(OUTPUTS / "answers.json", "w") as fh:
        json.dump(answers, fh, indent=2, default=str)
    return answers


def run_all() -> Dict:
    d = load_clean()
    with open(OUTPUTS / "cleaning_audit.json") as fh:
        audit = json.load(fh)
    return answer_questions(d, audit)


if __name__ == "__main__":
    ans = run_all()
    print(json.dumps(ans, indent=2))
