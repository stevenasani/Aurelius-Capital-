"""Verifica automatica degli esiti — AURELIUS CAPITAL (Fase 3, §15).

:func:`verify_signal_outcome` esegue la verifica solo dopo
pubblicazione/attivazione del segnale (stato di registro APPROVED,
PENDING, ENTRY_TRIGGERED o ACTIVE). Un segnale ancora PROPOSED,
REJECTED o CANCELLED viene rifiutato con ``UNVERIFIABLE`` e NON viene
registrato alcun esito (mai una vincita/perdita su un segnale non
pubblicato).

Coerenza dei dati, prima della simulazione:
- venue: se il segnale dichiara una venue, ogni candela che dichiara
  una venue deve coincidere; mismatch -> ``UNVERIFIABLE``;
- bid/ask: se una candela porta bid e ask, deve valere ``bid <= ask``;
  altrimenti -> ``UNVERIFIABLE`` (dati incoerenti, mai simulati).

L'esito della simulazione viene registrato nel registro append-only
con hash chain: mappatura ``NOT_A_WIN`` -> stato EXPIRED (payload con
``outcome="NOT_A_WIN"``, mai TP_HIT), ``TP_HIT``/``SL_HIT``/
``EXPIRED``/``AMBIGUOUS``/``PENDING`` -> stato omonimo. Il payload
registra ``pnl_net``, ``pnl_gross``, ``costs_total``, ``mfe``, ``mae``,
``duration_seconds``, ``exit_price``, ``reason``, ``venue`` e ``mode``.
"""

from __future__ import annotations

from .simulator import Candle, Outcome, SignalSpec, simulate_signal

# Stati di registro che autorizzano la verifica dell'esito: il segnale
# e' stato pubblicato e/o attivato (non solo proposto).
_VERIFIABLE_STATES = {"APPROVED", "PENDING", "ENTRY_TRIGGERED", "ACTIVE"}

# Mappatura esito simulazione -> stato di registro.
_STATE_MAP = {
    "TP_HIT": "TP_HIT",
    "SL_HIT": "SL_HIT",
    "EXPIRED": "EXPIRED",
    "AMBIGUOUS": "AMBIGUOUS",
    "PENDING": "PENDING",
    "PARTIAL": "PARTIAL",
    "CLOSED": "CLOSED",
    "NOT_A_WIN": "EXPIRED",
}


def verify_signal_outcome(registry, signal: SignalSpec, candles: list[Candle]) -> Outcome:
    """Verifica l'esito di ``signal`` e lo registra, se verificabile.

    ``registry`` e' un :class:`backend.app.registry.store.Registry`
    (o un oggetto con ``current_state(signal_id)`` e
    ``append(signal_id, state, payload)``). Ritorna sempre un
    :class:`Outcome`; per i casi rifiutati/non verificabili non viene
    scritto alcun evento di esito nel registro.
    """
    current = registry.current_state(signal.signal_id)
    if current is None or current.value not in _VERIFIABLE_STATES:
        return Outcome(
            signal_id=signal.signal_id,
            status="UNVERIFIABLE",
            reason="signal_not_published_or_activated",
            quantity_requested=signal.quantity,
            venue=signal.venue,
            mode=signal.mode,
            data_quality_notes=[
                "current registry state: %s"
                % (current.value if current is not None else "none")
            ],
        )

    # --- Coerenza venue ------------------------------------------------------
    if signal.venue is not None:
        for candle in candles:
            candle_venue = candle.get("venue")
            if candle_venue is not None and candle_venue != signal.venue:
                outcome = Outcome(
                    signal_id=signal.signal_id,
                    status="UNVERIFIABLE",
                    reason="venue_mismatch",
                    quantity_requested=signal.quantity,
                    venue=signal.venue,
                    mode=signal.mode,
                    data_quality_notes=[
                        "candle venue %r != signal venue %r"
                        % (candle_venue, signal.venue)
                    ],
                )
                _record(registry, signal, outcome)
                return outcome

    # --- Coerenza bid/ask -----------------------------------------------------
    for candle in candles:
        bid, ask = candle.get("bid"), candle.get("ask")
        if isinstance(bid, (int, float)) and isinstance(ask, (int, float)):
            if bid > ask:
                outcome = Outcome(
                    signal_id=signal.signal_id,
                    status="UNVERIFIABLE",
                    reason="bid_above_ask",
                    quantity_requested=signal.quantity,
                    venue=signal.venue,
                    mode=signal.mode,
                    data_quality_notes=[
                        "bid %s > ask %s in a candle" % (bid, ask)
                    ],
                )
                _record(registry, signal, outcome)
                return outcome

    outcome = simulate_signal(signal, candles)
    _record(registry, signal, outcome)
    return outcome


def _record(registry, signal: SignalSpec, outcome: Outcome) -> None:
    """Registra l'esito nel registro append-only (stato mappato)."""
    from backend.app.registry.store import SignalState

    state_name = _STATE_MAP.get(outcome.status, "UNVERIFIABLE")
    try:
        state = SignalState(state_name)
    except ValueError:
        state = SignalState.UNVERIFIABLE
    registry.append(
        signal.signal_id,
        state,
        {
            "outcome": outcome.status,
            "reason": outcome.reason,
            "venue": outcome.venue,
            "mode": outcome.mode,
            "entry_price": outcome.entry_price,
            "exit_price": outcome.exit_price,
            "quantity_filled": outcome.quantity_filled,
            "quantity_cancelled": outcome.quantity_cancelled,
            "pnl_gross": outcome.pnl_gross,
            "costs_total": outcome.costs_total,
            "pnl_net": outcome.pnl_net,
            "mfe": outcome.mfe,
            "mae": outcome.mae,
            "duration_seconds": outcome.duration_seconds,
            "fills": outcome.fills,
            "data_quality_notes": outcome.data_quality_notes,
        },
    )
