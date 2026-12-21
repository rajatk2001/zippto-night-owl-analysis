"""Quick profile of the raw Zippto Night Owl data: shapes, dtypes, nulls, anomalies."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def _profile(name: str, df: pd.DataFrame) -> dict:
    return {
        "file": name,
        "rows": len(df),
        "cols": df.shape[1],
        "columns": list(df.columns),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "null_counts": {c: int(df[c].isna().sum()) for c in df.columns},
    }


def main() -> None:
    orders = pd.read_csv(RAW / "orders.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    riders = pd.read_csv(RAW / "riders.csv")
    assign = pd.read_csv(RAW / "experiment_assignment.csv")
    rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    with open(RAW / "cost_sheet.json") as fh:
        cost_sheet = json.load(fh)

    for name, df in [
        ("orders", orders),
        ("customers", customers),
        ("stores", stores),
        ("riders", riders),
        ("experiment_assignment", assign),
        ("cost_rider_by_hour", rider_cost),
    ]:
        p = _profile(name, df)
        print("\n==", name, "==")
        print(f"  rows: {p['rows']:,}  cols: {p['cols']}")
        print(f"  cols: {p['columns']}")
        print(f"  nulls: { {k:v for k,v in p['null_counts'].items() if v} }")

    print("\n== orders: anomalies ==")
    print("  status value counts:")
    print(orders["status"].value_counts(dropna=False).to_string())
    print("\n  source_system value counts:")
    print(orders["source_system"].value_counts(dropna=False).to_string())
    print("\n  raw city value counts:")
    print(orders["city"].value_counts(dropna=False).to_string())
    print("\n  is_test counts:")
    print(orders["is_test"].value_counts(dropna=False).to_string())

    print("\n  duplicate order_id rows (any):", (orders.duplicated(subset=["order_id"], keep=False)).sum())
    print("  perfectly duplicated full rows:", orders.duplicated().sum())

    print("\n  created_at sample by source_system:")
    for ss in orders["source_system"].dropna().unique():
        s = orders.loc[orders["source_system"] == ss, "created_at"].head(3).tolist()
        print(f"    {ss}: {s}")

    print("\n  gmv stats (all rows):")
    print(orders["gmv"].describe().to_string())

    print("\n  negative gmv rows (refund candidates):", (orders["gmv"] < 0).sum())
    print("  rows with status REFUNDED:", (orders["status"] == "REFUNDED").sum())

    print("\n== cost_sheet ==")
    print(json.dumps(cost_sheet, indent=2))


if __name__ == "__main__":
    main()
