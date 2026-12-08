"""Connettore BCE (European Central Bank).

- Cambio EUR/USD: ECB Data Portal API (SDMX-JSON), nessuna chiave.
  Endpoint: https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A
- Tassi di riferimento BCE: la pagina HTML pubblica viene controllata
  solo per raggiungibilità; i numeri NON vengono estratti da HTML
  (parsing fragile) -> status PARTIAL con data=None.
"""

from __future__ import annotations

import time

import httpx

from .base import SourceResult, SourceStatus, make_client, now_utc

SOURCE_ID = "ecb"
EXR_URL = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A"
KEY_RATES_URL = (
    "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/"
    "key_ecb_interest_rates/html/index.en.html"
)


def _parse_sdmx_eur_usd(payload: dict) -> tuple[float, str | None]:
    """Estrae l'ultimo tasso EUR/USD da un payload SDMX-JSON ECB.

    Struttura attesa: dataSets[0].series -> {"0:0:0:0": {"observations":
    {"0": [OBS_VALUE, ...], ...}}}; la data dell'osservazione si trova
    in structure.dimensions.observation[0].values[idx]["id"].
    Solleva ValueError/KeyError/TypeError se il parsing fallisce.
    """
    datasets = payload["dataSets"]
    series = datasets[0]["series"]
    if not series:
        raise ValueError("nessuna serie nel payload SDMX")
    first_series = next(iter(series.values()))
    observations = first_series["observations"]
    if not observations:
        raise ValueError("nessuna osservazione nel payload SDMX")

    last_idx = max(int(k) for k in observations.keys())
    obs = observations[str(last_idx)]
    rate = float(obs[0])

    date: str | None = None
    try:
        time_values = payload["structure"]["dimensions"]["observation"][0][
            "values"
        ]
        date = time_values[last_idx].get("id")
    except (KeyError, IndexError, TypeError):
        date = None

    return rate, date


async def fetch_eur_usd() -> SourceResult:
    """Recupera il tasso di cambio EUR/USD dall'ECB Data Portal (SDMX).

    HTTP 200 e parsing SDMX riuscito con OBS_VALUE presente ->
    CONNECTED con ``data={"pair": "EURUSD", "rate": float, "date": ...}``.
    Parsing fallito o HTTP != 200 -> UNAVAILABLE con l'errore reale.
    Mai inventare un tasso.
    """
    started = time.monotonic()
    try:
        async with make_client() as client:
            response = await client.get(
                EXR_URL,
                params={"format": "jsondata"},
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
            error=f"Errore di rete ECB: {exc}",
        )

    latency_ms = (time.monotonic() - started) * 1000.0

    if response.status_code != 200:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"ECB HTTP {response.status_code}",
        )

    try:
        payload = response.json()
        rate, date = _parse_sdmx_eur_usd(payload)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"Parsing SDMX ECB fallito: {exc}",
        )

    return SourceResult(
        source_id=SOURCE_ID,
        status=SourceStatus.CONNECTED,
        data={"pair": "EURUSD", "rate": rate, "date": date},
        fetched_at_utc=now_utc(),
        latency_ms=latency_ms,
        error=None,
    )


async def fetch_key_rates() -> SourceResult:
    """Verifica solo la raggiungibilità della pagina tassi BCE.

    Se HTTP 200 -> PARTIAL con ``data=None`` e
    ``error="HTML non parsato come dato strutturato — N/D"``.
    I numeri non vengono estratti da HTML: parsing fragile e non
    verificabile. Se la pagina non è raggiungibile -> UNAVAILABLE.
    """
    started = time.monotonic()
    try:
        async with make_client() as client:
            response = await client.get(
                KEY_RATES_URL,
                headers={"Accept": "text/html"},
            )
    except httpx.HTTPError as exc:
        latency_ms = (time.monotonic() - started) * 1000.0
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"Errore di rete ECB (key rates): {exc}",
        )

    latency_ms = (time.monotonic() - started) * 1000.0

    if response.status_code != 200:
        return SourceResult(
            source_id=SOURCE_ID,
            status=SourceStatus.UNAVAILABLE,
            data=None,
            fetched_at_utc=now_utc(),
            latency_ms=latency_ms,
            error=f"ECB key rates HTTP {response.status_code}",
        )

    return SourceResult(
        source_id=SOURCE_ID,
        status=SourceStatus.PARTIAL,
        data=None,
        fetched_at_utc=now_utc(),
        latency_ms=latency_ms,
        error="HTML non parsato come dato strutturato — N/D",
    )
