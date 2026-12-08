"""AURELIUS CAPITAL — FastAPI application (Phase 1).

Rules:
- Absent data is reported as N/D / empty, never invented.
- No real orders are executed.
- All optional connector imports are guarded: the app must import and
  serve /health even when no connector or external dependency beyond
  FastAPI/SQLAlchemy is present.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings
from backend.app.core.security import (
    ApiRateLimiter,
    SECURITY_HEADERS,
    detect_prompt_injection,
    redact_secrets,
    setup_logging,
    validate_identifier,
)
from backend.app.office import OfficeTaskStore, office_state
from backend.app.risk.limits import KillSwitch, RiskConfig

VERSION = "0.1.0"

_PROJECT_ROOT = Path(__file__).resolve().parents[2]  # backend/app/main.py -> root progetto (Fase 5: prima parents[3] puntava a ~/workspace)
_REGISTRY_PATH = _PROJECT_ROOT / "data" / "registry.jsonl"
_KNOWLEDGE_PATH = _PROJECT_ROOT / "data" / "knowledge_graph.json"
_FRONTEND_DIR = _PROJECT_ROOT / "frontend"

app = FastAPI(title="AURELIUS CAPITAL", version=VERSION)

_LOGGER = setup_logging("aurelius")
_TASK_STORE = OfficeTaskStore()
_KILL_SWITCH = KillSwitch()
_API_LIMITER = ApiRateLimiter(
    max_calls=int(os.getenv("AURELIUS_RATE_LIMIT_PER_MINUTE", "600")),
    window_seconds=60.0,
)
_API_KEY = os.getenv("AURELIUS_API_KEY") or None
if _API_KEY is None:
    # Sicurezza (2026-12-08): senza chiave le scritture API sono aperte
    # in locale per la DEMO. Non esporre mai il servizio su internet
    # senza AURELIUS_API_KEY — vedi SECURITY.md.
    _LOGGER.warning(
        "AURELIUS_API_KEY non impostata: le scritture API sono aperte "
        "in locale (modalita DEMO). Non esporre questo servizio su internet."
    )


@app.middleware("http")
async def _security_middleware(request: Request, call_next):
    """Header di sicurezza, logging senza segreti, rate limit, API key.

    - La chiave API (se ``AURELIUS_API_KEY`` è impostata) è richiesta
      solo per le scritture (POST/PUT/DELETE/PATCH) sulle API; senza
      chiave configurata le scritture restano aperte in locale (default
      DEMO, documentato in README/.env.example).
    - Il rate limit non si applica a /health né al frontend statico.
    """
    started = time.monotonic()
    path = request.url.path
    client = request.client.host if request.client else "unknown"
    if _API_KEY and request.method in ("POST", "PUT", "DELETE", "PATCH"):
        if not path.startswith("/ui") and request.headers.get("x-api-key") != _API_KEY:
            return JSONResponse(
                status_code=401,
                content={"detail": "API key richiesta (header x-api-key)"},
                headers=SECURITY_HEADERS,
            )
    if not path.startswith(("/health", "/ui", "/vendor")):
        if not _API_LIMITER.allow(client):
            return JSONResponse(
                status_code=429,
                content={"detail": "rate limit superato, riprovare tra 60s"},
                headers={**SECURITY_HEADERS, "Retry-After": "60"},
            )
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers[key] = value
    elapsed_ms = (time.monotonic() - started) * 1000.0
    _LOGGER.info(
        "%s %s -> %s (%.1f ms) client=%s",
        request.method, redact_secrets(path), response.status_code,
        elapsed_ms, client,
    )
    return response


def _get_committee():
    """Comitato persistente (DB) o nuovo comitato vuoto in fallback."""
    try:
        from backend.app.committee.store import load_committee

        return load_committee()
    except Exception:  # noqa: BLE001 - DB assente/corrotto: in memoria
        from backend.app.committee import Committee

        return Committee()


def _persist_committee(committee) -> None:
    try:
        from backend.app.committee.store import save_committee

        save_committee(committee)
    except Exception:  # noqa: BLE001 - la mutazione in memoria resta
        pass


_COMMITTEE = _get_committee()


def _get_graph():
    try:
        from backend.app.knowledge import KnowledgeGraph

        return KnowledgeGraph.load(_KNOWLEDGE_PATH)
    except Exception:  # noqa: BLE001
        from backend.app.knowledge import KnowledgeGraph

        return KnowledgeGraph()


_GRAPH = _get_graph()


def _persist_graph() -> None:
    try:
        _GRAPH.save(_KNOWLEDGE_PATH)
    except Exception:  # noqa: BLE001
        pass


def _fallback_sources() -> list[dict]:
    """Honest default: every source unavailable until a connector loads."""
    reason = "connector not yet loaded"
    return [
        {"name": "FRED", "status": "unavailable", "reason": reason},
        {"name": "CoinGecko", "status": "unavailable", "reason": reason},
        {"name": "ECB", "status": "unavailable", "reason": reason},
        {"name": "Gold", "status": "unavailable", "reason": reason},
    ]


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    return {"status": "ok", "mode": settings.mode, "version": VERSION}


@app.get("/")
def root() -> RedirectResponse:
    """La UI è in /ui/ (frontend statico servito con API reali)."""
    return RedirectResponse(url="/ui/", status_code=302)


@app.get("/capabilities")
def capabilities() -> dict:
    """Capacità reali del sistema (guidano i pulsanti disabilitati in UI).

    Nessuna capacità viene dichiarata attiva senza verifica: PDF solo
    se reportlab è importabile, scheduler solo se un processo esterno
    è in esecuzione (qui sempre False: va avviato esplicitamente).
    """
    try:
        import reportlab  # noqa: F401  # type: ignore

        pdf_available = True
    except ImportError:
        pdf_available = False
    from backend.app.reports import morning_time

    return {
        "version": VERSION,
        "mode": get_settings().mode,
        "pdf_available": pdf_available,
        "pdf_note": (
            "PDF disponibile (reportlab installata)"
            if pdf_available
            else "PDF non disponibile — libreria reportlab assente (PDF = NOT RUN)"
        ),
        "scheduler_active": False,
        "scheduler_note": (
            "Nessuno scheduler attivo: avviare esplicitamente "
            "python -m worker.scheduler per il Morning Briefing 07:00"
        ),
        "three_available": (_FRONTEND_DIR / "vendor" / "three.min.js").exists(),
        "api_key_required": _API_KEY is not None,
        "rate_limit_per_minute": _API_LIMITER.max_calls,
        "morning_time": morning_time(),
    }


@app.get("/risk")
def risk() -> dict:
    """Limiti di rischio §18 e stato del kill switch (capitale virtuale)."""
    config = RiskConfig()
    return {
        "virtual_capital_usd": str(config.virtual_capital_usd),
        "risk_per_trade_pct": str(config.risk_per_trade_pct),
        "risk_per_trade_usd": str(
            config.virtual_capital_usd * config.risk_per_trade_pct
        ),
        "daily_loss_limit_pct": str(config.daily_loss_limit_pct),
        "daily_loss_limit_usd": str(
            config.virtual_capital_usd * config.daily_loss_limit_pct
        ),
        "max_new_entries_per_day": config.max_new_entries_per_day,
        "min_net_reward_risk": config.min_net_reward_risk,
        "max_positions_per_strategy": config.max_positions_per_strategy,
        "kill_switch_active": _KILL_SWITCH.is_active(),
        "kill_switch_history": list(_KILL_SWITCH.history),
    }


class KillSwitchIn(BaseModel):
    active: bool
    reason: str = ""


@app.post("/risk/kill-switch")
def risk_kill_switch(body: KillSwitchIn) -> dict:
    """Attiva/disattiva manualmente il kill switch (§18)."""
    if body.active:
        _KILL_SWITCH.trigger(body.reason or "attivato manualmente dalla UI")
    else:
        _KILL_SWITCH.reset()
    return {
        "kill_switch_active": _KILL_SWITCH.is_active(),
        "history": list(_KILL_SWITCH.history),
    }


@app.get("/settings")
def settings_view() -> dict:
    """Impostazioni pubbliche (mai segreti): modalità, capitale, briefing."""
    from backend.app.reports import morning_time, next_morning_briefing

    return {
        **get_settings().public_summary(),
        "morning_time": morning_time(),
        "next_morning_briefing_utc": next_morning_briefing().isoformat(),
        "scheduler_active": False,
    }


# --- Task reali degli agenti e stato ufficio (§2, Fase 5) --------------------

class AgentTaskIn(BaseModel):
    assignee: str
    priority: int = 3
    input_data: dict = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)


@app.get("/agents/tasks")
def agent_tasks(status: str | None = None) -> dict:
    return {"tasks": _TASK_STORE.list_records(status=status)}


@app.post("/agents/tasks", status_code=201)
def agent_task_create(body: AgentTaskIn) -> dict:
    from backend.app.agents.roles import all_agents

    if not validate_identifier(body.assignee.replace(" ", "_").replace("/", "_")):
        raise HTTPException(status_code=422, detail="invalid assignee identifier")
    try:
        task = _TASK_STORE.submit_task(
            body.assignee, body.priority, body.input_data, body.sources,
            valid_agents={a.name for a in all_agents()},
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _TASK_STORE.get_record(task.task_id)  # type: ignore[return-value]


@app.get("/agents/tasks/{task_id}")
def agent_task_get(task_id: str) -> dict:
    record = _TASK_STORE.get_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    return record


@app.post("/agents/tasks/{task_id}/run")
def agent_task_run(task_id: str) -> dict:
    from backend.app.agents.roles import all_agents

    try:
        return _TASK_STORE.run_task(task_id, all_agents())
    except KeyError:
        raise HTTPException(status_code=404, detail="task not found")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/office/state")
def office_state_view() -> dict:
    """Stato dell'ufficio 3D: solo stati reali (task/comitato), mai simulati."""
    from backend.app.agents.roles import all_agents

    return office_state(all_agents(), _TASK_STORE, _COMMITTEE)


