"""Zippto Night Owl — Streamlit analytics dashboard.

Reads only the cleaned Parquet snapshots and precomputed outputs committed
under data/clean and data/outputs. Raw source CSVs are not needed at runtime.
Run locally with: streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
CLEAN = ROOT / "data" / "clean"
OUTPUTS = ROOT / "data" / "outputs"

st.set_page_config(
    page_title="Zippto Night Owl | Business Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top:1.4rem;padding-bottom:2rem;max-width:1500px;}
    [data-testid="stMetric"] {background:#fff;border:1px solid #e5e7eb;padding:14px 16px;border-radius:12px;}
    [data-testid="stMetricLabel"] {color:#475569;}
    section[data-testid="stSidebar"] {background:#f8fafc;}
    </style>
    """,
    unsafe_allow_html=True,
)

REQUIRED_FILES = [
    CLEAN / "orders_delivered.parquet",
    CLEAN / "orders_enriched.parquet",
    CLEAN / "orders_refunds.parquet",
    CLEAN / "experiment_per_customer.parquet",
    OUTPUTS / "answers.json",
    OUTPUTS / "experiment_results.json",
    OUTPUTS / "experiment_weekly.csv",
    OUTPUTS / "night_store_fixed_costs.csv",
    OUTPUTS / "cleaning_audit.json",
]
missing = [p.relative_to(ROOT).as_posix() for p in REQUIRED_FILES if not p.exists()]
if missing:
    st.error("The dashboard data package is incomplete.")
    st.write("Missing files:")
    st.code("\n".join(missing))
    st.info(
        "Upload the cleaned data and output files from the app-ready project bundle. "
        "Raw CSVs are intentionally not required by this dashboard."
    )
    st.stop()


@st.cache_data(show_spinner="Loading cleaned order data…")
def read_orders(path: str) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    frame["created_at_ist"] = pd.to_datetime(
        frame["created_at_ist"], utc=True
    ).dt.tz_convert("Asia/Kolkata")
    if "is_night" in frame:
        frame["is_night"] = frame["is_night"].astype(bool)
    return frame


@st.cache_data
def read_experiment_users() -> pd.DataFrame:
    users = pd.read_parquet(CLEAN / "experiment_per_customer.parquet")
    return users[["customer_id", "experiment_group"]].drop_duplicates("customer_id")


@st.cache_data
def read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


