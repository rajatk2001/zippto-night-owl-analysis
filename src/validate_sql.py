"""
Run the SQL answer file through DuckDB and compare it to the Python answers.

Prints a side-by-side table so any drift is obvious.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

from .config import OUTPUTS, ROOT


def run_sql_pack() -> dict:
    con = duckdb.connect()
    # Views first
    con.execute(open(ROOT / "sql" / "00_clean_orders_view.sql").read())

    sql = open(ROOT / "sql" / "01_question_answers.sql").read()
    # Split on semicolons, then drop empties and pure-comment blocks.
    raw_stmts = [s.strip() for s in sql.split(";")]
    results: dict[str, pd.DataFrame] = {}
    for stmt in raw_stmts:
        # Strip leading comment lines but keep the body.
        body_lines = [ln for ln in stmt.splitlines() if ln.strip() and not ln.strip().startswith("--")]
        if not body_lines:
            continue
        body = "\n".join(body_lines)
        if not body.lstrip().upper().startswith(("SELECT", "WITH")):
            continue
        tag = f"Q{len(results)+1}"
        results[tag] = con.execute(body).fetchdf()
    return results


def main() -> None:
    sql_results = run_sql_pack()
    with open(OUTPUTS / "answers.json") as fh:
        py = json.load(fh)

    print("\n=== SQL query results (one row-table per answer) ===\n")
    for q, df in sql_results.items():
        print(f"-- {q}")
        print(df.to_string(index=False))
        print()

    # Side-by-side spot checks:
    print("\n=== SQL vs Python cross-check ===\n")
    print(f"Q1 delivered:     python={py['Q1_delivered_orders_all_16_weeks']:,}   "
          f"sql={int(sql_results['Q1'].iloc[0,1]):,}")
    print(f"Q3 night share %: python={py['Q3_night_share_pct_since_launch']}   "
          f"sql={float(sql_results['Q3'].iloc[0,0])}")
    print(f"Q10 duplicates removed (python/cleaning audit): {py['Q10_duplicate_rows_removed']}")
    print(f"Q11 UTC rows:     python={py['Q11_raw_utc_rows']:,}   "
          f"sql={int(sql_results['Q11'].iloc[0,0]):,}")


if __name__ == "__main__":
    main()
