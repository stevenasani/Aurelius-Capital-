"""Test metriche performance §16 — AURELIUS CAPITAL (Fase 3).

Importa il modulo reale (``backend.app.performance.metrics``).
Trade e rendimenti sono DEMO (valori sintetici): servono solo a
verificare le formule e le regole N/D. Nessun rendimento reale.
"""

import math
import statistics

import pytest

from backend.app.performance.metrics import (
    TradeRecord,
    compute_all_modes,
    compute_metrics,
    metrics_from_registry_events,
)


def _trades(pnls, mode="PAPER", **overrides):
    return [
        TradeRecord(pnl_net=p, mode=mode, outcome="CLOSED", **overrides)
        for p in pnls
    ]


# --- N/D su campioni vuoti / inadeguati ----------------------------------------

def test_empty_trades_all_nd():
    m = compute_metrics([])
    assert m["n_closed_evaluable"] == 0
    assert m["win_rate_pct"] is None
    assert m["profit_factor"] is None
    assert m["expectancy"] is None
    assert m["equity_curve"] == []
    assert m["sharpe"] is None
    assert m["sortino"] is None
    assert m["calmar"] is None
    assert m["max_drawdown_pct"] is None
    assert m["mfe_mean"] is None
    assert m["brier"] is None


def test_small_sample_risk_metrics_are_nd():
    # 5 trade: win rate ecc. calcolabili, Sharpe/Sortino/Calmar N/D.
    trades = _trades([100, -50, 200, -100, 50], mode="PAPER")
    for i, r in enumerate([0.01, -0.005, 0.02, -0.01, 0.005]):
        trades[i].return_pct = r
    m = compute_metrics(trades, initial_equity=10000.0)
    assert m["win_rate_pct"] == 60.0
    assert m["risk_metrics_adequate"] is False
    assert m["sharpe"] is None
    assert m["sortino"] is None
    assert m["calmar"] is None


def test_profit_factor_none_without_losses_not_infinite():
    m = compute_metrics(_trades([100, 200]))
    assert m["profit_factor"] is None  # mai infinito fuorviante
    assert m["win_rate_pct"] == 100.0


# --- Formule §16 su campione noto ----------------------------------------------

def test_win_rate_profit_factor_expectancy_known():
    # [100, -50, 0, 200, -100]: win 2/5 = 40%, PF 300/150 = 2, E = 30.
    m = compute_metrics(_trades([100, -50, 0, 200, -100]))
    assert m["n_closed_evaluable"] == 5
    assert m["n_win"] == 2
    assert m["n_loss"] == 2
    assert m["n_breakeven"] == 1  # pareggio incluso nel denominatore
    assert m["win_rate_pct"] == 40.0
    assert m["profit_factor"] == 2.0
    assert m["expectancy"] == 30.0
    assert m["total_pnl_net"] == 150.0
    assert m["equity_curve"] == [100, 50, 50, 250, 150]


def test_max_drawdown_known():
    # Equity da 1000: 1100, 900, 950, 850, 1150 -> peggio (1100-850)/1100.
    m = compute_metrics(
        _trades([100, -200, 50, -100, 300]), initial_equity=1000.0
    )
    assert m["max_drawdown_pct"] == (1100 - 850) / 1100 * 100


def test_max_drawdown_none_without_initial_equity():
    m = compute_metrics(_trades([100, -200, 50]))
    assert m["max_drawdown_pct"] is None


