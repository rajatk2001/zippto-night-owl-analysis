# Zippto Night Owl — Night Delivery Analysis

A Python, SQL, and Streamlit project analysing Zippto's midnight-to-4 AM grocery delivery service.

## Key findings

- **316,981** delivered orders remained after cleaning across the 16-week dataset.
- Night orders made up **16.89%** of orders after launch.
- Contribution margin was **-₹21.52 per night order**, compared with **+₹97.17 per day order**, after allocating night-store fixed costs.
- Hyderabad had the lowest city-level night contribution margin at **-₹52.14 per order**.
- Free delivery increased night orders per assigned user by **14.85%**, but reduced variable margin per assigned user.

## Dashboard

The Streamlit app uses five aggregate files in `data/outputs/`. It does not load or publish individual order or customer records.

Run locally:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

## SQL notebook

Open [notebooks/01_sql_analysis.ipynb](notebooks/01_sql_analysis.ipynb) for the complete DuckDB analysis: cleaning views, all 12 business questions, and night-store unit economics.

To run the notebook, place the original `orders.csv`, `stores.csv`, `cost_rider_by_hour.csv`, and `experiment_assignment.csv` files in `data/raw/`.

## Reproduce the full analysis

Place the original challenge data files in `data/raw/`, then run:

```bash
python -m pip install -r requirements.txt
python -m src.run_all
pytest -q
```

The full pipeline also requires the customer, rider, and cost reference files from the challenge dataset. The SQL validator runs the queries from the notebook.

## Deploy

On [Streamlit Community Cloud](https://share.streamlit.io/), create an app using this repository, the `main` branch, and `app.py` as the main file. Select Python 3.11 if the option is available.

## Data and licensing

The source dataset and cleaned order/customer-level files are not included because redistribution permission has not been confirmed. Only aggregate outputs needed by the public dashboard are committed. The MIT licence applies to project code only, not to the source dataset or derived data.

## AI assistance

AI was used to polish parts of the project and assist with some code improvements. I reviewed the final work.
