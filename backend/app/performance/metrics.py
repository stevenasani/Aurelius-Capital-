"""Dashboard performance — AURELIUS CAPITAL (Fase 3, §16).

Metriche calcolate SOLO su trade chiusi e valutabili, mai aggregate
tra modalita' diverse (BACKTEST / REPLAY / FORWARD / PAPER / DEMO):
ogni modalita' ha le sue metriche; :func:`compute_all_modes` non
mescola mai i campioni.

Formule (§16):
- WR = N_win / N_closed_evaluable x 100, pareggi inclusi nel
  denominatore e dichiarati;
- PF = somma P&L netti positivi / |somma P&L netti negativi|;
- E = media P&L netto per trade valutabile
  (= p_win x vincita media - p_loss x perdita media, perdita media
  positiva);
- MDD = max_t[(peak_t - equity_t) / peak_t] per picchi positivi;
- Brier = media((p - y)^2) sulle previsioni fornite;
- Sharpe = media(rendimenti) / dev.std.(rendimenti, ddof=1) x
  sqrt(annualizzazione), con tasso risk-free dichiarato;
- Sortino: come Sharpe ma con downside deviation (rendimenti sotto
  il target, default 0);
- Calmar = rendimento annualizzato / MDD.

N/D (``None``) su campioni inadeguati o denominatori nulli, mai
infinito fuorviante:
- n = 0 -> win rate, profit factor, expectancy, equity curve vuota;
- nessuna perdita -> profit factor ``None`` (non infinito);
- Sharpe/Sortino/Calmar: servono almeno ``min_risk_sample`` (default
  10) rendimenti, deviazione standard > 0 (Sharpe) / downside > 0
  (Sortino), MDD > 0 (Calmar);
- MDD: serve ``initial_equity`` positivo, altrimenti ``None``.

``equity_curve`` e' la cumulata dei P&L netti a partire da 0, in
ordine cronologico cosi' come i trade sono forniti (il chiamante
ordina per data di chiusura). I trade aperti o ambigui non sono
valutabili e vengono esclusi (contati in ``n_excluded``).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

MODES = ("BACKTEST", "REPLAY", "FORWARD", "PAPER", "DEMO")

# Stati di esito che contano come trade chiuso e valutabile.
_EVALUABLE_OUTCOMES = {"TP_HIT", "SL_HIT", "CLOSED", "EXPIRED", "PARTIAL"}


@dataclass
class TradeRecord:
    """Un trade chiuso e valutabile (o escluso se non valutabile)."""

    pnl_net: float | None
    mode: str
    outcome: str | None = None
    mfe: float | None = None
    mae: float | None = None
    return_pct: float | None = None  # rendimento frazionario del trade
    forecast_p: float | None = None  # probabilita' prevista (0..1)
    forecast_y: int | None = None  # esito reale 0/1
    symbol: str | None = None
    agent: str | None = None
    strategy: str | None = None


def _is_evaluable(trade: TradeRecord) -> bool:
    if trade.pnl_net is None:
        return False
    if trade.outcome is not None and trade.outcome not in _EVALUABLE_OUTCOMES:
        return False
    return True


def compute_metrics(
    trades: list[TradeRecord],
    *,
    mode: str | None = None,
    initial_equity: float | None = None,
    risk_free_rate: float = 0.0,
    annualization: int = 252,
    min_risk_sample: int = 10,
) -> dict:
    """Metriche §16 per i trade forniti (gia' filtrati per modalita').

    Se ``mode`` e' dato, i trade di altre modalita' vengono esclusi
    (mai aggregati). I trade non valutabili (P&L ``None``, esito
    AMBIGUOUS/PENDING/UNVERIFIABLE/NOT_A_WIN) sono esclusi e contati
    in ``n_excluded``.
    """
    selected = [
        t for t in trades if mode is None or t.mode == mode
    ]
    evaluable = [t for t in selected if _is_evaluable(t)]
    excluded = len(selected) - len(evaluable)
    n = len(evaluable)
    notes: list[str] = []

    pnls = [t.pnl_net for t in evaluable if t.pnl_net is not None]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    breakevens = [p for p in pnls if p == 0]

    win_rate = (len(wins) / n * 100.0) if n else None
    if n == 0:
        notes.append("N/D: nessun trade chiuso valutabile")
    profit_factor = None
    if n:
        neg_sum = abs(sum(losses))
        if neg_sum > 0:
            profit_factor = sum(wins) / neg_sum
        elif wins:
            notes.append("N/D: profit factor senza perdite (non infinito)")
    expectancy = (sum(pnls) / n) if n else None

    equity_curve: list[float] = []
    running = 0.0
    for p in pnls:
        running += p
        equity_curve.append(running)
    total_pnl = sum(pnls) if n else 0.0

    max_drawdown_pct: float | None = None
    if initial_equity is not None and initial_equity > 0 and n:
        equity = initial_equity
        peak = initial_equity
        worst = 0.0
        for p in pnls:
            equity += p
            peak = max(peak, equity)
            if peak > 0:
                worst = max(worst, (peak - equity) / peak)
        max_drawdown_pct = worst * 100.0 if worst > 0 else 0.0
    elif n:
        notes.append("N/D: max drawdown senza initial_equity positivo")

    # Rendimenti per Sharpe/Sortino/Calmar.
    returns: list[float] = []
    for t in evaluable:
        if t.return_pct is not None:
            returns.append(t.return_pct)
        elif initial_equity is not None and initial_equity > 0 and t.pnl_net is not None:
            returns.append(t.pnl_net / initial_equity)

    sharpe: float | None = None
    sortino: float | None = None
    calmar: float | None = None
    risk_adequate = len(returns) >= min_risk_sample
    if not risk_adequate and n:
        notes.append(
            "N/D: Sharpe/Sortino/Calmar con campione < %d rendimenti"
            % min_risk_sample
        )
    if risk_adequate and len(returns) >= 2:
        mean_ret = statistics.mean(returns)
        excess = mean_ret - risk_free_rate / annualization
        try:
            std = statistics.stdev(returns)
        except statistics.StatisticsError:
            std = 0.0
        if std > 0:
            sharpe = excess / std * math.sqrt(annualization)
        else:
            notes.append("N/D: Sharpe con deviazione standard nulla")
        downside = [min(0.0, r) for r in returns]
        downside_dev = math.sqrt(sum(d * d for d in downside) / len(returns))
        if downside_dev > 0:
            sortino = excess / downside_dev * math.sqrt(annualization)
        else:
            notes.append("N/D: Sortino senza downside deviation")
        if max_drawdown_pct is not None and max_drawdown_pct > 0:
            annualised_return = mean_ret * annualization
            calmar = annualised_return / (max_drawdown_pct / 100.0)
        elif max_drawdown_pct == 0.0:
            notes.append("N/D: Calmar con drawdown nullo")

    mfes = [t.mfe for t in evaluable if t.mfe is not None]
    maes = [t.mae for t in evaluable if t.mae is not None]
    forecasts = [
        (t.forecast_p, t.forecast_y)
        for t in evaluable
        if t.forecast_p is not None and t.forecast_y in (0, 1)
    ]
    brier = (
        sum((p - y) ** 2 for p, y in forecasts) / len(forecasts)
        if forecasts
        else None
    )

    return {
        "mode": mode,
        "n_closed_evaluable": n,
        "n_excluded": excluded,
        "n_win": len(wins),
        "n_loss": len(losses),
        "n_breakeven": len(breakevens),
        "win_rate_pct": win_rate,
        "profit_factor": profit_factor,
        "expectancy": expectancy,
        "total_pnl_net": total_pnl,
        "equity_curve": equity_curve,
        "max_drawdown_pct": max_drawdown_pct,
        "sharpe": sharpe,
        "sortino": sortino,
        "calmar": calmar,
        "risk_metrics_adequate": risk_adequate,
        "sample_size_returns": len(returns),
        "mfe_mean": (sum(mfes) / len(mfes)) if mfes else None,
        "mfe_max": max(mfes) if mfes else None,
        "mae_mean": (sum(maes) / len(maes)) if maes else None,
        "mae_max": max(maes) if maes else None,
        "brier": brier,
        "notes": notes,
    }


def compute_all_modes(
    trades: list[TradeRecord],
    *,
    initial_equity: float | None = None,
    risk_free_rate: float = 0.0,
    annualization: int = 252,
    min_risk_sample: int = 10,
) -> dict[str, dict]:
    """Metriche per modalita', senza mai aggregare tra modalita'.

    Ritorna ``{mode: metriche}`` solo per le modalita' presenti nei
    trade. Un dizionario vuoto significa nessun trade valutabile.
    """
    result: dict[str, dict] = {}
    for mode in sorted({t.mode for t in trades}):
        result[mode] = compute_metrics(
            trades,
            mode=mode,
            initial_equity=initial_equity,
            risk_free_rate=risk_free_rate,
            annualization=annualization,
            min_risk_sample=min_risk_sample,
        )
    return result


def metrics_from_registry_events(events: list[dict]) -> list[TradeRecord]:
    """Estrae TradeRecord dagli eventi di registro con esito terminale.

    Considera solo eventi con stato TP_HIT/SL_HIT/CLOSED/EXPIRED/PARTIAL
    e payload con ``pnl_net`` numerico e ``mode``: gli eventi PENDING,
    AMBIGUOUS, UNVERIFIABLE e NOT_A_WIN non sono trade valutabili.
    """
    records: list[TradeRecord] = []
    for event in events:
        if not isinstance(event, dict):
            continue
        if event.get("state") not in _EVALUABLE_OUTCOMES:
            continue
        payload = event.get("payload") or {}
        pnl = payload.get("pnl_net")
        if not isinstance(pnl, (int, float)):
            continue
        records.append(
            TradeRecord(
                pnl_net=float(pnl),
                mode=str(payload.get("mode") or "PAPER"),
                outcome=str(event.get("state")),
                mfe=payload.get("mfe"),
                mae=payload.get("mae"),
            )
        )
    return records
