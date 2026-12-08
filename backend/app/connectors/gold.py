"""Connettore oro spot (XAUUSD).

Fonti provate in ordine:
1. metals.live — https://api.metals.live/v1/spot/gold (JSON con "price").
2. CoinGecko — token gold-backed ("tether-gold", "pax-gold") via
   simple/price, usati solo come fallback se metals.live fallisce.

Se entrambe falliscono -> UNAVAILABLE, mai inventare un prezzo.

Nota: LBMA Gold Price e World Gold Council non hanno un'API pubblica
gratuita verificata e restano unavailable: nessun connettore finto
verso di esse viene implementato in questo modulo.
"""

from __future__ import annotations

import time

import httpx

from .base import SourceResult, SourceStatus, make_client, now_utc
from .coingecko import fetch_crypto_prices

SOURCE_ID = "gold"
METALS_LIVE_URL = "https://api.metals.live/v1/spot/gold"
GOLD_BACKED_IDS = ("tether-gold", "pax-gold")


async def fetch_gold_spot() -> SourceResult:
    """Recupera il prezzo spot dell'oro in USD per oncia troy.

    Data reale: ``{"instrument": "XAUUSD", "price_usd_per_oz": float,
    "source": "metals.live" | "coingecko", "timestamp": ...}``.
    """
    started = time.monotonic()

    # (1) metals.live
    try:
        async with make_client() as client:
            response = await client.get(
                METALS_LIVE_URL,
                headers={"Accept": "application/json"},
            )
        latency_ms = (time.monotonic() - started) * 1000.0
        if response.status_code == 200:
            payload = response.json()
            price = payload.get("price") if isinstance(payload, dict) else None
            if isinstance(price, (int, float)):
                return SourceResult(
                    source_id=SOURCE_ID,
                    status=SourceStatus.CONNECTED,
                    data={
                        "instrument": "XAUUSD",
                        "price_usd_per_oz": float(price),
                        "source": "metals.live",
                        "timestamp": payload.get("timestamp"),
                    },
                    fetched_at_utc=now_utc(),
                    latency_ms=latency_ms,
                    error=None,
                )
            metals_error = (
                "metals.live: campo 'price' assente o non numerico"
            )
        else:
            metals_error = f"metals.live HTTP {response.status_code}"
    except (httpx.HTTPError, ValueError) as exc:
        latency_ms = (time.monotonic() - started) * 1000.0
        metals_error = f"metals.live errore: {exc}"

    # (2) Fallback CoinGecko (token gold-backed)
    fallback_started = time.monotonic()
    cg_result = await fetch_crypto_prices(ids=list(GOLD_BACKED_IDS))
    fallback_latency_ms = (time.monotonic() - fallback_started) * 1000.0
    total_latency_ms = (time.monotonic() - started) * 1000.0

    if cg_result.status == SourceStatus.CONNECTED and isinstance(
        cg_result.data, dict
    ):
        for coin_id in GOLD_BACKED_IDS:
            entry = cg_result.data.get(coin_id)
            if isinstance(entry, dict) and isinstance(
                entry.get("usd"), (int, float)
            ):
                return SourceResult(
                    source_id=SOURCE_ID,
                    status=SourceStatus.CONNECTED,
                    data={
                        "instrument": "XAUUSD",
                        "price_usd_per_oz": float(entry["usd"]),
                        "source": "coingecko",
                        "timestamp": cg_result.fetched_at_utc.isoformat(),
                    },
                    fetched_at_utc=now_utc(),
                    latency_ms=total_latency_ms,
                    error=None,
                )

    return SourceResult(
        source_id=SOURCE_ID,
        status=SourceStatus.UNAVAILABLE,
        data=None,
        fetched_at_utc=now_utc(),
        latency_ms=total_latency_ms,
        error=(
            f"Oro spot non disponibile: {metals_error}; "
            f"fallback CoinGecko: {cg_result.error or cg_result.status.value}"
        ),
    )
