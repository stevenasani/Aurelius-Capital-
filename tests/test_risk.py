"""Test limiti di rischio — AURELIUS CAPITAL.

Importa i moduli reali (``backend.app.risk.limits``) e, per il veto CRO,
l'agente reale (``backend.app.agents.roles``). Capitale virtuale di
default 10.000.000 USD: rischio per trade 0,25% = 25.000, perdita
giornaliera max 0,75% = 75.000. Nessun denaro reale coinvolto.
"""

from decimal import Decimal

from backend.app.agents.roles import ChiefRiskOfficerAgent
from backend.app.risk.limits import (
    KillSwitch,
    RiskConfig,
    Veto,
    check_trade,
    daily_loss_limit_money,
    max_risk_money,
    position_size,
)

CAPITAL = Decimal("10000000")


def _config() -> RiskConfig:
    return RiskConfig()


def _valid_trade_kwargs(**overrides):
    kwargs = {
        "entry": 100,
        "stop": 90,
        "target": 125,
        "daily_loss_so_far": Decimal("0"),
        "entries_today": 0,
    }
    kwargs.update(overrides)
    return kwargs


# --- Limiti monetari ---------------------------------------------------------

def test_max_risk_money_is_25000_on_10m():
    assert max_risk_money(_config()) == Decimal("25000")


def test_daily_loss_limit_is_75000_on_10m():
    assert daily_loss_limit_money(_config()) == Decimal("75000")


def test_position_size():
    # 25.000 USD di rischio / 10 USD di perdita per unita' = 2.500 unita'
    assert position_size(Decimal("25000"), Decimal("10")) == Decimal("2500")


def test_position_size_none_when_loss_per_unit_non_positive():
    assert position_size(Decimal("25000"), Decimal("0")) is None
    assert position_size(Decimal("25000"), Decimal("-5")) is None


# --- check_trade -------------------------------------------------------------

def test_check_trade_allows_valid_trade():
    result = check_trade(_config(), **_valid_trade_kwargs())
    assert result["allowed"] is True
    assert result["reasons"] == []
    assert result["reward_risk"] == 2.5


def test_check_trade_rejects_reward_risk_below_minimum():
    # R/R = (110-100)/(100-90) = 1.0 < 1.5
    result = check_trade(_config(), **_valid_trade_kwargs(target=110))
    assert result["allowed"] is False
    assert "reward_risk_below_minimum" in result["reasons"]


def test_check_trade_rejects_when_kill_switch_active():
    ks = KillSwitch()
    ks.trigger("manual test trigger")
    result = check_trade(_config(), kill_switch=ks, **_valid_trade_kwargs())
    assert result["allowed"] is False
    assert "kill_switch_active" in result["reasons"]


def test_check_trade_rejects_when_daily_limit_exceeded():
    # 60.000 gia' persi + 25.000 di rischio = 85.000 > 75.000
    result = check_trade(
        _config(), **_valid_trade_kwargs(daily_loss_so_far=Decimal("60000"))
    )
    assert result["allowed"] is False
    assert "daily_loss_limit_exceeded" in result["reasons"]


def test_check_trade_rejects_when_max_entries_reached():
    result = check_trade(_config(), **_valid_trade_kwargs(entries_today=3))
    assert result["allowed"] is False
    assert "max_entries_per_day_reached" in result["reasons"]


# --- Kill switch --------------------------------------------------------------

def test_kill_switch_trigger_and_reset():
    ks = KillSwitch()
    assert ks.is_active() is False
    ks.trigger("test reason")
    assert ks.is_active() is True
    assert "test reason" in ks.history
    ks.reset()
    assert ks.is_active() is False


# --- Veto CRO -------------------------------------------------------------------

def test_cro_agent_vetoes_breach_of_daily_limit():
    cro = ChiefRiskOfficerAgent()
    assert cro.role == "Chief Risk Officer"
    analysis = cro.analyze([{"risk_money": 80000, "daily_limit": 75000}])
    assert analysis.judgement == "veto"
    assert analysis.confidence is None


def test_cro_agent_approves_within_limit():
    cro = ChiefRiskOfficerAgent()
    analysis = cro.analyze([{"risk_money": 10000, "daily_limit": 75000}])
    assert analysis.judgement == "approved"


def test_veto_class_blocks_and_clears():
    veto = Veto("Chief Risk Officer")
    assert veto.is_vetoed() is False
    veto.veto("daily limit breach")
    assert veto.is_vetoed() is True
    assert veto.reason == "daily limit breach"
    veto.clear()
    assert veto.is_vetoed() is False
