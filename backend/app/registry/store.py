"""Registro segnali append-only con hash chain — AURELIUS CAPITAL.

Event sourcing su file JSONL: ogni evento e' una riga JSON con
``event_id`` (uuid), ``signal_id``, ``state``, ``payload``, ``timestamp``
(UTC, ISO 8601), ``prev_hash`` e ``hash`` dove::

    hash = sha256(prev_hash + canonical_json_senza_hash)

``canonical_json_senza_hash`` e' il JSON dell'evento senza il campo
``hash``, con chiavi ordinate e separatori compatti. Il primo evento ha
``prev_hash = "0" * 64`` (genesi). :meth:`Registry.verify_chain` ricalcola
ogni hash e verifica il collegamento: ritorna ``False`` se una riga e'
stata manomessa.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

GENESIS_PREV_HASH = "0" * 64


def default_registry_path() -> Path:
    """Percorso di default: ``data/registry.jsonl`` sotto la root progetto."""
    return Path(__file__).parents[3] / "data" / "registry.jsonl"


class SignalState(str, Enum):
    """Stati del ciclo di vita di un segnale."""

    PROPOSED = "PROPOSED"
    REJECTED = "REJECTED"
    APPROVED = "APPROVED"
    PENDING = "PENDING"
    ENTRY_TRIGGERED = "ENTRY_TRIGGERED"
    ACTIVE = "ACTIVE"
    PARTIAL = "PARTIAL"
    TP_HIT = "TP_HIT"
    SL_HIT = "SL_HIT"
    CLOSED = "CLOSED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    AMBIGUOUS = "AMBIGUOUS"
    UNVERIFIABLE = "UNVERIFIABLE"


def _canonical_json(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _event_hash(prev_hash: str, record_without_hash: dict) -> str:
    return hashlib.sha256((prev_hash + _canonical_json(record_without_hash)).encode("utf-8")).hexdigest()


class Registry:
    """Registro append-only di eventi di segnale su file JSONL."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_registry_path()

    def _read_lines(self) -> list[dict]:
        if not self.path.exists():
            return []
        events: list[dict] = []
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return events

    def append(self, signal_id: str, state: SignalState, payload: dict | None = None) -> dict:
        """Aggiunge un evento in coda alla catena e lo ritorna."""
        events = self._read_lines()
        prev_hash = events[-1]["hash"] if events else GENESIS_PREV_HASH
        event = {
            "event_id": str(uuid.uuid4()),
            "signal_id": signal_id,
            "state": state.value if isinstance(state, SignalState) else str(state),
            "payload": payload or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "prev_hash": prev_hash,
        }
        event["hash"] = _event_hash(prev_hash, event)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(_canonical_json(event) + "\n")
        return event

    def events(self, signal_id: str | None = None) -> list[dict]:
        """Tutti gli eventi, opzionalmente filtrati per ``signal_id``."""
        all_events = self._read_lines()
        if signal_id is None:
            return all_events
        return [e for e in all_events if e.get("signal_id") == signal_id]

    def verify_chain(self) -> bool:
        """Ricalcola ogni hash e verifica i collegamenti.

        ``True`` se la catena e' integra (anche se vuota o file assente),
        ``False`` se una riga e' manomessa, malformata o scollegata.
        """
        if not self.path.exists():
            return True
        expected_prev = GENESIS_PREV_HASH
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    stored_hash = event["hash"]
                    prev_hash = event["prev_hash"]
                except (json.JSONDecodeError, KeyError, TypeError):
                    return False
                if prev_hash != expected_prev:
                    return False
                record = {k: v for k, v in event.items() if k != "hash"}
                if _event_hash(prev_hash, record) != stored_hash:
                    return False
                expected_prev = stored_hash
        return True

    def current_state(self, signal_id: str) -> SignalState | None:
        """Ultimo stato registrato per ``signal_id``, o ``None``."""
        signal_events = self.events(signal_id)
        if not signal_events:
            return None
        try:
            return SignalState(signal_events[-1]["state"])
        except (KeyError, ValueError):
            return None


def verify_outcome(
    *,
    entry_low: float,
    entry_high: float,
    stop: float,
    target: float,
    candles: list[dict],
) -> str:
    """Verifica l'esito di un segnale sulle candele, in ordine temporale.

    Ogni candela e' ``{"high": .., "low": .., "close": ..}``. La direzione
    e' dedotta dal target rispetto al centro dell'area di ingresso
    (``target >= centro`` = long, altrimenti short). Per un long il target
    e' toccato se ``high >= target`` e lo stop se ``low <= stop``; per uno
    short i confronti sono speculari.

    Regole, applicate candela per candela in ordine temporale:
    1. Se una candela tocca il target PRIMA che qualsiasi candela abbia
       toccato l'area di ingresso (``low <= entry_high`` e
       ``high >= entry_low``) -> ``"NOT_A_WIN"``: il chiamante la mappa a
       EXPIRED/UNVERIFIABLE, mai a TP_HIT.
    2. Dopo l'ingresso (inclusa la candela che lo innesca), se in una
       stessa candela vengono toccati sia stop che target e non c'e'
       sequenza determinabile -> ``"AMBIGUOUS"``.
    3. Se dopo l'ingresso viene toccato solo il target -> ``"TP_HIT"``.
    4. Se dopo l'ingresso viene toccato solo lo stop -> ``"SL_HIT"``.
    5. Se nessuno dei due viene mai toccato -> ``"PENDING"``.

    Uno stop toccato prima dell'ingresso e' irrilevante (posizione non
    ancora aperta). Ritorna solo una delle stringhe: ``NOT_A_WIN``,
    ``AMBIGUOUS``, ``TP_HIT``, ``SL_HIT``, ``PENDING``.
    """
    if not candles:
        return "PENDING"

    entry_mid = (entry_low + entry_high) / 2.0
    is_long = target >= entry_mid

    def touches_target(candle: dict) -> bool:
        try:
            if is_long:
                return candle["high"] >= target
            return candle["low"] <= target
        except (KeyError, TypeError):
            return False

    def touches_stop(candle: dict) -> bool:
        try:
            if is_long:
                return candle["low"] <= stop
            return candle["high"] >= stop
        except (KeyError, TypeError):
            return False

    def touches_entry(candle: dict) -> bool:
        try:
            return candle["low"] <= entry_high and candle["high"] >= entry_low
        except (KeyError, TypeError):
            return False

    entered = False
    for candle in candles:
        hit_entry = touches_entry(candle)
        hit_target = touches_target(candle)
        hit_stop = touches_stop(candle)
        if not entered:
            if hit_target and not hit_entry:
                return "NOT_A_WIN"
            if not hit_entry:
                continue
            entered = True
        # Da qui la posizione e' aperta (ingresso in questa o in una
        # candela precedente).
        if hit_target and hit_stop:
            return "AMBIGUOUS"
        if hit_target:
            return "TP_HIT"
        if hit_stop:
            return "SL_HIT"
    return "PENDING"