@app.get("/sources")
async def sources() -> dict:
    """Matrice delle fonti allo stato LIVE (fetch reali, Fase 3).

    Esegue ``fetch_all_status()``: ogni riga riporta lo stato
    misurato (connected/partial/unavailable), latenza, ultimo dato
    valido e errore. Se il controllo live fallisce, ritorna la lista
    statica iniziale con una nota esplicita — mai uno stato inventato.
    """
    try:
        from backend.app.connectors import fetch_all_status_cached  # type: ignore

        return {"sources": await fetch_all_status_cached(), "cached": True}
    except Exception as exc:  # noqa: BLE001 - report, don't invent
        return {
            "sources": _fallback_sources(),
            "note": "N/D — controllo live delle fonti fallito",
            "error": str(exc),
        }


@app.get("/performance")
def performance(mode: str | None = None) -> dict:
    """Metriche §16 dai trade chiusi registrati nel registro.

    Legge gli eventi terminali di ``data/registry.jsonl`` (solo
    P&L netti registrati dalla verifica esiti), separa per modalita'
    (BACKTEST/REPLAY/FORWARD/PAPER/DEMO, mai aggregate) e ritorna
    ``modes``. Con ``?mode=PAPER`` ritorna solo quella modalita'.
    Senza trade valutabili ogni metrica e' N/D (``None``).
    """
    try:
        from backend.app.performance.metrics import (  # type: ignore
            compute_all_modes,
            metrics_from_registry_events,
        )
    except Exception as exc:  # noqa: BLE001
        return {"modes": {}, "note": "N/D — modulo performance non disponibile", "error": str(exc)}
    events: list[dict] = []
    try:
        if _REGISTRY_PATH.exists():
            with _REGISTRY_PATH.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        events.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
    except OSError:
        events = []
    trades = metrics_from_registry_events(events)
    modes = compute_all_modes(trades)
    if mode is not None:
        modes = {mode: modes[mode]} if mode in modes else {}
    if not modes:
        return {
            "modes": {},
            "note": "N/D — nessun trade chiuso valutabile registrato",
        }
    return {"modes": modes}


