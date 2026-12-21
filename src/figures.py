"""Render the figures used in the full PDF report."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import CLEAN, FIGURES, OUTPUTS, RAW

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e2e8f0",
    "grid.linewidth": 0.7,
})

NAVY = "#1e293b"
BLUE = "#3b82f6"
ROSE = "#f43f5e"
GREEN = "#10b981"


def _save(fig, name: str) -> Path:
    path = FIGURES / name
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def fig_orders_by_hour(enriched: pd.DataFrame) -> Path:
    hourly = enriched.groupby("hour_ist").size()
    fig, ax = plt.subplots(figsize=(7, 3.2))
    colors = [NAVY if 0 <= h <= 3 else BLUE for h in hourly.index]
    ax.bar(hourly.index, hourly.values, color=colors)
    ax.set_title("Orders by hour of day (IST), since launch")
    ax.set_xlabel("Hour (IST)")
    ax.set_ylabel("Orders")
    ax.set_xticks(range(0, 24))
    return _save(fig, "orders_by_hour.png")


def fig_margin_by_hour(enriched: pd.DataFrame) -> Path:
    m = enriched.groupby("hour_ist")["total_margin"].mean()
    fig, ax = plt.subplots(figsize=(7, 3.2))
    colors = [ROSE if 0 <= h <= 3 else GREEN for h in m.index]
    ax.bar(m.index, m.values, color=colors)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title("Contribution margin per order by hour (IST), since launch")
    ax.set_xlabel("Hour (IST)")
    ax.set_ylabel("INR per order")
    ax.set_xticks(range(0, 24))
    return _save(fig, "margin_by_hour.png")


def fig_city_margin(enriched: pd.DataFrame) -> Path:
    city_m = enriched.groupby(["city", "is_night"])["total_margin"].mean().unstack()
    city_m.columns = ["Day", "Night"]
    city_m = city_m.sort_values("Night")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    x = np.arange(len(city_m))
    w = 0.38
    ax.bar(x - w/2, city_m["Day"], width=w, label="Day", color=GREEN)
    ax.bar(x + w/2, city_m["Night"], width=w, label="Night", color=ROSE)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(city_m.index)
    ax.set_ylabel("Contribution margin per order (INR)")
    ax.set_title("Contribution margin per order by city and segment (since launch)")
    ax.legend()
    return _save(fig, "city_margin.png")


def fig_weekly_experiment(weekly: pd.DataFrame) -> Path:
    piv = weekly.pivot(index="exp_week", columns="experiment_group", values="orders_per_user")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.plot(piv.index, piv["control"], marker="o", label="Control", color=BLUE)
    ax.plot(piv.index, piv["free_delivery"], marker="o", label="Free delivery", color=NAVY)
    ax.set_title("Weekly night orders per assigned user (ITT)")
    ax.set_xlabel("Experiment week"); ax.set_ylabel("Orders / user")
    ax.legend()
    return _save(fig, "experiment_weekly.png")


def fig_weekly_lift(weekly: pd.DataFrame) -> Path:
    piv = weekly.pivot(index="exp_week", columns="experiment_group", values="orders_per_user")
    lift = 100 * (piv["free_delivery"] - piv["control"]) / piv["control"]
    fig, ax = plt.subplots(figsize=(7, 3.0))
    ax.bar(lift.index, lift.values, color=np.where(lift.values > 0, GREEN, ROSE))
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title("Weekly lift (free vs control) — novelty decay")
    ax.set_xlabel("Experiment week"); ax.set_ylabel("% lift")
    return _save(fig, "experiment_lift.png")


def fig_weekly_orders(delivered: pd.DataFrame) -> Path:
    weekly = (
        delivered.assign(week=delivered["created_at_ist"].dt.tz_localize(None).dt.to_period("W-SUN").astype(str))
        .groupby(["week", "is_night"]).size().unstack(fill_value=0)
    )
    weekly.columns = ["Day", "Night"]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ax.plot(weekly.index, weekly["Day"], marker="o", label="Day", color=BLUE)
    ax.plot(weekly.index, weekly["Night"], marker="o", label="Night", color=NAVY)
    ax.set_title("Weekly delivered orders, all 16 weeks")
    ax.set_ylabel("Orders")
    ax.set_xticks(range(0, len(weekly), 2))
    ax.set_xticklabels([w for i, w in enumerate(weekly.index) if i % 2 == 0], rotation=30, ha="right")
    ax.legend()
    return _save(fig, "weekly_orders.png")


def main() -> list[Path]:
    enriched = pd.read_parquet(CLEAN / "orders_enriched.parquet")
    enriched["created_at_ist"] = pd.to_datetime(enriched["created_at_ist"], utc=True) \
                                    .dt.tz_convert("Asia/Kolkata")
    delivered = pd.read_parquet(CLEAN / "orders_delivered.parquet")
    delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"], utc=True) \
                                    .dt.tz_convert("Asia/Kolkata")
    weekly = pd.read_csv(OUTPUTS / "experiment_weekly.csv")

    paths = [
        fig_orders_by_hour(enriched),
        fig_margin_by_hour(enriched),
        fig_city_margin(enriched),
        fig_weekly_experiment(weekly),
        fig_weekly_lift(weekly),
        fig_weekly_orders(delivered),
    ]
    for p in paths:
        print(" wrote", p.name)
    return paths


if __name__ == "__main__":
    main()
