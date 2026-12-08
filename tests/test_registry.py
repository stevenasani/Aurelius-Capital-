"""Test registro append-only con hash chain — AURELIUS CAPITAL.

Importa il modulo reale (``backend.app.registry.store``). Il registro
usa un file JSONL temporaneo (fixture ``tmp_path``): nessun file di
produzione viene toccato. Candele e segnali sono sintetici, etichettati
DEMO.
"""

import json

import pytest

from backend.app.registry.store import Registry, SignalState, verify_outcome


@pytest.fixture
def registry(tmp_path):
    return Registry(tmp_path / "registry.jsonl")


# --- Hash chain ---------------------------------------------------------------

def test_append_three_events_and_verify_chain(registry):
    registry.append("SIG-1", SignalState.PROPOSED, {"note": "first"})
    registry.append("SIG-1", SignalState.APPROVED, {"note": "second"})
    registry.append("SIG-1", SignalState.ENTRY_TRIGGERED, {"note": "third"})
    assert len(registry.events("SIG-1")) == 3
    assert registry.verify_chain() is True


def test_tampered_row_breaks_chain(registry):
    registry.append("SIG-1", SignalState.PROPOSED, {"note": "first"})
    registry.append("SIG-1", SignalState.APPROVED, {"note": "second"})
    registry.append("SIG-1", SignalState.ENTRY_TRIGGERED, {"note": "third"})
    assert registry.verify_chain() is True

    lines = registry.path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[1])
    tampered["payload"] = {"note": "tampered"}
    lines[1] = json.dumps(tampered)
    registry.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert registry.verify_chain() is False


# --- verify_outcome ------------------------------------------------------------
# DEMO long: ingresso [100, 101], stop 95, target 110.

def test_verify_outcome_target_before_entry_is_not_a_win():
    # DEMO: la prima candela tocca il target senza mai toccare l'ingresso.
    candles = [{"high": 111, "low": 105, "close": 108}]
    assert (
        verify_outcome(
            entry_low=100, entry_high=101, stop=95, target=110, candles=candles
        )
        == "NOT_A_WIN"
    )


def test_verify_outcome_stop_and_target_same_candle_is_ambiguous():
    # DEMO: candela di ingresso tocca sia stop che target, senza sequenza.
    candles = [{"high": 110, "low": 94, "close": 102}]
    assert (
        verify_outcome(
            entry_low=100, entry_high=101, stop=95, target=110, candles=candles
        )
        == "AMBIGUOUS"
    )


def test_verify_outcome_only_target_after_entry_is_tp_hit():
    # DEMO: ingresso nella prima candela, target nella seconda.
    candles = [
        {"high": 100.5, "low": 99.5, "close": 100},
        {"high": 111, "low": 102, "close": 109},
    ]
    assert (
        verify_outcome(
            entry_low=100, entry_high=101, stop=95, target=110, candles=candles
        )
        == "TP_HIT"
    )


def test_verify_outcome_only_stop_after_entry_is_sl_hit():
    # DEMO: ingresso nella prima candela, stop nella seconda.
    candles = [
        {"high": 100.5, "low": 99.5, "close": 100},
        {"high": 102, "low": 94, "close": 96},
    ]
    assert (
        verify_outcome(
            entry_low=100, entry_high=101, stop=95, target=110, candles=candles
        )
        == "SL_HIT"
    )


def test_verify_outcome_never_touched_is_pending():
    # DEMO: ingresso avvenuto, ma ne' target ne' stop toccati.
    candles = [
        {"high": 100.5, "low": 99.5, "close": 100},
        {"high": 103, "low": 98, "close": 101},
    ]
    assert (
        verify_outcome(
            entry_low=100, entry_high=101, stop=95, target=110, candles=candles
        )
        == "PENDING"
    )


# --- current_state ---------------------------------------------------------------

def test_current_state_returns_last_state(registry):
    registry.append("SIG-1", SignalState.PROPOSED)
    registry.append("SIG-1", SignalState.APPROVED)
    registry.append("SIG-1", SignalState.ENTRY_TRIGGERED)
    assert registry.current_state("SIG-1") == SignalState.ENTRY_TRIGGERED


def test_current_state_none_for_unknown_signal(registry):
    assert registry.current_state("SIG-UNKNOWN") is None