@app.get("/quotes")
async def quotes() -> dict:
    """Live quotes only from a real, importable connector.

    Uses the CoinGecko connector's ``fetch_crypto_prices()`` when
    importable; on any failure returns an empty list with an honest
    note — never invented prices.
    """
    try:
        from backend.app.connectors.coingecko import fetch_crypto_prices  # type: ignore
    except Exception as exc:  # connector not yet implemented
        return {
            "quotes": [],
            "note": "N/D — nessun feed collegato in questa risposta",
            "error": str(exc),
        }
    try:
        result = await fetch_crypto_prices()
    except Exception as exc:  # noqa: BLE001 - report, don't invent
        return {
            "quotes": [],
            "note": "N/D — nessun feed collegato in questa risposta",
            "error": str(exc),
        }
    if result.status.value != "connected" or not isinstance(result.data, dict):
        return {
            "quotes": [],
            "note": "N/D — nessun feed collegato in questa risposta",
            "error": result.error or "source unavailable",
            "source": result.source_id,
            "status": result.status.value,
        }
    quote_list = [
        {
            "symbol": coin_id,
            "price_usd": entry.get("usd"),
            "source": result.source_id,
            "fetched_at_utc": result.fetched_at_utc.isoformat(),
            "latency_ms": result.latency_ms,
        }
        for coin_id, entry in result.data.items()
        if isinstance(entry, dict) and isinstance(entry.get("usd"), (int, float))
    ]
    return {"quotes": quote_list, "source": result.source_id}


