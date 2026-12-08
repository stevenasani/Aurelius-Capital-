"""AURELIUS CAPITAL — SQLAlchemy 2.0 data model.

Rules (non-negotiable):
- Every data record carries ``source_id``, ``provenance``, ``data_nature``,
  ``verification_status``, ``freshness`` and UTC timestamps
  (``event_time`` / ``publication_time`` / ``received_time``).
- Absent values are NULL (N/D), never invented.
- Monetary values and prices use ``Numeric(20, 8)``.
- No real orders are executed anywhere in this codebase.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Declarative base for all AURELIUS models."""


class CommonMixin:
    """Primary key + audit timestamps shared by every table."""

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )


class DataRecordMixin:
    """Provenance / quality fields required on every data record.

    ``data_nature``: observed | estimated | manual | synthetic
    ``verification_status``: verified | reported | unconfirmed | conflicting
        | unavailable
    ``freshness``: real-time | delayed | historical | stale
    """

    source_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provenance: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    data_nature: Mapped[str] = mapped_column(
        String(32), nullable=False, default="observed"
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unconfirmed"
    )
    freshness: Mapped[str] = mapped_column(
        String(32), nullable=False, default="delayed"
    )
    event_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    publication_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    received_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


MONEY = Numeric(20, 8)


# ---------------------------------------------------------------------------
# Sources & market data
# ---------------------------------------------------------------------------


class Source(Base, CommonMixin, DataRecordMixin):
    """A data source (FRED, CoinGecko, ECB, ...)."""

    __tablename__ = "source"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    kind: Mapped[str | None] = mapped_column(String(128), nullable=True)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unavailable"
    )
    cost: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_valid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Instrument(Base, CommonMixin, DataRecordMixin):
    """A tradable instrument (gold, BTC, equity, FX pair, ...)."""

    __tablename__ = "instrument"

    symbol: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    asset_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(128), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    tick_size: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)


class MarketQuote(Base, CommonMixin, DataRecordMixin):
    """A market quote for an instrument at a point in time."""

    __tablename__ = "market_quote"

    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    bid: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    ask: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)


class TradePrint(Base, CommonMixin, DataRecordMixin):
    """A single observed trade print."""

    __tablename__ = "trade_print"

    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    size: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    side: Mapped[str | None] = mapped_column(String(16), nullable=True)


class BookSnapshot(Base, CommonMixin, DataRecordMixin):
    """An order-book snapshot (levels stored as JSON)."""

    __tablename__ = "book_snapshot"

    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bids_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    asks_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


# ---------------------------------------------------------------------------
# Macro / news / institutional research
# ---------------------------------------------------------------------------


class MacroRelease(Base, CommonMixin, DataRecordMixin):
    """An official macroeconomic release (FRED, BLS, ECB, ...)."""

    __tablename__ = "macro_release"

    series_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    value: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    previous: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    forecast: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(64), nullable=True)


class NewsEvent(Base, CommonMixin, DataRecordMixin):
    """A news event with a source URL; never invented."""

    __tablename__ = "news_event"

    headline: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String(32), nullable=True)


class InstitutionalReport(Base, CommonMixin, DataRecordMixin):
    """An institutional research report (e.g. World Gold Council, IMF)."""

    __tablename__ = "institutional_report"

    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    issuer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class OfficialVote(Base, CommonMixin, DataRecordMixin):
    """An official committee vote (e.g. FOMC, ECB Governing Council)."""

    __tablename__ = "official_vote"

    body: Mapped[str | None] = mapped_column(String(255), nullable=True)
    meeting: Mapped[str | None] = mapped_column(String(255), nullable=True)
    decision: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    votes_for: Mapped[int | None] = mapped_column(Integer, nullable=True)
    votes_against: Mapped[int | None] = mapped_column(Integer, nullable=True)
    votes_abstain: Mapped[int | None] = mapped_column(Integer, nullable=True)


# ---------------------------------------------------------------------------
# Agents, tasks, evidence, analysis
# ---------------------------------------------------------------------------


class Agent(Base, CommonMixin):
    """A logical agent role (macro, crypto, gold, risk, audit, ...)."""

    __tablename__ = "agent"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)


class AgentTask(Base, CommonMixin, DataRecordMixin):
    """A unit of work assigned to an agent."""

    __tablename__ = "agent_task"

    task_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assignee: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )
    deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    input_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    sources_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Evidence(Base, CommonMixin, DataRecordMixin):
    """A piece of evidence backing an analysis (with source URL)."""

    __tablename__ = "evidence"

    agent_task_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_task.id"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)


class Analysis(Base, CommonMixin, DataRecordMixin):
    """An agent's written analysis."""

    __tablename__ = "analysis"

    agent_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent.id"), nullable=True
    )
    agent_task_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_task.id"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------------------
