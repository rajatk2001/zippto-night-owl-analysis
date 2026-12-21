"""Shared constants and paths for the Zippto Night Owl project."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"
OUTPUTS = DATA / "outputs"
FIGURES = ROOT / "figures"
REPORTS = ROOT / "reports"

for _p in (CLEAN, OUTPUTS, FIGURES, REPORTS):
    _p.mkdir(parents=True, exist_ok=True)

# Business definitions from questions.md and cost_sheet.json.
NIGHT_START_HOUR = 0           # 00:00 IST inclusive
NIGHT_END_HOUR = 4             # 04:00 IST exclusive
LAUNCH_DATE = "2026-09-28"     # Night delivery launched (IST)
IST_OFFSET_HOURS = 5.5

GROSS_MARGIN_ON_GOODS = 0.22
PACKAGING_COST_PER_ORDER = 7.0
NIGHT_STORE_COST_PER_STORE_PER_NIGHT = 2300.0

# Canonical city mapping. All unknowns pass through unchanged (and show up in audit).
CITY_CANONICAL = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