@app.get("/signals")
def signals() -> dict:
    """Structured signals from the append-only registry (Fase 4).

    One entry per registered signal_id with its current state; empty
    when nothing was ever submitted — no signals invented.
    """
    settings = get_settings()
    try:
        from backend.app.registry.store import Registry

        events = Registry(_REGISTRY_PATH).events()
    except Exception:  # noqa: BLE001
        events = []
    seen: dict[str, dict] = {}
    for event in events:
        sid = event.get("signal_id")
        if not sid:
            continue
        seen[sid] = {
            "signal_id": sid,
            "state": event.get("state"),
            "last_event_at": event.get("timestamp"),
            "payload": event.get("payload", {}),
        }
    return {
        "signals": list(seen.values()),
        "note": (
            "N/D — nessun segnale registrato"
            if not seen
            else f"{len(seen)} segnali registrati"
        ),
        "mode": settings.mode,
    }


@app.get("/signals/{signal_id}")
def signal_detail(signal_id: str) -> dict:
    """All registry events for one signal (lifecycle, §15)."""
    try:
        from backend.app.registry.store import Registry

        events = Registry(_REGISTRY_PATH).events(signal_id)
    except Exception as exc:  # noqa: BLE001
        return {"signal_id": signal_id, "events": [], "error": str(exc)}
    if not events:
        raise HTTPException(status_code=404, detail="signal not found")
    return {"signal_id": signal_id, "events": events}


class SignalIn(BaseModel):
    symbol: str
    direction: str  # LONG | SHORT
    entry_low: float
    entry_high: float
    stop_loss: float
    take_profit: float
    mode: str = "PAPER"
    probability: float | None = None  # None = N/D, never invented


@app.post("/signals", status_code=201)
def create_signal(body: SignalIn) -> dict:
    """Register a structured signal (PROPOSED) in the append-only registry.

    Validation only; no trade is created and no order is executed.
    ``probability`` stays None unless the caller supplies a calibrated
    value — the API never invents one.
    """
    if body.direction.upper() not in ("LONG", "SHORT"):
        raise HTTPException(status_code=422, detail="direction must be LONG or SHORT")
    if body.entry_low > body.entry_high:
        raise HTTPException(
            status_code=422, detail="entry_low must be <= entry_high"
        )
    if body.probability is not None and not 0.0 <= body.probability <= 1.0:
        raise HTTPException(
            status_code=422, detail="probability must be in [0, 1] or null"
        )
    signal_id = str(uuid.uuid4())
    try:
        from backend.app.registry.store import Registry, SignalState

        Registry(_REGISTRY_PATH).append(
            signal_id,
            SignalState.PROPOSED,
            {
                "symbol": body.symbol,
                "direction": body.direction.upper(),
                "entry_low": body.entry_low,
                "entry_high": body.entry_high,
                "stop_loss": body.stop_loss,
                "take_profit": body.take_profit,
                "mode": body.mode,
                "probability": body.probability,
            },
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"registry write failed: {exc}")
    return {"signal_id": signal_id, "state": "PROPOSED"}


class SimulateIn(BaseModel):
    signal_id: str | None = None
    symbol: str
    direction: str
    entry_low: float
    entry_high: float
    stop: float
    target: float
    venue: str | None = None
    mode: str = "PAPER"
    quantity: float = 1.0
    contract_multiplier: float = 1.0
    commission_per_unit: float = 0.0
    slippage_per_unit: float = 0.0
    funding_per_unit_per_day: float = 0.0
    entry_expiry_index: int | None = None
    max_holding_index: int | None = None
    candles: list[dict] = Field(default_factory=list)


