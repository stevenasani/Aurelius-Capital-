#!/usr/bin/env python3
"""
Engulfing BTCUSD backtest — REALE, riproducibile.
Regole CONGELATE (scritte prima dei risultati), identiche per 15m / 30m / 1h.
Fonte: Binance Vision API pubblica klines, symbol BTCUSDT spot.
NOTA FONTE: Kraken API pubblica OHLC restituisce solo le ultime 720
candele e non permette paginazione all'indietro per 90 giorni (verificato:
since=2026-09-09 restituisce comunque 2026-11-30/2026-12-08); Binance
api.binance.com risponde 451 (Unavailable For Legal Reasons) da questo
ambiente. Si usa quindi data-api.binance.vision (archivio pubblico
Binance, stessi dati klines), dichiarato in ogni output.
Periodo: ultimi 90 giorni di candele chiuse, fino all'ultima candela chiusa
prima di 2026-12-08 03:30 UTC.
Seed: 42.

Definizioni:
- Pattern CDLENGULFING: corpo candela i copre corpo candela i-1, colore opposto,
  almeno un bordo stretto (un confronto stretto, l'altro >=).
- Trend Nison: close[i-1] almeno 1 ATR(14) sotto/sopra close[i-11],
  e close[i-1] nella meta' inferiore/superiore del range dei 40 close
  precedenti (close[i-41:i-1]).
- Entry conservativa: long al break del massimo del pattern
  (max(high[i-1], high[i])), short al break del minimo
  (min(low[i-1], low[i])). Solo sulle 20 candele successive alla chiusura
  del pattern. Se lo stop viene toccato prima dell'entry -> NO_ENTRY.
  Se entry e stop sono entrambi nella stessa candela -> NO_ENTRY (ambiguo,
  sequenza intra-candela non determinabile da OHLC).
- Stop: sotto il minimo del pattern (long), sopra il massimo (short).
- Varianti uscita:
  A) TP50/TP100 punti: 50% a +50 punti, stop a breakeven, resto a +100.
     Se stop prima di TP50 = perdita piena (-1R).
  B) TP 1R: tutto a 1x rischio.
  C) TP 2R: tutto a 2x rischio.
- Costi: ipotesi esplicita 0,10% round-trip sul nozionale. Sizing a rischio
  fisso: 1R = 100 USD. cost_R = 0.001 * entry_price / risk_distance.
  Risultati lordi e netti riportati separatamente.
- Nessun look-ahead: segnali solo su candele chiuse, entry solo dopo.
- Filtro volume: volume candela engulfing > media 20 candele.
  Risultati CON e SENZA filtro, separati.
- Baseline random: 200 entry casuali per timeframe, stesse condizioni di
  trend, stessa struttura entry/stop (massimo/minimo delle 2 candele
  casuali), varianti A e C, seed 42.
- Dopo l'entry, se TP e SL sono entrambi nella stessa candela, esito
  AMBIGUOUS: uscita a entry (0R lordo), escluso da win rate / profit factor,
  conteggiato a parte.
"""
import csv
import json
import math
import os
import random
import time
import urllib.request
from datetime import datetime, timezone

SEED = 42
RISK_USD = 100.0
COST_RT = 0.001  # 0,10% round-trip, ipotesi esplicita
CUTOFF = datetime(2026, 12, 8, 3, 30, tzinfo=timezone.utc)
DAYS = 90
MAX_ENTRY_BARS = 20
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "engulfing-btc")
os.makedirs(DATA_DIR, exist_ok=True)

TIMEFRAMES = {"15m": 15, "30m": 30, "1h": 60}


BINANCE_INTERVAL = {"15m": "15m", "30m": "30m", "1h": "1h"}


