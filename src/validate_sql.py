"""Run the SQL notebook in DuckDB and compare key results with Python outputs."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .config import OUTPUTS, ROOT


NOTEBOOK = ROOT / "notebooks" / "01_sql_analysis.ipynb"


def run_sql_pack() -> dict[str, pd.DataFrame]:
    """Execute the notebook's Python/SQL cells in order and return key results."""
    with NOTEBOOK.open(encoding="utf-8") as fh:
        notebook = json.load(fh)

    namespace: dict = {}
    for index, cell in enumerate(notebook.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        code = "".join(source) if isinstance(source, list) else source
        if not code.strip():
            continue
        exec(compile(code, f"{NOTEBOOK.name}:cell-{index + 1}", "exec"), namespace)

    required = ["q1_result", "q3_result", "q10_result", "q11_result"]
    missing = [name for name in required if name not in namespace]
    if missing:
        raise RuntimeError(
            "The SQL notebook is missing expected result variables: "
            + ", ".join(missing)
        )

    return {name: namespace[name] for name in required}


def main() -> None:
    sql = run_sql_pack()
    with (OUTPUTS / "answers.json").open(encoding="utf-8") as fh:
        py = json.load(fh)

    checks = [
        (
            "Q1 delivered orders",
            int(sql["q1_result"].iloc[0]["delivered_orders"]),
            int(py["Q1_delivered_orders_all_16_weeks"]),
        ),
        (
            "Q3 night share (%)",
            float(sql["q3_result"].iloc[0]["night_share_pct"]),
            float(py["Q3_night_share_pct_since_launch"]),
        ),
        (
            "Q10 duplicate rows removed",
            int(sql["q10_result"].iloc[0]["duplicate_rows_removed"]),
            int(py["Q10_duplicate_rows_removed"]),
        ),
        (
            "Q11 UTC rows",
            int(sql["q11_result"].iloc[0]["utc_rows"]),
            int(py["Q11_raw_utc_rows"]),
        ),
    ]

    print("\n=== SQL vs Python cross-check ===\n")
    failed = []
    for label, sql_value, python_value in checks:
        status = "OK" if sql_value == python_value else "MISMATCH"
        print(f"{label}: SQL={sql_value} | Python={python_value} [{status}]")
        if sql_value != python_value:
            failed.append(label)

    if failed:
        raise AssertionError("SQL/Python results differ for: " + ", ".join(failed))


if __name__ == "__main__":
    main()
