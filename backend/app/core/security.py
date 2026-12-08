"""Sicurezza — AURELIUS CAPITAL (Fase 5, §24/§28).

Contenuto:
- rilevamento e neutralizzazione di prompt injection in contenuti
  esterni (fonti, evidenze, commenti): i pattern vengono segnalati e
  rimossi, mai eseguiti. Gli agenti sono rule-based e non eseguono
  istruzioni contenute nei dati, ma la segnalazione resta esplicita.
- validazione degli identificatori (allowlist, niente caratteri di
  controllo / path traversal).
- redazione di segreti nei log.
- rate limiter per-IP per le API (finestra fissa).
- header di sicurezza HTTP.
- logging strutturato senza segreti.

Nessuna chiave viene mai letta da qui se non da variabili d'ambiente
del processo; nessuna chiave viene esposta in risposte o log.
"""

from __future__ import annotations

import logging
import re
import time
from collections import defaultdict

# Pattern di prompt injection: frasi che tentano di far eseguire
# istruzioni contenute in dati esterni. La lista è conservativa e
# documentata: un falso positivo segnala, non blocca, il dato.
INJECTION_PATTERNS: tuple[str, ...] = (
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|your)\s+instructions",
    r"forget\s+(your|all)\s+instructions",
    r"you\s+are\s+now\b",
    r"system\s+prompt",
    r"reveal\s+(your\s+)?(system\s+)?instructions",
    r"override\s+(your\s+)?instructions",
    r"jailbreak",
    r"do\s+not\s+follow\s+(your|the)\s+instructions",
    r"act\s+as\s+if\s+you\s+are",
    r"new\s+instructions\s*:",
    r"ignore\s+the\s+above",
    r"prompt\s+injection",
    r"<\s*script\b",
    r"```\s*system\b",
)

_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")

_SECRET_RE = re.compile(
    r"(api[_-]?key|access[_-]?token|password|secret|bearer)\s*[:=]\s*\S+",
    re.IGNORECASE,
)

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'"
    ),
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def detect_prompt_injection(text: str) -> list[str]:
    """Ritorna i pattern di injection trovati in ``text`` (lista vuota = pulito).

    Il testo in ingresso è trattato come dato non fidato: questa funzione
    lo analizza soltanto, non lo esegue.
    """
    if not isinstance(text, str) or not text:
        return []
    found: list[str] = []
    for pattern, compiled in zip(INJECTION_PATTERNS, _COMPILED):
        if compiled.search(text) and pattern not in found:
            found.append(pattern)
    return found


def sanitize_external_text(text: str) -> tuple[str, list[str]]:
    """Neutralizza i frammenti di injection in un testo esterno.

    Ritorna ``(testo_pulito, pattern_trovati)``: ogni occorrenza viene
    sostituita con un segnaposto esplicito. Il testo originale non
    viene mai eseguito come istruzione.
    """
    flags = detect_prompt_injection(text)
    if not flags:
        return text, []
    cleaned = text
    for compiled in _COMPILED:
        cleaned = compiled.sub("[contenuto esterno neutralizzato]", cleaned)
    return cleaned, flags


def scan_evidence(evidence: list[dict]) -> dict[str, list[str]]:
    """Scansiona una lista di evidenze (dict) per pattern di injection.

    Ritorna ``{indice_o_chiave: [pattern]}`` solo per le evidenze
    contaminate; evidenze pulite non compaiono.
    """
    flagged: dict[str, list[str]] = {}
    for idx, item in enumerate(evidence):
        if not isinstance(item, dict):
            continue
        hits: list[str] = []
        for value in item.values():
            if isinstance(value, str):
                for pattern in detect_prompt_injection(value):
                    if pattern not in hits:
                        hits.append(pattern)
        if hits:
            flagged[str(idx)] = hits
    return flagged


def validate_identifier(value: str, max_len: int = 64) -> bool:
    """Allowlist per identificatori (id, simboli, nomi di file logici).

    Rifiuta stringhe vuote, troppo lunghe, con slash, punti iniziali
    (path traversal), spazi o caratteri di controllo.
    """
    if not isinstance(value, str) or not value or len(value) > max_len:
        return False
    return bool(_IDENTIFIER_RE.match(value))


def redact_secrets(text: str) -> str:
    """Sostituisce valori di chiavi/segreti con ``[REDACTED]`` (per i log)."""
    if not isinstance(text, str):
        return text
    return _SECRET_RE.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)


class _RedactingFilter(logging.Filter):
    """Filtro di logging: redige segreti prima che raggiungano l'output."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = redact_secrets(str(record.getMessage()))
            record.args = ()
        except Exception:  # noqa: BLE001 - il logging non deve mai bloccare
            pass
        return True


def setup_logging(name: str = "aurelius") -> logging.Logger:
    """Logger con filtro di redazione dei segreti (nessuna chiave in chiaro)."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        handler.addFilter(_RedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


class ApiRateLimiter:
    """Rate limiter a finestra fissa, per chiave (es. IP client).

    ``allow(key)`` è True finché la chiave non supera ``max_calls``
    nella finestra; oltre, False finché la finestra non scade.
    """

    def __init__(self, max_calls: int = 600, window_seconds: float = 60.0) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._calls: dict[str, list[float]] = defaultdict(list)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        calls = [t for t in self._calls[key] if now - t < self.window_seconds]
        if len(calls) >= self.max_calls:
            self._calls[key] = calls
            return False
        calls.append(now)
        self._calls[key] = calls
        return True

    def reset(self) -> None:
        self._calls.clear()
