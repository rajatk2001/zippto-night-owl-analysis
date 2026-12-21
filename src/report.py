"""Generate the full analytical PDF and the one-page CFO memo PDF."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .config import FIGURES, OUTPUTS, REPORTS

NAVY = colors.HexColor("#0f172a")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
BORDER = colors.HexColor("#cbd5e1")
GREEN = colors.HexColor("#047857")
ROSE = colors.HexColor("#be123c")

# Default PDF fonts lack the rupee glyph. Use 'Rs.' in PDF strings so the
# figure character always renders; the Streamlit app and the raw answer
# JSON keep the Rs. symbol.
R = "Rs."


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("Heading0", parent=ss["Heading1"], fontSize=20, spaceAfter=10, textColor=NAVY))
    ss.add(ParagraphStyle("H2", parent=ss["Heading2"], fontSize=14, textColor=NAVY, spaceBefore=12, spaceAfter=6))
    ss.add(ParagraphStyle("H3", parent=ss["Heading3"], fontSize=11.5, textColor=SLATE, spaceBefore=8, spaceAfter=4))
    ss.add(ParagraphStyle("Body2", parent=ss["BodyText"], fontSize=10.5, leading=14, textColor=SLATE, spaceAfter=6))
    ss.add(ParagraphStyle("Small", parent=ss["BodyText"], fontSize=9, leading=11.5, textColor=MUTED))
    ss.add(ParagraphStyle("Cap", parent=ss["BodyText"], fontSize=8.5, leading=10, textColor=MUTED, alignment=1))
    return ss


def _para(text: str, style) -> Paragraph:
    return Paragraph(text, style)


def _table(rows: Iterable[list], col_widths=None, header_bg=NAVY, zebra=True):
    rows = list(rows)
    t = Table(rows, colWidths=col_widths, hAlign="LEFT", repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.3, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if zebra:
        for i in range(1, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f8fafc")))
    t.setStyle(TableStyle(style))
    return t


def build_full_report() -> Path:
    ss = _styles()
    with open(OUTPUTS / "answers.json") as fh:
        ans = json.load(fh)
    with open(OUTPUTS / "cleaning_audit.json") as fh:
        audit = json.load(fh)
    with open(OUTPUTS / "experiment_results.json") as fh:
        exp = json.load(fh)

    out = REPORTS / "zippto_night_owl_full_report.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=1.8*cm, bottomMargin=1.8*cm,
                            title="Zippto Night Owl — Analytical Report")

    story = []
    story.append(_para("Zippto Night Owl — Analytical Report", ss["Heading0"]))
    story.append(_para(
        "Data: Zippto Night Owl v1.1 (synthetic, India AI Open). Scope: 16 weeks "
        "from 3 Aug 2026, night delivery launched 28 Sep 2026. Author: Rajat Kumar. "
        "Reproducible from <font face='Courier'>src/</font>.", ss["Body2"]))

    story.append(_para("Executive summary", ss["H2"]))
    story.append(_para(
        "After cleaning, Zippto delivered "
        f"<b>{ans['Q1_delivered_orders_all_16_weeks']:,}</b> orders across 16 weeks. "
        f"Since the night launch on 28 Sep, {ans['Q3_night_share_pct_since_launch']}% of orders were placed "
        "between 00:00 and 04:00 IST. Night operations are "
        "<b>loss-making per order</b> once the fixed night-store cost is allocated: "
        f"<b>Rs.{ans['Q6_contribution_margin_per_order_since_launch']['night']:.1f}</b> per night order "
        f"versus <b>Rs.{ans['Q6_contribution_margin_per_order_since_launch']['day']:.1f}</b> per day order. "
        "The pattern is worst in "
        f"<b>{ans['Q7_city_most_negative_margin_per_night_order']['city']}</b> "
        f"(Rs.{ans['Q7_city_most_negative_margin_per_night_order']['margin_inr']:.1f}/order) "
        "and least bad in Bengaluru.",
        ss["Body2"]))
    p = exp["primary"]
    nov = exp["novelty"]
    story.append(_para(
        "The free-delivery experiment produced a statistically significant "
        f"<b>+{p['night_orders_per_user']['lift_pct']:.1f}% lift in night orders per assigned user</b> "
        f"(p≈{p['night_orders_per_user']['p']:.1e}), but the lift came from existing night buyers ordering more often "
        f"(frequency +{p['night_frequency_purchasers']['diff']:.2f} orders per purchaser, p≈{p['night_frequency_purchasers']['p']:.1e}) "
        f"rather than from new converts (conversion p≈{p['night_conversion']['p']:.2f}). "
        f"ITT variable margin per assigned user <b>fell by Rs.{abs(p['night_variable_margin_per_user_itt']['diff']):.1f}</b> "
        f"(p≈{p['night_variable_margin_per_user_itt']['p']:.1e}), and the lift showed severe novelty decay — "
        f"<b>+{nov['first_two_weeks_lift_pct']:.1f}% in weeks 1–2 → +{nov['last_two_weeks_lift_pct']:.1f}% in weeks 7–8</b>. "
        "Recommendation: wind down the night operation in Hyderabad and Gurugram, keep a small Bengaluru pilot, "
        "and sunset the blanket free-delivery promotion.",
        ss["Body2"]))

    story.append(_para("1. Methodology", ss["H2"]))
    story.append(_para(
        "All analysis runs from the files under <font face='Courier'>src/</font>, which read "
        "<font face='Courier'>data/raw/</font> (never mutated) and write "
        "<font face='Courier'>data/clean/</font> and <font face='Courier'>data/outputs/</font>. Parallel SQL "
        "queries under <font face='Courier'>sql/</font> reproduce every numeric answer via DuckDB. "
        "Night = orders placed 00:00–04:00 IST. Since launch = orders with "
        "<font face='Courier'>created_at_ist ≥ 2026-09-28 00:00 IST</font>. "
        "Only DELIVERED orders are used for business metrics; REFUNDED rows feed Q9 only; "
        "CANCELLED rows are excluded.", ss["Body2"]))

    story.append(_para("2. Data quality audit", ss["H2"]))
    story.append(_para(
        "Before/after counts from <font face='Courier'>data/outputs/cleaning_audit.json</font>:", ss["Body2"]))
    audit_rows = [["Metric", "Count"]]
    labels = {
        "raw_rows": "Raw rows (orders.csv)",
        "utc_rows": "Rows with UTC timestamp (source=legacy_pos)",
        "ist_rows": "Rows with IST timestamp (source=app)",
        "rows_with_city_fixed": "Rows whose city spelling was normalised",
        "unknown_city_rows": "Rows with unknown city after mapping",
        "test_order_rows_removed": "Test order rows removed",
        "perfect_duplicate_rows_removed": "Perfect duplicate rows removed",
        "order_id_duplicate_rows_removed": "Same-order_id duplicate rows removed",
        "cancelled_rows": "CANCELLED rows (excluded)",
        "delivered_rows": "DELIVERED rows kept",
        "refund_rows": "REFUNDED rows kept",
        "rows_with_missing_delivered_minutes": "Delivered rows with missing delivered_minutes",
    }
    for k, label in labels.items():
        audit_rows.append([label, f"{audit[k]:,}"])
    story.append(_table(audit_rows, col_widths=[11*cm, 4*cm]))
    story.append(_para(
        "Notes. (1) The UTC/IST distinction is strict by source_system, matching the file conventions: "
        "legacy_pos rows carry an explicit 'Z' suffix and are shifted by +5:30. "
        "(2) 'Duplicate rows removed' = 1,127 perfect duplicates + 2,558 same-order_id duplicates = 3,685 (Q10). "
        "(3) No row had a missing delivered_minutes after keeping only DELIVERED orders. "
        "(4) The cost sheet's night-store fixed cost is applied only to night-enabled stores and only since launch; "
        "the full store-night grid is in <font face='Courier'>data/outputs/night_store_fixed_costs.csv</font>.",
        ss["Small"]))

    story.append(_para("3. The 12 business answers", ss["H2"]))
    cell = ParagraphStyle("Cell", parent=ss["BodyText"], fontSize=9.5, leading=12, textColor=SLATE)
    rows = [["#", "Question", "Answer"]]
    answer_table = [
        ("Q1", "Delivered orders, 16 weeks", f"{ans['Q1_delivered_orders_all_16_weeks']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)",
         " · ".join(f"{c} Rs.{v/1e7:.2f} Cr" for c, v in ans["Q2_net_gmv_by_city_since_launch"].items())),
        ("Q3", "Night order share since launch", f"{ans['Q3_night_share_pct_since_launch']}%"),
        ("Q4", "AOV night vs day since launch",
         f"Day Rs.{ans['Q4_aov_since_launch']['day']:.1f} · Night Rs.{ans['Q4_aov_since_launch']['night']:.1f}"),
        ("Q5", "On-time % night vs day since launch",
         f"Day {ans['Q5_on_time_pct_since_launch']['day']}% · Night {ans['Q5_on_time_pct_since_launch']['night']}%"),
        ("Q6", "Contribution margin / order (with fixed cost)",
         f"Day Rs.{ans['Q6_contribution_margin_per_order_since_launch']['day']:.1f} · "
         f"Night Rs.{ans['Q6_contribution_margin_per_order_since_launch']['night']:.1f}"),
        ("Q7", "City with most negative night margin / order",
         f"{ans['Q7_city_most_negative_margin_per_night_order']['city']}, "
         f"Rs.{ans['Q7_city_most_negative_margin_per_night_order']['margin_inr']:.1f}/order"),
        ("Q8", "Night repeat rate (≥2 orders)",
         f"{ans['Q8_night_repeat_rate_pct']}% of {ans['Q8_night_customers']:,} night customers"),
        ("Q9", "Refund rate night vs day since launch",
         f"Day {ans['Q9_refund_rate_pct_since_launch']['day']}% · "
         f"Night {ans['Q9_refund_rate_pct_since_launch']['night']}%"),
        ("Q10", "Duplicate order rows removed",
         f"{ans['Q10_duplicate_rows_removed']:,} (1,127 perfect + 2,558 same-order_id)"),
        ("Q11", "Raw rows stamped in UTC", f"{ans['Q11_raw_utc_rows']:,}"),
        ("Q12", "Free vs control: night orders / assigned user",
         f"Free {ans['Q12_experiment_night_orders_per_assigned_user']['free_delivery']:.3f} · "
         f"Control {ans['Q12_experiment_night_orders_per_assigned_user']['control']:.3f} · "
         f"Lift +{ans['Q12_experiment_night_orders_per_assigned_user']['lift_pct']}%"),
    ]
    for q, qq, aa in answer_table:
        rows.append([q, Paragraph(qq, cell), Paragraph(aa, cell)])
    story.append(_table(rows, col_widths=[1.2*cm, 6.5*cm, 8.8*cm]))
    story.append(_para(
        "Each answer has a Python version in <font face='Courier'>src/metrics.py</font> and a SQL version in "
        "<font face='Courier'>sql/01_question_answers.sql</font> (Q6/Q7 in <font face='Courier'>sql/02_unit_economics.sql</font>). "
        "SQL and Python agree on all twelve, cross-checked by <font face='Courier'>src/validate_sql.py</font>.", ss["Small"]))

    story.append(_para("4. Unit economics", ss["H2"]))
    story.append(_para(
        "Per-order net revenue is 22% of (GMV − discount) plus the delivery fee. "
        "From that we deduct rider cost (varies by hour; Rs.58 between 00:00 and 03:59 IST, Rs.42 at 04:00–05:59 and "
        "22:00–23:59, Rs.34 elsewhere), packaging Rs.7, and an allocated share of the fixed night-store cost (Rs.2,300 per "
        "night-enabled store per night, split across the night orders that store took that night; a night-enabled "
        "store with zero orders would leave the full Rs.2,300 unassigned). Across the entire post-launch window every "
        "night-enabled store received at least one night order every night — the unassigned cost pool is Rs.0.",
        ss["Body2"]))
    cm_ans = ans["Q6_contribution_margin_per_order_since_launch"]
    cm_rows = [["Segment", "Margin per order"],
               ["Day", f"Rs.{cm_ans['day']:.2f}"],
               ["Night", f"Rs.{cm_ans['night']:.2f}"]]
    story.append(_table(cm_rows, col_widths=[6*cm, 6*cm]))
    story.append(Spacer(1, 6))
    story.append(Image(str(FIGURES / "margin_by_hour.png"), width=16*cm, height=7*cm))
    story.append(_para("Figure 1. Contribution margin per order by hour. Night hours are consistently loss-making.", ss["Cap"]))
    story.append(Spacer(1, 6))
    story.append(Image(str(FIGURES / "city_margin.png"), width=16*cm, height=7.5*cm))
    story.append(_para("Figure 2. Margin by city shows Hyderabad and Gurugram carry the worst night economics.", ss["Cap"]))

    city_rows = [["City", "Night margin / order", "Delta vs best city"]]
    best = max(ans["Q7_city_most_negative_margin_per_night_order"]["all_cities"].values())
    for c, v in ans["Q7_city_most_negative_margin_per_night_order"]["all_cities"].items():
        city_rows.append([c, f"Rs.{v:.2f}", f"Rs.{v - best:+.2f}"])
    story.append(Spacer(1, 6))
    story.append(_table(city_rows, col_widths=[4.5*cm, 5*cm, 5*cm]))
    story.append(_para(
        "Interpretation. Night AOV (Rs."
        f"{ans['Q4_aov_since_launch']['night']:.0f}) is 17% lower than day (Rs.{ans['Q4_aov_since_launch']['day']:.0f}), "
        "rider cost is 71% higher at night (Rs.58 vs Rs.34), and every order carries a share of the Rs.2,300/store/night fixed "
        "cost. The three effects stack to turn a Rs.97 margin into a −Rs.22 margin. Hyderabad and Gurugram are worst because "
        "they run the lowest night volume, which raises the per-order share of the fixed cost. The refund rate is also higher at night "
        f"({ans['Q9_refund_rate_pct_since_launch']['night']}% vs {ans['Q9_refund_rate_pct_since_launch']['day']}%), compounding the gap.",
        ss["Body2"]))

    story.append(_para("5. Experiment analysis (free delivery vs control)", ss["H2"]))
    bal = exp["balance"]
    story.append(_para(
        "<b>5.1 Randomisation balance.</b> The arms are nearly equal in size "
        f"({bal['group_sizes'].get('free_delivery', 0):,} free vs "
        f"{bal['group_sizes'].get('control', 0):,} control), and the city split is balanced "
        f"(χ² = {bal['chi2_city']['chi2']:.2f}, p ≈ {bal['chi2_city']['p']:.3f}). "
        f"Mean signup dates differ by less than a day between arms. No re-weighting needed.",
        ss["Body2"]))

    p = exp["primary"]
    primary_rows = [["Metric", "Free", "Control", "Diff", "95% CI", "p"]]
    primary_rows.append(["Night orders / user (ITT)",
                         f"{p['night_orders_per_user']['free']:.3f}",
                         f"{p['night_orders_per_user']['control']:.3f}",
                         f"{p['night_orders_per_user']['diff']:+.3f}",
                         f"[{p['night_orders_per_user']['ci95_low']:.3f}, {p['night_orders_per_user']['ci95_high']:.3f}]",
                         f"{p['night_orders_per_user']['p']:.2e}"])
    primary_rows.append(["Conversion (any night order)",
                         f"{100*p['night_conversion']['free']:.2f}%",
                         f"{100*p['night_conversion']['control']:.2f}%",
                         f"{100*(p['night_conversion']['free']-p['night_conversion']['control']):+.2f}pp",
                         "—", f"{p['night_conversion']['p']:.3f}"])
    primary_rows.append(["Night AOV (purchasers)",
                         f"Rs.{p['night_aov_purchasers']['free']:.1f}",
                         f"Rs.{p['night_aov_purchasers']['control']:.1f}",
                         f"Rs.{p['night_aov_purchasers']['diff']:+.1f}",
                         f"[Rs.{p['night_aov_purchasers']['ci95_low']:.1f}, Rs.{p['night_aov_purchasers']['ci95_high']:.1f}]",
                         f"{p['night_aov_purchasers']['p']:.3f}"])
    primary_rows.append(["Night frequency (purchasers)",
                         f"{p['night_frequency_purchasers']['free']:.2f}",
                         f"{p['night_frequency_purchasers']['control']:.2f}",
                         f"{p['night_frequency_purchasers']['diff']:+.2f}",
                         f"[{p['night_frequency_purchasers']['ci95_low']:.2f}, {p['night_frequency_purchasers']['ci95_high']:.2f}]",
                         f"{p['night_frequency_purchasers']['p']:.2e}"])
    primary_rows.append(["Variable margin / user (ITT)",
                         f"Rs.{p['night_variable_margin_per_user_itt']['free']:.2f}",
                         f"Rs.{p['night_variable_margin_per_user_itt']['control']:.2f}",
                         f"Rs.{p['night_variable_margin_per_user_itt']['diff']:+.2f}",
                         f"[Rs.{p['night_variable_margin_per_user_itt']['ci95_low']:.1f}, Rs.{p['night_variable_margin_per_user_itt']['ci95_high']:.1f}]",
                         f"{p['night_variable_margin_per_user_itt']['p']:.2e}"])
    story.append(_table(primary_rows, col_widths=[4.3*cm, 2.2*cm, 2.2*cm, 2.0*cm, 3.0*cm, 2.0*cm]))

    story.append(Spacer(1, 6))
    story.append(_para(
        "<b>5.2 What drives the lift?</b> Free delivery does not materially convert new customers to night ordering "
        "(+0.35 pp, p ≈ 0.38) and does not change basket size (ΔAOV −Rs.0.4, p ≈ 0.88). It increases how often existing "
        "night buyers order (+0.40 night orders per purchaser, p ≈ 2e-29).",
        ss["Body2"]))

    story.append(Image(str(FIGURES / "experiment_weekly.png"), width=16*cm, height=7*cm))
    story.append(_para("Figure 3. Weekly night orders per assigned user by arm.", ss["Cap"]))
    story.append(Spacer(1, 4))
    story.append(Image(str(FIGURES / "experiment_lift.png"), width=16*cm, height=6.5*cm))
    story.append(_para(
        f"Figure 4. Weekly % lift (free − control) / control. Week 1 +{nov['first_two_weeks_lift_pct']:.0f}% → "
        f"week 8 +{nov['last_two_weeks_lift_pct']:.0f}%: the response decays sharply over eight weeks.",
        ss["Cap"]))

    story.append(_para(
        "<b>5.3 Novelty effect and ITT economics.</b> The cumulative ITT margin impact is "
        f"roughly −Rs.{abs(p['night_variable_margin_per_user_itt']['diff'])*bal['group_sizes'].get('free_delivery', 0)/1e5:.1f} lakh across the free arm "
        "over eight weeks (variable margin only — the fixed night-store cost is not caused by any one customer). "
        "The trajectory suggests the incremental volume is pulled forward from later weeks rather than added. "
        "A longer post-period test would be needed to size the true steady-state effect.",
        ss["Body2"]))

    story.append(_para("6. Business recommendations", ss["H2"]))
    recs = [
        ("Close or pilot the worst city-nights.",
         "Hyderabad (Rs.−52/order) and Gurugram (Rs.−51/order) carry the worst night economics and the smallest night volume. "
         "The honest options are to close night operations in both, or to cut night-enabled stores from four to one per city "
         "and reassess after four weeks with the revised fixed-cost base."),
        ("Keep a single Bengaluru pilot.",
         "Bengaluru's night margin (Rs.−1.8/order) is close to break-even. A right-sized, data-tracked pilot there is the "
         "cheapest way to keep learning about demand before deciding on a larger rollout."),
        ("Sunset the blanket free-delivery promotion.",
         "The ITT lift is real (+14.9%) but the ITT variable margin is −Rs.12.5 per assigned user. Novelty decay suggests the "
         "steady-state effect is near zero. Replace with a targeted offer (new night customers only, capped to the first two "
         "orders) that we can measure in a follow-up test."),
        ("Investigate the night refund gap.",
         f"Night refund rate ({ans['Q9_refund_rate_pct_since_launch']['night']}%) is "
         f"{ans['Q9_refund_rate_pct_since_launch']['night']/ans['Q9_refund_rate_pct_since_launch']['day']:.1f}× the day rate "
         f"({ans['Q9_refund_rate_pct_since_launch']['day']}%). Pull the top refund reasons by hour and store before closing "
         "any location — a fixable packaging or restaurant handoff could change the economics."),
    ]
    for title, body in recs:
        story.append(_para(f"<b>{title}</b>", ss["H3"]))
        story.append(_para(body, ss["Body2"]))

    story.append(_para("7. Limitations and caveats", ss["H2"]))
    story.append(_para(
        "• The dataset covers 16 weeks and only 8 of them post-launch. Seasonal effects (festivals, exam weeks) can shift "
        "night demand and we cannot adjust for them. "
        "• The cost sheet gives one gross margin rate (22%) across all cities and cuisines, which oversimplifies. "
        "• The 'night order' definition (00:00–04:00 IST) is applied by order creation time. Delivery minutes that push the order into "
        "04:00+ are still counted as night for cost and KPI purposes, which matches the brief. "
        "• The experiment arms were assigned on 28 Sep 2026 and the free-delivery incentive remains live for the entire post-launch window, so the novelty decay reflects behavioural adaptation, not withdrawal. "
        "• Streamlit's filters support the three main slicers (city, hour band, experiment arm) but do not re-run the margin calculation "
        "if you slice to a subset that leaves an entire night without orders; the per-order fixed share stays at the full-grid value.",
        ss["Body2"]))

    doc.build(story)
    return out


def build_cfo_memo() -> Path:
    ss = _styles()
    with open(OUTPUTS / "answers.json") as fh:
        ans = json.load(fh)
    with open(OUTPUTS / "experiment_results.json") as fh:
        exp = json.load(fh)

    out = REPORTS / "zippto_night_owl_cfo_memo.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=1.8*cm, rightMargin=1.8*cm,
                            topMargin=1.6*cm, bottomMargin=1.6*cm,
                            title="Night Owl — CFO Memo")
    story = []
    p = exp["primary"]
    nov = exp["novelty"]

    story.append(_para("Zippto Night Owl — One-page memo for the CFO", ss["Heading0"]))
    story.append(_para(
        "From: Data Analyst · To: CFO · Date: 21 Dec 2026 · Subject: Night-delivery economics and free-delivery promo",
        ss["Small"]))
    story.append(Spacer(1, 6))

    story.append(_para("Decision", ss["H2"]))
    story.append(_para(
        "Wind down night operations in Hyderabad and Gurugram, downsize Bengaluru and Mumbai to a single pilot store each, "
        "and end the blanket free-delivery promotion when its current period closes. "
        "Review in eight weeks against a new experiment on a targeted first-order incentive.",
        ss["Body2"]))

    story.append(_para("The three strongest pieces of evidence", ss["H2"]))
    body_cell = ParagraphStyle("BodyCell", parent=ss["BodyText"], fontSize=9, leading=12, textColor=SLATE)
    source_cell = ParagraphStyle("SourceCell", parent=ss["BodyText"], fontSize=8.5, leading=11, textColor=MUTED)
    evidence_rows = [["#", "Evidence", "Source"]]
    evidence_rows.append([
        "1",
        Paragraph(
            "Every night order destroys an average of "
            f"Rs.{abs(ans['Q6_contribution_margin_per_order_since_launch']['night']):.1f} after the fixed night-store cost; "
            f"day orders earn Rs.{ans['Q6_contribution_margin_per_order_since_launch']['day']:.1f}. "
            "Hyderabad is worst at "
            f"Rs.{ans['Q7_city_most_negative_margin_per_night_order']['margin_inr']:.1f}/order.",
            body_cell),
        Paragraph("Q6, Q7 (<font face='Courier'>src/metrics.py</font>)", source_cell),
    ])
    evidence_rows.append([
        "2",
        Paragraph(
            "The free-delivery arm placed +14.9% more night orders per assigned user (p &asymp; 1e-10), but ITT variable margin "
            f"fell by Rs.{abs(p['night_variable_margin_per_user_itt']['diff']):.1f}/user (p &lt; 1e-47). The lift came from "
            "frequency among existing night buyers, not new converts (conversion p &asymp; 0.38).",
            body_cell),
        Paragraph("Experiment (<font face='Courier'>src/experiment.py</font>)", source_cell),
    ])
    evidence_rows.append([
        "3",
        Paragraph(
            f"The lift decayed from +{nov['first_two_weeks_lift_pct']:.0f}% in weeks 1-2 to +{nov['last_two_weeks_lift_pct']:.0f}% "
            "in weeks 7-8. The incremental volume is likely pulled forward rather than added.",
            body_cell),
        Paragraph("Weekly experiment table", source_cell),
    ])
    story.append(_table(evidence_rows, col_widths=[0.8*cm, 11.2*cm, 5*cm]))

    story.append(_para("Risks", ss["H2"]))
    story.append(_para(
        "• <b>Brand risk.</b> Pulling a flagship night launch after eight weeks can read as a retreat. Frame the decision "
        "as a pilot that learned fast and keeps a Bengaluru foothold.<br/>"
        "• <b>Rider earnings.</b> About 30 riders per city are tagged to night shifts. Transition them to day shifts first "
        "and communicate the reason.<br/>"
        "• <b>Experiment steady state.</b> Eight weeks is short. A longer post-period could reveal a residual effect we do not see here; "
        "the targeted test proposed below quantifies that.<br/>"
        "• <b>Refund driver.</b> Night refund rate is "
        f"{ans['Q9_refund_rate_pct_since_launch']['night']/ans['Q9_refund_rate_pct_since_launch']['day']:.1f}× day. "
        "If a fixable cause (packaging, specific restaurant partner) is behind it, closing cities too fast hides a cheap win.",
        ss["Body2"]))

    story.append(_para("Recommended next actions (this week)", ss["H2"]))
    story.append(_para(
        "1. <b>Freeze</b> the blanket free-delivery promo at month end. "
        "2. <b>Close</b> Hyderabad and Gurugram night operations in the next pay cycle; retain one night-enabled store in "
        "Bengaluru and one in Mumbai. "
        "3. <b>Investigate</b> the top five refund reasons by store-hour over the last four weeks. "
        "4. <b>Design</b> a four-week targeted experiment: free delivery for a customer's first two night orders only, "
        "Bengaluru and Mumbai pilot stores. Measure ITT night orders and variable margin per assigned user. "
        "5. <b>Report</b> to the CFO at the four-week mark with the new metrics side-by-side.",
        ss["Body2"]))

    doc.build(story)
    return out


def main() -> None:
    p1 = build_full_report()
    p2 = build_cfo_memo()
    print("wrote", p1)
    print("wrote", p2)


if __name__ == "__main__":
    main()
