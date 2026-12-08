"""Simulatore ordini — AURELIUS CAPITAL (Fase 3).

Simulazione paper-only di segnali strutturati: nessun ordine reale.
"""

from .simulator import (
    Candle,
    Outcome,
    SignalSpec,
    simulate_signal,
)
from .verifier import verify_signal_outcome

__all__ = [
    "Candle",
    "Outcome",
    "SignalSpec",
    "simulate_signal",
    "verify_signal_outcome",
]
