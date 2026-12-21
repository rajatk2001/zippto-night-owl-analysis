# Streamlit deployment

1. Sign in at https://share.streamlit.io/ using the GitHub account that can access this repository.
2. Select Create app.
3. Repository: rajatk2001/zippto-night-owl-analysis.
4. Branch: main.
5. Main file path: app.py.
6. Select Python 3.11 if the runtime selector is available.
7. Deploy.

The public dashboard uses aggregate files in data/outputs/; it does not need raw CSVs or order-level Parquet snapshots.

Check that these files exist before deployment:
- data/outputs/answers.json
- data/outputs/cleaning_audit.json
- data/outputs/experiment_results.json
- data/outputs/experiment_weekly.csv
- data/outputs/night_store_fixed_costs.csv

For local use:
    python -m pip install -r requirements.txt
    streamlit run app.py
