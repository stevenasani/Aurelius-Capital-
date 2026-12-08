"""Fase 4 — endpoint API (agenti, comitato, simulazioni, report, KG, lab).

Isolation: the app-level committee/graph are replaced with fresh
in-memory instances and persistence is stubbed, so these tests never
touch the production DB / knowledge graph / registry.
"""

import pytest
from fastapi.testclient import TestClient

import backend.app.main as main_module
from backend.app.committee import Committee
from backend.app.knowledge import KnowledgeGraph


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(main_module, "_COMMITTEE", Committee())
    monkeypatch.setattr(main_module, "_persist_committee", lambda committee: None)
    monkeypatch.setattr(main_module, "_GRAPH", KnowledgeGraph())
    monkeypatch.setattr(main_module, "_persist_graph", lambda: None)
    return TestClient(main_module.app)


def test_get_agents_lists_24(client):
    resp = client.get("/agents")
    assert resp.status_code == 200
    assert resp.json()["count"] == 24
    assert resp.json()["agents"][0]["role"] == "CIO"


def test_analyze_agents_independent(client):
    resp = client.post(
        "/agents/analyze",
        json={
            "evidence_map": {
                "Fed Analyst": [{"event": "FOMC", "decision": "hike", "source": "fed.gov"}],
                "Counter-Thesis / Red Team": [
                    {"thesis": "t", "contrary_evidence": True, "contrary_summary": "yields up", "source": "fred"}
                ],
            }
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["analyses"]) == 24
    by_agent = {a["agent"]: a for a in body["analyses"]}
    assert by_agent["Fed Analyst"]["judgement"] == "hawkish"
    assert by_agent["Crypto Analyst"]["judgement"] == "insufficient data"
    assert by_agent["Crypto Analyst"]["confidence"] is None
    assert len(body["dissents"]) == 1


def test_simulate_endpoint_no_real_order(client):
    candles = [
        {"open": 100, "high": 101, "low": 100, "close": 100.5},
        {"open": 100.5, "high": 102, "low": 100, "close": 101.5},
        {"open": 101.5, "high": 106, "low": 101, "close": 105.5},
    ]
    resp = client.post(
        "/simulate",
        json={
            "symbol": "BTCUSD", "direction": "LONG",
            "entry_low": 100, "entry_high": 101,
            "stop": 99, "target": 105,
            "quantity": 1.0, "candles": candles,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "TP_HIT"


def test_simulate_rejects_empty_candles(client):
    resp = client.post(
        "/simulate",
        json={
            "symbol": "BTCUSD", "direction": "LONG",
            "entry_low": 100, "entry_high": 101,
            "stop": 99, "target": 105, "candles": [],
        },
    )
    assert resp.status_code == 422


def _proposal(client):
    resp = client.post(
        "/committee/proposals",
        json={"title": "LONG XAUUSD", "symbol": "XAUUSD", "direction": "LONG"},
    )
    assert resp.status_code == 201
    return resp.json()["proposal_id"]


def test_committee_flow_via_api(client):
    pid = _proposal(client)
    for member, vote in [
        ("CIO", "bullish"),
        ("Chief Economist", "bullish"),
        ("Gold Analyst", "strongly bullish"),
        ("Crypto Analyst", "neutral"),
    ]:
        resp = client.post(
            f"/committee/proposals/{pid}/vote",
            json={"member": member, "vote": vote},
        )
        assert resp.status_code == 200, resp.text
    # Double vote is rejected (independent, one-shot votes).
    resp = client.post(
        f"/committee/proposals/{pid}/vote",
        json={"member": "CIO", "vote": "bearish"},
    )
    assert resp.status_code == 422
    # Risk authorisation is CRO-only.
    resp = client.post(
        f"/committee/proposals/{pid}/authorize-risk",
        json={"officer": "CIO", "approved": True},
    )
    assert resp.status_code == 403
    resp = client.post(
        f"/committee/proposals/{pid}/authorize-risk",
        json={"officer": "Chief Risk Officer", "approved": True, "reason": "within limits"},
    )
    assert resp.status_code == 200
    assert resp.json()["risk_authorized"] is True
    resp = client.post(f"/committee/proposals/{pid}/decide")
    assert resp.status_code == 200
    assert resp.json()["state"] == "APPROVED"
    assert resp.json()["tradable"] is True


def test_committee_veto_blocks_and_cannot_be_cleared_by_cio(client):
    pid = _proposal(client)
    resp = client.post(
        f"/committee/proposals/{pid}/veto",
        json={"officer": "Chief Risk Officer", "reason": "daily limit"},
    )
    assert resp.status_code == 200
    resp = client.post(f"/committee/proposals/{pid}/decide")
    assert resp.json()["state"] == "VETOED"
    resp = client.post(
        f"/committee/proposals/{pid}/clear-veto",
        json={"officer": "CIO", "reason": "x"},
    )
    assert resp.status_code == 403
    resp = client.post(
        f"/committee/proposals/{pid}/clear-veto",
        json={"officer": "Chief Risk Officer", "reason": "x"},
    )
    assert resp.status_code == 200


def test_report_json_csv_and_pdf_note(client):
    resp = client.get("/reports/morning")
    assert resp.status_code == 200
    assert resp.json()["kind"] == "morning"
    resp = client.get("/reports/weekly?format=csv")
    assert resp.status_code == 200
    assert "kind,generated_at_utc,section,key,value" in resp.text
    resp = client.get("/reports/morning?format=pdf")
    # Fase 5: reportlab installata -> PDF reale (byte %PDF), non 501.
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"
    assert client.get("/reports/nope").status_code == 404


def test_knowledge_graph_endpoints(client):
    resp = client.post(
        "/knowledge-graph/nodes",
        json={"node_id": "fed", "node_type": "institution", "label": "Federal Reserve", "source": "federalreserve.gov"},
    )
    assert resp.status_code == 201
    resp = client.post(
        "/knowledge-graph/nodes",
        json={"node_id": "xau", "node_type": "asset", "label": "Gold", "source": "lbma.org.uk"},
    )
    assert resp.status_code == 201
    resp = client.post(
        "/knowledge-graph/edges",
        json={"from_id": "fed", "to_id": "xau", "relation": "influences", "source": "federalreserve.gov"},
    )
    assert resp.status_code == 201
    resp = client.post(
        "/knowledge-graph/scenarios",
        json={"scenario_id": "s1", "kind": "base", "description": "base", "invalidation": "CPI surprise"},
    )
    assert resp.status_code == 201
    assert resp.json()["probability"] is None
    resp = client.get("/knowledge-graph")
    assert len(resp.json()["nodes"]) == 2
    assert len(resp.json()["edges"]) == 1


def test_lab_run_endpoint(client, monkeypatch, tmp_path):
    # Lab persistence goes to a temp DB, not production.
    import backend.app.core.db as db_module
    from backend.app.core.models import Base as _Base

    def _tmp_init(db_url=None):
        engine = db_module.get_engine(f"sqlite:///{tmp_path}/lab.db")
        _Base.metadata.create_all(engine)
        return engine

    monkeypatch.setattr(db_module, "init_db", _tmp_init)
    prices = [100.0 + i * 0.4 for i in range(120)]
    resp = client.post(
        "/lab/run",
        json={"name": "sma-test", "prices": prices, "params": {"fast": 5, "slow": 20}, "seed": 42},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["code_version"] == "lab-1.0"
    assert body["all_leakage_clean"] is True
    resp = client.post("/lab/run", json={"name": "x", "prices": [1.0, 2.0]})
    assert resp.status_code == 422