def download_tf(label, interval_min):
    """Scarica klines Binance Vision BTCUSDT, paginando per startTime."""
    start_ms = int((CUTOFF.timestamp() - DAYS * 86400) * 1000)
    cutoff_ms = int(CUTOFF.timestamp() * 1000)
    interval_ms = interval_min * 60 * 1000
    rows = []
    since_ms = start_ms
    for _ in range(30):
        url = (
            "https://data-api.binance.vision/api/v3/klines"
            f"?symbol=BTCUSDT&interval={BINANCE_INTERVAL[label]}"
            f"&startTime={since_ms}&limit=1000"
        )
        req = urllib.request.Request(
            url, headers={"User-Agent": "AURELIUS-research/1.0"}
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            chunk = json.load(r)
        if not chunk:
            break
        rows.extend(chunk)
        last_open = int(chunk[-1][0])
        if last_open + interval_ms >= cutoff_ms:
            break
        since_ms = last_open + interval_ms
        time.sleep(0.2)
    seen = {}
    for r in rows:
        seen[int(r[0])] = r
    out = []
    for ts_ms in sorted(seen):
        r = seen[ts_ms]
        close_time = int(r[6])
        # solo candele chiuse prima del cutoff
        if close_time < cutoff_ms:
            out.append(
                {
                    "time": ts_ms // 1000,
                    "open": float(r[1]),
                    "high": float(r[2]),
                    "low": float(r[3]),
                    "close": float(r[4]),
                    "volume": float(r[5]),
                }
            )
    path = os.path.join(DATA_DIR, f"btcusd_{label}.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=["time", "open", "high", "low", "close", "volume"]
        )
        w.writeheader()
        for r in out:
            w.writerow(r)
    return out, path


def atr(candles, i, n=14):
    """ATR Wilder(14) fino all'indice i incluso."""
    if i < n:
        return None
    trs = []
    for k in range(i - n + 1, i + 1):
        prev_close = candles[k - 1]["close"]
        trs.append(
            max(
                candles[k]["high"] - candles[k]["low"],
                abs(candles[k]["high"] - prev_close),
                abs(candles[k]["low"] - prev_close),
            )
        )
    return sum(trs) / n


def detect(candles, i):
    """Ritorna 'bull' / 'bear' / None per pattern che chiude all'indice i."""
    if i < 41:
        return None
    c1, c2 = candles[i - 1], candles[i]
    # corpi
    b1_o, b1_c = c1["open"], c1["close"]
    b2_o, b2_c = c2["open"], c2["close"]
    a = atr(candles, i - 1, 14)
    if a is None or a == 0:
        return None
    prev40 = [c["close"] for c in candles[i - 41 : i - 1]]
    lo, hi = min(prev40), max(prev40)
    mid = (lo + hi) / 2
    # bullish: c1 rossa, c2 verde che copre corpo c1
    if b1_c < b1_o and b2_c > b2_o:
        if b2_o <= b1_c and b2_c >= b1_o and (b2_o < b1_c or b2_c > b1_o):
            trend = (c1["close"] <= candles[i - 11]["close"] - a) and (
                c1["close"] <= mid
            )
            if trend:
                return "bull"
    if b1_c > b1_o and b2_c < b2_o:
        if b2_o >= b1_c and b2_c <= b1_o and (b2_o > b1_c or b2_c < b1_o):
            trend = (c1["close"] >= candles[i - 11]["close"] + a) and (
                c1["close"] >= mid
            )
            if trend:
                return "bear"
    return None


def volume_ok(candles, i):
    vols = [c["volume"] for c in candles[i - 20 : i]]
    if len(vols) < 20:
        return False
    return candles[i]["volume"] > sum(vols) / len(vols)


def simulate(candles, pattern_idx, direction, variant):
    """
    Ritorna dict con outcome: 'TP'/'SL'/'NO_ENTRY'/'AMBIGUOUS'/'EXPIRED',
    R lordo, prezzo entry, stop, durata in candele, tp50/tp100 flags.
    """
    c1, c2 = candles[pattern_idx - 1], candles[pattern_idx]
    if direction == "bull":
        entry_px = max(c1["high"], c2["high"])
        stop_px = min(c1["low"], c2["low"])
        sign = 1
    else:
        entry_px = min(c1["low"], c2["low"])
        stop_px = max(c1["high"], c2["high"])
        sign = -1
    risk = abs(entry_px - stop_px)
    if risk <= 0:
        return {"outcome": "NO_ENTRY", "R_gross": 0.0}
    entry_idx = None
    for j in range(pattern_idx + 1, min(pattern_idx + 1 + MAX_ENTRY_BARS, len(candles))):
        c = candles[j]
        hit_entry = c["high"] >= entry_px if direction == "bull" else c["low"] <= entry_px
        hit_stop = c["low"] <= stop_px if direction == "bull" else c["high"] >= stop_px
        if hit_entry and hit_stop:
            return {"outcome": "NO_ENTRY", "R_gross": 0.0, "ambiguous_entry": True}
        if hit_stop:
            return {"outcome": "NO_ENTRY", "R_gross": 0.0}
        if hit_entry:
            entry_idx = j
            break
    if entry_idx is None:
        return {"outcome": "EXPIRED", "R_gross": 0.0}
    # dopo l'entry
    tp50_hit = False
    tp100_hit = False
    for j in range(entry_idx, len(candles)):
        c = candles[j]
        # prezzi in direzione: per bull, massimo favorevole = high, avverso = low
        fav = c["high"] if direction == "bull" else -c["low"]
        adv = c["low"] if direction == "bull" else -c["high"]
        entry_s = entry_px if direction == "bull" else -entry_px
        stop_s = stop_px if direction == "bull" else -stop_px
        if variant == "A":
            tp50_s = entry_s + 50
            tp100_s = entry_s + 100
            if not tp50_hit:
                if fav >= tp50_s:
                    tp50_hit = True
                    # stop a breakeven da ora; continua per il resto
                    # se nella stessa candela tocca anche BE -> resto a 0, ma
                    # la prima meta' e' gia' incassata: esito parziale
                    if adv <= entry_s:
                        return {
                            "outcome": "TP",
                            "R_gross": 0.5 * 50 / risk,
                            "entry": entry_px,
                            "stop": stop_px,
                            "risk": risk,
                            "bars": j - entry_idx + 1,
                            "tp50": True,
                            "tp100": False,
                        }
                    continue
                if adv <= stop_s:
                    return {
                        "outcome": "SL",
                        "R_gross": -1.0,
                        "entry": entry_px,
                        "stop": stop_px,
                        "risk": risk,
                        "bars": j - entry_idx + 1,
                        "tp50": False,
                        "tp100": False,
                    }
            else:
                if fav >= tp100_s:
                    return {
                        "outcome": "TP",
                        "R_gross": (0.5 * 50 + 0.5 * 100) / risk,
                        "entry": entry_px,
                        "stop": stop_px,
                        "risk": risk,
                        "bars": j - entry_idx + 1,
                        "tp50": True,
                        "tp100": True,
                    }
                if adv <= entry_s:  # breakeven
                    return {
                        "outcome": "TP",
                        "R_gross": 0.5 * 50 / risk,
                        "entry": entry_px,
                        "stop": stop_px,
                        "risk": risk,
                        "bars": j - entry_idx + 1,
                        "tp50": True,
                        "tp100": False,
                    }
        else:
            mult = 1.0 if variant == "B" else 2.0
            tp_s = entry_s + mult * risk
            hit_tp = fav >= tp_s
            hit_sl = adv <= stop_s
            if hit_tp and hit_sl:
                return {
                    "outcome": "AMBIGUOUS",
                    "R_gross": 0.0,
                    "entry": entry_px,
                    "stop": stop_px,
                    "risk": risk,
                    "bars": j - entry_idx + 1,
                    "tp50": False,
                    "tp100": False,
                }
            if hit_tp:
                return {
                    "outcome": "TP",
                    "R_gross": mult,
                    "entry": entry_px,
                    "stop": stop_px,
                    "risk": risk,
                    "bars": j - entry_idx + 1,
                    "tp50": False,
                    "tp100": False,
                }
            if hit_sl:
                return {
                    "outcome": "SL",
                    "R_gross": -1.0,
                    "entry": entry_px,
                    "stop": stop_px,
                    "risk": risk,
                    "bars": j - entry_idx + 1,
                    "tp50": False,
                    "tp100": False,
                }
    return {"outcome": "OPEN", "R_gross": 0.0, "entry": entry_px, "stop": stop_px, "risk": risk}


def summarize(trades):
    """trades: lista di dict con outcome, R_gross, entry, risk."""
    closed = [t for t in trades if t["outcome"] in ("TP", "SL")]
    wins = [t for t in closed if t["outcome"] == "TP"]
    losses = [t for t in closed if t["outcome"] == "SL"]
    n = len(closed)
    if n == 0:
        return {
            "n_trades": 0,
            "win_rate": None,
            "profit_factor": None,
            "expectancy_R_gross": None,
            "expectancy_R_net": None,
            "pnl_net_usd": None,
            "max_dd_R": None,
            "tp50_pct": None,
            "tp100_pct": None,
            "sl_pct": None,
            "avg_bars": None,
        }
    gross_R = []
    net_R = []
    for t in closed:
        cost_r = COST_RT * t["entry"] / t["risk"] if t.get("risk") else 0.0
        gross_R.append(t["R_gross"])
        net_R.append(t["R_gross"] - cost_r)
    gp = sum(r for r in gross_R if r > 0)
    gl = abs(sum(r for r in gross_R if r < 0))
    pf = (gp / gl) if gl > 0 else (float("inf") if gp > 0 else None)
    # max drawdown su curva cumulata netta (in R)
    cum, peak, mdd = 0.0, 0.0, 0.0
    for r in net_R:
        cum += r
        peak = max(peak, cum)
        mdd = max(mdd, peak - cum)
    return {
        "n_trades": n,
        "win_rate": len(wins) / n * 100,
        "profit_factor": pf,
        "expectancy_R_gross": sum(gross_R) / n,
        "expectancy_R_net": sum(net_R) / n,
        "pnl_net_usd": sum(net_R) * RISK_USD,
        "max_dd_R": mdd,
        "tp50_pct": sum(1 for t in closed if t.get("tp50")) / n * 100,
        "tp100_pct": sum(1 for t in closed if t.get("tp100")) / n * 100,
        "sl_pct": len(losses) / n * 100,
        "avg_bars": sum(t.get("bars", 0) for t in closed) / n,
    }


def run():
    rng = random.Random(SEED)
    results = {"cutoff_utc": CUTOFF.isoformat(), "seed": SEED,
               "cost_rt_pct": 0.10, "risk_usd": RISK_USD, "timeframes": {}}
    for label, interval in TIMEFRAMES.items():
        candles, path = download_tf(label, interval)
        start = datetime.fromtimestamp(candles[0]["time"], tz=timezone.utc)
        end = datetime.fromtimestamp(candles[-1]["time"], tz=timezone.utc)
        signals = []
        for i in range(41, len(candles)):
            d = detect(candles, i)
            if d:
                signals.append((i, d))
        tf = {
            "source": "Binance Vision API pubblica klines BTCUSDT spot "
            "(Kraken OHLC limitato a ultime 720 candele, non paginabile a "
            "90 giorni; api.binance.com 451 da questo ambiente)",
            "url": "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT",
            "n_candles": len(candles),
            "start_utc": start.isoformat(),
            "end_utc": end.isoformat(),
            "n_signals": len(signals),
            "n_bull": sum(1 for _, d in signals if d == "bull"),
            "n_bear": sum(1 for _, d in signals if d == "bear"),
            "csv": path,
            "variants": {},
            "baseline_random": {},
        }
        for vol_filter in (False, True):
            tag = "vol_filter" if vol_filter else "no_filter"
            for variant in ("A", "B", "C"):
                for side in ("all", "bull", "bear"):
                    trades = []
                    no_entry = 0
                    for (i, d) in signals:
                        if side != "all" and d != side:
                            continue
                        if vol_filter and not volume_ok(candles, i):
                            continue
                        res = simulate(candles, i, d, variant)
                        if res["outcome"] in ("NO_ENTRY", "EXPIRED"):
                            no_entry += 1
                            continue
                        if res["outcome"] == "OPEN":
                            continue
                        trades.append(res)
                    key = f"{tag}_{variant}_{side}"
                    s = summarize(trades)
                    s["n_no_entry"] = no_entry
                    s["n_ambiguous"] = sum(1 for t in trades if t["outcome"] == "AMBIGUOUS")
                    tf["variants"][key] = s
        # baseline random: 200 coppie casuali con stesso filtro trend
        for variant in ("A", "C"):
            trades = []
            tried = 0
            while len(trades) < 200 and tried < 5000:
                tried += 1
                i = rng.randrange(41, len(candles) - 25)
                # trend casuale ma nella stessa direzione di un segnale possibile
                d = rng.choice(["bull", "bear"])
                c1 = candles[i - 1]
                a = atr(candles, i - 1, 14)
                if a is None:
                    continue
                prev40 = [c["close"] for c in candles[i - 41 : i - 1]]
                mid = (min(prev40) + max(prev40)) / 2
                if d == "bull":
                    if not (c1["close"] <= candles[i - 11]["close"] - a and c1["close"] <= mid):
                        continue
                else:
                    if not (c1["close"] >= candles[i - 11]["close"] + a and c1["close"] >= mid):
                        continue
                res = simulate(candles, i, d, variant)
                if res["outcome"] in ("NO_ENTRY", "EXPIRED", "OPEN"):
                    continue
                trades.append(res)
            tf["baseline_random"][f"random_{variant}"] = summarize(trades)
        results["timeframes"][label] = tf
        print(label, "candele:", len(candles), "segnali:", len(signals),
              "dal", start, "al", end)
    out = os.path.join(BASE_DIR, "data", "engulfing-btc", "backtest_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print("Risultati:", out)
    return results


if __name__ == "__main__":
    run()
