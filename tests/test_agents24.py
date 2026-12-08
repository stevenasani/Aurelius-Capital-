"""Fase 4 — 24 agenti (§3): ruoli, giudizi indipendenti, N/D."""

from backend.app.agents.roles import (
    all_agents,
    collect_dissents,
    independent_analyses,
)

EXPECTED_ROLES = [
    "CIO",
    "Chief Economist",
    "Fed Analyst",
    "Global Central Banks Analyst",
    "Geopolitical Analyst",
    "Political Analyst",
    "Quantitative Researcher",
    "Market Microstructure Analyst",
    "Institutional Flow Analyst",
    "Gold Analyst",
    "Crypto Analyst",
    "Equity Analyst",
    "Fixed Income Analyst",
    "FX Analyst",
    "Derivatives & Volatility Analyst",
    "News Intelligence Analyst",
    "Emerging Opportunities Analyst",
    "Portfolio Manager",
    "Chief Risk Officer",
    "Execution Analyst",
    "Counter-Thesis / Red Team",
    "Statistical Auditor",
    "Data Integrity & Compliance Officer",
    "Performance Analyst",
]


def test_24_agents_in_section3_order():
    agents = all_agents()
    assert len(agents) == 24
    assert [a.role for a in agents] == EXPECTED_ROLES
    assert len({a.name for a in agents}) == 24


def test_empty_evidence_is_insufficient_data_with_nd_confidence():
    for agent in all_agents():
        analysis = agent.analyze([])
        assert analysis.judgement == "insufficient data"
        assert analysis.confidence is None
        assert analysis.dissent is None


def test_each_new_agent_has_a_rule():
    cases = {
        "Fed Analyst": ([{"event": "FOMC", "decision": "cut", "source": "fed.gov"}], "dovish"),
        "Global Central Banks Analyst": ([{"bank": "ECB", "decision": "hold", "source": "ecb.europa.eu"}], "neutral"),
        "Geopolitical Analyst": ([{"event_type": "sanctions", "severity": 5, "source": "un.org"}], "elevated risk"),
        "Political Analyst": ([{"policy_direction": "expansionary", "source": "gov"}], "expansionary"),
        "Quantitative Researcher": ([{"backtest_runs": 2, "out_of_sample": True, "source": "lab"}], "validated"),
        "Market Microstructure Analyst": ([{"instrument": "XAUUSD", "ofi": 0.4, "source": "cme"}], "bullish pressure"),
        "Institutional Flow Analyst": ([{"source": "COT", "net_long_change_pct": -3.0}], "positioning decreasing"),
        "Equity Analyst": ([{"ticker": "AAPL", "earnings_surprise_pct": 2.0, "source": "sec"}], "beat"),
        "Fixed Income Analyst": ([{"tenor": "10Y", "yield_change_bps": 12, "source": "fred"}], "yields rising"),
        "FX Analyst": ([{"pair": "EURUSD", "change_pct": -0.5, "source": "ecb"}], "bearish"),
        "Derivatives & Volatility Analyst": ([{"index": "VIX", "change_pct": 20.0, "source": "cboe"}], "volatility rising"),
        "News Intelligence Analyst": ([{"headline": "x", "verified": True, "source": "reuters"}], "verified news"),
        "Emerging Opportunities Analyst": ([{"theme": "AI", "evidence_strength": "strong", "source": "ssrn"}], "watch — strong evidence"),
        "Portfolio Manager": ([{"allocation_pct": 5.0, "limit_pct": 10.0, "source": "risk"}], "within limits"),
        "Execution Analyst": ([{"slippage_bps": 25.0, "source": "sim"}], "poor fill quality"),
        "Counter-Thesis / Red Team": ([{"thesis": "gold up", "contrary_evidence": True, "contrary_summary": "real yields up", "source": "fred"}], "thesis challenged"),
        "Data Integrity & Compliance Officer": ([{"source_verified": False, "license_ok": True, "source": "audit"}], "veto"),
        "Performance Analyst": ([{"win_rate": 55.0, "n_closed": 40, "source": "perf"}], "evaluating"),
    }
    by_name = {a.name: a for a in all_agents()}
    for name, (evidence, expected) in cases.items():
        analysis = by_name[name].analyze(evidence)
        assert analysis.judgement == expected, name
        assert analysis.confidence is None, name


def test_unverified_news_never_directional():
    by_name = {a.name: a for a in all_agents()}
    analysis = by_name["News Intelligence Analyst"].analyze(
        [{"headline": "rumour", "verified": False, "source": "social"}]
    )
    assert analysis.judgement == "unverified — hold"


def test_data_officer_veto_and_approval():
    by_name = {a.name: a for a in all_agents()}
    agent = by_name["Data Integrity & Compliance Officer"]
    assert agent.analyze([{"source_verified": True, "license_ok": True}]).judgement == "approved"
    assert agent.analyze([{"source_verified": True, "license_ok": False}]).judgement == "veto"


def test_independent_analyses_see_only_own_evidence():
    agents = all_agents()
    evidence_map = {
        "Fed Analyst": [{"event": "FOMC", "decision": "hike", "source": "fed.gov"}],
        "Gold Analyst": [{"instrument": "XAUUSD", "change_pct": -1.0, "source": "x"}],
    }
    analyses = independent_analyses(agents, evidence_map)
    by_agent = {a.agent: a for a in analyses}
    assert by_agent["Fed Analyst"].judgement == "hawkish"
    assert by_agent["Gold Analyst"].judgement == "bearish"
    # Agents with no evidence slice stay insufficient, even though
    # other agents received evidence.
    assert by_agent["Crypto Analyst"].judgement == "insufficient data"
    assert by_agent["Crypto Analyst"].evidence == []


def test_dissents_are_conserved():
    agents = all_agents()
    evidence_map = {
        "Counter-Thesis / Red Team": [
            {
                "thesis": "t",
                "contrary_evidence": True,
                "contrary_summary": "yields rose",
                "source": "fred",
            }
        ],
        "News Intelligence Analyst": [
            {"headline": "h", "verified": True, "duplicate_of": "event-1", "source": "x"}
        ],
    }
    analyses = independent_analyses(agents, evidence_map)
    dissents = collect_dissents(analyses)
    assert len(dissents) == 2
    assert {d["agent"] for d in dissents} == {
        "Counter-Thesis / Red Team",
        "News Intelligence Analyst",
    }


def test_performance_analyst_needs_adequate_sample():
    by_name = {a.name: a for a in all_agents()}
    agent = by_name["Performance Analyst"]
    assert agent.analyze([{"n_closed": 5}]).judgement == "insufficient data"
    assert agent.analyze([{"n_closed": 10}]).judgement == "evaluating"
