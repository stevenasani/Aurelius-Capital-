"""Connettore CoinGecko (API pubblica, nessuna chiave richiesta).

Endpoint: https://api.coingecko.com/api/v3/simple/price
Prezzi spot crypto in USD. Rate limit dell'API pubblica gratuita:
in caso di HTTP 429 la fonte è UNAVAILABLE con reason "rate limited".
"""

from __future__ import annotations

import time

import httpx

from .base import SourceResult, SourceStatus, make_client, now_utc

SOURCE_ID = "coingecko"
BASE_URL = "https://api.coingecko.com/api/v3/simple/price"

DEFAULT_IDS = ("bitcoin", "ethereum", "solana")


async def fetch_crypto_prices(
    ids: list[str] | None = None,
) -> SourceResult:
    """Recupera i prezzi USD per gli id CoinGecko indicati.

    Default: ["bitcoin", "ethereum", "solana"].
    HTTP 200 -> CONNECTED con ``data={"bitcoin": {"usd": ...}, ...}``
    contenente solo valori numerici reali restituiti dall'API.
    HTTP 429 -> UNAVAILABLE "rate limited". Altri errori -> UNAVAILABLE
    con l'errore reale (status code / errore di rete).
    """
    coin_ids = list(ids) if ids else list(DEFAULT_IDS)

    started = time.monotonic()
    try:
        async with make_client() as client:
            response = await client.get(
                BASE_URL,
                params={
                    "ids": ",".join(coin_ids),
                    "vs_currencies": "usd",
                },
                headers={"Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        latency_ms = (time.monotonic() - started) * 1000.0
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"Errore di rete CoinGecko: {exc}",
        )

    latency_ms = (time.monotonic() - started) * 1000.0

    if response.status_code == 429:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error="rate limited",
        )

    if response.status_code != 200:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"CoinGecko HTTP {response.status_code}",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"Risposta CoinGecko non JSON: {exc}",
        )

    # Solo valori numerici reali; scarta chiavi non numeriche o assenti.
    data: dict[str, dict[str, float]] = {}
    for coin_id in coin_ids:
        entry = payload.get(coin_id)
        if isinstance(entry, dict):
            usd = entry.get("usd")
            if isinstance(usd, (int, float)):
                data[coin_id] = {"usd": float(usd)}

    if not data:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error="CoinGecko: nessun prezzo numerico nella risposta",
        )

    return SourceResult(
        source_id=SOURCE_ID,
        status=SourceStatus.CONNECTED,
        data=data,
        fetched_at_utc=now_utc(),
        latency_ms=latency_ms,
        error=None,
    )


async def fetch_price(symbol: str) -> SourceResult:
    """Wrapper per il prezzo USD di un singolo id CoinGecko.

    ``symbol`` è l'id CoinGecko (es. "bitcoin"), non il ticker.
    """
    return await fetch_crypto_prices(ids=[symbol])
