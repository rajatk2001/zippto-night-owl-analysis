"""One-shot pipeline: raw CSV -> clean -> metrics -> experiment -> figures -> PDFs."""
from __future__ import annotations

from . import clean, experiment, figures, metrics, report, validate_sql


def main() -> None:
    print("1/6 cleaning raw data...")
    clean.clean_orders()
    print("2/6 computing 12 business answers...")
    metrics.run_all()
    print("3/6 running experiment analysis...")
    experiment.run_experiment()
    print("4/6 rendering figures...")
    figures.main()
    print("5/6 validating SQL vs Python...")
    validate_sql.main()
    print("6/6 building PDF reports...")
    report.main()
    print("\nAll outputs under data/outputs/ and reports/. Dashboard: `streamlit run app.py`.")


if __name__ == "__main__":
    main()
