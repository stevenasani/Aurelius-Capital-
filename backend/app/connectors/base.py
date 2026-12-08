"""Tipi di base per i connettori di fonti di mercato di AURELIUS CAPITAL.

Regola assoluta: mai inventare prezzi, mai fingere una connessione.
Una fonte non raggiungibile o senza chiave restituisce status
``UNAVAILABLE`` con ``error`` esplicativo e ``data=None``.
Ogni fetch misura la latenza reale.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

import httpx


def make_client() -> httpx.AsyncClient:
    """Crea un AsyncClient httpx con timeout 10s, adatto a questo runtime.

    Perché non il default ``httpx.AsyncClient(timeout=10.0)``:
    - il runtime instrada l'egress via proxy autenticato (``HTTPS_PROXY``)
      e le voci IPv6 in ``NO_PROXY`` (``::1``, ``[::1]``) fanno fallire
      il parsing env di httpx (``InvalidURL: Invalid port: ':1]'``):
      si passa quindi il proxy in modo esplicito con ``trust_env=False``;
    - il proxy intercetta TLS con una CA custom: il bundle è indicato
      da ``SSL_CERT_FILE`` e viene passato come ``verify``.
    Senza proxy in env (ambiente normale) il client è diretto con
    verifica TLS di default. Nessuna credenziale viene loggata.
    """
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    verify: str | bool = True
    ca_bundle = os.environ.get("SSL_CERT_FILE")
    if ca_bundle and os.path.isfile(ca_bundle):
        verify = ca_bundle
    kwargs: dict = {"timeout": 10.0, "verify": verify}
    if proxy:
        kwargs["trust_env"] = False
        kwargs["proxy"] = proxy
    return httpx.AsyncClient(**kwargs)


class SourceStatus(str, Enum):
    """Stato di una fonte dati."""

    CONNECTED = "connected"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"


def now_utc() -> datetime:
    """Datetime corrente in UTC (timezone-aware)."""
    return datetime.now(timezone.utc)


@dataclass
class SourceResult:
    """Esito di un singolo fetch verso una fonte.

    ``data`` contiene SOLO valori reali restituiti dalla fonte.
    Se la fonte non è raggiungibile / non configurata, ``data`` è None
    e ``status`` è ``UNAVAILABLE`` con ``error`` che ne spiega il motivo.
    """

    source_id: str
    status: SourceStatus
    data: dict | list | None
    fetched_at_utc: datetime
    latency_ms: float
    error: str | None = None
    last_valid: datetime | None = None


def result_unavailable(source_id: str, reason: str) -> SourceResult:
    """Costruisce un SourceResult UNAVAILABLE con latenza 0.

    Da usare quando il fetch non viene nemmeno tentato (es. chiave
    API assente). Per fallimenti dopo una chiamata HTTP reale,
    costruire il SourceResult con la latenza misurata.
    """
    return SourceResult(
        source_id=source_id,
        status=SourceStatus.UNAVAILABLE,
        data=None,
        fetched_at_utc=now_utc(),
        latency_ms=0.0,
        error=reason,
        last_valid=None,
    )
