# Zippto Night Owl — Data Analyst Build

A reproducible analytics project and Streamlit dashboard for the Zippto Night Owl business case (India AI Open, Round 2).

Zippto launched midnight-to-4 AM grocery delivery on **28 September 2026** and waived delivery fees for a randomly assigned half of eligible users. The analysis covers the 16-week dataset from **3 August to 23 November 2026**.

## Headline findings

The analysis reports:

- **316,981** delivered orders after cleaning across all 16 weeks.
- Night orders account for **16.89%** of orders since launch.
- Contribution margin after allocated night-store fixed costs is **-₹21.52 per night order**, compared with **+₹97.17 per day order**.
- Hyderabad has the most negative city-level night contribution margin at approximately **-₹52.14 per night order**.
- The free-delivery experiment increased night orders per assigned user by **14.85%** (0.747 vs 0.650), while intention-to-treat variable margin per assigned user decreased by approximately **₹12.48**.
- The experiment's weekly lift declined from approximately **31.9%** in weeks 1–2 to **3.7%** in weeks 7–8.

These figures are analysis outputs, not a guarantee of future performance. See the report and experiment methodology for the definitions, uncertainty and limitations.

## Project contents

- `app.py` — Streamlit dashboard.
- `requirements.txt` — Python dependencies.
- `src/` — cleaning, metric calculation, experiment analysis, figures, report generation and validation pipeline.
- `sql/` — SQL views, the 12 business-question queries and unit-economics calculations.
- `notebooks/` — analysis walkthrough.
- `tests/` — tests for cleaning and experiment logic.
- `data/clean/` — cleaned Parquet data required by the dashboard.
- `data/outputs/` — answer table, cleaning audit, experiment results and fixed-cost allocation.
- `reports/` — full analytical report and one-page CFO memo.
- `figures/` — charts used by the report.

## Run the dashboard

Use Python 3.11 or newer from the repository root:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard uses the cleaned Parquet files under `data/clean/` and precomputed results under `data/outputs/`. Raw source CSVs are **not** needed at dashboard runtime.

## Re-run the analysis pipeline

The reproducible pipeline uses the original dataset files. Place the source files in `data/raw/` (orders, customers, stores, riders, experiment assignments and cost sheets), then run:

```bash
python -m pip install -r requirements.txt
python -m src.run_all
pytest -q
```

The pipeline regenerates cleaned data, metrics, experiment outputs, charts and PDF reports. The raw source files are excluded from Git by default.

## Deploy on Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io/) with GitHub.
2. Click **Create app**.
3. Choose repository `rajatk2001/zippto-night-owl-analysis`.
4. Choose branch `main`.
5. Set **Main file path** to `app.py`.
6. Choose Python 3.11 in advanced settings, if offered.
7. Click **Deploy**.

The app will only start successfully after all required cleaned Parquet and output files listed in `app.py` are present in the repository at their expected paths.

## Data handling and licensing

The original data files are kept out of this public repository because the source dataset redistribution terms have not been confirmed. The cleaned Parquet files contain derived order-level records, so they may also be subject to the original dataset's terms. **Verify that redistribution is permitted before committing or publicly hosting cleaned data.**

Do not add credentials, API keys, private customer information or other secrets to this repository.

## Business definitions

- Night: order created from **00:00 to before 04:00 IST**.
- Since launch: order created on or after **28 September 2026, 00:00 IST**.
- Net revenue: `0.22 × (GMV − discount) + delivery fee`.
- Contribution margin: net revenue less rider cost, packaging cost and allocated night-store fixed cost.
- Night-store fixed cost: **₹2,300 per night-enabled store per night**, including store-nights with no orders where applicable.

## AI assistance

AI assistance was used for selected scaffolding and review tasks. The project documentation describes how the calculations were cross-checked and records an AI-generated SQL approach that initially omitted fixed night-store costs and was corrected during validation.

## Licence

The code is provided under the MIT licence in `LICENSE`. The dataset is subject to the original India AI Open terms and is not relicensed by this repository.
