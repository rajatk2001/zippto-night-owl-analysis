"""
Reproducible cleaning pipeline for Zippto Night Owl orders.

Policy
------
1. Load the raw CSV verbatim. Never mutate data/raw/.
2. Normalise city spellings against a canonical map.
3. Interpret timestamps: `legacy_pos` rows carry UTC ('Z' suffix), `app` rows
   carry naive IST. Both land in a tz-aware IST column `created_at_ist`.
4. Flag duplicates. We keep the first occurrence of each `order_id`
   (ordered by created_at_ist) and drop the rest.
5. Drop `is_test=True` rows.
6. Split the result into two frames:
     - `delivered`: status == 'DELIVERED', positive GMV. Used for everything
       except the refund question.
     - `refunds`: status == 'REFUNDED', negative GMV. Linked to delivered
       rows by `order_id`.
   Cancelled rows (status == 'CANCELLED') are excluded from both.
7. Write a `cleaning_audit.json` with every before/after row count.

Re-running the script reproduces the files byte-for-byte.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict

import pandas as pd

from .config import CITY_CANONICAL, CLEAN, OUTPUTS, RAW


@dataclass
class CleaningAudit:
    raw_rows: int = 0
    utc_rows: int = 0                     # Q11
    ist_rows: int = 0
    unknown_source_rows: int = 0
    rows_with_city_fixed: int = 0
    unknown_city_rows: int = 0
    test_order_rows_removed: int = 0
    perfect_duplicate_rows_removed: int = 0
    order_id_duplicate_rows_removed: int = 0   # Q10 (after perfect dedupe)
    cancelled_rows: int = 0
    delivered_rows: int = 0
    refund_rows: int = 0
    rows_with_missing_delivered_minutes: int = 0
    city_raw_counts: Dict[str, int] = field(default_factory=dict)
    city_clean_counts: Dict[str, int] = field(default_factory=dict)
    status_counts: Dict[str, int] = field(default_factory=dict)


def _canonical_city(raw: str) -> str:
    if not isinstance(raw, str):
        return raw
    return CITY_CANONICAL.get(raw.strip().lower(), raw)


def _to_ist(series_created: pd.Series, series_source: pd.Series) -> pd.Series:
    """Return IST tz-aware timestamps."""
    out = pd.Series(pd.NaT, index=series_created.index, dtype="datetime64[ns, Asia/Kolkata]")
    is_utc = series_source == "legacy_pos"
    is_ist = series_source == "app"

    if is_utc.any():
        parsed_utc = pd.to_datetime(series_created[is_utc], utc=True, errors="coerce")
        out.loc[is_utc] = parsed_utc.dt.tz_convert("Asia/Kolkata")
    if is_ist.any():
        parsed_ist = pd.to_datetime(series_created[is_ist], errors="coerce")
        # app timestamps are naive IST wall clock; localise, no shift
        parsed_ist = parsed_ist.dt.tz_localize("Asia/Kolkata", ambiguous="NaT", nonexistent="NaT")
        out.loc[is_ist] = parsed_ist
    return out


def clean_orders(verbose: bool = True) -> Dict[str, pd.DataFrame]:
    audit = CleaningAudit()
    orders = pd.read_csv(RAW / "orders.csv")
    audit.raw_rows = len(orders)
    audit.utc_rows = int((orders["source_system"] == "legacy_pos").sum())
    audit.ist_rows = int((orders["source_system"] == "app").sum())
    audit.unknown_source_rows = int(orders["source_system"].isna().sum())
    audit.city_raw_counts = orders["city"].value_counts(dropna=False).to_dict()
    audit.status_counts = orders["status"].value_counts(dropna=False).to_dict()

    # Normalise city.
    orders["city_raw"] = orders["city"]
    orders["city"] = orders["city_raw"].map(_canonical_city)
    audit.rows_with_city_fixed = int((orders["city"] != orders["city_raw"]).sum())
    audit.city_clean_counts = orders["city"].value_counts(dropna=False).to_dict()
    known = set(CITY_CANONICAL.values()) | set(CITY_CANONICAL.keys())
    audit.unknown_city_rows = int(
        (~orders["city"].str.lower().isin({c.lower() for c in known})).sum()
    )

    # Timestamps -> IST tz-aware.
    orders["created_at_ist"] = _to_ist(orders["created_at"], orders["source_system"])
    orders["hour_ist"] = orders["created_at_ist"].dt.hour
    orders["date_ist"] = orders["created_at_ist"].dt.date
    # Naive copy for period conversion (safe: we already have IST wall-clock values).
    _naive = orders["created_at_ist"].dt.tz_localize(None)
    orders["week_ist"] = _naive.dt.to_period("W-SUN").astype(str)
    orders["is_night"] = orders["hour_ist"].between(0, 3, inclusive="both")  # 00:00-04:00

    # Drop test orders.
    before = len(orders)
    orders = orders.loc[~orders["is_test"].astype(bool)].copy()
    audit.test_order_rows_removed = before - len(orders)

    # Drop perfect row duplicates first.
    before = len(orders)
    orders = orders.drop_duplicates()
    audit.perfect_duplicate_rows_removed = before - len(orders)

    # Then dedupe by order_id (keep first by created_at_ist).
    before = len(orders)
    orders = (
        orders.sort_values(["order_id", "created_at_ist"])
        .drop_duplicates(subset=["order_id"], keep="first")
    )
    audit.order_id_duplicate_rows_removed = before - len(orders)

    # Split by status.
    delivered = orders.loc[orders["status"] == "DELIVERED"].copy()
    refunds = orders.loc[orders["status"] == "REFUNDED"].copy()
    cancelled = orders.loc[orders["status"] == "CANCELLED"].copy()
    audit.delivered_rows = len(delivered)
    audit.refund_rows = len(refunds)
    audit.cancelled_rows = len(cancelled)
    audit.rows_with_missing_delivered_minutes = int(delivered["delivered_minutes"].isna().sum())

    # Persist cleaned frames.
    delivered.to_parquet(CLEAN / "orders_delivered.parquet", index=False)
    refunds.to_parquet(CLEAN / "orders_refunds.parquet", index=False)
    cancelled.to_parquet(CLEAN / "orders_cancelled.parquet", index=False)

    # Also keep a cleaned CSV of the delivered frame (easier to view in GitHub).
    delivered.assign(created_at_ist=delivered["created_at_ist"].astype(str)) \
             .to_csv(CLEAN / "orders_delivered.csv", index=False)

    with open(OUTPUTS / "cleaning_audit.json", "w") as fh:
        json.dump(asdict(audit), fh, indent=2, default=str)

    if verbose:
        print("--- cleaning audit ---")
        for k, v in asdict(audit).items():
            if isinstance(v, (int, str)):
                print(f"  {k}: {v}")

    return {
        "delivered": delivered,
        "refunds": refunds,
        "cancelled": cancelled,
        "audit": asdict(audit),
    }


if __name__ == "__main__":
    clean_orders()
