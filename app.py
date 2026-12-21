"""Zippto Night Owl — clean, aggregate-only Streamlit dashboard."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "outputs"

st.set_page_config(
    page_title="Zippto Night Owl | Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Visual style
# ---------------------------------------------------------------------------
INK = "#172033"
MUTED = "#64748b"
LINE = "#e6eaf0"
PANEL = "#f7f8fc"
INDIGO = "#4f46e5"
BLUE = "#0ea5e9"
GREEN = "#059669"
RED = "#e11d48"
AMBER = "#d97706"
NAVY = "#171b3b"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] {{
        font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        color: {INK};
    }}
    .block-container {{max-width: 1380px; padding-top: 1.2rem; padding-bottom: 3rem;}}
    h1, h2, h3 {{color: {INK}; letter-spacing: -0.025em;}}
    h2 {{font-size: 1.35rem;}}
    section[data-testid="stSidebar"] {{
        background: #f8f9fc;
        border-right: 1px solid {LINE};
    }}
    .brand {{
        display:flex; align-items:center; gap:11px;
        padding: 8px 0 18px 0; border-bottom:1px solid {LINE}; margin-bottom:18px;
    }}
    .brand-icon {{
        width:40px; height:40px; border-radius:12px;
        display:flex; align-items:center; justify-content:center;
        color:white; font-size:21px;
        background:linear-gradient(135deg, {NAVY}, {INDIGO});
    }}
    .brand-name {{font-size:1rem; font-weight:800; color:{INK};}}
    .brand-sub {{font-size:.76rem; color:{MUTED}; margin-top:2px;}}
    .hero {{
        background: linear-gradient(120deg, {NAVY} 0%, #302b70 58%, {INDIGO} 100%);
        color:white; border-radius:18px; padding:27px 30px; margin: 2px 0 19px 0;
        box-shadow:0 12px 28px rgba(23,27,59,.13);
    }}
    .hero-kicker {{
        color:#c7d2fe; font-size:.72rem; font-weight:700;
        letter-spacing:.11em; text-transform:uppercase; margin-bottom:9px;
    }}
    .hero-title {{font-size:2rem; line-height:1.16; font-weight:800; color:white;}}
    .hero-copy {{color:#dbe3f4; font-size:.94rem; margin-top:8px; max-width:780px;}}
    .hero-meta {{display:flex; gap:24px; flex-wrap:wrap; margin-top:19px;}}
    .hero-meta-item {{font-size:.8rem; color:#dbe3f4;}}
    .hero-meta-item b {{display:block; color:white; font-size:1.1rem; margin-bottom:1px;}}
    div[data-testid="stMetric"] {{
        background:white; border:1px solid {LINE}; border-radius:13px;
        padding:13px 15px; box-shadow:0 2px 6px rgba(15,23,42,.025);
    }}
    div[data-testid="stMetricLabel"] p {{
        color:{MUTED}; font-size:.72rem; font-weight:700;
        text-transform:uppercase; letter-spacing:.055em;
    }}
    div[data-testid="stMetricValue"] {{font-weight:800; color:{INK};}}
    .section-label {{
        display:flex; align-items:center; gap:9px;
        margin:18px 0 11px 0; padding-bottom:8px;
        border-bottom:1px solid {LINE}; font-size:1.05rem;
        font-weight:750; color:{INK};
    }}
    .section-dot {{width:5px; height:19px; border-radius:8px; background:{INDIGO};}}
    .insight-card {{
        background:white; border:1px solid {LINE}; border-radius:13px;
        padding:15px 16px; min-height:145px;
    }}
    .insight-tag {{
        font-size:.68rem; font-weight:800; letter-spacing:.07em;
        text-transform:uppercase; margin-bottom:9px;
    }}
    .insight-heading {{font-size:1rem; font-weight:750; line-height:1.35; color:{INK};}}
    .insight-copy {{font-size:.82rem; line-height:1.5; color:{MUTED}; margin-top:7px;}}
    .answer-card {{
        background:white; border:1px solid {LINE}; border-radius:12px;
        padding:13px 15px; margin-bottom:10px; min-height:105px;
    }}
    .answer-id {{
        display:inline-block; color:{INDIGO}; background:#eef2ff;
        font-size:.68rem; font-weight:800; padding:3px 8px; border-radius:6px;
    }}
    .answer-question {{font-size:.78rem; color:{MUTED}; margin:8px 0 5px 0;}}
    .answer-value {{font-size:.98rem; font-weight:750; color:{INK}; line-height:1.35;}}
    .footer {{
        margin-top:42px; padding-top:16px; border-top:1px solid {LINE};
        text-align:center; color:{MUTED}; font-size:.78rem;
    }}
    .stTabs [data-baseweb="tab-list"] {{gap:5px; border-bottom:1px solid {LINE};}}
    .stTabs [data-baseweb="tab"] {{padding:10px 14px; font-weight:600;}}
    .stTabs [aria-selected="true"] {{color:{INDIGO} !important;}}
    .stDataFrame {{border:1px solid {LINE}; border-radius:10px; overflow:hidden;}}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
required = [
    "answers.json",
    "cleaning_audit.json",
    "experiment_results.json",
    "experiment_weekly.csv",
    "night_store_fixed_costs.csv",
]
missing = [name for name in required if not (OUT / name).is_file()]
if missing:
    st.error("The dashboard data package is incomplete.")
    st.write("Missing files:")
    st.code("\n".join(f"data/outputs/{name}" for name in missing))
    st.info("Restore the aggregate files listed above and refresh the app.")
    st.stop()


@st.cache_data
def load_json(name: str) -> dict:
    with open(OUT / name, encoding="utf-8") as handle:
        return json.load(handle)


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / name)


answers = load_json("answers.json")
audit = load_json("cleaning_audit.json")
experiment = load_json("experiment_results.json")
weekly = load_csv("experiment_weekly.csv")
store_costs = load_csv("night_store_fixed_costs.csv")

q6 = answers["Q6_contribution_margin_per_order_since_launch"]
q7 = answers["Q7_city_most_negative_margin_per_night_order"]
primary = experiment["primary"]
novelty = experiment["novelty"]


def money(value: float, decimals: int = 1) -> str:
    return f"₹{float(value):,.{decimals}f}"


def section(title: str) -> None:
    st.markdown(
        f'<div class="section-label"><span class="section-dot"></span>{title}</div>',
        unsafe_allow_html=True,
    )


def answer_card(number: str, question: str, value: str) -> None:
    st.markdown(
        f'<div class="answer-card"><span class="answer-id">{number}</span>'
        f'<div class="answer-question">{question}</div>'
        f'<div class="answer-value">{value}</div></div>',
        unsafe_allow_html=True,
    )


PLOT_LAYOUT = dict(
    font=dict(family="DM Sans, sans-serif", color=INK, size=12),
    paper_bgcolor="white",
    plot_bgcolor="white",
    margin=dict(l=24, r=18, t=58, b=35),
    xaxis=dict(showgrid=False, linecolor=LINE, zerolinecolor=LINE),
    yaxis=dict(gridcolor="#edf0f5", zerolinecolor=LINE),
    legend=dict(orientation="h", y=1.12, x=0, bgcolor="rgba(255,255,255,0)"),
    hoverlabel=dict(bgcolor="white", bordercolor=LINE, font=dict(color=INK)),
)


def polish(fig, height: int = 360):
    fig.update_layout(**PLOT_LAYOUT, height=height)
    return fig


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-icon">🌙</div>'
        '<div><div class="brand-name">Zippto Night Owl</div>'
        '<div class="brand-sub">Business analytics · India AI Open</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("**Project overview**")
    st.caption("A 16-week review of night-delivery economics and a free-delivery experiment.")
    st.markdown("---")
    st.markdown("**At a glance**")
    st.metric("Delivered orders", f"{answers['Q1_delivered_orders_all_16_weeks']:,}")
    st.metric("Night order share", f"{answers['Q3_night_share_pct_since_launch']:.2f}%")
    st.metric("Night margin / order", money(q6["night"], 2))
    st.markdown("---")
    st.caption("Night window: 00:00–04:00 IST")
    st.caption("Launch date: 28 September 2026")
    st.markdown(
        "[GitHub repository](https://github.com/rajatk2001/zippto-night-owl-analysis)"
    )
    st.caption("This dashboard uses aggregate outputs only; it does not load order-level data.")


# ---------------------------------------------------------------------------
# Hero and KPI summary
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="hero">
      <div class="hero-kicker">India AI Open · Round 2 · Data Analyst project</div>
      <div class="hero-title">Is night delivery creating value?</div>
      <div class="hero-copy">
        A focused review of Zippto's night-delivery launch and free-delivery experiment.
        Explore the unit economics, city differences and experiment results.
      </div>
      <div class="hero-meta">
        <div class="hero-meta-item"><b>{answers['Q1_delivered_orders_all_16_weeks']:,}</b>delivered orders</div>
        <div class="hero-meta-item"><b>{answers['Q3_night_share_pct_since_launch']:.2f}%</b>night order share</div>
        <div class="hero-meta-item"><b>{money(q6['night'], 2)}</b>night margin / order</div>
        <div class="hero-meta-item"><b>+{primary['night_orders_per_user']['lift_pct']:.1f}%</b>experiment lift</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

kpis = st.columns(5)
kpis[0].metric("Delivered orders", f"{answers['Q1_delivered_orders_all_16_weeks']:,}")
kpis[1].metric("Night share", f"{answers['Q3_night_share_pct_since_launch']:.2f}%")
kpis[2].metric("Day margin / order", money(q6["day"], 2))
kpis[3].metric("Night margin / order", money(q6["night"], 2), delta="Loss-making", delta_color="inverse")
kpis[4].metric("Free-delivery lift", f"+{primary['night_orders_per_user']['lift_pct']:.1f}%")

st.caption("Data period: 3 August–23 November 2026 · Night delivery launched 28 September 2026")
tabs = st.tabs(["Overview", "City economics", "Experiment", "12 answers", "Data quality"])

# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
with tabs[0]:
    section("Three findings to focus on")
    a, b, c = st.columns(3)
    with a:
        st.markdown(
            f"""
            <div class="insight-card">
              <div class="insight-tag" style="color:{RED}">01 · Unit economics</div>
              <div class="insight-heading">Night orders lose {money(abs(q6['night']), 2)} each</div>
              <div class="insight-copy">After allocating fixed night-store costs, day orders earn
              {money(q6['day'], 2)} per order. {q7['city']} has the weakest city-level night margin.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with b:
        st.markdown(
            f"""
            <div class="insight-card">
              <div class="insight-tag" style="color:{AMBER}">02 · Promotion</div>
              <div class="insight-heading">More orders, lower variable margin</div>
              <div class="insight-copy">Free delivery lifted night orders per assigned user by
              {primary['night_orders_per_user']['lift_pct']:.1f}%, but reduced variable margin by
              {money(abs(primary['night_variable_margin_per_user_itt']['diff']), 2)} per assigned user.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c:
        st.markdown(
            f"""
            <div class="insight-card">
              <div class="insight-tag" style="color:{INDIGO}">03 · Sustainability</div>
              <div class="insight-heading">The promotion lift faded</div>
              <div class="insight-copy">Weekly lift moved from {novelty['first_two_weeks_lift_pct']:.1f}%
              in weeks 1–2 to {novelty['last_two_weeks_lift_pct']:.1f}% in weeks 7–8.
              A longer test is needed to establish the steady-state effect.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    section("Night versus day")
    left, right = st.columns(2)
    with left:
        margin_frame = pd.DataFrame([
            {"Period": "Day", "Margin": q6["day"]},
            {"Period": "Night", "Margin": q6["night"]},
        ])
        fig = px.bar(
            margin_frame, x="Period", y="Margin", color="Period",
            color_discrete_map={"Day": GREEN, "Night": RED},
            title="Contribution margin per order",
            text="Margin",
        )
        fig.update_traces(texttemplate="₹%{text:,.1f}", textposition="outside", cliponaxis=False)
        fig.add_hline(y=0, line_color=MUTED, line_dash="dash")
        fig.update_layout(showlegend=False, yaxis_title="INR per order")
        st.plotly_chart(polish(fig), use_container_width=True)
    with right:
        city_frame = pd.DataFrame([
            {"City": name, "Night margin": value}
            for name, value in q7["all_cities"].items()
        ]).sort_values("Night margin")
        fig = px.bar(
            city_frame, x="City", y="Night margin", color="Night margin",
            color_continuous_scale=["#e11d48", "#f59e0b", "#059669"],
            title="Night margin by city",
            text="Night margin",
        )
        fig.update_traces(texttemplate="₹%{text:,.1f}", textposition="outside", cliponaxis=False)
        fig.add_hline(y=0, line_color=MUTED, line_dash="dash")
        fig.update_layout(coloraxis_showscale=False, yaxis_title="INR per order")
        st.plotly_chart(polish(fig), use_container_width=True)

    st.info(
        "Interpretation: the experiment increased night-order frequency, but it did not produce "
        "a statistically significant increase in conversion to night ordering. More volume alone "
        "does not solve the negative unit economics."
    )

# ---------------------------------------------------------------------------
# City economics
# ---------------------------------------------------------------------------
with tabs[1]:
    section("Where night operations perform worst")
    city_frame = pd.DataFrame([
        {"City": name, "Night margin / order": value}
        for name, value in q7["all_cities"].items()
    ]).sort_values("Night margin / order")
    fig = px.bar(
        city_frame, x="City", y="Night margin / order",
        color="Night margin / order",
        color_continuous_scale=["#e11d48", "#f59e0b", "#059669"],
        text="Night margin / order",
        title="Contribution margin per night order by city",
    )
    fig.update_traces(texttemplate="₹%{text:,.2f}", textposition="outside", cliponaxis=False)
    fig.add_hline(y=0, line_color=MUTED, line_dash="dash", annotation_text="Break-even")
    fig.update_layout(coloraxis_showscale=False, yaxis_title="INR per order")
    st.plotly_chart(polish(fig, 390), use_container_width=True)

    gmv_frame = pd.DataFrame([
        {"City": name, "Net GMV": value}
        for name, value in answers["Q2_net_gmv_by_city_since_launch"].items()
    ]).sort_values("Net GMV", ascending=False)
    left, right = st.columns([1.2, 1])
    with left:
        section("Net GMV since launch")
        fig = px.bar(
            gmv_frame, x="City", y="Net GMV", color="City",
            color_discrete_sequence=[INDIGO, BLUE, GREEN, AMBER],
            text="Net GMV", title="Net GMV by city",
        )
        fig.update_traces(texttemplate="₹%{text:.2s}", textposition="outside")
        fig.update_layout(showlegend=False, yaxis_title="INR")
        st.plotly_chart(polish(fig, 340), use_container_width=True)
    with right:
        section("City summary")
        display = city_frame.copy()
        display["Night margin / order"] = display["Night margin / order"].map(lambda x: money(x, 2))
        st.dataframe(display, hide_index=True, use_container_width=True, height=250)

    st.warning(
        f"{q7['city']} is the weakest city at {money(q7['margin_inr'], 2)} per night order. "
        "Treat city-level recommendations as decisions to test against store capacity, rider scheduling "
        "and customer demand—not as automatic closure instructions."
    )

# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------
with tabs[2]:
    section("Free delivery versus control")
    exp_kpis = st.columns(4)
    exp_kpis[0].metric(
        "Night orders / user",
        f"{primary['night_orders_per_user']['free']:.3f}",
        delta=f"+{primary['night_orders_per_user']['lift_pct']:.1f}% vs control",
    )
    exp_kpis[1].metric(
        "Conversion to night",
        f"{primary['night_conversion']['free']:.1%}",
        delta=f"p = {primary['night_conversion']['p']:.3f}",
        delta_color="off",
    )
    exp_kpis[2].metric(
        "Frequency / purchaser",
        f"{primary['night_frequency_purchasers']['free']:.2f}",
        delta=f"+{primary['night_frequency_purchasers']['diff']:.2f} vs control",
    )
    exp_kpis[3].metric(
        "Variable margin / user",
        money(primary["night_variable_margin_per_user_itt"]["diff"], 2),
        delta="Free delivery minus control",
        delta_color="inverse",
    )

    section("Weekly response")
    pivot = weekly.pivot(index="exp_week", columns="experiment_group", values="orders_per_user").sort_index()
    pivot["lift_pct"] = 100 * (pivot["free_delivery"] - pivot["control"]) / pivot["control"]
    left, right = st.columns(2)
    with left:
        weekly_long = weekly.copy()
        weekly_long["Arm"] = weekly_long["experiment_group"].map({
            "free_delivery": "Free delivery", "control": "Control"
        })
        fig = px.line(
            weekly_long, x="exp_week", y="orders_per_user", color="Arm",
            markers=True, line_shape="linear",
            color_discrete_map={"Free delivery": INDIGO, "Control": BLUE},
            title="Night orders per assigned user",
        )
        fig.update_traces(line=dict(width=3))
        fig.update_layout(xaxis_title="Experiment week", yaxis_title="Orders per user")
        st.plotly_chart(polish(fig, 350), use_container_width=True)
    with right:
        lift = pivot.reset_index()
        fig = px.bar(
            lift, x="exp_week", y="lift_pct",
            color="lift_pct",
            color_continuous_scale=["#e11d48", "#f59e0b", "#059669"],
            text="lift_pct",
            title="Weekly lift over control",
        )
        fig.update_traces(texttemplate="%{text:+.1f}%", textposition="outside", cliponaxis=False)
        fig.add_hline(y=0, line_color=MUTED, line_dash="dash")
        fig.update_layout(coloraxis_showscale=False, xaxis_title="Experiment week", yaxis_title="% lift")
        st.plotly_chart(polish(fig, 350), use_container_width=True)

    with st.expander("Statistical details"):
        st.write("Randomisation balance")
        st.json(experiment["balance"])
        st.write("Primary outcomes")
        st.json(primary)

    st.info(
        f"The lift declined from {novelty['first_two_weeks_lift_pct']:.1f}% in weeks 1–2 "
        f"to {novelty['last_two_weeks_lift_pct']:.1f}% in weeks 7–8. "
        "Conversion was not statistically significant; the lift was mainly from frequency "
        "among customers who already ordered at night."
    )

# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------
with tabs[3]:
    section("All 12 business questions")
    answers_list = [
        ("Q1", "Delivered orders · 16 weeks", f"{answers['Q1_delivered_orders_all_16_weeks']:,}"),
        ("Q2", "Net GMV · since launch",
         " · ".join(f"{city}: ₹{value/1e7:.2f} Cr" for city, value in answers["Q2_net_gmv_by_city_since_launch"].items())),
        ("Q3", "Night order share · since launch", f"{answers['Q3_night_share_pct_since_launch']:.2f}%"),
        ("Q4", "Average order value · day vs night",
         f"Day {money(answers['Q4_aov_since_launch']['day'], 0)} · Night {money(answers['Q4_aov_since_launch']['night'], 0)}"),
        ("Q5", "On-time delivery · day vs night",
         f"Day {answers['Q5_on_time_pct_since_launch']['day']}% · Night {answers['Q5_on_time_pct_since_launch']['night']}%"),
        ("Q6", "Contribution margin · day vs night",
         f"Day {money(q6['day'], 2)} · Night {money(q6['night'], 2)}"),
        ("Q7", "Lowest night-margin city",
         f"{q7['city']} · {money(q7['margin_inr'], 2)} per order"),
        ("Q8", "Night repeat rate",
         f"{answers['Q8_night_repeat_rate_pct']}% of {answers['Q8_night_customers']:,} customers"),
        ("Q9", "Refund rate · day vs night",
         f"Day {answers['Q9_refund_rate_pct_since_launch']['day']}% · Night {answers['Q9_refund_rate_pct_since_launch']['night']}%"),
        ("Q10", "Duplicate rows removed", f"{answers['Q10_duplicate_rows_removed']:,}"),
        ("Q11", "Raw rows with UTC timestamps", f"{answers['Q11_raw_utc_rows']:,}"),
        ("Q12", "Experiment lift · night orders per user",
         f"+{answers['Q12_experiment_night_orders_per_assigned_user']['lift_pct']:.2f}%"),
    ]
    for start in range(0, len(answers_list), 3):
        cols = st.columns(3)
        for col, item in zip(cols, answers_list[start:start + 3]):
            with col:
                answer_card(*item)

    st.caption("Metric definitions and reproducibility details are documented in the SQL and source folders.")

# ---------------------------------------------------------------------------
# Data quality and costs
# ---------------------------------------------------------------------------
with tabs[4]:
    section("Cleaning audit")
    audit_keys = [
        ("raw_rows", "Raw rows"),
        ("utc_rows", "UTC timestamp rows"),
        ("ist_rows", "IST timestamp rows"),
        ("rows_with_city_fixed", "City names normalised"),
        ("test_order_rows_removed", "Test rows removed"),
        ("perfect_duplicate_rows_removed", "Perfect duplicates removed"),
        ("order_id_duplicate_rows_removed", "Duplicate order IDs removed"),
        ("cancelled_rows", "Cancelled rows"),
        ("delivered_rows", "Delivered rows kept"),
        ("refund_rows", "Refund rows kept"),
        ("rows_with_missing_delivered_minutes", "Delivered rows missing duration"),
    ]
    audit_frame = pd.DataFrame([
        {"Measure": label, "Count": audit[key]}
        for key, label in audit_keys if key in audit
    ])
    st.dataframe(
        audit_frame.style.format({"Count": "{:,.0f}"}),
        hide_index=True, use_container_width=True,
    )

    section("Night-store fixed-cost allocation")
    st.caption("Store-level aggregate summary; no individual orders or customer identifiers.")
    cost_cols = [c for c in [
        "city", "store_id", "store_nights", "total_fixed",
        "avg_orders_per_night", "avg_per_order_share", "unassigned_cost"
    ] if c in store_costs.columns]
    st.dataframe(
        store_costs[cost_cols].style.format({
            "store_nights": "{:,.0f}",
            "total_fixed": "₹{:,.0f}",
            "avg_orders_per_night": "{:.1f}",
            "avg_per_order_share": "₹{:.2f}",
            "unassigned_cost": "₹{:,.0f}",
        }),
        hide_index=True, use_container_width=True,
    )

    st.caption(
        "Raw CSVs and order-level/customer-level Parquet files are intentionally excluded from "
        "this public dashboard while redistribution permission remains unverified."
    )

st.markdown(
    """
    <div class="footer">
      Zippto Night Owl · India AI Open, Round 2 · Built by Rajat Kumar<br>
      <a href="https://github.com/rajatk2001/zippto-night-owl-analysis" target="_blank">View source on GitHub</a>
    </div>
    """,
    unsafe_allow_html=True,
)
