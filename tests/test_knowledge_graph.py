"""Fase 4 — knowledge graph e scenari (§20)."""

import pytest

from backend.app.knowledge import KnowledgeGraph


def _graph():
    graph = KnowledgeGraph()
    graph.add_node("fed", "institution", "Federal Reserve", source="federalreserve.gov")
    graph.add_node("xau", "asset", "Gold XAUUSD", source="lbma.org.uk")
    graph.add_node("usa", "country", "United States", source="cia.gov")
    return graph


def test_nodes_edges_and_neighbours():
    graph = _graph()
    edge = graph.add_edge(
        "fed", "xau", "influences",
        source="federalreserve.gov", validity="2026",
        uncertainty="medium",
    )
    assert edge["relation"] == "influences"
    assert len(graph.neighbours("fed")) == 1
    assert graph.neighbours("usa") == []


def test_edge_requires_existing_nodes_and_source():
    graph = _graph()
    with pytest.raises(ValueError):
        graph.add_edge("fed", "missing", "influences", source="x")
    with pytest.raises(ValueError):
        graph.add_edge("fed", "xau", "influences", source="")


def test_duplicate_node_rejected_and_bad_type_rejected():
    graph = _graph()
    with pytest.raises(ValueError):
        graph.add_node("fed", "institution", "Fed again", source="x")
    with pytest.raises(ValueError):
        graph.add_node("z", "planet", "Z", source="x")


def test_scenarios_have_no_invented_probability():
    graph = _graph()
    for kind in ("base", "bullish", "bearish", "extreme"):
        scenario = graph.add_scenario(
            f"s-{kind}", kind,
            description=f"{kind} scenario",
            conditions=["rates hold"],
            invalidation="CPI surprise > 1pp",
        )
        assert scenario["probability"] is None
    with pytest.raises(ValueError):
        graph.add_scenario("bad", "certain", description="x")


def test_save_load_round_trip(tmp_path):
    graph = _graph()
    graph.add_edge("fed", "xau", "influences", source="federalreserve.gov")
    graph.add_scenario("s-base", "base", description="base case", invalidation="data surprise")
    path = tmp_path / "kg.json"
    graph.save(path)
    loaded = KnowledgeGraph.load(path)
    assert set(loaded.nodes) == {"fed", "xau", "usa"}
    assert len(loaded.edges) == 1
    assert loaded.scenarios["s-base"]["probability"] is None
    assert KnowledgeGraph.load(tmp_path / "missing.json").nodes == {}
