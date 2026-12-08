"""Fase 4 — report automatici (§23): contenuti, export, orari."""

import csv
import io
import json
from datetime import datetime, timezone

import pytest

from backend.app.reports import (
    build_report,
    morning_time,
    next_morning_briefing,
    report_to_csv,
    report_to_json,
    report_to_pdf,
)


def test_morning_report_has_timestamps_and_nd_sections():
    report = build_report("morning")
    assert report["kind"] == "morning"
    assert report["title"] == "Morning Briefing"
    assert report["generated_at_utc"]
    assert report["generated_at_europe_rome"]
    assert report["generated_at_america_new_york"]
    assert "N/D" in str(report["sections"]["sources"])
    assert "N/D" in str(report["sections"]["committee_votes"])
    assert "N/D" in str(report["sections"]["performance"])


def test_report_includes_real_inputs():
    report = build_report(
        "weekly",
        sources=[{"source_id": "ecb", "status": "connected", "last_valid_at": "2026-12-08T00:00:00Z", "latency_ms": 123}],
        committee_tallies=[{"proposal_id": "p1", "consensus": "bullish", "mean_score": 1.0, "quorum_met": True, "dissents": ["CRO"], "vetoes": {}}],
        performance_modes={"PAPER": {"n_trades": 2, "win_rate_pct": 50.0, "profit_factor": 1.5, "expectancy": 10.0}},
        signals=[{"signal_id": "s1", "symbol": "XAUUSD", "direction": "LONG", "state": "APPROVED"}],
    )
    assert report["sections"]["sources"][0]["source_id"] == "ecb"
    assert report["sections"]["committee_votes"][0]["consensus"] == "bullish"
    assert report["sections"]["performance"]["PAPER"]["n_trades"] == 2
    assert report["sections"]["signals"][0]["signal_id"] == "s1"


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        build_report("nope")


def test_json_and_csv_round_trip():
    report = build_report(
        "closing",
        sources=[{"source_id": "ecb", "status": "connected", "last_valid_at": None, "latency_ms": 5}],
    )
    parsed = json.loads(report_to_json(report))
    assert parsed["kind"] == "closing"
    rows = list(csv.DictReader(io.StringIO(report_to_csv(report))))
    assert rows and rows[0]["section"] == "sources"
    assert rows[0]["value"] in ("ecb",)


def test_pdf_available_with_reportlab():
    # Fase 5: reportlab installata -> PDF reale (byte %PDF), non 501.
    # Se reportlab manca, report_to_pdf ritorna None (PDF = NOT RUN).
    pdf = report_to_pdf(build_report("morning"))
    assert pdf is not None
    assert pdf[:4] == b"%PDF"


def test_morning_time_default_and_next_run():
    assert morning_time() == "07:00"
    now = datetime(2026, 12, 8, 5, 0, tzinfo=timezone.utc)  # 06:00 Roma
    nxt = next_morning_briefing(now)
    assert nxt > now
    assert nxt.hour == 6 and nxt.minute == 0  # 07:00 CET = 06:00 UTC
    late = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)  # 09:00 Roma
    nxt2 = next_morning_briefing(late)
    assert nxt2.date().day == 9