@app.post("/simulate")
def simulate(body: SimulateIn) -> dict:
    """Simulate a signal over caller-supplied candles (§14-15).

    Candles are supplied by the caller (real or DEMO data); the API
    invents none. Returns the simulator outcome, never a real fill.
    """
    if body.direction.upper() not in ("LONG", "SHORT"):
        raise HTTPException(status_code=422, detail="direction must be LONG or SHORT")
    if not body.candles:
        raise HTTPException(status_code=422, detail="candles are required")
    try:
        from backend.app.execution.simulator import SignalSpec, simulate_signal

        outcome = simulate_signal(
            SignalSpec(
                signal_id=body.signal_id or str(uuid.uuid4()),
                symbol=body.symbol,
                direction=body.direction.upper(),
                entry_low=body.entry_low,
                entry_high=body.entry_high,
                stop=body.stop,
                target=body.target,
                venue=body.venue,
                mode=body.mode,
                quantity=body.quantity,
                contract_multiplier=body.contract_multiplier,
                commission_per_unit=body.commission_per_unit,
                slippage_per_unit=body.slippage_per_unit,
                funding_per_unit_per_day=body.funding_per_unit_per_day,
                entry_expiry_index=body.entry_expiry_index,
                max_holding_index=body.max_holding_index,
            ),
            list(body.candles),
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=str(exc))
    return asdict(outcome)


# --- Agenti (§3, 24 ruoli) -------------------------------------------------

@app.get("/agents")
def agents() -> dict:
    """The 24 logical agent roles with name and role."""
    from backend.app.agents.roles import all_agents

    return {
        "agents": [
            {"name": agent.name, "role": agent.role} for agent in all_agents()
        ],
        "count": len(all_agents()),
    }


class AnalyzeIn(BaseModel):
    evidence_map: dict[str, list[dict]] = Field(default_factory=dict)


@app.post("/agents/analyze")
def analyze_agents(body: AnalyzeIn) -> dict:
    """Run all 24 agents independently on their own evidence (§3).

    Each agent receives ONLY its own evidence slice, so judgements
    are formed before any agent sees another's. Dissents are
    conserved in the response.
    """
    from backend.app.agents.roles import (
        all_agents,
        collect_dissents,
        independent_analyses,
    )

    agents_list = all_agents()
    analyses = independent_analyses(agents_list, body.evidence_map)
    # Neutralizzazione prompt injection (§6/§24): le evidenze sono dati
    # non fidati. I pattern vengono segnalati e non eseguiti (gli agenti
    # sono rule-based e leggono solo chiavi note); la risposta lo dichiara.
    injection_flags: dict[str, list[str]] = {}
    for name, evidence in body.evidence_map.items():
        hits: list[str] = []
        for item in evidence:
            if isinstance(item, dict):
                for value in item.values():
                    if isinstance(value, str):
                        for pattern in detect_prompt_injection(value):
                            if pattern not in hits:
                                hits.append(pattern)
        if hits:
            injection_flags[name] = hits
    return {
        "analyses": [
            {
                "agent": a.agent,
                "judgement": a.judgement,
                "confidence": a.confidence,
                "dissent": a.dissent,
                "sources": a.sources,
            }
            for a in analyses
        ],
        "dissents": collect_dissents(analyses),
        "injection_flags": injection_flags,
        "injection_note": (
            "Pattern di istruzione rilevati nelle evidenze e neutralizzati "
            "(non eseguiti)" if injection_flags else None
        ),
    }


# --- Comitato (§13, persistente in DB) --------------------------------------

class ProposalIn(BaseModel):
    title: str
    symbol: str
    direction: str
    payload: dict = Field(default_factory=dict)


class VoteIn(BaseModel):
    member: str
    vote: str
    rationale: str | None = None
    evidence: list[str] = Field(default_factory=list)


class VetoIn(BaseModel):
    officer: str
    reason: str


class RiskIn(BaseModel):
    officer: str
    approved: bool
    reason: str | None = None


def _committee_record(proposal_id: str) -> dict:
    return _COMMITTEE.record(proposal_id)


