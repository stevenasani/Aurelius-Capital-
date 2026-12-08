"""Concrete rule-based agents for AURELIUS CAPITAL (backend/app/agents/roles.py).

Every agent reasons ONLY over the evidence dicts it is given: no invented
data, no invented probabilities (``confidence`` stays None unless a rule
computes a real value). Empty evidence -> judgement "insufficient data",
confidence None, dissent None.

Roles (exact strings):
- "CIO"
- "Chief Economist"
- "Gold Analyst"
- "Crypto Analyst"
- "Chief Risk Officer"
- "Statistical Auditor"
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from .base import Analysis, BaseAgent, _collect_sources, _now_utc


def _analysis(
    agent: "BaseAgent",
    judgement: str,
    evidence: list[dict],
    dissent: str | None = None,
    confidence: float | None = None,
) -> Analysis:
    return Analysis(
        agent=agent.name,
        judgement=judgement,
        confidence=confidence,
        evidence=list(evidence),
        dissent=dissent,
        sources=_collect_sources(evidence),
        created_at_utc=_now_utc(),
    )


def _insufficient(agent: "BaseAgent", evidence: list[dict]) -> Analysis:
    return _analysis(agent, "insufficient data", evidence)


def _direction_from_change(change_pct: float) -> str:
    if change_pct > 0:
        return "bullish"
    if change_pct < 0:
        return "bearish"
    return "neutral"


class CIOAgent(BaseAgent):
    """Synthesises the other agents' judgements by majority vote."""

    def __init__(self, name: str = "CIO") -> None:
        super().__init__(role="CIO", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        judgements = [
            item["judgement"]
            for item in evidence
            if isinstance(item, dict)
            and isinstance(item.get("judgement"), str)
            and item["judgement"] != "insufficient data"
        ]
        if not judgements:
            return _insufficient(self, evidence)
        counts = Counter(judgements)
        top_count = max(counts.values())
        winners = sorted(j for j, c in counts.items() if c == top_count)
        dissent = None
        if len(counts) > 1:
            breakdown = ", ".join(
                f"{n} x {j}" for j, n in sorted(counts.items(), key=lambda kv: -kv[1])
            )
            dissent = f"Disagreement among agents: {breakdown}."
        if len(winners) > 1:
            # Tie at the top: no majority, stay neutral and record dissent.
            if dissent is None:
                dissent = "Tie among agents: " + ", ".join(winners) + "."
            return _analysis(self, "neutral", evidence, dissent=dissent)
        return _analysis(self, winners[0], evidence, dissent=dissent)


class ChiefEconomistAgent(BaseAgent):
    """Reads macro indicator surprises.

    Evidence: {"indicator": "CPI", "surprise": x}.
    A positive CPI surprise (inflation above expectations) is hawkish,
    a negative surprise is dovish, zero surprise is neutral.
    """

    def __init__(self, name: str = "Chief Economist") -> None:
        super().__init__(role="Chief Economist", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if item.get("indicator") == "CPI" and isinstance(
                item.get("surprise"), (int, float)
            ):
                surprise = item["surprise"]
                if surprise > 0:
                    judgement = "hawkish"
                elif surprise < 0:
                    judgement = "dovish"
                else:
                    judgement = "neutral"
                return _analysis(self, judgement, evidence)
        return _insufficient(self, evidence)


class GoldAnalystAgent(BaseAgent):
    """Reads XAUUSD moves.

    Evidence: {"instrument": "XAUUSD", "change_pct": x}.
    """

    def __init__(self, name: str = "Gold Analyst") -> None:
        super().__init__(role="Gold Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if item.get("instrument") == "XAUUSD" and isinstance(
                item.get("change_pct"), (int, float)
            ):
                return _analysis(
                    self, _direction_from_change(item["change_pct"]), evidence
                )
        return _insufficient(self, evidence)


class CryptoAnalystAgent(BaseAgent):
    """Reads BTCUSD / ETHUSD moves.

    Evidence: {"instrument": "BTCUSD" | "ETHUSD", "change_pct": x}.
    """

    def __init__(self, name: str = "Crypto Analyst") -> None:
        super().__init__(role="Crypto Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if item.get("instrument") in ("BTCUSD", "ETHUSD") and isinstance(
                item.get("change_pct"), (int, float)
            ):
                return _analysis(
                    self, _direction_from_change(item["change_pct"]), evidence
                )
        return _insufficient(self, evidence)


class ChiefRiskOfficerAgent(BaseAgent):
    """Vetoes trades that breach the daily loss limit.

    Evidence: {"risk_money": ..., "daily_limit": ...}.
    Judgement "veto" when risk_money > daily_limit, else "approved".
    """

    def __init__(self, name: str = "Chief Risk Officer") -> None:
        super().__init__(role="Chief Risk Officer", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("risk_money"), (int, float)) and isinstance(
                item.get("daily_limit"), (int, float)
            ):
                judgement = (
                    "veto" if item["risk_money"] > item["daily_limit"] else "approved"
                )
                return _analysis(self, judgement, evidence)
        return _insufficient(self, evidence)


class StatisticalAuditorAgent(BaseAgent):
    """Validates sample adequacy. Never invents probabilities.

    Evidence: {"sample_size": n}.
    Judgement "insufficient data" when n < 30, else "validated".
    Confidence is always None.
    """

    MIN_SAMPLE_SIZE = 30

    def __init__(self, name: str = "Statistical Auditor") -> None:
        super().__init__(role="Statistical Auditor", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("sample_size"), (int, float)):
                judgement = (
                    "insufficient data"
                    if item["sample_size"] < self.MIN_SAMPLE_SIZE
                    else "validated"
                )
                return _analysis(self, judgement, evidence, confidence=None)
        return _insufficient(self, evidence)


def _first_with_key(evidence: list[dict], key: str) -> dict | None:
    for item in evidence:
        if isinstance(item, dict) and key in item:
            return item
    return None


class FedAnalystAgent(BaseAgent):
    """FOMC: decision hike/cut/hold + dissent.

    Evidence: {"event": "FOMC", "decision": "hike"|"cut"|"hold",
    "dissent": bool, "source": ...}.
    """

    def __init__(self, name: str = "Fed Analyst") -> None:
        super().__init__(role="Fed Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "decision")
        if item is None or item.get("event") != "FOMC":
            return _insufficient(self, evidence)
        decision = item["decision"]
        mapping = {"hike": "hawkish", "cut": "dovish", "hold": "neutral"}
        if decision not in mapping:
            return _insufficient(self, evidence)
        dissent = (
            "Dissent recorded at the FOMC vote."
            if item.get("dissent") is True
            else None
        )
        return _analysis(self, mapping[decision], evidence, dissent=dissent)


class GlobalCentralBanksAnalystAgent(BaseAgent):
    """BCE/BoE/BoJ/PBoC decisions.

    Evidence: {"bank": "ECB"|"BoE"|"BoJ"|"PBoC"|..., "decision":
    "hike"|"cut"|"hold", "source": ...}.
    """

    def __init__(self, name: str = "Global Central Banks Analyst") -> None:
        super().__init__(role="Global Central Banks Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        for item in evidence:
            if not isinstance(item, dict):
                continue
            if item.get("bank") in ("ECB", "BoE", "BoJ", "PBoC", "SNB", "BoC", "RBA"):
                decision = item.get("decision")
                mapping = {"hike": "hawkish", "cut": "dovish", "hold": "neutral"}
                if decision in mapping:
                    return _analysis(self, mapping[decision], evidence)
        return _insufficient(self, evidence)


class GeopoliticalAnalystAgent(BaseAgent):
    """Wars, sanctions, tariffs, energy, supply chains.

    Evidence: {"event_type": "sanctions"|"war"|"tariff"|"energy"|...,
    "severity": 1..5, "source": ...}. Severity >= 4 -> "elevated risk",
    2-3 -> "monitor", 1 -> "stable".
    """

    def __init__(self, name: str = "Geopolitical Analyst") -> None:
        super().__init__(role="Geopolitical Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "severity")
        if item is None or not isinstance(item.get("severity"), (int, float)):
            return _insufficient(self, evidence)
        severity = item["severity"]
        if severity >= 4:
            judgement = "elevated risk"
        elif severity >= 2:
            judgement = "monitor"
        elif severity >= 1:
            judgement = "stable"
        else:
            return _insufficient(self, evidence)
        return _analysis(self, judgement, evidence)


class PoliticalAnalystAgent(BaseAgent):
    """Elections, votes, laws, budgets, taxation.

    Evidence: {"policy_direction": "expansionary"|"restrictive"|
    "neutral", "source": ...} or {"event": "election", "outcome": ...}.
    """

    def __init__(self, name: str = "Political Analyst") -> None:
        super().__init__(role="Political Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "policy_direction")
        if item is not None and item["policy_direction"] in (
            "expansionary",
            "restrictive",
            "neutral",
        ):
            return _analysis(self, item["policy_direction"], evidence)
        item = _first_with_key(evidence, "outcome")
        if item is not None and item.get("event") == "election":
            return _analysis(self, "election outcome recorded", evidence)
        return _insufficient(self, evidence)


class MicrostructureAnalystAgent(BaseAgent):
    """Book, OFI, delta, CVD, footprint, VWAP.

    Evidence: {"instrument": ..., "ofi": x} (order-flow imbalance,
    -1..1) or {"cvd_change": x}. Positive OFI -> bullish pressure,
    negative -> bearish pressure. No OHLC-derived footprint: without
    ``ofi``/``cvd_change`` the judgement is insufficient data.
    """

    def __init__(self, name: str = "Market Microstructure Analyst") -> None:
        super().__init__(role="Market Microstructure Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "ofi")
        value = item.get("ofi") if item else None
        if not isinstance(value, (int, float)):
            item = _first_with_key(evidence, "cvd_change")
            value = item.get("cvd_change") if item else None
        if not isinstance(value, (int, float)):
            return _insufficient(self, evidence)
        if value > 0:
            judgement = "bullish pressure"
        elif value < 0:
            judgement = "bearish pressure"
        else:
            judgement = "neutral"
        return _analysis(self, judgement, evidence)


class InstitutionalFlowAnalystAgent(BaseAgent):
    """COT, 13F, ETF flows, open interest, TIC.

    Evidence: {"source": "COT"|"13F"|"ETF", "net_long_change_pct": x}
    or {"flow_pct": x}. COT/13F are delayed by construction: the
    analysis never claims live institutional positioning.
    """

    def __init__(self, name: str = "Institutional Flow Analyst") -> None:
        super().__init__(role="Institutional Flow Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "net_long_change_pct")
        value = item.get("net_long_change_pct") if item else None
        if not isinstance(value, (int, float)):
            item = _first_with_key(evidence, "flow_pct")
            value = item.get("flow_pct") if item else None
        if not isinstance(value, (int, float)):
            return _insufficient(self, evidence)
        if value > 0:
            judgement = "positioning increasing"
        elif value < 0:
            judgement = "positioning decreasing"
        else:
            judgement = "positioning unchanged"
        return _analysis(self, judgement, evidence)


class EquityAnalystAgent(BaseAgent):
    """Earnings, valuations, guidance.

    Evidence: {"ticker": ..., "earnings_surprise_pct": x}.
    """

    def __init__(self, name: str = "Equity Analyst") -> None:
        super().__init__(role="Equity Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "earnings_surprise_pct")
        if item is None or not isinstance(
            item.get("earnings_surprise_pct"), (int, float)
        ):
            return _insufficient(self, evidence)
        surprise = item["earnings_surprise_pct"]
        judgement = (
            "beat" if surprise > 0 else "miss" if surprise < 0 else "in line"
        )
        return _analysis(self, judgement, evidence)


class FixedIncomeAnalystAgent(BaseAgent):
    """Curves, real yields, credit, duration, auctions.

    Evidence: {"tenor": "10Y", "yield_change_bps": x}.
    """

    def __init__(self, name: str = "Fixed Income Analyst") -> None:
        super().__init__(role="Fixed Income Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "yield_change_bps")
        if item is None or not isinstance(
            item.get("yield_change_bps"), (int, float)
        ):
            return _insufficient(self, evidence)
        change = item["yield_change_bps"]
        judgement = (
            "yields rising"
            if change > 0
            else "yields falling"
            if change < 0
            else "yields unchanged"
        )
        return _analysis(self, judgement, evidence)


class FXAnalystAgent(BaseAgent):
    """Currencies, rate differentials, carry, dollar.

    Evidence: {"pair": "EURUSD", "change_pct": x}.
    """

    def __init__(self, name: str = "FX Analyst") -> None:
        super().__init__(role="FX Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "pair")
        if item is None or not isinstance(item.get("change_pct"), (int, float)):
            return _insufficient(self, evidence)
        return _analysis(
            self, _direction_from_change(item["change_pct"]), evidence
        )


class DerivativesVolatilityAnalystAgent(BaseAgent):
    """Options, skew, volatility, expiries, estimated gamma.

    Evidence: {"index": "VIX", "change_pct": x} or
    {"skew_change": x}. Gamma exposure is an estimate only.
    """

    def __init__(self, name: str = "Derivatives & Volatility Analyst") -> None:
        super().__init__(role="Derivatives & Volatility Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "change_pct")
        value = item.get("change_pct") if item else None
        if not isinstance(value, (int, float)):
            item = _first_with_key(evidence, "skew_change")
            value = item.get("skew_change") if item else None
        if not isinstance(value, (int, float)):
            return _insufficient(self, evidence)
        judgement = (
            "volatility rising"
            if value > 0
            else "volatility falling"
            if value < 0
            else "volatility unchanged"
        )
        return _analysis(self, judgement, evidence)


class NewsIntelligenceAnalystAgent(BaseAgent):
    """Verified news, deduplication, relevance.

    Evidence: {"headline": ..., "verified": bool, "source": ...,
    "duplicate_of": str|None}. Unverified news never drives a
    directional judgement.
    """

    def __init__(self, name: str = "News Intelligence Analyst") -> None:
        super().__init__(role="News Intelligence Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "headline")
        if item is None:
            return _insufficient(self, evidence)
        if item.get("verified") is True:
            judgement = "verified news"
            dissent = None
            if item.get("duplicate_of"):
                dissent = "Duplicate of an already-recorded event; not a new event."
            return _analysis(self, judgement, evidence, dissent=dissent)
        return _analysis(self, "unverified — hold", evidence)


class EmergingOpportunitiesAnalystAgent(BaseAgent):
    """Innovation, imbalances, structural change.

    Evidence: {"theme": ..., "evidence_strength": "strong"|"weak"|...}.
    """

    def __init__(self, name: str = "Emerging Opportunities Analyst") -> None:
        super().__init__(role="Emerging Opportunities Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "evidence_strength")
        if item is None:
            return _insufficient(self, evidence)
        strength = item["evidence_strength"]
        if strength == "strong":
            judgement = "watch — strong evidence"
        elif strength == "weak":
            judgement = "watch — weak evidence"
        else:
            return _insufficient(self, evidence)
        return _analysis(self, judgement, evidence)


class PortfolioManagerAgent(BaseAgent):
    """Simulated allocation, exposures, optimisation.

    Evidence: {"allocation_pct": x, "limit_pct": y}. Judgement
    "within limits" or "over-concentrated".
    """

    def __init__(self, name: str = "Portfolio Manager") -> None:
        super().__init__(role="Portfolio Manager", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "allocation_pct")
        if item is None or not isinstance(
            item.get("allocation_pct"), (int, float)
        ):
            return _insufficient(self, evidence)
        limit = item.get("limit_pct")
        if isinstance(limit, (int, float)) and item["allocation_pct"] > limit:
            return _analysis(self, "over-concentrated", evidence)
        return _analysis(self, "within limits", evidence)


class ExecutionAnalystAgent(BaseAgent):
    """Simulated orders, fills, costs, outcome verification.

    Evidence: {"expected_price": x, "fill_price": y,
    "slippage_bps": z}. Slippage > 10 bps -> "poor fill quality",
    otherwise "acceptable fill". No real orders.
    """

    MAX_ACCEPTABLE_SLIPPAGE_BPS = 10.0

    def __init__(self, name: str = "Execution Analyst") -> None:
        super().__init__(role="Execution Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "slippage_bps")
        if item is None or not isinstance(item.get("slippage_bps"), (int, float)):
            return _insufficient(self, evidence)
        judgement = (
            "poor fill quality"
            if item["slippage_bps"] > self.MAX_ACCEPTABLE_SLIPPAGE_BPS
            else "acceptable fill"
        )
        return _analysis(self, judgement, evidence)


class CounterThesisAgent(BaseAgent):
    """Red Team: contrary evidence and bias (§19, §21).

    Evidence: {"thesis": ..., "contrary_evidence": bool,
    "contrary_summary": str|None}. With contrary evidence the
    judgement is "thesis challenged" and the summary is the dissent.
    """

    def __init__(self, name: str = "Counter-Thesis / Red Team") -> None:
        super().__init__(role="Counter-Thesis / Red Team", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "thesis")
        if item is None:
            return _insufficient(self, evidence)
        if item.get("contrary_evidence") is True:
            dissent = item.get("contrary_summary") or "Contrary evidence found."
            return _analysis(self, "thesis challenged", evidence, dissent=dissent)
        return _analysis(self, "no contrary evidence found", evidence)


class DataIntegrityComplianceAgent(BaseAgent):
    """Provenance, licences, security, data veto (§6, §13).

    Evidence: {"source_verified": bool, "license_ok": bool}.
    Judgement "veto" when the source is unverified or unlicensed,
    else "approved". Confidence always None.
    """

    def __init__(self, name: str = "Data Integrity & Compliance Officer") -> None:
        super().__init__(role="Data Integrity & Compliance Officer", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "source_verified")
        if item is None:
            return _insufficient(self, evidence)
        if item.get("source_verified") is not True or item.get("license_ok") is False:
            return _analysis(self, "veto", evidence)
        return _analysis(self, "approved", evidence)


class PerformanceAnalystAgent(BaseAgent):
    """Metrics, attribution, reports, post-trade review (§16).

    Evidence: {"win_rate": x, "n_closed": n}. Judgement
    "evaluating" only with n_closed >= 10; below that the sample is
    inadequate and the judgement is "insufficient data".
    """

    MIN_CLOSED = 10

    def __init__(self, name: str = "Performance Analyst") -> None:
        super().__init__(role="Performance Analyst", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "n_closed")
        if item is None or not isinstance(item.get("n_closed"), (int, float)):
            return _insufficient(self, evidence)
        if item["n_closed"] < self.MIN_CLOSED:
            return _insufficient(self, evidence)
        return _analysis(self, "evaluating", evidence)


def independent_analyses(
    agents: list[BaseAgent], evidence_map: dict[str, list[dict]]
) -> list[Analysis]:
    """Run each agent ONLY on its own evidence slice (§3).

    No agent sees another agent's evidence or judgement before
    forming its own: ``evidence_map`` is keyed by agent ``name`` and
    defaults to an empty list ( -> "insufficient data"). Returns the
    analyses in the order the agents were given.
    """
    return [
        agent.analyze(list(evidence_map.get(agent.name, [])))
        for agent in agents
    ]


def collect_dissents(analyses: list[Analysis]) -> list[dict]:
    """Conserve dissents: every non-None dissent, with its agent."""
    return [
        {"agent": a.agent, "judgement": a.judgement, "dissent": a.dissent}
        for a in analyses
        if a.dissent is not None
    ]


def all_agents() -> list[BaseAgent]:
    """Return one instance of each of the 24 agents (§3), in order."""
    return [
        CIOAgent(),
        ChiefEconomistAgent(),
        FedAnalystAgent(),
        GlobalCentralBanksAnalystAgent(),
        GeopoliticalAnalystAgent(),
        PoliticalAnalystAgent(),
        QuantitativeResearcherAgent(),
        MicrostructureAnalystAgent(),
        InstitutionalFlowAnalystAgent(),
        GoldAnalystAgent(),
        CryptoAnalystAgent(),
        EquityAnalystAgent(),
        FixedIncomeAnalystAgent(),
        FXAnalystAgent(),
        DerivativesVolatilityAnalystAgent(),
        NewsIntelligenceAnalystAgent(),
        EmergingOpportunitiesAnalystAgent(),
        PortfolioManagerAgent(),
        ChiefRiskOfficerAgent(),
        ExecutionAnalystAgent(),
        CounterThesisAgent(),
        StatisticalAuditorAgent(),
        DataIntegrityComplianceAgent(),
        PerformanceAnalystAgent(),
    ]


class QuantitativeResearcherAgent(BaseAgent):
    """Models, strategies, validation, academic research (§17).

    Evidence: {"backtest_runs": n, "out_of_sample": bool}. Judgement
    "validated" only with at least one out-of-sample run, else
    "not validated".
    """

    def __init__(self, name: str = "Quantitative Researcher") -> None:
        super().__init__(role="Quantitative Researcher", name=name)

    def analyze(self, evidence: list[dict]) -> Analysis:
        item = _first_with_key(evidence, "backtest_runs")
        if item is None or not isinstance(item.get("backtest_runs"), (int, float)):
            return _insufficient(self, evidence)
        if item["backtest_runs"] >= 1 and item.get("out_of_sample") is True:
            return _analysis(self, "validated", evidence)
        return _analysis(self, "not validated", evidence)


__all__ = [
    "CIOAgent",
    "ChiefEconomistAgent",
    "FedAnalystAgent",
    "GlobalCentralBanksAnalystAgent",
    "GeopoliticalAnalystAgent",
    "PoliticalAnalystAgent",
    "GoldAnalystAgent",
    "MicrostructureAnalystAgent",
    "InstitutionalFlowAnalystAgent",
    "CryptoAnalystAgent",
    "EquityAnalystAgent",
    "FixedIncomeAnalystAgent",
    "FXAnalystAgent",
    "DerivativesVolatilityAnalystAgent",
    "NewsIntelligenceAnalystAgent",
    "EmergingOpportunitiesAnalystAgent",
    "PortfolioManagerAgent",
    "ChiefRiskOfficerAgent",
    "ExecutionAnalystAgent",
    "CounterThesisAgent",
    "StatisticalAuditorAgent",
    "DataIntegrityComplianceAgent",
    "PerformanceAnalystAgent",
    "QuantitativeResearcherAgent",
    "independent_analyses",
    "collect_dissents",
    "all_agents",
]
