"""Connettore FRED (Federal Reserve Economic Data, St. Louis Fed).

Endpoint: https://api.stlouisfed.org/fred/series/observations
Richiede la chiave API ``FRED_API_KEY`` (variabile d'ambiente, mai in chiaro).
Senza chiave la fonte è UNAVAILABLE, mai finta connessa.

Serie di default documentate (verificare l'esistenza sul sito FRED
prima dell'uso in produzione):
- ``DGS10`` — Market Yield on U.S. Treasury Securities at 10 Years.
- ``FEDFUNDS`` — Effective Federal Funds Rate.
- ``GOLDAMGBD228NLBM`` — Gold Fixing Price, London Bullion Market,
  in U.S. Dollars (serie storica LBMA via FRED).
"""

from __future__ import annotations

import time

import httpx

from .base import SourceResult, SourceStatus, make_client, now_utc, result_unavailable

SOURCE_ID = "fred"
BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

DEFAULT_SERIES = ("DGS10", "FEDFUNDS", "GOLDAMGBD228NLBM")


async def fetch_series(
    series_id: str, api_key: str | None = None
) -> SourceResult:
    """Recupera l'ultima osservazione di una serie FRED.

    Se ``api_key`` è None o vuota -> UNAVAILABLE
    ("FRED_API_KEY non configurata"). Altrimenti GET verso l'API FRED;
    con HTTP 200 e osservazioni non vuote -> CONNECTED con
    ``data={"series_id": ..., "value": float | None, "date": ...}``.
    Il valore "." di FRED (dato mancante) viene mappato a None.
    """
    if not api_key:
        return result_unavailable(
            SOURCE_ID, "FRED_API_KEY non configurata"
        )

    started = time.monotonic()
    try:
        async with make_client() as client:
            response = await client.get(
                BASE_URL,
                params={
                    "series_id": series_id,
                    "api_key": api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": 1,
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
            error=f"Errore di rete FRED: {exc}",
        )

    latency_ms = (time.monotonic() - started) * 1000.0

    if response.status_code != 200:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"FRED HTTP {response.status_code}",
        )

    try:
        payload = response.json()
        observations = payload.get("observations") or []
    except ValueError as exc:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"Risposta FRED non JSON: {exc}",
        )

    if not observations:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"FRED: nessuna osservazione per la serie {series_id}",
        )

    obs = observations[0]
    raw_value = obs.get("value")
    value = None
    if raw_value not in (None, ".", ""):
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            value = None

    return SourceResult(
        source_id=SOURCE_ID,
        status=SourceStatus.CONNECTED,
        data={
            "series_id": series_id,
            "value": value,
            "date": obs.get("date"),
        },
        fetched_at_utc=now_utc(),
        latency_ms=latency_ms,
        error=None,
    )