def test_sharpe_sortino_calmar_adequate_sample():
    returns = [0.02, -0.01, 0.03, 0.01, -0.02, 0.02, 0.01, 0.0, 0.02, -0.01, 0.01, 0.02]
    trades = [
        TradeRecord(
            pnl_net=r * 10000.0, mode="PAPER", outcome="CLOSED", return_pct=r
        )
        for r in returns
    ]
    m = compute_metrics(trades, initial_equity=10000.0)
    assert m["risk_metrics_adequate"] is True
    mean_ret = statistics.mean(returns)
    std = statistics.stdev(returns)
    assert m["sharpe"] == pytest.approx(math.sqrt(252) * mean_ret / std)
    downside = math.sqrt(sum(min(0.0, r) ** 2 for r in returns) / len(returns))
    assert m["sortino"] == pytest.approx(math.sqrt(252) * mean_ret / downside)
    # MDD: equity 10200, 10100, 10400, 10500, 10300, ... -> max 1.90476%.
    assert m["max_drawdown_pct"] == pytest.approx((10500 - 10300) / 10500 * 100)
    assert m["calmar"] == pytest.approx(
        (mean_ret * 252) / (m["max_drawdown_pct"] / 100.0)
    )


def test_mfe_mae_and_brier():
    trades = [
        TradeRecord(pnl_net=100, mode="PAPER", outcome="TP_HIT", mfe=10, mae=5, forecast_p=0.8, forecast_y=1),
        TradeRecord(pnl_net=-50, mode="PAPER", outcome="SL_HIT", mfe=20, mae=None, forecast_p=0.2, forecast_y=0),
        TradeRecord(pnl_net=0, mode="PAPER", outcome="CLOSED", mfe=None, mae=15, forecast_p=0.5, forecast_y=1),
    ]
    m = compute_metrics(trades)
    assert m["mfe_mean"] == 15.0
    assert m["mfe_max"] == 20.0
    assert m["mae_mean"] == 10.0
    assert m["mae_max"] == 15.0
    assert m["brier"] == pytest.approx((0.04 + 0.04 + 0.25) / 3)


# --- Separazione modalita' -------------------------------------------------------

def test_modes_never_aggregated():
    trades = _trades([100, -50], mode="PAPER") + _trades([1000], mode="DEMO")
    modes = compute_all_modes(trades)
    assert set(modes) == {"PAPER", "DEMO"}
    assert modes["PAPER"]["n_closed_evaluable"] == 2
    assert modes["PAPER"]["total_pnl_net"] == 50.0
    assert modes["DEMO"]["n_closed_evaluable"] == 1
    assert modes["DEMO"]["total_pnl_net"] == 1000.0
    # compute_metrics con mode filtra, non aggrega.
    assert compute_metrics(trades, mode="PAPER")["total_pnl_net"] == 50.0


def test_non_evaluable_trades_excluded():
    trades = [
        TradeRecord(pnl_net=100, mode="PAPER", outcome="TP_HIT"),
        TradeRecord(pnl_net=None, mode="PAPER", outcome="PENDING"),
        TradeRecord(pnl_net=100, mode="PAPER", outcome="AMBIGUOUS"),
        TradeRecord(pnl_net=-50, mode="PAPER", outcome="SL_HIT"),
    ]
    m = compute_metrics(trades)
    assert m["n_closed_evaluable"] == 2
    assert m["n_excluded"] == 2
    assert m["total_pnl_net"] == 50.0


def test_metrics_from_registry_events_only_terminal():
    events = [
        {"state": "TP_HIT", "payload": {"pnl_net": 87.0, "mode": "DEMO", "mfe": 10.0, "mae": 1.0}},
        {"state": "SL_HIT", "payload": {"pnl_net": -63.0, "mode": "DEMO"}},
        {"state": "PENDING", "payload": {"pnl_net": 10.0, "mode": "DEMO"}},
        {"state": "AMBIGUOUS", "payload": {"pnl_net": None, "mode": "DEMO"}},
        {"state": "EXPIRED", "payload": {"pnl_net": None, "mode": "DEMO"}},
    ]
    records = metrics_from_registry_events(events)
    assert len(records) == 2  # solo TP_HIT e SL_HIT con pnl numerico
    assert [r.pnl_net for r in records] == [87.0, -63.0]
    assert all(r.mode == "DEMO" for r in records)
