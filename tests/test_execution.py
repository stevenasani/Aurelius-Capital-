"""Test simulatore ordini e verifica esiti — AURELIUS CAPITAL (Fase 3).

Importa i moduli reali (``backend.app.execution.simulator`` e
``.verifier``). Candele e segnali sono DEMO (prezzi sintetici):
nessun dato reale e' inventato, i valori servono solo a verificare
le regole deterministiche. Capitale e P&L sono virtuali.
"""

import pytest

from backend.app.execution.simulator import SignalSpec, simulate_signal
from backend.app.execution.verifier import verify_signal_outcome
from backend.app.registry.store import Registry, SignalState


def _long(**overrides):
    spec = {
        "signal_id": "SIG-DEMO-1",
        "symbol": "BTC/USD",
        "direction": "LONG",
        "entry_low": 100.0,
        "entry_high": 101.0,
        "stop": 95.0,
        "target": 110.0,
        "venue": "VENUE-DEMO",
        "mode": "DEMO",
        "quantity": 10.0,
        "contract_multiplier": 1.0,
        "commission_per_unit": 0.1,
        "slippage_per_unit": 0.05,
    }
    spec.update(overrides)
    return SignalSpec(**spec)


def _candle(high, low, close, open_=None, **extra):
    candle = {
        "open": open_ if open_ is not None else close,
        "high": high,
        "low": low,
        "close": close,
    }
    candle.update(extra)
    return candle


_ENTRY = _candle(101, 100, 100.5)  # tocca l'area, fill LONG a 101.0


# --- TP / SL -------------------------------------------------------------------

