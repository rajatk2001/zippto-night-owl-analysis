"""Aggregate-only Streamlit dashboard for the Zippto Night Owl analysis.

This public dashboard deliberately uses aggregate results only. It does not
require or expose cleaned order-level/customer-level Parquet records.
Run with: streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "outputs"

st.set_page_config(page_title="Zippto Night Owl | Business Analytics", page_icon="🌙", layout="wide")

st.markdown(
    """
    <style>
    .block-container {max-width:1450px;padding-top:1.5rem;}
    [data-testid="stMetric"] {border:1px solid #e2e8f0;border-radius:12px;padding:12px;}
    section[data-testid="stSidebar"] {background:#f8fafc;}
    </style>
    """,
    unsafe_allow_html=True,
)

required = [
    OUT / "answers.json",
    OUT / "cleaning_audit.json",
    OUT / "experiment_results.json",
    OUT / "experiment_weekly.csv",
    OUT / "night_store_fixed_costs.csv",
]
missing = [str(p.relative_to(ROOT)) for p in required if not p.is_file()]
if missing:
    st.error("The aggregate dashboard package is incomplete.")
    st.code("\n".join(missing))
    st.stop()


@st.cache_data
def load_json(name: str) -> dict:
    with open(OUT / name, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / name)


answers = load_json("answers.json")
audit = load_json("cleaning_audit.json")
experiment = load_json("experiment_results.json")
weekly = load_csv("experiment_weekly.csv")
stores = load_csv("night_store_fixed_costs.csv")

st.caption("BUSINESS PERFORMANCE REVIEW · 3 AUGUST – 23 NOVEMBER 2026")
st.title("Zippto Night Owl")
st.write(
    "Night-delivery unit economics and the free-delivery experiment. "
    "This public view contains aggregate metrics and store-level summaries only."
)

q6 = answers["Q6_contribution_margin_per_order_since_launch"]
q7 = answers["Q7_city_most_negative_margin_per_night_order"]
exp = experiment["primary"]
novelty = experiment["novelty"]

k = st.columns(5)
k[0].metric("Delivered orders", f"{answers['Q1_delivered_orders_all_16_weeks']:,}")
k[1].metric("Night-order share", f"{answers['Q3_night_share_pct_since_launch']:.2f}%")
k[2].metric("Day margin / order", f"₹{q6['day']:.2f}")
k[3].metric("Night margin / order", f"₹{q6['night']:.2f}")
k[4].metric("Experiment lift", f"+{exp['night_orders_per_user']['lift_pct']:.1f}%")

tabs = st.tabs(["Overview", "City economics", "Experiment", "Data quality", "Store costs"])

with tabs[0]:
    st.subheader("The unit-economics gap")
    comp = pd.DataFrame([
        {"Segment": "Day", "Contribution margin": q6["day"]},
        {"Segment": "Night", "Contribution margin": q6["night"]},
    ])
    fig = px.bar(
        comp, x="Segment", y="Contribution margin", color="Segment",
        color_discrete_map={"Day": "#2563eb", "Night": "#e11d48"},
        title="Contribution margin per order after fixed-cost allocation",
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#64748b")
    fig.update_layout(showlegend=False, yaxis_title="INR per order", height=370)
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
        f"Night orders contribute **₹{q6['night']:.2f} per order**, compared with "
        f"**₹{q6['day']:.2f} per day order**. The weakest city is **{q7['city']}** "
        f"at **₹{q7['margin_inr']:.2f} per night order**."
    )
    st.caption("Night means order creation from 00:00 to before 04:00 IST. The night margin includes fixed night-store costs.")

with tabs[1]:
    st.subheader("Night contribution margin by city")
    city = pd.DataFrame([
        {"City": city_name, "Margin per night order": margin}
        for city_name, margin in q7["all_cities"].items()
    ]).sort_values("Margin per night order")
    fig = px.bar(
        city, x="City", y="Margin per night order", color="Margin per night order",
        color_continuous_scale=["#be123c", "#f59e0b", "#047857"],
        title="Night contribution margin per order",
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#64748b")
    fig.update_layout(height=380, yaxis_title="INR per order")
    st.plotly_chart(fig, use_container_width=True)
    net_gmv = pd.DataFrame([
        {"City": city_name, "Net GMV": value}
        for city_name, value in answers["Q2_net_gmv_by_city_since_launch"].items()
    ]).sort_values("Net GMV", ascending=False)
    st.dataframe(net_gmv.style.format({"Net GMV": "₹{:,.0f}"}), hide_index=True, use_container_width=True)

with tabs[2]:
    st.subheader("Free delivery versus control")
    n1, n2, n3, n4 = st.columns(4)
    n1.metric(
        "Night orders / assigned user",
        f"{exp['night_orders_per_user']['free']:.3f} vs {exp['night_orders_per_user']['control']:.3f}",
        delta=f"+{exp['night_orders_per_user']['lift_pct']:.1f}%",
    )
    n2.metric("Primary test p-value", f"{exp['night_orders_per_user']['p']:.2e}")
    n3.metric(
        "Night conversion",
        f"{exp['night_conversion']['free']:.1%} vs {exp['night_conversion']['control']:.1%}",
        delta=f"p={exp['night_conversion']['p']:.3f}",
    )
    n4.metric(
        "Variable margin / user",
        f"₹{exp['night_variable_margin_per_user_itt']['diff']:.2f}",
        delta="Free delivery vs control",
    )
    fig = px.line(
        weekly, x="exp_week", y="orders_per_user",
        color="experiment_group", markers=True,
        color_discrete_map={"free_delivery": "#2563eb", "control": "#64748b"},
        title="Night orders per assigned user by experiment week",
    )
    fig.update_layout(height=390, xaxis_title="Experiment week", yaxis_title="Orders per assigned user")
    st.plotly_chart(fig, use_container_width=True)
    st.info(
        f"Weekly lift declined from {novelty['first_two_weeks_lift_pct']:.1f}% in weeks 1–2 "
        f"to {novelty['last_two_weeks_lift_pct']:.1f}% in weeks 7–8. "
        "The analysis window is short; this suggests novelty decay, not a proven long-run effect."
    )
    with st.expander("Full experiment results"):
        st.json(experiment)

with tabs[3]:
    st.subheader("Cleaning audit")
    summary_keys = [
        "raw_rows", "utc_rows", "ist_rows", "rows_with_city_fixed",
        "test_order_rows_removed", "perfect_duplicate_rows_removed",
        "order_id_duplicate_rows_removed", "cancelled_rows",
        "delivered_rows", "refund_rows", "rows_with_missing_delivered_minutes",
    ]
    audit_df = pd.DataFrame([
        {"Audit measure": key.replace("_", " ").title(), "Count": audit[key]}
        for key in summary_keys
    ])
    st.dataframe(audit_df, hide_index=True, use_container_width=True)
    st.caption("The raw source files are not distributed in this public repository.")

with tabs[4]:
    st.subheader("Store-night fixed-cost allocation")
    st.caption("Aggregated by city and store; no individual order rows are included.")
    st.dataframe(
        stores.style.format({
            "total_fixed": "₹{:,.0f}",
            "avg_orders_per_night": "{:.1f}",
            "avg_per_order_share": "₹{:.2f}",
            "unassigned_cost": "₹{:,.0f}",
        }),
        hide_index=True,
        use_container_width=True,
    )

st.divider()
st.caption("Zippto Night Owl · Aggregate analytical outputs · INR · All timestamps interpreted in IST.")
