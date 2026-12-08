"""Report automatici (§23)."""

from .generator import (
    KIND_TITLES,
    REPORT_KINDS,
    build_report,
    morning_time,
    next_morning_briefing,
    report_to_csv,
    report_to_json,
    report_to_pdf,
)

__all__ = [
    "REPORT_KINDS",
    "KIND_TITLES",
    "build_report",
    "morning_time",
    "next_morning_briefing",
    "report_to_csv",
    "report_to_json",
    "report_to_pdf",
]
