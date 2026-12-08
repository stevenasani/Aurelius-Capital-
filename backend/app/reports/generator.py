"""Report automatici — AURELIUS CAPITAL (Fase 4, §23).

Morning Briefing (default 07:00 Europe/Rome, configurabile via env
``AURELIUS_MORNING_TIME``, formato HH:MM), London Session, NY
Opening, intraday, closing, weekly outlook, monthly review.

A report is built ONLY from inputs the caller passes in — source
statuses, committee tallies, performance modes, signals — each with
its own timestamp. Anything absent is rendered as "N/D", never
invented. Export: JSON and CSV are real; PDF is attempted only if
``reportlab`` is installed, otherwise ``pdf_bytes`` is None and the
note says so (PDF = NOT RUN, not faked).
"""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REPORT_KINDS = (
    "morning",
    "london",
    "ny_opening",
    "intraday",
    "closing",
    "weekly",
    "monthly",
)

KIND_TITLES = {
    "morning": "Morning Briefing",
    "london": "London Session",
    "ny_opening": "NY Opening",
    "intraday": "Intraday Update",
    "closing": "Closing Briefing",
    "weekly": "Weekly Outlook",
    "monthly": "Monthly Review",
}

DEFAULT_MORNING_TIME = "07:00"


def morning_time() -> str:
    """Configured Morning Briefing time (HH:MM, Europe/Rome)."""
    value = os.getenv("AURELIUS_MORNING_TIME", DEFAULT_MORNING_TIME)
    parts = value.split(":")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        hour, minute = int(parts[0]), int(parts[1])
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}"
    return DEFAULT_MORNING_TIME


def next_morning_briefing(now_utc: datetime | None = None) -> datetime:
    """Next 07:00 (configurabile) Europe/Rome, as UTC datetime."""
    rome = ZoneInfo("Europe/Rome")
    now = (now_utc or datetime.now(timezone.utc)).astimezone(rome)
    hour, minute = (int(p) for p in morning_time().split(":"))
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate = candidate.fromordinal(candidate.toordinal() + 1)
        # fromordinal keeps the time; rebuild explicitly to avoid DST drift
        candidate = candidate.replace(hour=hour, minute=minute)
    return candidate.astimezone(timezone.utc)


def build_report(
    kind: str,
    *,
    sources: list[dict] | None = None,
    committee_tallies: list[dict] | None = None,
    performance_modes: dict | None = None,
    signals: list[dict] | None = None,
    generated_at_utc: datetime | None = None,
) -> dict:
    """Build a report dict from real inputs only.

    ``sources`` / ``committee_tallies`` / ``performance_modes`` /
    ``signals`` default to empty (rendered as N/D sections).
    """
    if kind not in REPORT_KINDS:
        raise ValueError(f"unknown report kind {kind!r}; allowed: {REPORT_KINDS}")
    generated = generated_at_utc or datetime.now(timezone.utc)
    rome = ZoneInfo("Europe/Rome")
    new_york = ZoneInfo("America/New_York")
    sources = sources or []
    tallies = committee_tallies or []
    modes = performance_modes or {}
    signals = signals or []

    def _nd(value, label: str = "N/D"):
        return value if value not in (None, "", [], {}) else label

    sections: dict[str, object] = {
        "summary": (
            f"{KIND_TITLES[kind]} — {len(sources)} fonti controllate, "
            f"{len(tallies)} proposte di comitato, "
            f"{len(signals)} segnali registrati."
            if (sources or tallies or signals)
            else "N/D — nessun dato di input disponibile per questo report."
        ),
        "sources": [
            {
                "source_id": s.get("source_id"),
                "status": s.get("status"),
                "last_valid_at": s.get("last_valid_at"),
                "latency_ms": s.get("latency_ms"),
            }
            for s in sources
        ]
        or "N/D — nessuna fonte controllata.",
        "committee_votes": [
            {
                "proposal_id": t.get("proposal_id"),
                "consensus": t.get("consensus"),
                "mean_score": t.get("mean_score"),
                "quorum_met": t.get("quorum_met"),
                "dissents": t.get("dissents"),
                "vetoes": t.get("vetoes"),
            }
            for t in tallies
        ]
        or "N/D — nessuna votazione di comitato.",
        "performance": {
            mode: {
                "n_trades": metrics.get("n_trades"),
                "win_rate_pct": metrics.get("win_rate_pct"),
                "profit_factor": metrics.get("profit_factor"),
                "expectancy": metrics.get("expectancy"),
            }
            for mode, metrics in modes.items()
            if isinstance(metrics, dict)
        }
        or "N/D — nessun trade chiuso valutabile.",
        "signals": [
            {
                "signal_id": s.get("signal_id"),
                "symbol": s.get("symbol"),
                "direction": s.get("direction"),
                "state": s.get("state"),
            }
            for s in signals
        ]
        or "N/D — nessun segnale.",
        "risks": (
            "Vedere i veto attivi e i dissensi nelle sezioni comitato; "
            "nessun rischio aggiuntivo quantificato dai dati forniti."
        ),
        "limitations": (
            "Report di ricerca e paper trading. Dati assenti = N/D, mai "
            "inventati. Le probabilita' non sono stimate se non da modelli "
            "calibrati con test fuori campione."
        ),
    }
    return {
        "kind": kind,
        "title": KIND_TITLES[kind],
        "generated_at_utc": generated.isoformat(),
        "generated_at_europe_rome": generated.astimezone(rome).isoformat(),
        "generated_at_america_new_york": generated.astimezone(new_york).isoformat(),
        "morning_briefing_time_europe_rome": morning_time(),
        "next_morning_briefing_utc": next_morning_briefing(generated).isoformat(),
        "sections": sections,
    }


