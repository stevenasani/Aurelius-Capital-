"""Simulatore ordini — AURELIUS CAPITAL (Fase 3, §14-15).

Simula l'esecuzione di un :class:`SignalSpec` su una sequenza di
candele fornite dal chiamante (dati reali o DEMO, mai inventati qui).
Nessun ordine reale viene eseguito.

Regole deterministiche, applicate candela per candela in ordine:
1. Target toccato PRIMA di qualsiasi tocco dell'area di ingresso ->
   ``NOT_A_WIN``: nessun fill, mai una vincita. Uno stop toccato
   prima dell'ingresso e' irrilevante (posizione non ancora aperta).
2. Ingresso: prima candela che tocca l'area ``[entry_low, entry_high]``.
   Prezzo di fill conservativo, dentro il range della candela e senza
   look-ahead: LONG ``min(high, entry_high)``, SHORT
   ``max(low, entry_low)``; se la candela porta ``ask`` (LONG) o ``bid``
   (SHORT), il fill usa quello. Fill parziali: ``max_fill_per_candle``
   limita la quantita' eseguita per candela; il resto resta in attesa
   finche' una candela successiva tocca di nuovo l'area di ingresso.
3. Dopo l'ingresso, stessa candela con stop E target toccati:
   ``AMBIGUOUS`` se la candela non porta ``sequence`` determinabile
   (``"stop"`` o ``"target"``); con sequenza, vince il primo toccato.
   Un gap di apertura oltre stop/target chiude all'``open`` della
   candela, non al prezzo stop/target.
4. Chiusura parziale: se ``partial_tp_price`` e' toccato, si chiude
   ``partial_fraction`` della quantita' residua a quel prezzo e lo stop
   del resto si sposta a breakeven (prezzo di fill). In alternativa
   ``breakeven_trigger_price`` sposta lo stop a breakeven senza chiudere.
5. Scadenza: ``entry_expiry_index`` (ingresso non piu' valido oltre
   quell'indice) e ``max_holding_index`` (chiusura al close di quella
   candela se ancora aperto) -> ``EXPIRED``.
6. Candele esaurite senza TP/SL/scadenza -> ``PENDING`` (posizione
   ancora aperta): ``pnl_net`` e' ``None`` (N/D), ``unrealized_pnl``
   e' calcolato sull'ultimo close disponibile.

Costi (dedotti dal P&L lordo, sempre espliciti):
- commissioni: ``commission_per_unit`` per unita', per lato
  (ingresso + uscita);
- slippage: ``slippage_per_unit`` avverso per unita', per lato;
- funding: ``funding_per_unit_per_day`` per unita' per giorno di
  detenzione (da timestamp delle candele; senza timestamp e' 0 e
  ``funding`` resta 0 con nota in ``data_quality_notes``).

MFE/MAE sono escursioni massime favorevoli/avverse in unita' di
prezzo rispetto al prezzo di fill, sulle candele dall'ingresso in poi
(``None`` se nessun fill). ``duration_seconds`` richiede timestamp
sulle candele di ingresso e uscita, altrimenti ``None`` (N/D).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

# Tipi di candela accettati: dict con open/high/low/close (float) e
# chiavi opzionali timestamp (ISO 8601 o datetime), volume, bid, ask,
# venue, sequence ("stop" | "target").
Candle = dict[str, Any]


@dataclass
class SignalSpec:
    """Specifica di un segnale da simulare (tutti i campi espliciti)."""

    signal_id: str
    symbol: str
    direction: str  # "LONG" | "SHORT"
    entry_low: float
    entry_high: float
    stop: float
    target: float
    venue: str | None = None
    mode: str = "PAPER"  # LIVE | PAPER | REPLAY | DEMO (mai mischiati, §25)
    quantity: float = 1.0
    contract_multiplier: float = 1.0
    commission_per_unit: float = 0.0
    slippage_per_unit: float = 0.0
    funding_per_unit_per_day: float = 0.0
    entry_expiry_index: int | None = None
    max_holding_index: int | None = None
    breakeven_trigger_price: float | None = None
    partial_tp_price: float | None = None
    partial_fraction: float = 0.0
    max_fill_per_candle: float | None = None


@dataclass
class Outcome:
    """Esito della simulazione di un segnale."""

    signal_id: str
    status: str  # TP_HIT | SL_HIT | EXPIRED | CLOSED | PARTIAL | AMBIGUOUS | UNVERIFIABLE | PENDING | NOT_A_WIN
    reason: str
    fills: list[dict] = field(default_factory=list)
    entry_price: float | None = None
    exit_price: float | None = None
    quantity_requested: float = 0.0
    quantity_filled: float = 0.0
    quantity_cancelled: float = 0.0
    mfe: float | None = None
    mae: float | None = None
    duration_seconds: float | None = None
    pnl_gross: float | None = None
    commission: float = 0.0
    slippage: float = 0.0
    funding: float = 0.0
    costs_total: float = 0.0
    pnl_net: float | None = None
    unrealized_pnl: float | None = None
    venue: str | None = None
    mode: str = "PAPER"
    data_quality_notes: list[str] = field(default_factory=list)


def _parse_ts(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _num(candle: Candle, key: str) -> float | None:
    value = candle.get(key)
    return float(value) if isinstance(value, (int, float)) else None


def _touches(candle: Candle, low: float, high: float) -> bool:
    c_low, c_high = _num(candle, "low"), _num(candle, "high")
    if c_low is None or c_high is None:
        return False
    return c_low <= high and c_high >= low


def simulate_signal(signal: SignalSpec, candles: list[Candle]) -> Outcome:
    """Simula ``signal`` sulle ``candles`` in ordine temporale."""
    direction = signal.direction.upper()
    if direction not in ("LONG", "SHORT"):
        return Outcome(
            signal_id=signal.signal_id,
            status="UNVERIFIABLE",
            reason="invalid_direction",
            quantity_requested=signal.quantity,
            venue=signal.venue,
            mode=signal.mode,
        )
    is_long = direction == "LONG"

    def touches_target(c: Candle) -> bool:
        high, low = _num(c, "high"), _num(c, "low")
        if high is None or low is None:
            return False
        return high >= signal.target if is_long else low <= signal.target

    def touches_stop(c: Candle) -> bool:
        high, low = _num(c, "high"), _num(c, "low")
        if high is None or low is None:
            return False
        return low <= signal.stop if is_long else high >= signal.stop

    def entry_fill_price(c: Candle) -> float | None:
        high, low = _num(c, "high"), _num(c, "low")
        if high is None or low is None:
            return None
        if is_long:
            ask = _num(c, "ask")
            if ask is not None:
                return ask
            return min(high, signal.entry_high)
        bid = _num(c, "bid")
        if bid is not None:
            return bid
        return max(low, signal.entry_low)

    def exit_price_for(c: Candle, price: float) -> float:
        # Prezzo realmente incassato/pagato all'uscita: bid per LONG,
        # ask per SHORT, se presenti; altrimenti il prezzo limite/stop.
        if is_long:
            bid = _num(c, "bid")
            return bid if bid is not None else price
        ask = _num(c, "ask")
        return ask if ask is not None else price

    def signed_pnl(fill_price: float, exit_price: float, qty: float) -> float:
        diff = (exit_price - fill_price) if is_long else (fill_price - exit_price)
        return diff * qty * signal.contract_multiplier

    outcome = Outcome(
        signal_id=signal.signal_id,
        status="PENDING",
        reason="no_candles" if not candles else "still_open",
        quantity_requested=signal.quantity,
        venue=signal.venue,
        mode=signal.mode,
    )
    if not candles:
        outcome.data_quality_notes.append("no candles provided")
        return outcome
    if signal.quantity <= 0:
        outcome.status = "UNVERIFIABLE"
        outcome.reason = "invalid_quantity"
        return outcome

    filled = 0.0
    closed_qty = 0.0
    entry_price: float | None = None
    entry_ts: datetime | None = None
    entry_index: int | None = None
    stop_price = signal.stop
    breakeven_done = False
    partial_done = False
    mfe: float | None = None
    mae: float | None = None
    pnl_gross = 0.0
    commission = 0.0
    slippage = 0.0
    last_close: float | None = None
    last_ts: datetime | None = None

    def _close(qty: float, price: float, candle: Candle, kind: str) -> None:
        nonlocal closed_qty, pnl_gross, commission, slippage
        if qty <= 0 or entry_price is None:
            return
        gross = signed_pnl(entry_price, price, qty)
        pnl_gross += gross
        commission += signal.commission_per_unit * qty
        slippage += signal.slippage_per_unit * qty
        closed_qty += qty
        outcome.fills.append(
            {
                "kind": kind,
                "side": "SELL" if is_long else "BUY",
                "price": price,
                "quantity": qty,
                "pnl_gross": gross,
            }
        )

    def _finalise(status: str, reason: str, exit_price: float | None, exit_ts: datetime | None) -> Outcome:
        funding = 0.0
        if signal.funding_per_unit_per_day and entry_ts is not None and exit_ts is not None:
            days = (exit_ts - entry_ts).total_seconds() / 86400.0
            funding = signal.funding_per_unit_per_day * closed_qty * max(days, 0.0)
        outcome.status = status
        outcome.reason = reason
        outcome.entry_price = entry_price
        outcome.exit_price = exit_price
        outcome.quantity_filled = filled
        outcome.quantity_cancelled = max(signal.quantity - filled, 0.0)
        outcome.mfe = mfe
        outcome.mae = mae
        outcome.pnl_gross = pnl_gross if closed_qty else None
        outcome.commission = commission
        outcome.slippage = slippage
        outcome.funding = funding
        outcome.costs_total = commission + slippage + funding
        outcome.pnl_net = (
            pnl_gross - outcome.costs_total if closed_qty else None
        )
        if entry_ts is not None and exit_ts is not None:
            outcome.duration_seconds = (exit_ts - entry_ts).total_seconds()
        return outcome

    for idx, candle in enumerate(candles):
        close = _num(candle, "close")
        if close is not None:
            last_close = close
        ts = _parse_ts(candle.get("timestamp"))
        if ts is not None:
            last_ts = ts

        # --- MFE/MAE sulle candele dall'ingresso in poi -------------------
        if entry_price is not None:
            high, low = _num(candle, "high"), _num(candle, "low")
            if high is not None and low is not None:
                fav = (high - entry_price) if is_long else (entry_price - low)
                adv = (entry_price - low) if is_long else (high - entry_price)
                mfe = fav if mfe is None else max(mfe, fav)
                mae = adv if mae is None else max(mae, adv)

        # --- Fase pre-ingresso --------------------------------------------
        if filled < signal.quantity and entry_price is None:
            if signal.entry_expiry_index is not None and idx > signal.entry_expiry_index:
                outcome.status = "EXPIRED"
                outcome.reason = "entry_never_triggered_before_expiry"
                outcome.quantity_filled = 0.0
                outcome.quantity_cancelled = signal.quantity
                return outcome
            hit_target = touches_target(candle)
            hit_entry = _touches(candle, signal.entry_low, signal.entry_high)
            if hit_target and not hit_entry:
                outcome.status = "NOT_A_WIN"
                outcome.reason = "target_before_entry"
                outcome.quantity_filled = 0.0
                outcome.quantity_cancelled = signal.quantity
                return outcome
            if not hit_entry:
                continue
            # Ingresso (eventualmente parziale) in questa candela.
            price = entry_fill_price(candle)
            if price is None:
                continue
            entry_price = price
            entry_ts = ts
            entry_index = idx
            chunk = signal.quantity
            if signal.max_fill_per_candle is not None:
                chunk = min(chunk, signal.max_fill_per_candle)
            filled = chunk
            commission += signal.commission_per_unit * chunk
            slippage += signal.slippage_per_unit * chunk
            outcome.fills.append(
                {
                    "kind": "ENTRY",
                    "side": "BUY" if is_long else "SELL",
                    "price": price,
                    "quantity": chunk,
                    "pnl_gross": 0.0,
                }
            )
            # MFE/MAE includono anche la candela di ingresso (il calcolo
            # a inizio loop l'ha saltata perche' entry_price era None).
            _high, _low = _num(candle, "high"), _num(candle, "low")
            if _high is not None and _low is not None:
                _fav = (_high - price) if is_long else (price - _low)
                _adv = (price - _low) if is_long else (_high - price)
                mfe = _fav if mfe is None else max(mfe, _fav)
                mae = _adv if mae is None else max(mae, _adv)
            # La candela di ingresso puo' toccare anche stop e target:
            # senza sequenza determinabile e' AMBIGUOUS (§15).
            hit_stop = touches_stop(candle)
            hit_target = touches_target(candle)
            if hit_stop and hit_target:
                seq = candle.get("sequence")
                if seq not in ("stop", "target"):
                    return _finalise("AMBIGUOUS", "stop_and_target_same_candle_no_sequence", None, ts)
                if seq == "target":
                    _close(filled, exit_price_for(candle, signal.target), candle, "TP")
                    return _finalise("TP_HIT", "target_hit", outcome.fills[-1]["price"], ts)
                _close(filled, exit_price_for(candle, stop_price), candle, "SL")
                return _finalise("SL_HIT", "stop_hit", outcome.fills[-1]["price"], ts)
            if hit_target:
                _close(filled, exit_price_for(candle, signal.target), candle, "TP")
                return _finalise("TP_HIT", "target_hit", outcome.fills[-1]["price"], ts)
            if hit_stop:
                _close(filled, exit_price_for(candle, stop_price), candle, "SL")
                return _finalise("SL_HIT", "stop_hit", outcome.fills[-1]["price"], ts)
            continue

        # --- Fill aggiuntivi (parziali) ------------------------------------
        if filled < signal.quantity:
            if _touches(candle, signal.entry_low, signal.entry_high):
                price = entry_fill_price(candle)
                if price is not None:
                    chunk = signal.quantity - filled
                    if signal.max_fill_per_candle is not None:
                        chunk = min(chunk, signal.max_fill_per_candle)
                    filled += chunk
                    commission += signal.commission_per_unit * chunk
                    slippage += signal.slippage_per_unit * chunk
                    outcome.fills.append(
                        {
                            "kind": "ENTRY",
                            "side": "BUY" if is_long else "SELL",
                            "price": price,
                            "quantity": chunk,
                            "pnl_gross": 0.0,
                        }
                    )
            # Senza nuovo fill in questa candela si prosegue con la
            # gestione della parte gia' aperta (TP/SL/scadenza sotto).

        open_qty = filled - closed_qty
        if open_qty <= 0:
            break

        # --- Chiusura parziale / breakeven ---------------------------------
        if entry_price is not None and not partial_done and signal.partial_tp_price is not None and signal.partial_fraction > 0:
            hit_partial = (
                _num(candle, "high") is not None
                and _num(candle, "high") >= signal.partial_tp_price
                if is_long
                else _num(candle, "low") is not None
                and _num(candle, "low") <= signal.partial_tp_price
            )
            if hit_partial:
                qty = open_qty * signal.partial_fraction
                _close(qty, exit_price_for(candle, signal.partial_tp_price), candle, "PARTIAL_TP")
                partial_done = True
                stop_price = entry_price  # breakeven sul resto
                breakeven_done = True
                open_qty = filled - closed_qty
                if open_qty <= 0:
                    return _finalise("PARTIAL", "partial_tp_closed_position", outcome.fills[-1]["price"], ts)
        if (
            entry_price is not None
            and not breakeven_done
            and signal.breakeven_trigger_price is not None
        ):
            hit_be = (
                _num(candle, "high") is not None
                and _num(candle, "high") >= signal.breakeven_trigger_price
                if is_long
                else _num(candle, "low") is not None
                and _num(candle, "low") <= signal.breakeven_trigger_price
            )
            if hit_be:
                stop_price = entry_price
                breakeven_done = True

        # --- Gap di apertura oltre stop/target ------------------------------
        open_price = _num(candle, "open")
        if open_price is not None and entry_index is not None and idx > entry_index:
            if is_long and open_price <= stop_price:
                _close(open_qty, open_price, candle, "SL_GAP")
                return _finalise("SL_HIT", "gap_through_stop_exit_at_open", open_price, ts)
            if is_long and open_price >= signal.target:
                _close(open_qty, open_price, candle, "TP_GAP")
                return _finalise("TP_HIT", "gap_through_target_exit_at_open", open_price, ts)
            if not is_long and open_price >= stop_price:
                _close(open_qty, open_price, candle, "SL_GAP")
                return _finalise("SL_HIT", "gap_through_stop_exit_at_open", open_price, ts)
            if not is_long and open_price <= signal.target:
                _close(open_qty, open_price, candle, "TP_GAP")
                return _finalise("TP_HIT", "gap_through_target_exit_at_open", open_price, ts)

        # --- TP / SL sulla candela ------------------------------------------
        hit_target = touches_target(candle)
        hit_stop = touches_stop(candle)
        if hit_target and hit_stop:
            seq = candle.get("sequence")
            if seq not in ("stop", "target"):
                return _finalise("AMBIGUOUS", "stop_and_target_same_candle_no_sequence", None, ts)
            if seq == "target":
                _close(open_qty, exit_price_for(candle, signal.target), candle, "TP")
                return _finalise("TP_HIT", "target_hit", outcome.fills[-1]["price"], ts)
            _close(open_qty, exit_price_for(candle, stop_price), candle, "SL")
            return _finalise("SL_HIT", "stop_hit", outcome.fills[-1]["price"], ts)
        if hit_target:
            _close(open_qty, exit_price_for(candle, signal.target), candle, "TP")
            return _finalise("TP_HIT", "target_hit", outcome.fills[-1]["price"], ts)
        if hit_stop:
            _close(open_qty, exit_price_for(candle, stop_price), candle, "SL")
            return _finalise("SL_HIT", "stop_hit", outcome.fills[-1]["price"], ts)

        # --- Scadenza di detenzione ------------------------------------------
        if signal.max_holding_index is not None and idx >= signal.max_holding_index:
            if close is not None:
                _close(open_qty, exit_price_for(candle, close), candle, "EXPIRY")
                return _finalise("EXPIRED", "max_holding_reached", outcome.fills[-1]["price"], ts)
            return _finalise("EXPIRED", "max_holding_reached_no_close_price", None, ts)

    # --- Fine candele ---------------------------------------------------------
    outcome.entry_price = entry_price
    outcome.quantity_filled = filled
    outcome.quantity_cancelled = max(signal.quantity - filled, 0.0)
    outcome.mfe = mfe
    outcome.mae = mae
    outcome.commission = commission
    outcome.slippage = slippage
    outcome.costs_total = commission + slippage
    if entry_price is None:
        outcome.status = "PENDING"
        outcome.reason = "entry_never_triggered"
        return outcome
    outcome.status = "PENDING"
    outcome.reason = "still_open"
    if last_close is not None:
        outcome.unrealized_pnl = signed_pnl(entry_price, last_close, filled - closed_qty)
    if entry_ts is not None and last_ts is not None:
        outcome.duration_seconds = (last_ts - entry_ts).total_seconds()
    if signal.funding_per_unit_per_day and entry_ts is not None and last_ts is not None:
        outcome.data_quality_notes.append(
            "funding not applied: position still open (N/D until close)"
        )
    return outcome