def test_long_tp_hit_net_pnl_with_costs():
    # Lordo (110-101)*10 = 90; commissioni 2.0 + slippage 1.0 = 3.0.
    outcome = simulate_signal(
        _long(), [_ENTRY, _candle(111, 102, 109)]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.entry_price == pytest.approx(101.0)
    assert outcome.exit_price == pytest.approx(110.0)
    assert outcome.pnl_gross == pytest.approx(90.0)
    assert outcome.costs_total == pytest.approx(3.0)
    assert outcome.pnl_net == pytest.approx(87.0)
    assert outcome.mfe == pytest.approx(10.0)
    assert outcome.mae == pytest.approx(1.0)


def test_long_sl_hit_net_pnl():
    outcome = simulate_signal(
        _long(), [_ENTRY, _candle(102, 94, 96)]
    )
    assert outcome.status == "SL_HIT"
    assert outcome.exit_price == pytest.approx(95.0)
    assert outcome.pnl_gross == pytest.approx(-60.0)
    assert outcome.pnl_net == pytest.approx(-63.0)
    assert outcome.mae == pytest.approx(7.0)


def test_short_tp_hit_mirrored():
    spec = _long(direction="SHORT", stop=106.0, target=90.0)
    outcome = simulate_signal(
        spec, [_ENTRY, _candle(99, 89, 92)]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.entry_price == pytest.approx(100.0)  # max(low, entry_low)
    assert outcome.exit_price == pytest.approx(90.0)
    assert outcome.pnl_net == pytest.approx(97.0)


def test_target_before_entry_is_not_a_win():
    outcome = simulate_signal(_long(), [_candle(111, 105, 108)])
    assert outcome.status == "NOT_A_WIN"
    assert outcome.reason == "target_before_entry"
    assert outcome.fills == []
    assert outcome.pnl_net is None


def test_stop_and_target_same_candle_is_ambiguous():
    outcome = simulate_signal(_long(), [_candle(110, 94, 102)])
    assert outcome.status == "AMBIGUOUS"
    assert outcome.exit_price is None
    assert outcome.pnl_net is None
    assert len(outcome.fills) == 1  # solo l'ingresso, nessuna uscita


def test_same_candle_with_sequence_target_is_tp_hit():
    outcome = simulate_signal(
        _long(), [_candle(110, 94, 102, sequence="target")]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.exit_price == pytest.approx(110.0)


def test_same_candle_with_sequence_stop_is_sl_hit():
    outcome = simulate_signal(
        _long(), [_candle(110, 94, 102, sequence="stop")]
    )
    assert outcome.status == "SL_HIT"
    assert outcome.exit_price == pytest.approx(95.0)


def test_entry_expiry_without_entry():
    spec = _long(entry_expiry_index=0)
    outcome = simulate_signal(
        spec, [_candle(99, 98, 98.5), _ENTRY]
    )
    assert outcome.status == "EXPIRED"
    assert outcome.reason == "entry_never_triggered_before_expiry"
    assert outcome.quantity_filled == 0.0
    assert outcome.quantity_cancelled == pytest.approx(10.0)


def test_max_holding_closes_at_close_price():
    spec = _long(max_holding_index=1)
    outcome = simulate_signal(
        spec, [_ENTRY, _candle(106, 102, 105)]
    )
    assert outcome.status == "EXPIRED"
    assert outcome.exit_price == pytest.approx(105.0)
    assert outcome.pnl_net == pytest.approx(37.0)  # (105-101)*10 - 3


def test_pending_still_open_pnl_is_nd():
    outcome = simulate_signal(_long(), [_ENTRY, _candle(103, 99, 102)])
    assert outcome.status == "PENDING"
    assert outcome.pnl_net is None
    assert outcome.unrealized_pnl == pytest.approx(10.0)  # (102-101)*10


def test_no_candles_is_pending():
    outcome = simulate_signal(_long(), [])
    assert outcome.status == "PENDING"
    assert outcome.reason == "no_candles"


# --- Breakeven e chiusure parziali --------------------------------------------

def test_breakeven_stop_after_trigger():
    spec = _long(breakeven_trigger_price=105.0)
    outcome = simulate_signal(
        spec,
        [_ENTRY, _candle(106, 102, 104), _candle(103, 100.5, 101)],
    )
    assert outcome.status == "SL_HIT"
    assert outcome.exit_price == pytest.approx(101.0)  # stop a breakeven
    assert outcome.pnl_gross == pytest.approx(0.0)
    assert outcome.pnl_net == pytest.approx(-3.0)  # solo costi


def test_partial_tp_then_breakeven_stop():
    spec = _long(partial_tp_price=105.0, partial_fraction=0.5)
    outcome = simulate_signal(
        spec,
        [_ENTRY, _candle(106, 103, 105), _candle(104, 100, 101)],
    )
    assert outcome.status == "SL_HIT"
    # Parziale: (105-101)*5 = 20; resto a breakeven: 0. Costi 3.0.
    assert outcome.pnl_gross == pytest.approx(20.0)
    assert outcome.pnl_net == pytest.approx(17.0)
    assert outcome.quantity_filled == pytest.approx(10.0)


# --- Gap e fill parziali ---------------------------------------------------------

def test_gap_through_stop_exits_at_open():
    outcome = simulate_signal(
        _long(), [_ENTRY, _candle(92, 89, 91, open_=90.0)]
    )
    assert outcome.status == "SL_HIT"
    assert outcome.reason == "gap_through_stop_exit_at_open"
    assert outcome.exit_price == pytest.approx(90.0)  # non 95 (stop)
    assert outcome.pnl_net == pytest.approx(-113.0)


def test_partial_fills_across_candles():
    spec = _long(max_fill_per_candle=4.0)
    outcome = simulate_signal(
        spec, [_ENTRY, _ENTRY, _ENTRY, _candle(111, 102, 109)]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.quantity_filled == pytest.approx(10.0)
    assert outcome.quantity_cancelled == pytest.approx(0.0)
    entry_fills = [f for f in outcome.fills if f["kind"] == "ENTRY"]
    assert [f["quantity"] for f in entry_fills] == [4.0, 4.0, 2.0]


def test_partial_fill_then_tp_closes_only_filled_qty():
    spec = _long(max_fill_per_candle=4.0)
    outcome = simulate_signal(
        spec, [_ENTRY, _candle(111, 102, 109)]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.quantity_filled == pytest.approx(4.0)
    assert outcome.quantity_cancelled == pytest.approx(6.0)
    assert outcome.pnl_gross == pytest.approx((110 - 101) * 4.0)


# --- Funding, bid/ask, durata ----------------------------------------------------

def test_funding_and_duration_from_timestamps():
    spec = _long(funding_per_unit_per_day=0.5)
    candles = [
        _candle(101, 100, 100.5, timestamp="2026-01-01T00:00:00Z"),
        _candle(111, 102, 109, timestamp="2026-01-03T00:00:00Z"),
    ]
    outcome = simulate_signal(spec, candles)
    assert outcome.status == "TP_HIT"
    assert outcome.funding == pytest.approx(10.0)  # 0.5 * 10 * 2 giorni
    assert outcome.duration_seconds == pytest.approx(172800.0)
    assert outcome.pnl_net == pytest.approx(90.0 - 3.0 - 10.0)


def test_bid_ask_used_for_entry_and_exit():
    candles = [
        _candle(101, 100, 100.5, bid=100.4, ask=100.6),
        _candle(111, 102, 109, bid=109.5, ask=110.5),
    ]
    outcome = simulate_signal(_long(), candles)
    assert outcome.entry_price == pytest.approx(100.6)  # ask LONG
    assert outcome.exit_price == pytest.approx(109.5)  # bid LONG
    assert outcome.pnl_gross == pytest.approx((109.5 - 100.6) * 10.0)


# --- Verifier ----------------------------------------------------------------------

@pytest.fixture
def registry(tmp_path):
    return Registry(tmp_path / "registry.jsonl")


def test_verifier_refuses_unpublished_signal(registry):
    outcome = verify_signal_outcome(
        registry, _long(), [_ENTRY, _candle(111, 102, 109)]
    )
    assert outcome.status == "UNVERIFIABLE"
    assert outcome.reason == "signal_not_published_or_activated"
    assert registry.events("SIG-DEMO-1") == []


def test_verifier_records_tp_hit_with_hash_chain(registry):
    registry.append("SIG-DEMO-1", SignalState.APPROVED, {"note": "published"})
    outcome = verify_signal_outcome(
        registry, _long(), [_ENTRY, _candle(111, 102, 109)]
    )
    assert outcome.status == "TP_HIT"
    assert outcome.pnl_net == pytest.approx(87.0)
    assert registry.current_state("SIG-DEMO-1") == SignalState.TP_HIT
    assert registry.verify_chain() is True
    payload = registry.events("SIG-DEMO-1")[-1]["payload"]
    assert payload["pnl_net"] == pytest.approx(87.0)
    assert payload["mode"] == "DEMO"


def test_verifier_target_before_entry_never_tp_hit(registry):
    registry.append("SIG-DEMO-1", SignalState.APPROVED, {"note": "published"})
    outcome = verify_signal_outcome(
        registry, _long(), [_candle(111, 105, 108)]
    )
    assert outcome.status == "NOT_A_WIN"
    assert registry.current_state("SIG-DEMO-1") == SignalState.EXPIRED
    payload = registry.events("SIG-DEMO-1")[-1]["payload"]
    assert payload["outcome"] == "NOT_A_WIN"


def test_verifier_venue_mismatch_is_unverifiable(registry):
    registry.append("SIG-DEMO-1", SignalState.APPROVED, {"note": "published"})
    candles = [_ENTRY, _candle(111, 102, 109, venue="ICE")]
    outcome = verify_signal_outcome(registry, _long(), candles)
    assert outcome.status == "UNVERIFIABLE"
    assert outcome.reason == "venue_mismatch"
    assert registry.current_state("SIG-DEMO-1") == SignalState.UNVERIFIABLE


def test_verifier_bid_above_ask_is_unverifiable(registry):
    registry.append("SIG-DEMO-1", SignalState.APPROVED, {"note": "published"})
    candles = [_candle(101, 100, 100.5, bid=101.0, ask=100.0)]
    outcome = verify_signal_outcome(registry, _long(), candles)
    assert outcome.status == "UNVERIFIABLE"
    assert outcome.reason == "bid_above_ask"