@st.cache_data
def read_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def attach_experiment_group(frame: pd.DataFrame, users: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    if "experiment_group" not in result.columns:
        result = result.merge(
            users, on="customer_id", how="left", validate="many_to_one"
        )
    result["experiment_group"] = result["experiment_group"].fillna("unassigned")
    return result


def hour_band(hour: int) -> str:
    hour = int(hour)
    if 0 <= hour <= 3:
        return "Night (00–04)"
    if 4 <= hour <= 7:
        return "Early (04–08)"
    if 8 <= hour <= 11:
        return "Morning (08–12)"
    if 12 <= hour <= 16:
        return "Midday (12–17)"
    if 17 <= hour <= 20:
        return "Evening (17–21)"
    return "Late (21–24)"


def add_time_dimensions(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    local_naive = result["created_at_ist"].dt.tz_localize(None)
    result["week_label"] = local_naive.dt.to_period("W-SUN").astype(str)
    result["hour_band"] = result["hour_ist"].astype(int).map(hour_band)
    return result


def apply_filters(
    frame: pd.DataFrame,
    date_range: tuple,
    cities: list[str],
    bands: list[str],
    weeks: list[str],
    arms: list[str],
) -> pd.DataFrame:
    result = add_time_dimensions(frame)
    mask = result["created_at_ist"].dt.date.between(date_range[0], date_range[1])
    mask &= result["city"].isin(cities)
    mask &= result["hour_band"].isin(bands)
    mask &= result["week_label"].isin(weeks)
    mask &= result["experiment_group"].isin(arms)
    return result.loc[mask].copy()


def inr(value: float) -> str:
    value = float(value)
    if abs(value) >= 1e7:
        return f"₹{value / 1e7:,.2f} Cr"
    if abs(value) >= 1e5:
        return f"₹{value / 1e5:,.2f} L"
    return f"₹{value:,.0f}"


def pct(numerator: float, denominator: float) -> float:
    return 100.0 * numerator / denominator if denominator else 0.0


users = read_experiment_users()
delivered = attach_experiment_group(
    read_orders(str(CLEAN / "orders_delivered.parquet")), users
)
enriched = attach_experiment_group(
    read_orders(str(CLEAN / "orders_enriched.parquet")), users
)
refunds = attach_experiment_group(
    read_orders(str(CLEAN / "orders_refunds.parquet")), users
)
answers = read_json(str(OUTPUTS / "answers.json"))
experiment = read_json(str(OUTPUTS / "experiment_results.json"))
weekly_experiment = read_csv(str(OUTPUTS / "experiment_weekly.csv"))
store_nights = read_csv(str(OUTPUTS / "night_store_fixed_costs.csv"))
cleaning_audit = read_json(str(OUTPUTS / "cleaning_audit.json"))

# Sidebar filters
with st.sidebar:
    st.title("🌙 Zippto Night Owl")
    st.caption("Night-delivery economics and the free-delivery experiment")
    min_date = delivered["created_at_ist"].dt.date.min()
    max_date = delivered["created_at_ist"].dt.date.max()
    scope = st.radio("Date range", ["Since launch", "All 16 weeks", "Choose dates"], index=0)

    if scope == "Choose dates":
        chosen = st.date_input(
            "Select dates",
            value=(max(min_date, pd.Timestamp("2026-09-28").date()), max_date),
            min_value=min_date,
            max_value=max_date,
        )
        if isinstance(chosen, (tuple, list)) and len(chosen) == 2:
            date_range = (chosen[0], chosen[1])
        else:
            date_range = (chosen, chosen)
    elif scope == "Since launch":
        date_range = (pd.Timestamp("2026-09-28").date(), max_date)
    else:
        date_range = (min_date, max_date)

    all_with_weeks = add_time_dimensions(delivered)
    week_options = sorted(all_with_weeks["week_label"].dropna().unique().tolist())
    date_weeks = all_with_weeks.loc[
        all_with_weeks["created_at_ist"].dt.date.between(*date_range), "week_label"
    ].dropna().unique().tolist()
    default_weeks = [week for week in week_options if week in date_weeks]

    city_options = sorted(delivered["city"].dropna().unique().tolist())
    band_options = [
        "Night (00–04)", "Early (04–08)", "Morning (08–12)",
        "Midday (12–17)", "Evening (17–21)", "Late (21–24)",
    ]
    arm_options = ["free_delivery", "control", "unassigned"]
    selected_cities = st.multiselect("City", city_options, default=city_options)
    selected_bands = st.multiselect("Hour band", band_options, default=band_options)
    selected_weeks = st.multiselect("Week", week_options, default=default_weeks)
    selected_arms = st.multiselect("Experiment group", arm_options, default=arm_options)
    st.divider()
    st.caption("All timestamps are displayed in IST. Monetary values are INR.")

f_delivered = apply_filters(
    delivered, date_range, selected_cities, selected_bands, selected_weeks, selected_arms
)
f_enriched = apply_filters(
    enriched, date_range, selected_cities, selected_bands, selected_weeks, selected_arms
)
f_refunds = apply_filters(
    refunds, date_range, selected_cities, selected_bands, selected_weeks, selected_arms
)

st.caption("BUSINESS PERFORMANCE REVIEW · 3 AUGUST – 23 NOVEMBER 2026")
st.title("Are late-night orders making or losing money?")
st.caption(
    "Zippto launched 00:00–04:00 delivery on 28 September 2026 and tested "
    "free delivery with a randomly assigned customer group."
)

n_orders = len(f_delivered)
gmv = float(f_delivered["gmv"].sum()) if n_orders else 0.0
aov = float(f_delivered["gmv"].mean()) if n_orders else 0.0
margin_total = float(f_enriched["total_margin"].sum()) if len(f_enriched) else 0.0
margin_per_order = float(f_enriched["total_margin"].mean()) if len(f_enriched) else 0.0
on_time = pct(
    float((f_delivered["delivered_minutes"] <= f_delivered["promised_minutes"]).sum()),
    n_orders,
)
night_orders = f_delivered.loc[f_delivered["is_night"]]
night_counts = night_orders.groupby("customer_id").size()
repeat_rate = pct(float((night_counts >= 2).sum()), len(night_counts))
night_share = pct(len(night_orders), n_orders)

kpis = st.columns(6)
kpis[0].metric("Delivered orders", f"{n_orders:,}")
kpis[1].metric("GMV", inr(gmv))
kpis[2].metric("AOV", inr(aov))
kpis[3].metric("Contribution / order", f"₹{margin_per_order:,.1f}")
kpis[4].metric("On-time delivery", f"{on_time:.1f}%")
kpis[5].metric("Night repeat rate", f"{repeat_rate:.1f}%")

st.caption(
    f"Selection: {date_range[0]} to {date_range[1]} · {len(selected_cities)} cities · "
    f"{len(selected_bands)} hour bands · {len(selected_weeks)} weeks · "
    f"{len(selected_arms)} experiment groups · Night order share: {night_share:.1f}%"
)
st.divider()

if f_delivered.empty:
    st.warning("No delivered orders match the selected filters. Adjust the sidebar filters.")
    st.stop()

tabs = st.tabs([
    "Overview", "City performance", "Hourly performance", "Weekly trends",
    "Experiment", "12 answers", "Drill-down",
])

with tabs[0]:
    st.subheader("Night versus day")
    left, right = st.columns(2)
    volume = (
        f_delivered.assign(segment=np.where(f_delivered["is_night"], "Night", "Day"))
        .groupby("segment").agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
        .reindex(["Day", "Night"]).reset_index()
    )
    with left:
        fig = px.bar(
            volume, x="segment", y="orders", text="orders", color="segment",
            color_discrete_map={"Day": "#3b82f6", "Night": "#172554"},
            title="Delivered orders",
        )
        fig.update_layout(showlegend=False, height=340, xaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        if len(f_enriched):
            margin_split = (
                f_enriched.assign(segment=np.where(f_enriched["is_night"], "Night", "Day"))
                .groupby("segment")["total_margin"].mean()
                .reindex(["Day", "Night"]).reset_index()
            )
            fig = px.bar(
                margin_split, x="segment", y="total_margin", text="total_margin",
                color="segment",
                color_discrete_map={"Day": "#16a34a", "Night": "#e11d48"},
                title="Contribution margin per order",
            )
            fig.update_traces(texttemplate="₹%{text:,.1f}")
            fig.update_layout(showlegend=False, height=340, yaxis_title="INR / order", xaxis_title="")
            st.plotly_chart(fig, use_container_width=True)
    if len(f_enriched):
        night_cm = f_enriched.loc[f_enriched["is_night"], "total_margin"].mean()
        day_cm = f_enriched.loc[~f_enriched["is_night"], "total_margin"].mean()
        st.markdown(
            f"Average contribution is **₹{day_cm:,.2f} per day order** and "
            f"**₹{night_cm:,.2f} per night order** in the current filtered selection. "
            "Night margin includes allocated fixed night-store costs."
        )
    st.info(
        "Night is defined by order creation time between 00:00 and 04:00 IST. "
        "This is not the delivery completion time."
    )

with tabs[1]:
    st.subheader("City performance")
    city = f_delivered.groupby("city").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        on_time_pct=("delivered_minutes",
                     lambda s: 100 * (s <= f_delivered.loc[s.index, "promised_minutes"]).mean()),
    ).reset_index()
    refund_by_city = f_refunds.groupby("city")["gmv"].sum() if len(f_refunds) else pd.Series(dtype=float)
    city["refund_gmv"] = city["city"].map(refund_by_city).fillna(0.0).abs()
    city["net_gmv"] = city["gmv"] - city["refund_gmv"]
    st.dataframe(
        city.sort_values("net_gmv", ascending=False).style.format({
            "orders": "{:,.0f}", "gmv": "₹{:,.0f}", "aov": "₹{:,.1f}",
            "refund_gmv": "₹{:,.0f}", "net_gmv": "₹{:,.0f}", "on_time_pct": "{:.1f}%",
        }),
        use_container_width=True, hide_index=True,
    )
    if len(f_enriched):
        city_margin = (
            f_enriched.assign(segment=np.where(f_enriched["is_night"], "Night", "Day"))
            .groupby(["city", "segment"])["total_margin"].mean().reset_index()
        )
        fig = px.bar(
            city_margin, x="city", y="total_margin", color="segment", barmode="group",
            color_discrete_map={"Day": "#3b82f6", "Night": "#e11d48"},
            title="Contribution margin per order by city",
        )
        fig.update_layout(height=420, yaxis_title="INR / order")
        st.plotly_chart(fig, use_container_width=True)

with tabs[2]:
    st.subheader("Hourly performance")
    hourly = f_delivered.groupby("hour_ist").agg(
        orders=("order_id", "count"), aov=("gmv", "mean")
    ).reset_index()
    fig = px.bar(
        hourly, x="hour_ist", y="orders", text="orders",
        color=hourly["hour_ist"].between(0, 3),
        color_discrete_map={True: "#172554", False: "#60a5fa"},
        title="Delivered orders by hour (IST)",
    )
    fig.update_layout(showlegend=False, height=360, xaxis_title="Hour (IST)")
    st.plotly_chart(fig, use_container_width=True)
    if len(f_enriched):
        hourly_margin = f_enriched.groupby("hour_ist")["total_margin"].mean().reset_index()
        fig = px.bar(
            hourly_margin, x="hour_ist", y="total_margin",
            color=hourly_margin["hour_ist"].between(0, 3),
            color_discrete_map={True: "#e11d48", False: "#16a34a"},
            title="Contribution margin per order by hour",
        )
        fig.update_layout(showlegend=False, height=360, xaxis_title="Hour (IST)", yaxis_title="INR / order")
        st.plotly_chart(fig, use_container_width=True)

with tabs[3]:
    st.subheader("Weekly trends")
    weekly = (
        f_delivered.assign(segment=np.where(f_delivered["is_night"], "Night", "Day"))
        .groupby(["week_label", "segment"])
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum")).reset_index()
    )
    fig = px.line(
        weekly, x="week_label", y="orders", color="segment", markers=True,
        color_discrete_map={"Day": "#3b82f6", "Night": "#172554"},
        title="Delivered orders by week",
    )
    fig.update_layout(height=360, xaxis_title="Week ending (IST)")
    st.plotly_chart(fig, use_container_width=True)
    fig = px.line(
        weekly, x="week_label", y="gmv", color="segment", markers=True,
        color_discrete_map={"Day": "#3b82f6", "Night": "#172554"},
        title="GMV by week",
    )
    fig.update_layout(height=360, xaxis_title="Week ending (IST)", yaxis_title="INR")
    st.plotly_chart(fig, use_container_width=True)

with tabs[4]:
    st.subheader("Free delivery versus control")
    primary = experiment["primary"]
    order_metric = primary["night_orders_per_user"]
    conversion_metric = primary["night_conversion"]
    aov_metric = primary["night_aov_purchasers"]
    margin_metric = primary["night_variable_margin_per_user_itt"]

    exp_kpis = st.columns(4)
    exp_kpis[0].metric(
        "Night orders / assigned user",
        f"{order_metric['free']:.3f} vs {order_metric['control']:.3f}",
        delta=f"{order_metric['lift_pct']:+.1f}% lift",
    )
    exp_kpis[1].metric(
        "Night conversion",
        f"{conversion_metric['free']:.1%} vs {conversion_metric['control']:.1%}",
        help=f"Two-sided test p = {conversion_metric['p']:.3f}",
    )
    exp_kpis[2].metric(
        "Night AOV / purchaser",
        f"₹{aov_metric['free']:.1f} vs ₹{aov_metric['control']:.1f}",
        delta=f"₹{aov_metric['diff']:+.1f}",
    )
    exp_kpis[3].metric(
        "Variable margin / assigned user",
        f"₹{margin_metric['free']:.1f} vs ₹{margin_metric['control']:.1f}",
        delta=f"₹{margin_metric['diff']:+.1f}",
    )
    exp_left, exp_right = st.columns(2)
    with exp_left:
        summary = pd.DataFrame([
            {"Metric": "Night orders / assigned user", "Free delivery": order_metric["free"],
             "Control": order_metric["control"], "p-value": order_metric["p"]},
            {"Metric": "Night conversion", "Free delivery": conversion_metric["free"],
             "Control": conversion_metric["control"], "p-value": conversion_metric["p"]},
            {"Metric": "Purchaser AOV", "Free delivery": aov_metric["free"],
             "Control": aov_metric["control"], "p-value": aov_metric["p"]},
            {"Metric": "Variable margin / user", "Free delivery": margin_metric["free"],
             "Control": margin_metric["control"], "p-value": margin_metric["p"]},
        ])
        st.dataframe(summary.style.format({
            "Free delivery": "{:.3f}", "Control": "{:.3f}", "p-value": "{:.3g}"
        }), use_container_width=True, hide_index=True)
    with exp_right:
        fig = px.line(
            weekly_experiment, x="exp_week", y="orders_per_user",
            color="experiment_group", markers=True,
            color_discrete_map={"free_delivery": "#2563eb", "control": "#64748b"},
            title="Night orders per assigned user by experiment week",
        )
        fig.update_layout(height=360, xaxis_title="Experiment week", yaxis_title="Orders / user")
        st.plotly_chart(fig, use_container_width=True)

    novelty = experiment["novelty"]
    st.info(
        f"Weekly lift declined from {novelty['first_two_weeks_lift_pct']:.1f}% "
        f"in weeks 1–2 to {novelty['last_two_weeks_lift_pct']:.1f}% in weeks 7–8. "
        "The eight-week window is short, so this is evidence of decay rather than proof "
        "of a permanent steady-state effect."
    )
    with st.expander("Randomisation balance and statistical details"):
        st.json(experiment["balance"])
        st.json(primary)

with tabs[5]:
    st.subheader("The 12 business answers")
    labels = {
        "Q1_delivered_orders_all_16_weeks": ("Q1", "Delivered orders after cleaning"),
        "Q2_net_gmv_by_city_since_launch": ("Q2", "Net GMV by city since launch"),
        "Q3_night_share_pct_since_launch": ("Q3", "Night share since launch"),
        "Q4_aov_since_launch": ("Q4", "AOV: night versus day"),
        "Q5_on_time_pct_since_launch": ("Q5", "On-time delivery: night versus day"),
        "Q6_contribution_margin_per_order_since_launch": ("Q6", "Contribution margin per order"),
        "Q7_city_most_negative_margin_per_night_order": ("Q7", "Most negative night-margin city"),
        "Q8_night_repeat_rate_pct": ("Q8", "Night repeat rate"),
        "Q9_refund_rate_pct_since_launch": ("Q9", "Refund rate: night versus day"),
        "Q10_duplicate_rows_removed": ("Q10", "Duplicate rows removed"),
        "Q11_raw_utc_rows": ("Q11", "Raw UTC timestamp rows"),
        "Q12_experiment_night_orders_per_assigned_user": ("Q12", "Experiment night orders per assigned user"),
    }
    rows = []
    for key, (number, question) in labels.items():
        value = answers.get(key, "Not available")
        rows.append({
            "Question": number,
            "Business question": question,
            "Answer": json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value,
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption("The SQL queries that reproduce the answers are in the sql/ folder.")

with tabs[6]:
    st.subheader("Filtered order-level detail")
    st.caption("Customer identifiers are pseudonymous dataset IDs. Download only for permitted internal analysis.")
    detail_columns = [
        "order_id", "customer_id", "city", "created_at_ist", "hour_ist", "hour_band",
        "experiment_group", "gmv", "discount", "delivery_fee", "delivered_minutes",
        "promised_minutes",
    ]
    detail = f_delivered.copy()
    if len(f_enriched):
        margin_columns = [
            c for c in ["order_id", "rider_cost_per_order", "packaging_cost",
                        "night_store_cost", "total_margin"] if c in f_enriched.columns
        ]
        detail = detail.merge(
            f_enriched[margin_columns], on="order_id", how="left", suffixes=("", "_margin")
        )
        detail_columns += [c for c in margin_columns[1:] if c in detail.columns]
    display_columns = [c for c in detail_columns if c in detail.columns]
    max_rows = st.select_slider(
        "Maximum rows to display", options=[100, 250, 500, 1000, 2500], value=500
    )
    st.dataframe(detail[display_columns].head(max_rows), use_container_width=True, hide_index=True)
    st.download_button(
        "Download filtered order rows as CSV",
        data=detail[display_columns].to_csv(index=False).encode("utf-8"),
        file_name="zippto_filtered_orders.csv",
        mime="text/csv",
    )

    st.subheader("Night-store fixed-cost allocation")
    grid = store_nights.copy()
    if "date_ist" in grid:
        grid["date_ist"] = pd.to_datetime(grid["date_ist"], errors="coerce").dt.date
    group_columns = [c for c in ["city", "store_id"] if c in grid.columns]
    if group_columns:
        aggregations = {}
        for column, operation in [
            ("date_ist", "count"), ("fixed_cost", "sum"),
            ("n_night_orders", "mean"), ("unassigned_cost", "sum"),
        ]:
            if column in grid.columns:
                aggregations[column] = operation
        grid_view = grid.groupby(group_columns).agg(aggregations).reset_index()
        st.dataframe(grid_view, use_container_width=True, hide_index=True)

    with st.expander("Data-cleaning audit"):
        audit_frame = pd.DataFrame([
            {"Check": str(key).replace("_", " ").title(), "Value": value}
            for key, value in cleaning_audit.items()
            if isinstance(value, (int, float, str))
        ])
        st.dataframe(audit_frame, use_container_width=True, hide_index=True)

st.caption(
    "Zippto Night Owl · Synthetic assessment dataset v1.1 · All monetary values in INR · "
    "All order times interpreted in IST."
)
