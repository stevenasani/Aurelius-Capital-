"""Test indicatori quantitativi — AURELIUS CAPITAL.

Importa i moduli reali (``backend.app.quant.indicators``). Tutti i dati
sono sintetici ed esplicitamente etichettati DEMO: nessuna quotazione
reale, nessun valore inventato oltre le formule verificate qui.
"""

import pytest

from backend.app.quant.indicators import (
    atr_wilder,
    efficiency_ratio,
    reward_risk,
    volume_profile,
    vwap,
)


# --- VWAP -----------------------------------------------------------------

def test_vwap_basic():
    # DEMO: (10*100 + 11*100) / 200 = 10.5
    assert vwap([10, 11], [100, 100]) == pytest.approx(10.5)


def test_vwap_zero_volumes_is_none():
    # DEMO: denominatore zero -> N/D
    assert vwap([10, 11], [0, 0]) is None


def test_vwap_empty_lists_is_none():
    assert vwap([], []) is None


# --- ATR (Wilder) ----------------------------------------------------------

def _rising_candles(n: int):
    """DEMO: n candele sintetiche crescenti di 1 punto ciascuna."""
    return (
        [101 + i for i in range(n)],  # highs
        [100 + i for i in range(n)],  # lows
        [100.5 + i for i in range(n)],  # closes
    )


def test_atr_wilder_insufficient_data_is_none():
    highs, lows, closes = _rising_candles(5)
    # DEMO: servono almeno period+1 = 15 barre con il default period=14
    assert atr_wilder(highs, lows, closes) is None
    assert atr_wilder([], [], []) is None


def test_atr_wilder_positive_on_rising_candles():
    highs, lows, closes = _rising_candles(20)
    atr = atr_wilder(highs, lows, closes)
    assert atr is not None
    assert atr > 0


# --- Efficiency Ratio -------------------------------------------------------

def test_efficiency_ratio_constant_prices_is_none():
    # DEMO: 13 prezzi costanti -> denominatore zero -> N/D
    assert efficiency_ratio([100.0] * 13) is None


def test_efficiency_ratio_trend_between_zero_and_one():
    # DEMO: trend perfettamente direzionale, 13 prezzi crescenti
    er = efficiency_ratio([100 + i for i in range(13)])
    assert er is not None
    assert 0 < er <= 1


# --- Volume Profile ---------------------------------------------------------

def test_volume_profile_poc_is_max_volume_price():
    # DEMO: con bins=3 ogni prezzo cade in un bin distinto e il POC
    # (centro del bin con volume max) coincide con il prezzo 11.
    profile = volume_profile([10, 11, 12], [100, 500, 200], bins=3)
    assert profile is not None
    assert profile["poc"] == pytest.approx(11.0)
    assert profile["total_volume"] == pytest.approx(800.0)


def test_volume_profile_zero_volume_is_none():
    assert volume_profile([10, 11], [0, 0]) is None


# --- Reward / Risk ----------------------------------------------------------

def test_reward_risk_basic():
    # (125 - 100) / (100 - 90) = 2.5
    assert reward_risk(100, 90, 125) == pytest.approx(2.5)


def test_reward_risk_stop_equals_entry_is_none():
    assert reward_risk(100, 100, 125) is None