def report_to_json(report: dict) -> str:
    """Serialise a report to JSON (UTF-8, human-readable)."""
    return json.dumps(report, indent=2, ensure_ascii=False, default=str)


def report_to_csv(report: dict) -> str:
    """Serialise the report's tabular sections to CSV.

    One row per source / vote / signal / performance mode, with the
    report kind and generation time repeated on each row.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["kind", "generated_at_utc", "section", "key", "value"]
    )
    sections = report.get("sections", {})
    for section_name in ("sources", "committee_votes", "signals"):
        rows = sections.get(section_name)
        if isinstance(rows, list):
            for row in rows:
                for key, value in row.items():
                    writer.writerow(
                        [
                            report.get("kind"),
                            report.get("generated_at_utc"),
                            section_name,
                            key,
                            "" if value is None else value,
                        ]
                    )
    perf = sections.get("performance")
    if isinstance(perf, dict):
        for mode, metrics in perf.items():
            for key, value in metrics.items():
                writer.writerow(
                    [
                        report.get("kind"),
                        report.get("generated_at_utc"),
                        "performance",
                        f"{mode}.{key}",
                        "" if value is None else value,
                    ]
                )
    return output.getvalue()


def report_to_pdf(report: dict) -> bytes | None:
    """Render the report to PDF if ``reportlab`` is installed.

    Returns None (PDF = NOT RUN) when the library is absent — the
    caller must say so instead of producing a fake PDF.
    """
    try:
        from reportlab.lib.pagesizes import A4  # type: ignore
        from reportlab.pdfgen import canvas  # type: ignore
    except ImportError:
        return None
    buffer = io.BytesIO()
    doc = canvas.Canvas(buffer, pagesize=A4)
    y = 800.0
    doc.setFont("Helvetica-Bold", 16)
    doc.drawString(40, y, str(report.get("title", "Report")))
    y -= 24
    doc.setFont("Helvetica", 10)
    for line in (
        f"Generated (UTC): {report.get('generated_at_utc')}",
        f"Generated (Europe/Rome): {report.get('generated_at_europe_rome')}",
        f"Kind: {report.get('kind')}",
    ):
        doc.drawString(40, y, line)
        y -= 16
    doc.setFont("Helvetica", 10)
    for section, content in report.get("sections", {}).items():
        if y < 60:
            doc.showPage()
            y = 800.0
        doc.setFont("Helvetica-Bold", 11)
        doc.drawString(40, y, section)
        y -= 16
        doc.setFont("Helvetica", 9)
        text = json.dumps(content, ensure_ascii=False, default=str)
        for chunk in (text[i : i + 110] for i in range(0, len(text), 110)):
            if y < 60:
                doc.showPage()
                y = 800.0
            doc.drawString(40, y, chunk)
            y -= 13
        y -= 8
    doc.save()
    return buffer.getvalue()
