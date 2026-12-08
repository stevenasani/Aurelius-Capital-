"""Laboratorio quantitativo — AURELIUS CAPITAL (Fase 4, §17).

Walk-forward backtest, out-of-sample split, Monte Carlo / bootstrap,
purge & embargo, leakage / look-ahead checks, baseline comparison,
realistic costs. Standard library only; every run is versioned with
code version, parameters, dataset hash and seed so it is reproducible.

Rules:
- Prices are supplied by the caller (real or DEMO data, labelled by
  the caller). This module never invents prices.
- ``check_leakage`` fails (returns False) when train and test indices
  overlap or are closer than purge + embargo.
- Probabilities / expected returns are NOT invented: metrics are
  computed from the supplied series only; empty or inadequate samples
  return None (N/D).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
from dataclasses import dataclass

CODE_VERSION = "lab-1.0"

MIN_SAMPLE = 10


def dataset_hash(prices: list[float]) -> str:
    """Deterministic hash of the dataset (for run reproducibility)."""
    payload = json.dumps([float(p) for p in prices], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def check_leakage(
    train_idx: list[int],
    test_idx: list[int],
    *,
    purge: int = 0,
    embargo: int = 0,
) -> bool:
    """True when train/test are clean (no overlap, gap >= purge+embargo).

    Returns False when the split leaks (overlap, or test starts
    before train ends + purge + embargo).
    """
    if not train_idx or not test_idx:
        return False
    train_set = set(train_idx)
    test_set = set(test_idx)
    if train_set & test_set:
        return False
    gap = min(test_idx) - max(train_idx) - 1
    return gap >= purge + embargo


def walk_forward_splits(
    n: int,
    *,
    n_splits: int = 3,
    train_ratio: float = 0.7,
    purge: int = 0,
    embargo: int = 0,
) -> list[dict]:
    """Walk-forward splits with purge/embargo between train and test.

    Each split: train = expanding window from 0, test = next block.
    Raises ValueError on inadequate data or bad parameters.
    """
    if n < MIN_SAMPLE:
        raise ValueError(f"need at least {MIN_SAMPLE} prices, got {n}")
    if n_splits < 1:
        raise ValueError("n_splits must be >= 1")
    if not 0 < train_ratio < 1:
        raise ValueError("train_ratio must be in (0, 1)")
    block = n // (n_splits + 1)
    if block < 2:
        raise ValueError("not enough data for the requested splits")
    splits: list[dict] = []
    for i in range(n_splits):
        train_end = block * (i + 1)
        test_start = train_end + purge + embargo
        test_end = min(test_start + block, n)
        if test_start >= test_end:
            break
        train_idx = list(range(0, train_end))
        test_idx = list(range(test_start, test_end))
        splits.append(
            {
                "split": i,
                "train": train_idx,
                "test": test_idx,
                "purge": purge,
                "embargo": embargo,
                "leakage_clean": check_leakage(
                    train_idx, test_idx, purge=purge, embargo=embargo
                ),
            }
        )
    if not splits:
        raise ValueError("purge/embargo leave no test data")
    return splits


def _returns(prices: list[float]) -> list[float]:
    out: list[float] = []
    for prev, cur in zip(prices, prices[1:]):
        if prev == 0:
            continue
        out.append(cur / prev - 1.0)
    return out


def sma_crossover_signals(
    prices: list[float], *, fast: int = 10, slow: int = 30
) -> list[int]:
    """Position signal: 1 long when fast SMA > slow SMA, else 0.

    No look-ahead: the signal at index i uses only prices up to i.
    Returns [] when the series is shorter than ``slow``.
    """
    if fast < 1 or slow <= fast:
        raise ValueError("need 1 <= fast < slow")
    if len(prices) < slow:
        return []
    signals: list[int] = []
    for i in range(len(prices)):
        if i + 1 < slow:
            signals.append(0)
            continue
        fast_sma = sum(prices[i - fast + 1 : i + 1]) / fast
        slow_sma = sum(prices[i - slow + 1 : i + 1]) / slow
        signals.append(1 if fast_sma > slow_sma else 0)
    return signals


@dataclass
class BacktestResult:
    n_trades: int
    total_return_net: float | None
    mean_return: float | None
    sharpe_like: float | None  # mean/std of net returns, NOT annualised
    max_drawdown: float | None
    costs_total: float
    n_periods: int


def backtest(
    prices: list[float],
    *,
    signals: list[int] | None = None,
    fast: int = 10,
    slow: int = 30,
    commission_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> BacktestResult:
    """Backtest an SMA-crossover (or caller-supplied) signal.

    Costs are realistic and explicit: commission + slippage in basis
    points, charged on every position change (entry/exit). Returns
    are net of costs. ``sharpe_like`` is None when std == 0 or the
    sample is inadequate.
    """
    if len(prices) < MIN_SAMPLE:
        raise ValueError(f"need at least {MIN_SAMPLE} prices")
    if signals is None:
        signals = sma_crossover_signals(prices, fast=fast, slow=slow)
    if len(signals) != len(prices):
        raise ValueError("signals length must match prices length")
    cost_per_trade = (commission_bps + slippage_bps) / 10000.0
    rets = _returns(prices)
    net_rets: list[float] = []
    costs_total = 0.0
    prev_pos = 0
    for i, r in enumerate(rets):
        pos = signals[i + 1]  # position held into the next bar
        if pos != prev_pos:
            costs_total += cost_per_trade
            net_rets.append(pos * r - cost_per_trade)
        else:
            net_rets.append(pos * r)
        prev_pos = pos
    n_trades = sum(
        1 for a, b in zip(signals, signals[1:]) if a != b
    )
    total = None
    equity = 1.0
    peak = 1.0
    mdd = 0.0
    for r in net_rets:
        equity *= 1.0 + r
        peak = max(peak, equity)
        if peak > 0:
            mdd = max(mdd, (peak - equity) / peak)
    total = equity - 1.0
    mean = statistics.mean(net_rets) if net_rets else None
    std = statistics.stdev(net_rets) if len(net_rets) >= 2 else None
    sharpe_like = (mean / std) if (mean is not None and std and std > 0) else None
    return BacktestResult(
        n_trades=n_trades,
        total_return_net=total,
        mean_return=mean,
        sharpe_like=sharpe_like,
        max_drawdown=mdd if net_rets else None,
        costs_total=costs_total,
        n_periods=len(net_rets),
    )


def buy_and_hold_return(prices: list[float]) -> float | None:
    """Baseline: buy-and-hold total return, None on bad input."""
    if len(prices) < 2 or prices[0] == 0:
        return None
    return prices[-1] / prices[0] - 1.0


def compare_baseline(strategy_return: float | None, baseline_return: float | None) -> dict:
    """Strategy vs baseline, N/D when either side is missing."""
    if strategy_return is None or baseline_return is None:
        return {
            "strategy_return": strategy_return,
            "baseline_return": baseline_return,
            "excess_return": None,
            "beats_baseline": None,
        }
    excess = strategy_return - baseline_return
    return {
        "strategy_return": strategy_return,
        "baseline_return": baseline_return,
        "excess_return": excess,
        "beats_baseline": excess > 0,
    }


def monte_carlo_bootstrap(
    returns: list[float], *, n_sims: int = 1000, seed: int = 42
) -> dict:
    """Bootstrap resampling of returns (deterministic seed).

    Returns the distribution of resampled total returns: mean, stdev
    and percentiles. This is a resampling distribution, NOT a
    probability that the strategy will profit.
    """
    if len(returns) < MIN_SAMPLE:
        raise ValueError(f"need at least {MIN_SAMPLE} returns")
    if n_sims < 1:
        raise ValueError("n_sims must be >= 1")
    rng = random.Random(seed)
    totals: list[float] = []
    for _ in range(n_sims):
        equity = 1.0
        for _ in range(len(returns)):
            equity *= 1.0 + rng.choice(returns)
        totals.append(equity - 1.0)
    totals.sort()
    def _pct(p: float) -> float:
        idx = min(len(totals) - 1, max(0, int(p * len(totals))))
        return totals[idx]
    return {
        "n_sims": n_sims,
        "seed": seed,
        "mean_total_return": statistics.mean(totals),
        "stdev_total_return": statistics.stdev(totals) if len(totals) >= 2 else None,
        "p5": _pct(0.05),
        "p50": _pct(0.50),
        "p95": _pct(0.95),
        "share_negative": sum(1 for t in totals if t < 0) / len(totals),
    }


def run_research_run(
    name: str,
    prices: list[float],
    *,
    params: dict | None = None,
    seed: int = 42,
    n_splits: int = 3,
    purge: int = 0,
    embargo: int = 0,
    commission_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> dict:
    """One versioned research run: walk-forward + baseline + bootstrap.

    The run record carries code version, params, dataset hash, seed
    and per-split results, so it can be reproduced exactly.
    """
    params = dict(params or {})
    fast = int(params.get("fast", 10))
    slow = int(params.get("slow", 30))
    splits = walk_forward_splits(
        len(prices), n_splits=n_splits, purge=purge, embargo=embargo
    )
    split_results = []
    for split in splits:
        test_prices = [prices[i] for i in split["test"]]
        # Train-only signal calibration would go here; the SMA rule
        # has no fitted parameters, so the test block is evaluated
        # directly without touching train data for fitting.
        try:
            result = backtest(
                test_prices,
                fast=fast,
                slow=slow,
                commission_bps=commission_bps,
                slippage_bps=slippage_bps,
            )
            split_results.append(
                {
                    "split": split["split"],
                    "leakage_clean": split["leakage_clean"],
                    "n_trades": result.n_trades,
                    "total_return_net": result.total_return_net,
                    "max_drawdown": result.max_drawdown,
                    "costs_total": result.costs_total,
                }
            )
        except ValueError:
            # Test block shorter than the slow window: N/D, not a
            # fabricated result.
            split_results.append(
                {
                    "split": split["split"],
                    "leakage_clean": split["leakage_clean"],
                    "n_trades": None,
                    "total_return_net": None,
                    "max_drawdown": None,
                    "costs_total": None,
                    "note": "N/D — test block shorter than slow window",
                }
            )
    full = backtest(
        prices,
        fast=fast,
        slow=slow,
        commission_bps=commission_bps,
        slippage_bps=slippage_bps,
    )
    baseline = buy_and_hold_return(prices)
    comparison = compare_baseline(full.total_return_net, baseline)
    bootstrap = monte_carlo_bootstrap(_returns(prices), seed=seed)
    return {
        "name": name,
        "code_version": CODE_VERSION,
        "params": {"fast": fast, "slow": slow, **params},
        "seed": seed,
        "dataset_hash": dataset_hash(prices),
        "dataset_n": len(prices),
        "splits": split_results,
        "all_leakage_clean": all(s["leakage_clean"] for s in split_results),
        "full_backtest": {
            "n_trades": full.n_trades,
            "total_return_net": full.total_return_net,
            "mean_return": full.mean_return,
            "sharpe_like": full.sharpe_like,
            "max_drawdown": full.max_drawdown,
            "costs_total": full.costs_total,
        },
        "baseline_comparison": comparison,
        "bootstrap": bootstrap,
        "status": "completed",
    }
