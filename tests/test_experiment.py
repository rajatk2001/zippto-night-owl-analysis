"""Tests for the experiment analysis."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config, experiment  # noqa: E402


def test_balance_group_sizes_similar():
    with open(config.OUTPUTS / "experiment_results.json") as fh:
        r = json.load(fh)
    sizes = r["balance"]["group_sizes"]
    a, b = sizes["free_delivery"], sizes["control"]
    assert abs(a - b) / max(a, b) < 0.05


def test_itt_primary_lift_significant():
    with open(config.OUTPUTS / "experiment_results.json") as fh:
        r = json.load(fh)
    p = r["primary"]["night_orders_per_user"]
    assert p["lift_pct"] > 5
    assert p["p"] < 0.001
    assert p["ci95_low"] > 0


def test_ci_consistent_with_mean_diff():
    with open(config.OUTPUTS / "experiment_results.json") as fh:
        r = json.load(fh)
    p = r["primary"]["night_orders_per_user"]
    assert p["ci95_low"] <= p["diff"] <= p["ci95_high"]


def test_itt_margin_negative_and_significant():
    with open(config.OUTPUTS / "experiment_results.json") as fh:
        r = json.load(fh)
    m = r["primary"]["night_variable_margin_per_user_itt"]
    assert m["diff"] < 0
    assert m["p"] < 0.001
    assert m["ci95_high"] < 0
