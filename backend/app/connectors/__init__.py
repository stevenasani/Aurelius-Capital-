"""Connettori fonti di mercato di AURELIUS CAPITAL.

``source_list()`` descrive le 4 fonti con stato statico iniziale
``"unavailable"`` (NON finto connected: e' lo stato iniziale prima di
qualsiasi fetch reale, non uno stato misurato).

``fetch_all()`` esegue i 4 fetch reali, leggendo ``FRED_API_KEY``
dall'ambiente se presente. ``fetch_all_status()`` fonde i descrittori
statici con gli esiti reali di ``fetch_all()`` e ritorna la matrice
delle fonti allo stato live: e' questa la fonte di verita' per
``GET /sources`` (Fase 3). Nessun valore e' inventato: ``last_valid_at``
e' valorizzato solo quando il fetch ha restituito dati reali.
"""

from __future__ import annotations

import asyncio
import os

from .base import SourceResult
from .cache import DEFAULT_TTL_SECONDS, RateLimiter, TTLCache
from .coingecko import fetch_crypto_prices
from .ecb import fetch_eur_usd
from .fred import fetch_series
from .gold import fetch_gold_spot

__all__ = [
    "source_list",
    "fetch_all",
    "fetch_all_status",
    "fetch_all_status_cached",
    "merge_status",
    "get_source_cache",
    "get_rate_limiter",
]

# Cache della matrice fonti (Fase 4): un solo fetch live ogni
# ``DEFAULT_TTL_SECONDS``; i hit restituiscono la matrice misurata
# in precedenza con il suo ``last_valid_at`` originale.
_source_cache = TTLCache(ttl_seconds=DEFAULT_TTL_SECONDS)
_rate_limiter = RateLimiter(max_calls=10, window_seconds=60.0)


def get_source_cache() -> TTLCache:
    return _source_cache


def get_rate_limiter() -> RateLimiter:
    return _rate_limiter


async def fetch_all_status_cached() -> list[dict]:
    """Matrice fonti con cache TTL (Fase 4).

    Se il rate limiter rifiuta la chiamata, ritorna la matrice in
    cache se presente, altrimenti la lista statica con una nota di
    rate limit — mai valori inventati.
    """
    cached = _source_cache.get("sources")
    if cached is not None:
        return cached  # type: ignore[return-value]
    if not _rate_limiter.allow("sources"):
        stale = _source_cache.get("sources")
        if stale is not None:
            return stale  # type: ignore[return-value]
        return [
            {**d, "error": "rate limit: riprovare piu' tardi"}
            for d in source_list()
        ]
    fresh = await fetch_all_status()
    _source_cache.set("sources", fresh)
    return fresh


def source_list() -> list[dict]:
    """Ritorna i 4 descrittori statici delle fonti.

    Lo ``status`` è statico e sempre ``"unavailable"``: è lo stato
    iniziale prima di qualsiasi fetch reale, non uno stato misurato.
    """
    return [
        {
            "source_id": "fred",
            "name": "FRED (St. Louis Fed)",
            "status": "unavailable",
            "cost": "free",
            "notes": "Richiede FRED_API_KEY da env; serie DGS10, FEDFUNDS, "
            "GOLDAMGBD228NLBM.",
        },
        {
            "source_id": "coingecko",
            "name": "CoinGecko",
            "status": "unavailable",
            "cost": "free",
            "notes": "API pubblica senza chiave; prezzi BTC/ETH/SOL in USD; "
            "rate limit possibile (429).",
        },
        {
            "source_id": "ecb",
            "name": "ECB Data Portal",
            "status": "unavailable",
            "cost": "free",
            "notes": "Cambio EUR/USD via API SDMX-JSON; tassi di riferimento "
            "solo verifica raggiungibilità pagina HTML (PARTIAL, non parsati).",
        },
        {
            "source_id": "gold",
            "name": "Gold spot (metals.live / CoinGecko)",
            "status": "unavailable",
            "cost": "free",
            "notes": "Spot XAUUSD via metals.live, fallback token gold-backed "
            "CoinGecko. LBMA Gold Price e World Gold Council: nessuna API "
            "pubblica gratuita verificata, restano unavailable.",
        },
    ]


async def fetch_all() -> list[SourceResult]:
    """Esegue i 4 fetch reali (FRED con chiave da env se presente)."""
    fred_api_key = os.environ.get("FRED_API_KEY") or None
    results = await asyncio.gather(
        fetch_series("DGS10", api_key=fred_api_key),
        fetch_crypto_prices(),
        fetch_eur_usd(),
        fetch_gold_spot(),
    )
    return list(results)


def merge_status(
    descriptors: list[dict], results: list[SourceResult]
) -> list[dict]:
    """Fonde descrittori statici con esiti reali di fetch.

    Per ogni fonte ritorna ``source_id, name, status, cost, notes,
    latency_ms, last_valid_at, error, data_available``. ``status`` e'
    quello misurato dal fetch (connected/partial/unavailable), mai
    quello statico iniziale. ``last_valid_at`` e' l'istante del fetch
    solo se sono arrivati dati reali (``data is not None``), altrimenti
    ``None`` (N/D). I risultati per fonti sconosciute vengono ignorati;
    le fonti senza esito restano ``unavailable`` con
    ``error="fetch non eseguito"``.
    """
    by_id = {r.source_id: r for r in results}
    merged: list[dict] = []
    for desc in descriptors:
        source_id = desc.get("source_id")
        result = by_id.get(source_id)
        if result is None:
            merged.append(
                {
                    **desc,
                    "latency_ms": None,
                    "last_valid_at": None,
                    "error": "fetch non eseguito",
                    "data_available": False,
                }
            )
            continue
        merged.append(
            {
                **desc,
                "status": result.status.value,
                "latency_ms": result.latency_ms,
                "last_valid_at": (
                    result.fetched_at_utc.isoformat()
                    if result.data is not None
                    else None
                ),
                "error": result.error,
                "data_available": result.data is not None,
            }
        )
    return merged


async def fetch_all_status() -> list[dict]:
    """Matrice delle fonti allo stato live (fetch reali + descrittori)."""
    results = await fetch_all()
    return merge_status(source_list(), results)
