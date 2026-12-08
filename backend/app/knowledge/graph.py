"""Knowledge graph e scenario engine — AURELIUS CAPITAL (Fase 4, §20).

Temporal network of institutions, public people, governments,
companies, countries, assets, reports and events. Every edge carries
relation, direction, source, validity and uncertainty. Scenarios are
base / bullish / bearish / extreme with invalidation conditions —
scenario probabilities are NEVER invented (``probability`` is always
None = N/D).
"""

from __future__ import annotations

import json
from pathlib import Path

NODE_TYPES = (
    "institution",
    "person",
    "government",
    "company",
    "country",
    "asset",
    "report",
    "event",
)

SCENARIO_KINDS = ("base", "bullish", "bearish", "extreme")

UNCERTAINTIES = ("low", "medium", "high", "unknown")


class KnowledgeGraph:
    """In-memory knowledge graph with JSON persistence."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self.scenarios: dict[str, dict] = {}

    # --- Nodi -------------------------------------------------------------
    def add_node(
        self,
        node_id: str,
        node_type: str,
        label: str,
        *,
        source: str,
        valid_from: str | None = None,
        valid_to: str | None = None,
        uncertainty: str = "unknown",
    ) -> dict:
        if node_type not in NODE_TYPES:
            raise ValueError(f"invalid node_type {node_type!r}; allowed: {NODE_TYPES}")
        if not node_id or not label:
            raise ValueError("node_id and label are required")
        if not source:
            raise ValueError("source is required: no node without provenance")
        if uncertainty not in UNCERTAINTIES:
            raise ValueError(f"invalid uncertainty {uncertainty!r}")
        if node_id in self.nodes:
            raise ValueError(f"node already exists: {node_id!r}")
        node = {
            "node_id": node_id,
            "type": node_type,
            "label": label,
            "source": source,
            "valid_from": valid_from,
            "valid_to": valid_to,
            "uncertainty": uncertainty,
        }
        self.nodes[node_id] = node
        return node

    # --- Archi ------------------------------------------------------------
    def add_edge(
        self,
        from_id: str,
        to_id: str,
        relation: str,
        *,
        source: str,
        validity: str | None = None,
        uncertainty: str = "unknown",
        direction: str = "directed",
    ) -> dict:
        if from_id not in self.nodes or to_id not in self.nodes:
            raise ValueError("both edge endpoints must exist as nodes")
        if not relation or not source:
            raise ValueError("relation and source are required")
        if uncertainty not in UNCERTAINTIES:
            raise ValueError(f"invalid uncertainty {uncertainty!r}")
        edge = {
            "from": from_id,
            "to": to_id,
            "relation": relation,
            "direction": direction,
            "source": source,
            "validity": validity,
            "uncertainty": uncertainty,
        }
        self.edges.append(edge)
        return edge

    def neighbours(self, node_id: str) -> list[dict]:
        if node_id not in self.nodes:
            raise KeyError(f"unknown node: {node_id!r}")
        return [
            edge
            for edge in self.edges
            if edge["from"] == node_id or edge["to"] == node_id
        ]

    # --- Scenari ----------------------------------------------------------
    def add_scenario(
        self,
        scenario_id: str,
        kind: str,
        *,
        description: str,
        conditions: list[str] | None = None,
        invalidation: str | None = None,
        impact_notes: str | None = None,
    ) -> dict:
        if kind not in SCENARIO_KINDS:
            raise ValueError(f"invalid scenario kind {kind!r}; allowed: {SCENARIO_KINDS}")
        if scenario_id in self.scenarios:
            raise ValueError(f"scenario already exists: {scenario_id!r}")
        scenario = {
            "scenario_id": scenario_id,
            "kind": kind,
            "description": description,
            "conditions": list(conditions or []),
            "invalidation": invalidation,
            "impact_notes": impact_notes,
            "probability": None,  # N/D — never invented (§20)
        }
        self.scenarios[scenario_id] = scenario
        return scenario

    # --- Serializzazione --------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "nodes": list(self.nodes.values()),
            "edges": list(self.edges),
            "scenarios": list(self.scenarios.values()),
        }

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return path

    @classmethod
    def load(cls, path: str | Path) -> "KnowledgeGraph":
        path = Path(path)
        graph = cls()
        if not path.exists():
            return graph
        data = json.loads(path.read_text(encoding="utf-8"))
        for node in data.get("nodes", []):
            graph.nodes[node["node_id"]] = node
        graph.edges = list(data.get("edges", []))
        for scenario in data.get("scenarios", []):
            graph.scenarios[scenario["scenario_id"]] = scenario
        return graph