# Strategy, committee, signals
# ---------------------------------------------------------------------------


class StrategyVersion(Base, CommonMixin, DataRecordMixin):
    """A versioned strategy definition."""

    __tablename__ = "strategy_version"

    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    params_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")


class CommitteeProposal(Base, CommonMixin):
    """A persisted Investment Committee proposal (Fase 4, §13).

    Votes, vetoes and risk authorisation are stored as JSON so the
    in-memory ``Committee`` can be rebuilt exactly after a restart.
    ``state`` mirrors the in-memory decision (PROPOSED / APPROVED /
    REJECTED / WAIT / VETOED / NO_QUORUM).
    """

    __tablename__ = "committee_proposal"

    proposal_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    direction: Mapped[str | None] = mapped_column(String(16), nullable=True)
    payload_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="PROPOSED")
    votes_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    vetoes_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risk_authorized: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class CommitteeVoteRecord(Base, CommonMixin):
    """One persisted directional vote on a committee proposal."""

    __tablename__ = "committee_vote_record"

    proposal_id: Mapped[str] = mapped_column(String(36), nullable=False)
    member: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vote: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[list | None] = mapped_column(JSON, nullable=True)


class CommitteeVote(Base, CommonMixin, DataRecordMixin):
    """A committee member's vote on a strategy version."""

    __tablename__ = "committee_vote"

    strategy_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("strategy_version.id"), nullable=True
    )
    voter: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vote: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)


class Signal(Base, CommonMixin, DataRecordMixin):
    """A structured trading signal.

    ``probability`` is NULL when unknown (N/D) — never invented.
    """

    __tablename__ = "signal"

    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    strategy_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("strategy_version.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    direction: Mapped[str | None] = mapped_column(String(16), nullable=True)
    entry_low: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    entry_high: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    stop_loss: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    take_profit: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )
    probability: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)


class SignalEvent(Base, CommonMixin, DataRecordMixin):
    """A lifecycle event for a signal (created, triggered, expired, ...)."""

    __tablename__ = "signal_event"

    signal_id: Mapped[str | None] = mapped_column(
        ForeignKey("signal.id"), nullable=True
    )
    event_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class SimulatedFill(Base, CommonMixin, DataRecordMixin):
    """A simulated (paper) fill — never a real order."""

    __tablename__ = "simulated_fill"

    signal_id: Mapped[str | None] = mapped_column(
        ForeignKey("signal.id"), nullable=True
    )
    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    side: Mapped[str | None] = mapped_column(String(16), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    quantity: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)


# ---------------------------------------------------------------------------
# Portfolio, risk, research, reporting
# ---------------------------------------------------------------------------


class Position(Base, CommonMixin, DataRecordMixin):
    """A (virtual) open position."""

    __tablename__ = "position"

    instrument_id: Mapped[str | None] = mapped_column(
        ForeignKey("instrument.id"), nullable=True
    )
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    quantity: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    avg_price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    side: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")


class PortfolioSnapshot(Base, CommonMixin, DataRecordMixin):
    """A point-in-time snapshot of the virtual portfolio."""

    __tablename__ = "portfolio_snapshot"

    total_value: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    cash: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    pnl: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    positions_json: Mapped[list | None] = mapped_column(JSON, nullable=True)


class RiskDecision(Base, CommonMixin, DataRecordMixin):
    """A risk decision (approve / veto / kill-switch / limit breach)."""

    __tablename__ = "risk_decision"

    decision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    limit_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    value: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ResearchRun(Base, CommonMixin, DataRecordMixin):
    """A quantitative research / backtest run."""

    __tablename__ = "research_run"

    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    params_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Report(Base, CommonMixin, DataRecordMixin):
    """A generated report (daily, weekly, committee, ...)."""

    __tablename__ = "report"

    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    kind: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    period: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Alert(Base, CommonMixin, DataRecordMixin):
    """An alert raised by the system (risk, data quality, ...)."""

    __tablename__ = "alert"

    severity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    related_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


__all__ = [
    "Base",
    "Source",
    "Instrument",
    "MarketQuote",
    "TradePrint",
    "BookSnapshot",
    "MacroRelease",
    "NewsEvent",
    "InstitutionalReport",
    "OfficialVote",
    "Agent",
    "AgentTask",
    "Evidence",
    "Analysis",
    "StrategyVersion",
    "CommitteeProposal",
    "CommitteeVoteRecord",
    "CommitteeVote",
    "Signal",
    "SignalEvent",
    "SimulatedFill",
    "Position",
    "PortfolioSnapshot",
    "RiskDecision",
    "ResearchRun",
    "Report",
    "Alert",
]
