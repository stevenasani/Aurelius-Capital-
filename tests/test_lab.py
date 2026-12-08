"""Fase 4 — laboratorio quantitativo (§17)."""

import pytest

from backend.app.quant.lab import (
    backtest,
    buy_and_hold_return,
    check_leakage,
    compare_baseline,
    dataset_hash,
    monte_carlo_bootstrap,
    run_research_run,
    sma_crossover_signals,
    walk_forward_splits,
)

PRICES = [100.0 + i * 0.5 + (3.0 if i % 10 == 0 else 0.0) for i in range(120)]


def test_walk_forward_splits_are_leakage_clean():
    splits = walk_forward_splits(120, n_splits=3, purge=2, embargo=1)
    assert len(splits) == 3
    for split in splits:
        assert split["leakage_clean"] is True
        assert max(split["train"]) + 2 + 1 < min(split["test"])


def test_check_leakage_detects_overlap_and_gap():
    assert check_leakage([0, 1, 2], [5, 6], purge=1, embargo=1) is True
    assert check_leakage([0, 1, 2], [3, 4], purge=1, embargo=1) is False
    assert check_leakage([0, 1, 2], [2, 3]) is False
    assert check_leakage([], [1]) is False


def test_sma_signals_use_no_lookahead():
    signals = sma_crossover_signals(PRICES, fast=5, slow=20)
    assert len(signals) == len(PRICES)
    assert signals[:19] == [0] * 19
    assert set(signals) <= {0, 1}


def test_backtest_charges_costs_and_beats_nothing_invented():
    no_cost = backtest(PRICES, fast=5, slow=20)
    with_cost = backtest(PRICES, fast=5, slow=20, commission_bps=10, slippage_bps=10)
    assert with_cost.costs_total > 0
    assert with_cost.total_return_net < no_cost.total_return_net
    assert with_cost.n_trades == no_cost.n_trades
    assert with_cost.max_drawdown is not None and with_cost.max_drawdown >= 0


def test_backtest_rejects_short_series():
    with pytest.raises(ValueError):
        backtest([100.0, 101.0])


def test_baseline_comparison_nd_when_missing():
    result = compare_baseline(None, 0.1)
    assert result["excess_return"] is None
    assert result["beats_baseline"] is None
    result = compare_baseline(0.2, 0.1)
    assert result["excess_return"] == pytest.approx(0.1)
    assert result["beats_baseline"] is True


def test_bootstrap_is_deterministic_and_labelled():
    returns = [0.01, -0.005, 0.02, -0.01, 0.005] * 10
    first = monte_carlo_bootstrap(returns, n_sims=100, seed=7)
    second = monte_carlo_bootstrap(returns, n_sims=100, seed=7)
    assert first == second
    assert first["p5"] <= first["p50"] <= first["p95"]
    assert 0.0 <= first["share_negative"] <= 1.0


def test_run_is_versioned_and_reproducible():
    run1 = run_research_run("sma", PRICES, params={"fast": 5, "slow": 20}, seed=42)
    run2 = run_research_run("sma", PRICES, params={"fast": 5, "slow": 20}, seed=42)
    assert run1 == run2
    assert run1["code_version"] == "lab-1.0"
    assert run1["dataset_hash"] == dataset_hash(PRICES)
    assert run1["all_leakage_clean"] is True
    assert run1["status"] == "completed"
    assert "baseline_comparison" in run1
    assert run1["bootstrap"]["n_sims"] >= 1


def test_run_with_different_seed_changes_bootstrap_only():
    a = run_research_run("sma", PRICES, seed=1)
    b = run_research_run("sma", PRICES, seed=2)
    assert a["full_backtest"] == b["full_backtest"]
    assert a["bootstrap"] != b["bootstrap"]


def test_buy_and_hold_baseline():
    assert buy_and_hold_return([100.0, 110.0]) == pytest.approx(0.1)
    assert buy_and_hold_return([100.0]) is None
