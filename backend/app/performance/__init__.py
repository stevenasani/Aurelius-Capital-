"""Metriche di performance — AURELIUS CAPITAL (Fase 3, §16)."""

from .metrics import (
    MODES,
    TradeRecord,
    compute_all_modes,
    compute_metrics,
    metrics_from_registry_events,
)

__all__ = [
    "MODES",
    "TradeRecord",
    "compute_all_modes",
    "compute_metrics",
    "metrics_from_registry_events",
]
