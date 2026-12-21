# Zippto Night Owl — Analytics

An interactive Streamlit dashboard and reproducible analysis for the Zippto Night Owl business case.

## Project status

The repository is being populated with the app source and its supporting analytics assets. The dashboard requires the processed files in `data/clean/` and `data/outputs/`. Raw source CSV files are intentionally not included until their redistribution terms are confirmed.

## Run locally

Python 3.11 or newer is recommended.

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Sign in at https://share.streamlit.io using GitHub.
2. Click **Create app**.
3. Select repository `rajatk2001/zippto-night-owl-analysis`.
4. Select branch `main`.
5. Set main file path to `app.py`.
6. Click **Deploy**.

## Data and licensing

The analysis uses the Zippto Night Owl v1.1 dataset. Check the original dataset terms before redistributing raw or derived order-level records. Do not publish source CSVs or processed order-level data unless redistribution is permitted.

## Main project areas

- `app.py`: Streamlit dashboard
- `src/`: cleaning, metrics, experiment analysis, report generation
- `sql/`: SQL answers and unit-economics calculations
- `notebooks/`: analysis walkthrough
- `reports/`: analytical report and CFO memo
- `tests/`: validation tests

The dashboard is not yet deployed.