# Zippto Night Owl — Data Analyst Build

A reproducible analysis project and aggregate-only Streamlit dashboard for the Zippto Night Owl business case (India AI Open, Round 2).

Zippto launched midnight-to-4 AM grocery delivery on **28 September 2026** and tested free delivery with a randomly assigned customer group. The analysis covers the 16-week dataset from **3 August to 23 November 2026**.

## Headline findings

- **316,981** delivered orders after cleaning across all 16 weeks.
- Night orders account for **16.89%** of orders since launch.
- Contribution margin after allocated night-store fixed costs is **-₹21.52 per night order**, compared with **+₹97.17 per day order**.
- Hyderabad has the most negative city-level night contribution margin at **-₹52.14 per night order**.
- The free-delivery experiment increased night orders per assigned user by **14.85%** (0.747 vs 0.650), while intention-to-treat variable margin per assigned user decreased by approximately **₹12.48**.
- The experiment's weekly lift declined from approximately **31.9%** in weeks 1–2 to **3.7%** in weeks 7–8.

See the SQL, tests, analysis source, and methodology notes for definitions and caveats.

## Run the public dashboard

The public dashboard is deliberately aggregate-only. It does not require or expose customer/order-level Parquet snapshots.

    python -m pip install -r requirements.txt
    streamlit run app.py

Required aggregate data files are under data/outputs/.

## Re-run the complete analysis

To rebuild the original cleaning, SQL validation, experiments, figures and PDF reports, place the original challenge dataset files in data/raw/ and run:

    python -m pip install -r requirements.txt
    python -m src.run_all
    pytest -q

The raw source files and derived order-level Parquet snapshots are not committed.

## Deploy

See DEPLOY_STREAMLIT.md.

## Data handling and licensing

See DATA_REUSE_NOTE.md. The MIT licence applies to project code only and does not grant rights to the source dataset or derived data.

## AI assistance

AI was used for selected scaffolding and review tasks, with the analysis checked against the documented questions and Python/SQL calculations. The project records an SQL approach that initially omitted fixed night-store costs and was corrected during validation.
