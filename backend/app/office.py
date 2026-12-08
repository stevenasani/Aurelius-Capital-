"""Stato reale dell'ufficio 3D — AURELIUS CAPITAL (Fase 5, §2).

Regola assoluta: lo stato di ogni avatar deriva SOLO da dati reali
già esistenti nel sistema:
- un AgentTask reale in coda/in esecuzione/completato/errore
  (``backend/app/agents/base.py``), oppure
- una proposta di comitato APERTA (stato PROPOSED) per un membro
  votante -> "meeting" (il membro è convocato in sala comitato),
- altrimenti "idle" (nessun task assegnato, nessuna riunione aperta).

Nessun movimento, nessuna attività e nessun avatar viene simulato:
se non c'è un task reale, l'agente è idle alla sua postazione.
Le transizioni di un task (queued -> researching -> validating ->
completed/error) avvengono solo durante l'esecuzione reale di
``run_task`` (analisi rule-based sull'evidenza fornita).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.agents.base import AgentTask, TaskQueue, VALID_STATUSES
from backend.app.core.security import scan_evidence

# Stanze dell'ufficio (§2) con gli agenti assegnati (home room).
# Ufficio del fondatore, sala server, archivio e mappa globale non
# hanno agenti assegnati: sono stanze reali dell'edificio, non scrivanie.
ROOMS: tuple[dict[str, Any], ...] = (
    {"room_id": "trading_floor", "name": "Trading Floor", "agents": [
        "Market Microstructure Analyst", "Institutional Flow Analyst",
        "Execution Analyst", "Gold Analyst", "Crypto Analyst",
        "Equity Analyst", "Fixed Income Analyst", "FX Analyst",
        "Derivatives & Volatility Analyst", "Portfolio Manager"]},
    {"room_id": "committee_room", "name": "Sala del Comitato", "agents": []},
    {"room_id": "founder_office", "name": "Ufficio del Fondatore", "agents": []},
    {"room_id": "cio_office", "name": "Ufficio del CIO", "agents": ["CIO"]},
    {"room_id": "quant_lab", "name": "Laboratorio Quantitativo", "agents": [
        "Quantitative Researcher", "Statistical Auditor"]},
    {"room_id": "macro_dept", "name": "Dipartimenti Macro e Geopolitica", "agents": [
        "Chief Economist", "Fed Analyst", "Global Central Banks Analyst",
        "Geopolitical Analyst", "Political Analyst",
        "News Intelligence Analyst", "Emerging Opportunities Analyst"]},
    {"room_id": "risk_room", "name": "Risk Room", "agents": [
        "Chief Risk Officer", "Data Integrity & Compliance Officer"]},
    {"room_id": "server_room", "name": "Sala Server", "agents": []},
    {"room_id": "archive", "name": "Archivio", "agents": []},
    {"room_id": "performance_center", "name": "Performance Center", "agents": [
        "Performance Analyst"]},
    {"room_id": "global_map", "name": "Mappa Globale", "agents": []},
)

AGENT_ROOM: dict[str, str] = {
    agent: room["room_id"] for room in ROOMS for agent in room["agents"]
}

# Colori di stato (anche in 2D): usati dal frontend, documentati qui.
STATUS_COLORS: dict[str, str] = {
    "idle": "#8a8f98",
    "queued": "#d9a441",
    "researching": "#4da3ff",
    "validating": "#b07fe8",
    "meeting": "#e8c15a",
    "completed": "#3fae6a",
    "error": "#d64545",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class OfficeTaskStore:
    """Registro in memoria dei task reali degli agenti.

    In memoria per design (perso al riavvio, dichiarato in README):
    i task sono unità di lavoro della sessione, non record permanenti
    — il registro permanente resta ``data/registry.jsonl`` (§15).
    """

    def __init__(self) -> None:
        self.queue = TaskQueue()
        self._records: dict[str, dict[str, Any]] = {}

    def submit_task(
        self, assignee: str, priority: int, input_data: dict,
        sources: list[str], valid_agents: set[str],
    ) -> AgentTask:
        if assignee not in valid_agents:
            raise ValueError(f"unknown agent: {assignee!r}")
        if not 1 <= priority <= 5:
            raise ValueError("priority must be in [1, 5]")
        task = AgentTask(
            priority=priority, assignee=assignee, status="queued",
            input_data=dict(input_data), sources=list(sources),
        )
        self.queue.submit(task)
        self._records[task.task_id] = {
            "task_id": task.task_id,
            "assignee": assignee,
            "priority": priority,
            "status": "queued",
            "input_data": dict(input_data),
            "sources": list(sources),
            "output_data": None,
            "injection_flags": {},
            "created_at_utc": _now_iso(),
            "updated_at_utc": _now_iso(),
        }
        return task

    def get_record(self, task_id: str) -> dict[str, Any] | None:
        return self._records.get(task_id)

    def list_records(self, status: str | None = None) -> list[dict[str, Any]]:
        records = list(self._records.values())
        if status is not None:
            records = [r for r in records if r["status"] == status]
        return records

    def run_task(self, task_id: str, agents: list) -> dict[str, Any]:
        """Esegue davvero il task: analisi rule-based dell'agente assegnato.

        Transizioni reali: queued -> researching (analisi) ->
        validating (controllo fonti/evidenze) -> completed, oppure
        error se l'analisi solleva un'eccezione. Nessun passaggio è
        simulato: ogni stato corrisponde a una fase eseguita.
        """
        record = self._records.get(task_id)
        if record is None:
            raise KeyError(f"unknown task_id: {task_id!r}")
        if record["status"] not in ("queued", "error"):
            raise ValueError(
                f"task {task_id!r} is {record['status']!r}, cannot run"
            )
        agent = next((a for a in agents if a.name == record["assignee"]), None)
        if agent is None:
            raise ValueError(f"unknown agent: {record['assignee']!r}")
        evidence = list(record["input_data"].get("evidence", []))
        flags = scan_evidence(evidence)
        record["injection_flags"] = flags
        task = next(
            (t for t in self.queue.list_tasks() if t.task_id == task_id), None
        )
        try:
            if task is not None:
                task.status = "researching"
            record["status"] = "researching"
            record["updated_at_utc"] = _now_iso()
            analysis = agent.analyze(evidence)
            if task is not None:
                task.status = "validating"
            record["status"] = "validating"
            record["updated_at_utc"] = _now_iso()
            # Validazione reale: le fonti dell'analisi devono provenire
            # dall'evidenza fornita (niente fonti inventate).
            valid = set(analysis.sources) <= {
                str(item.get("source"))
                for item in evidence
                if isinstance(item, dict) and item.get("source")
            }
            output = {
                "judgement": analysis.judgement,
                "confidence": analysis.confidence,
                "dissent": analysis.dissent,
                "sources": analysis.sources,
                "sources_validated": valid,
                "injection_flags": flags,
            }
            if task is not None:
                self.queue.complete(task_id, output)
            record["output_data"] = output
            record["status"] = "completed"
            record["updated_at_utc"] = _now_iso()
        except Exception as exc:  # noqa: BLE001 - errore reale registrato
            if task is not None:
                self.queue.fail(task_id, str(exc))
            record["output_data"] = {"error": str(exc)}
            record["status"] = "error"
            record["updated_at_utc"] = _now_iso()
        return record


def agent_status(
    name: str, store: OfficeTaskStore, committee=None,
) -> dict[str, Any]:
    """Stato reale di un agente: ultimo task reale, altrimenti meeting/idle."""
    records = [r for r in store.list_records() if r["assignee"] == name]
    latest = records[-1] if records else None
    votes: list[dict[str, Any]] = []
    meeting_proposal: str | None = None
    if committee is not None:
        for pid in list(getattr(committee, "proposals", {})):
            try:
                rec = committee.record(pid)
            except Exception:  # noqa: BLE001
                continue
            tally = rec.get("tally", {}) or {}
            for member, vote in (tally.get("votes", {}) or {}).items():
                if member == name:
                    votes.append({
                        "proposal_id": pid,
                        "vote": vote,
                        "title": rec.get("title"),
                        "state": rec.get("state"),
                    })
            if rec.get("state") == "PROPOSED" and name in committee.members:
                meeting_proposal = pid
    if latest is not None:
        status = latest["status"]
        return {
            "status": status,
            "task_id": latest["task_id"],
            "task_updated_at_utc": latest["updated_at_utc"],
            "sources": latest["sources"],
            "output": latest["output_data"],
            "error": (latest["output_data"] or {}).get("error")
            if latest["status"] == "error" else None,
            "injection_flags": latest["injection_flags"],
            "meeting_proposal": meeting_proposal,
            "votes": votes,
        }
    if meeting_proposal is not None:
        return {
            "status": "meeting", "task_id": None,
            "task_updated_at_utc": None, "sources": [],
            "output": None, "error": None, "injection_flags": {},
            "meeting_proposal": meeting_proposal, "votes": votes,
        }
    return {
        "status": "idle", "task_id": None, "task_updated_at_utc": None,
        "sources": [], "output": None, "error": None,
        "injection_flags": {}, "meeting_proposal": None, "votes": votes,
    }


def office_state(agents: list, store: OfficeTaskStore, committee=None) -> dict[str, Any]:
    """Stato completo dell'ufficio: stanze + agenti con stato reale."""
    assert set(VALID_STATUSES) >= {"idle", "queued", "researching",
                                   "validating", "meeting", "completed", "error"}
    agent_rows = []
    for agent in agents:
        st = agent_status(agent.name, store, committee)
        agent_rows.append({
            "name": agent.name,
            "role": agent.role,
            "room": AGENT_ROOM.get(agent.name, "trading_floor"),
            **st,
        })
    return {
        "generated_at_utc": _now_iso(),
        "rooms": [
            {"room_id": r["room_id"], "name": r["name"], "agents": list(r["agents"])}
            for r in ROOMS
        ],
        "agents": agent_rows,
        "status_colors": STATUS_COLORS,
        "note": (
            "Stati derivati solo da task reali e proposte di comitato aperte; "
            "nessuna attività simulata. Nessun task reale = idle."
        ),
    }
