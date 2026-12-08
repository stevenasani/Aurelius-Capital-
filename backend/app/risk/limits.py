"""Limiti di rischio — AURELIUS CAPITAL.

Regole deterministiche, senza eccezioni su input numerici validi.
Il capitale di riferimento e' virtuale (default 10.000.000 USD): nessun
denaro reale e' coinvolto.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..quant.indicators import reward_risk as _reward_risk


@dataclass
class RiskConfig:
    """Parametri di rischio di default (capitale virtuale)."""

    virtual_capital_usd: Decimal = Decimal("10000000")
    risk_per_trade_pct: Decimal = Decimal("0.0025")
    daily_loss_limit_pct: Decimal = Decimal("0.0075")
    max_new_entries_per_day: int = 3
    min_net_reward_risk: float = 1.5
    max_positions_per_strategy: int = 1


def position_size(risk_money: Decimal, loss_per_unit: Decimal) -> Decimal | None:
    """Taglia della posizione: ``risk_money / loss_per_unit``.

    Ritorna ``None`` se ``loss_per_unit <= 0`` (perdita per unita' nulla o
    negativa: taglia indefinita).
    """
    if loss_per_unit <= 0:
        return None
    return risk_money / loss_per_unit


def max_risk_money(config: RiskConfig) -> Decimal:
    """Rischio massimo per singolo trade: capitale * risk_per_trade_pct."""
    return config.virtual_capital_usd * config.risk_per_trade_pct


def daily_loss_limit_money(config: RiskConfig) -> Decimal:
    """Perdita giornaliera massima: capitale * daily_loss_limit_pct."""
    return config.virtual_capital_usd * config.daily_loss_limit_pct


class KillSwitch:
    """Interruttore di emergenza: blocca ogni nuovo trade finche' attivo.

    Si attiva con :meth:`trigger` (la ragione e' registrata in
    :attr:`history`) e si disattiva solo manualmente con :meth:`reset`.
    """

    def __init__(self) -> None:
        self.active: bool = False
        self.history: list[str] = []

    def trigger(self, reason: str) -> None:
        """Attiva il kill switch registrando la ragione."""
        self.active = True
        self.history.append(reason)

    def is_active(self) -> bool:
        return self.active

    def reset(self) -> None:
        """Disattivazione manuale. La storia dei trigger resta in history."""
        self.active = False


def check_trade(
    config: RiskConfig,
    *,
    entry: float,
    stop: float,
    target: float,
    daily_loss_so_far: Decimal,
    entries_today: int,
    kill_switch: KillSwitch | None = None,
) -> dict:
    """Verifica se un nuovo trade e' ammesso dai limiti di rischio.

    Ritorna ``{"allowed": bool, "reasons": list[str],
    "risk_money": Decimal, "reward_risk": float | None}``.

    Il trade e' vietato se si verifica almeno una di queste condizioni:
    - kill switch attivo;
    - reward/risk ``None`` (stop == entry) oppure sotto
      ``config.min_net_reward_risk``;
    - ``daily_loss_so_far + risk_money`` supera il limite di perdita
      giornaliera;
    - ``entries_today >= config.max_new_entries_per_day``.

    Non solleva mai eccezioni su input numerici validi.
    """
    reasons: list[str] = []
    risk_money = max_risk_money(config)
    rr = _reward_risk(entry, stop, target)

    if kill_switch is not None and kill_switch.is_active():
        reasons.append("kill_switch_active")
    if rr is None:
        reasons.append("invalid_reward_risk")
    elif rr < config.min_net_reward_risk:
        reasons.append("reward_risk_below_minimum")
    if daily_loss_so_far + risk_money > daily_loss_limit_money(config):
        reasons.append("daily_loss_limit_exceeded")
    if entries_today >= config.max_new_entries_per_day:
        reasons.append("max_entries_per_day_reached")

    return {
        "allowed": not reasons,
        "reasons": reasons,
        "risk_money": risk_money,
        "reward_risk": rr,
    }


class Veto:
    """Veto di un officer (CRO o Data Integrity Officer) su un'operazione.

    Un veto attivo blocca l'operazione finche' non viene rimosso
    esplicitamente con :meth:`clear`.
    """

    def __init__(self, officer: str) -> None:
        self.officer: str = officer
        self._vetoed: bool = False
        self.reason: str | None = None

    def veto(self, reason: str) -> None:
        """Appone il veto registrando la ragione."""
        self._vetoed = True
        self.reason = reason

    def clear(self) -> None:
        """Rimuove il veto."""
        self._vetoed = False
        self.reason = None

    def is_vetoed(self) -> bool:
        return self._vetoed