@app.get("/committee/proposals")
def committee_list() -> dict:
    return {
        "proposals": [
            _COMMITTEE.record(pid) for pid in list(_COMMITTEE.proposals)
        ]
    }


@app.post("/committee/proposals", status_code=201)
def committee_create(body: ProposalIn) -> dict:
    try:
        proposal = _COMMITTEE.submit_proposal(
            title=body.title,
            symbol=body.symbol,
            direction=body.direction,
            payload=body.payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal.proposal_id)


@app.get("/committee/proposals/{proposal_id}")
def committee_get(proposal_id: str) -> dict:
    try:
        return _committee_record(proposal_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="proposal not found")


@app.post("/committee/proposals/{proposal_id}/vote")
def committee_vote(proposal_id: str, body: VoteIn) -> dict:
    try:
        _COMMITTEE.cast_vote(
            proposal_id,
            body.member,
            body.vote,
            rationale=body.rationale,
            evidence=body.evidence,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal_id)


@app.post("/committee/proposals/{proposal_id}/veto")
def committee_veto(proposal_id: str, body: VetoIn) -> dict:
    try:
        ok = _COMMITTEE.veto(proposal_id, body.officer, body.reason)
    except KeyError:
        raise HTTPException(status_code=404, detail="proposal not found")
    if not ok:
        raise HTTPException(
            status_code=403, detail="only CRO / Data Integrity Officer can veto"
        )
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal_id)


@app.post("/committee/proposals/{proposal_id}/clear-veto")
def committee_clear_veto(proposal_id: str, body: VetoIn) -> dict:
    try:
        ok = _COMMITTEE.clear_veto(proposal_id, body.officer)
    except KeyError:
        raise HTTPException(status_code=404, detail="proposal not found")
    if not ok:
        raise HTTPException(
            status_code=403,
            detail="only the officer who placed the veto can clear it",
        )
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal_id)


@app.post("/committee/proposals/{proposal_id}/authorize-risk")
def committee_authorize_risk(proposal_id: str, body: RiskIn) -> dict:
    try:
        ok = _COMMITTEE.authorize_risk(
            proposal_id, body.officer, body.approved, reason=body.reason
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="proposal not found")
    if not ok:
        raise HTTPException(
            status_code=403, detail="only the Chief Risk Officer authorizes risk"
        )
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal_id)


@app.post("/committee/proposals/{proposal_id}/decide")
def committee_decide(proposal_id: str) -> dict:
    try:
        _COMMITTEE.decide(proposal_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="proposal not found")
    _persist_committee(_COMMITTEE)
    return _committee_record(proposal_id)


# --- Report (§23) ------------------------------------------------------------

@app.get("/reports/{kind}")
def report(kind: str, format: str = "json") -> Response:
    """Build a report from live inputs; export JSON / CSV / PDF.

    PDF returns 501 with an honest note when ``reportlab`` is not
    installed (PDF = NOT RUN, never faked).
    """
    from backend.app.performance.metrics import (
        compute_all_modes,
        metrics_from_registry_events,
    )
    from backend.app.reports import (
        build_report,
        report_to_csv,
        report_to_json,
        report_to_pdf,
    )

    if kind not in ("morning", "london", "ny_opening", "intraday", "closing", "weekly", "monthly"):
        raise HTTPException(status_code=404, detail="unknown report kind")
    # Sources from the TTL cache only (populated by GET /sources):
    # a report never triggers a slow live fetch itself, and absent
    # cached data is rendered as N/D.
    try:
        from backend.app.connectors import get_source_cache

        cached_sources = get_source_cache().get("sources")
        sources = list(cached_sources) if isinstance(cached_sources, list) else []
    except Exception:  # noqa: BLE001
        sources = []
    try:
        events: list[dict] = []
        if _REGISTRY_PATH.exists():
            with _REGISTRY_PATH.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        try:
                            events.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
        modes = compute_all_modes(metrics_from_registry_events(events))
    except Exception:  # noqa: BLE001
        modes = {}
    tallies = [_COMMITTEE.tally(pid) for pid in list(_COMMITTEE.proposals)]
    signals_list = signals()["signals"]
    built = build_report(
        kind,
        sources=sources,
        committee_tallies=tallies,
        performance_modes=modes,
        signals=signals_list,
    )
    if format == "csv":
        return Response(
            content=report_to_csv(built), media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=aurelius-{kind}.csv"},
        )
    if format == "pdf":
        pdf = report_to_pdf(built)
        if pdf is None:
            return Response(
                content=json.dumps(
                    {
                        "pdf_available": False,
                        "note": "PDF non disponibile — libreria reportlab assente (PDF = NOT RUN)",
                    }
                ),
                media_type="application/json",
                status_code=501,
            )
        return Response(
            content=pdf, media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=aurelius-{kind}.pdf"},
        )
    return Response(content=report_to_json(built), media_type="application/json")


