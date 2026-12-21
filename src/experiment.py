"""
Free-delivery vs control experiment analysis.

All metrics are assigned-user-level (intention-to-treat): every customer in
`experiment_assignment.csv` enters the denominator, whether or not they
placed an order. Purchaser-level metrics (AOV, on-time) are computed
separately and clearly labelled.

Significance tests use two-sided tests appropriate to the metric:
  - rates / counts per user: Welch's t-test on customer-level values, plus
    a non-parametric bootstrap 95% CI on the difference in means.
  - conversion (binary): two-proportion z-test.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats

from .config import CLEAN, OUTPUTS, RAW
from .metrics import attach_per_order_costs, since_launch

RNG = np.random.default_rng(42)
N_BOOT = 2000


def bootstrap_diff_ci(a: np.ndarray, b: np.ndarray, n: int = N_BOOT) -> tuple[float, float]:
    """Return 95% CI for mean(a) - mean(b)."""
    diffs = np.empty(n)
    na, nb = len(a), len(b)
    for i in range(n):
        sa = a[RNG.integers(0, na, na)]
        sb = b[RNG.integers(0, nb, nb)]
        diffs[i] = sa.mean() - sb.mean()
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def two_prop_z(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float]:
    """Two-proportion z-test. Returns (z, two-sided p-value)."""
    p1, p2 = k1 / n1, k2 / n2
    p_pool = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    if se == 0:
        return 0.0, 1.0
    z = (p1 - p2) / se
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    return float(z), float(p)


def _per_customer_frame(
    delivered_launch: pd.DataFrame,
    assignment: pd.DataFrame,
    customers: pd.DataFrame,
    rider_cost: pd.DataFrame,
) -> pd.DataFrame:
    """One row per assigned customer with every metric we need."""
    enriched = attach_per_order_costs(delivered_launch, rider_cost)
    night = enriched.loc[enriched["is_night"]].copy()

    base = assignment.merge(customers[["customer_id", "city"]], on="customer_id", how="left")

    # Aggregate per-customer totals (night-only for most metrics).
    agg = (
        night.groupby("customer_id")
             .agg(
                 n_night_orders=("order_id", "count"),
                 night_gmv=("gmv", "sum"),
                 night_variable_margin=("variable_margin", "sum"),
                 night_on_time=("delivered_minutes", lambda x: (x <= night.loc[x.index, "promised_minutes"]).sum()),
             ).reset_index()
    )
    # Also total orders across all hours.
    tot = enriched.groupby("customer_id").agg(n_orders=("order_id", "count"),
                                              total_gmv=("gmv", "sum")).reset_index()

    out = base.merge(agg, on="customer_id", how="left").merge(tot, on="customer_id", how="left")
    fill_cols = ["n_night_orders", "night_gmv", "night_variable_margin",
                 "night_on_time", "n_orders", "total_gmv"]
    for c in fill_cols:
        out[c] = out[c].fillna(0.0)
    out["converted_night"] = (out["n_night_orders"] > 0).astype(int)
    out["converted_any"] = (out["n_orders"] > 0).astype(int)
    return out


def balance_checks(per_cust: pd.DataFrame, customers: pd.DataFrame) -> Dict:
    """Randomisation balance: group sizes, city mix, signup-date distribution."""
    sizes = per_cust["experiment_group"].value_counts().to_dict()

    city_share = (
        per_cust.groupby(["experiment_group", "city"]).size().rename("n").reset_index()
    )
    totals = per_cust.groupby("experiment_group").size().rename("tot").reset_index()
    city_share = city_share.merge(totals, on="experiment_group")
    city_share["pct"] = 100 * city_share["n"] / city_share["tot"]
    pivot = city_share.pivot(index="city", columns="experiment_group", values="pct").round(2)

    # Chi-square test on city distribution.
    obs = per_cust.groupby(["experiment_group", "city"]).size().unstack(fill_value=0).values
    chi2, chi2_p, _, _ = stats.chi2_contingency(obs)

    # Signup-date means per arm.
    cust2 = customers.copy()
    cust2["signup_date"] = pd.to_datetime(cust2["signup_date"])
    merged = per_cust.merge(cust2[["customer_id", "signup_date"]], on="customer_id", how="left")
    signup_means = merged.groupby("experiment_group")["signup_date"].mean().astype(str).to_dict()

    return dict(
        group_sizes=sizes,
        city_share_pct=pivot.to_dict(),
        chi2_city=dict(chi2=float(chi2), p=float(chi2_p)),
        signup_date_mean=signup_means,
    )


def primary_tests(per_cust: pd.DataFrame) -> Dict:
    free = per_cust[per_cust["experiment_group"] == "free_delivery"]
    ctrl = per_cust[per_cust["experiment_group"] == "control"]
    out: Dict = {}

    # (1) Night orders per assigned user (ITT).
    a = free["n_night_orders"].values.astype(float)
    b = ctrl["n_night_orders"].values.astype(float)
    t, p = stats.ttest_ind(a, b, equal_var=False)
    lo, hi = bootstrap_diff_ci(a, b)
    out["night_orders_per_user"] = dict(
        free=float(a.mean()), control=float(b.mean()),
        diff=float(a.mean() - b.mean()),
        lift_pct=float(100.0 * (a.mean() - b.mean()) / b.mean()),
        t=float(t), p=float(p),
        ci95_low=lo, ci95_high=hi,
    )

    # (2) Conversion (any night order) — assigned-user level.
    k_f = int((free["converted_night"] == 1).sum())
    k_c = int((ctrl["converted_night"] == 1).sum())
    z, p2 = two_prop_z(k_f, len(free), k_c, len(ctrl))
    out["night_conversion"] = dict(
        free=k_f / len(free), control=k_c / len(ctrl),
        lift_pct=100.0 * ((k_f / len(free)) - (k_c / len(ctrl))) / (k_c / len(ctrl)),
        z=z, p=p2,
    )

    # (3) Night AOV — purchaser-level (only customers with >=1 night order).
    af = free.loc[free["n_night_orders"] > 0]
    ac = ctrl.loc[ctrl["n_night_orders"] > 0]
    aov_f = af["night_gmv"] / af["n_night_orders"]
    aov_c = ac["night_gmv"] / ac["n_night_orders"]
    t3, p3 = stats.ttest_ind(aov_f, aov_c, equal_var=False)
    lo3, hi3 = bootstrap_diff_ci(aov_f.values, aov_c.values)
    out["night_aov_purchasers"] = dict(
        free=float(aov_f.mean()), control=float(aov_c.mean()),
        diff=float(aov_f.mean() - aov_c.mean()),
        t=float(t3), p=float(p3), ci95_low=lo3, ci95_high=hi3,
        n_free=int(len(af)), n_control=int(len(ac)),
    )

    # (4) Purchase frequency among night purchasers.
    freq_f = af["n_night_orders"]
    freq_c = ac["n_night_orders"]
    t4, p4 = stats.ttest_ind(freq_f, freq_c, equal_var=False)
    lo4, hi4 = bootstrap_diff_ci(freq_f.values, freq_c.values)
    out["night_frequency_purchasers"] = dict(
        free=float(freq_f.mean()), control=float(freq_c.mean()),
        diff=float(freq_f.mean() - freq_c.mean()),
        t=float(t4), p=float(p4), ci95_low=lo4, ci95_high=hi4,
    )

    # (5) ITT contribution margin per assigned user (variable margin only;
    #     fixed night-store cost is not attributable to a single customer).
    m_f = free["night_variable_margin"].values.astype(float)
    m_c = ctrl["night_variable_margin"].values.astype(float)
    t5, p5 = stats.ttest_ind(m_f, m_c, equal_var=False)
    lo5, hi5 = bootstrap_diff_ci(m_f, m_c)
    out["night_variable_margin_per_user_itt"] = dict(
        free=float(m_f.mean()), control=float(m_c.mean()),
        diff=float(m_f.mean() - m_c.mean()),
        t=float(t5), p=float(p5), ci95_low=lo5, ci95_high=hi5,
    )

    return out


def weekly_treatment_effects(
    delivered_launch: pd.DataFrame, assignment: pd.DataFrame
) -> pd.DataFrame:
    """Night orders per assigned user by experiment-week, by arm."""
    night = delivered_launch.loc[delivered_launch["is_night"]].copy()
    # Experiment weeks are IST weeks starting from launch.
    night["exp_week"] = ((night["created_at_ist"] - pd.Timestamp("2026-09-28", tz="Asia/Kolkata"))
                        .dt.days // 7) + 1
    arm_sizes = assignment["experiment_group"].value_counts().to_dict()
    weekly = (
        night.merge(assignment, on="customer_id", how="inner")
             .groupby(["exp_week", "experiment_group"]).size().rename("n_orders").reset_index()
    )
    weekly["n_assigned"] = weekly["experiment_group"].map(arm_sizes)
    weekly["orders_per_user"] = weekly["n_orders"] / weekly["n_assigned"]
    return weekly


def novelty_check(weekly: pd.DataFrame) -> Dict:
    """Compare first two experiment weeks' lift to the last two weeks'."""
    piv = weekly.pivot(index="exp_week", columns="experiment_group", values="orders_per_user") \
                .fillna(0.0).sort_index()
    piv["lift_pct"] = 100.0 * (piv["free_delivery"] - piv["control"]) / piv["control"].replace(0, np.nan)
    first = piv["lift_pct"].head(2).mean()
    last = piv["lift_pct"].tail(2).mean()
    return dict(
        weekly_table=piv.round(4).reset_index().to_dict(orient="records"),
        first_two_weeks_lift_pct=float(first),
        last_two_weeks_lift_pct=float(last),
        novelty_decay_pct_points=float(first - last),
    )


def run_experiment() -> Dict:
    delivered = pd.read_parquet(CLEAN / "orders_delivered.parquet")
    delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"], utc=True) \
                                    .dt.tz_convert("Asia/Kolkata")
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    d_launch = since_launch(delivered)

    per_cust = _per_customer_frame(d_launch, assignment, customers, rider_cost)
    bal = balance_checks(per_cust, customers)
    tests = primary_tests(per_cust)
    weekly = weekly_treatment_effects(d_launch, assignment)
    nov = novelty_check(weekly)

    weekly.to_csv(OUTPUTS / "experiment_weekly.csv", index=False)
    per_cust.to_parquet(CLEAN / "experiment_per_customer.parquet", index=False)

    result = dict(
        balance=bal,
        primary=tests,
        novelty=nov,
    )
    with open(OUTPUTS / "experiment_results.json", "w") as fh:
        json.dump(result, fh, indent=2, default=str)
    return result


if __name__ == "__main__":
    print(json.dumps(run_experiment(), indent=2, default=str))