# --- Knowledge graph (§20) ---------------------------------------------------

class NodeIn(BaseModel):
    node_id: str
    node_type: str
    label: str
    source: str
    valid_from: str | None = None
    valid_to: str | None = None
    uncertainty: str = "unknown"


class EdgeIn(BaseModel):
    from_id: str
    to_id: str
    relation: str
    source: str
    validity: str | None = None
    uncertainty: str = "unknown"


class ScenarioIn(BaseModel):
    scenario_id: str
    kind: str
    description: str
    conditions: list[str] = Field(default_factory=list)
    invalidation: str | None = None
    impact_notes: str | None = None


@app.get("/knowledge-graph")
def knowledge_graph() -> dict:
    return _GRAPH.to_dict()


@app.post("/knowledge-graph/nodes", status_code=201)
def kg_add_node(body: NodeIn) -> dict:
    try:
        node = _GRAPH.add_node(
            body.node_id, body.node_type, body.label,
            source=body.source, valid_from=body.valid_from,
            valid_to=body.valid_to, uncertainty=body.uncertainty,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _persist_graph()
    return node


@app.post("/knowledge-graph/edges", status_code=201)
def kg_add_edge(body: EdgeIn) -> dict:
    try:
        edge = _GRAPH.add_edge(
            body.from_id, body.to_id, body.relation,
            source=body.source, validity=body.validity,
            uncertainty=body.uncertainty,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _persist_graph()
    return edge


@app.post("/knowledge-graph/scenarios", status_code=201)
def kg_add_scenario(body: ScenarioIn) -> dict:
    try:
        scenario = _GRAPH.add_scenario(
            body.scenario_id, body.kind,
            description=body.description, conditions=body.conditions,
            invalidation=body.invalidation, impact_notes=body.impact_notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _persist_graph()
    return scenario


# --- Laboratorio quantitativo (§17) ------------------------------------------

class LabRunIn(BaseModel):
    name: str = "research-run"
    prices: list[float]
    params: dict = Field(default_factory=dict)
    seed: int = 42
    n_splits: int = 3
    purge: int = 0
    embargo: int = 0
    commission_bps: float = 0.0
    slippage_bps: float = 0.0


@app.post("/lab/run", status_code=201)
def lab_run(body: LabRunIn) -> dict:
    """Versioned walk-forward research run on caller-supplied prices."""
    from backend.app.quant.lab import run_research_run

    try:
        run = run_research_run(
            body.name,
            list(body.prices),
            params=body.params,
            seed=body.seed,
            n_splits=body.n_splits,
            purge=body.purge,
            embargo=body.embargo,
            commission_bps=body.commission_bps,
            slippage_bps=body.slippage_bps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    try:
        from sqlalchemy.orm import Session

        from backend.app.core.db import init_db
        from backend.app.core.models import ResearchRun

        engine = init_db()
        with Session(engine) as session:
            session.add(
                ResearchRun(
                    name=body.name,
                    status="completed",
                    params_json=run["params"],
                    result_json=run,
                )
            )
            session.commit()
    except Exception:  # noqa: BLE001 - run result still returned
        pass
    return run


@app.get("/registry")
def registry() -> dict:
    """Append-only registry events (max 100), read from data/registry.jsonl."""
    events: list[dict] = []
    try:
        if _REGISTRY_PATH.exists():
            with _REGISTRY_PATH.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        events.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
                    if len(events) >= 100:
                        break
    except OSError:
        events = []
    return {"events": events}


# --- Frontend statico (Fase 5) ----------------------------------------------
# Servito DOPO le route API, così /health, /sources, ecc. non vengono
# oscurati. La UI chiama solo le API reali sopra; nessun dato inventato.
if _FRONTEND_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="ui")
