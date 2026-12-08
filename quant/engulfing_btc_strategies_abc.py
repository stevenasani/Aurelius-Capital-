#!/usr/bin/env python3
"""
Strategie BTC A/B/C — backtest REALE, riproducibile.
Regole CONGELATE dal report
~/workspace/research_notes/btc-excellent-strategy-research-20261208-0331/report.md
§3 e §4, scritte QUI prima di guardare i risultati. Nessuna modifica
dopo l'OOS. Data congelamento: 2026-12-08. Seed: 42.

Strumento: BTCUSDT spot, kline Binance Vision (data-api.binance.vision),
stessa fonte del backtest precedente (api.binance.com 451 da questo
ambiente; Kraken OHLC non paginabile a 90+ giorni).

Periodi (candele con close < fine periodo, solo candele chiuse):
- IN-SAMPLE: 2026-09-01 .. 2026-11-30
- OOS1:       2026-03-01 .. 2026-08-31
- OOS2:       2026-01-01 .. 2026-02-28
Warm-up dati da 2025-09-01 per EMA200/EMA50/ATR/volume/profile.

Regole comuni (report §3):
- Ingresso all'APERTURA della candela successiva alla chiusura che
  completa il segnale. Niente look-ahead, niente ingressi intra-bar.
- Costi: fee 0,10% taker/lato + slippage 0,02%/lato = 0,24% round-trip
  sul nozionale. Lordo e netto sempre separati.
  cost_R = 0.0024 * entry_price / risk_distance.
- Rischio fisso 1R = 1% capitale/trade, max 1 trade aperto, niente
  pyramiding, niente trade sovrapposti (un segnale durante un trade
  aperto viene ignorato).
- Stop e target toccati nella stessa candela -> conta come STOP
  (regola conservativa, da task).
- Target primario 2R fisso per tutte. Time-exit: A 24 candele 15m (6h),
  B e C 24 candele del timeframe trigger (B/C 1h = 24h).
- Stop: oltre l'estremo del pattern/sweep + 0,1x ATR(14) TF trigger.
  Distanza minima 1,0x ATR (stop allargato a 1,0x ATR se piu' stretto);
  se distanza > limite (A/B 2,5x ATR, C 2,0x ATR) -> trade saltato.
- Se l'open di ingresso ha gia' oltrepassato lo stop -> trade saltato.

IPOTESI A — Sweep + engulfing + reclaim VWAP (trigger 15m primario)
- Livello: max/min precedenti 20 candele 1h. Sweep long: candela 15m con
  low < min1h - 0,1x ATR15 e close > min1h (mirror short), entro le
  ultime 6 candele 15m prima del trigger.
- Trigger: engulfing entro 6 candele 15m dopo lo sweep; corpo >=0,5x ATR15,
  corpo >=1,2x corpo precedente, volume >=1,2x SMA20 volume 15m (SMA sui
  20 volumi precedenti, engulfing esclusa).
- Conferma VWAP: engulfing o una delle 3 candele 15m successive chiude
  sopra VWAP di sessione UTC (long) / sotto (short), altrimenti niente.
- Sessione: chiusura engulfing 07:00-20:00 UTC.
- Ingresso: open candela 15m successiva alla chiusura che completa
  engulfing+reclaim. Stop oltre estremo sweep +0,1x ATR15, min 1,0x,
  max 2,5x ATR. Dopo uno stop, stesso livello ignorato per 4 candele 15m.
- Controllo A0: sweep+engulfing SENZA reclaim VWAP (sessione e resto
  identici), per isolare il contributo del VWAP.

IPOTESI B — Trend EMA50 4h + engulfing a Value Area/POC (trigger 1h)
- Trend 4h: long solo se close 4h > EMA50(4h); short solo se <.
- Livello: POC/VAH/VAL del profilo volume del giorno UTC precedente,
  value area 70%, step 0,05% (vedi funzione profile_prev_day).
- Zona: long solo se corpo engulfing tocca o e' entro 0,25x ATR1h da
  VAL o POC; short a/near VAH o POC.
- Trigger: engulfing corpo >=0,5x ATR1h, >=1,2x corpo prec., volume
  >=1,2x SMA20 volume 1h.
- Ingresso: open candela 1h successiva. Stop oltre estremo engulfing
  +0,1x ATR1h, min 1,0x, max 2,5x ATR. Target 2R, time-exit 24 candele 1h.
- Invalidazione trend: close 1h oltre EMA50(4h) contro il trade ->
  uscita a mercato a quella close.
- Controllo B0: stessa regola SENZA filtro POC (qualsiasi engulfing
  con trend EMA50 4h).

IPOTESI C — Engulfing + conferma + volume, trend EMA200 1h (trigger 1h)
- Trend 1h: long solo se close > EMA200(1h); short solo se <.
- Trigger: engulfing corpo >=0,5x ATR1h, >=1,5x corpo prec., close nel
  terzo superiore (long) / inferiore (short) del range della candela.
- Volume engulfing >=1,5x SMA20 volume 1h (20 precedenti).
- Volatilita': ATR14(1h) > SMA50 degli ATR14.
- Conferma: candela 1h successiva chiude sopra close engulfing (long) /
  sotto (short); una sola candela ammessa, altrimenti niente.
- Ingresso: open candela 1h successiva alla conferma. Stop oltre estremo
  engulfing +0,1x ATR1h, min 1,0x, max 2,0x ATR. Target 2R,
  time-exit 24 candele 1h.
- Invalidazione trend: close 1h oltre EMA200 contro il trade ->
  uscita a mercato a quella close.
- Controllo C0: engulfing + trend EMA200 SENZA conferma/volume/volatilita'
  /terzo (corpo >=1,2x come base A/B), resto identico.

Controlli random (per ipotesi/periodo): 1000 simulazioni Monte Carlo.
Per run: n = n trade reali; si campionano n barre senza ripetizione tra
le barre eleggibili del periodo (trend nella direzione del trade per
quell'ipotesi, e sessione 07-20 UTC per A), direzione = direzione del
trend a quella barra; entry = open barra successiva; stop = entry -/+
risk_mediana_reale (multiplo di ATR mediano dei trade reali di
quell'ipotesi/periodo, documentato in output); TP 2R, time-exit uguale,
stessi costi, stop+target stessa candela = stop. Si riporta media,
percentile 2,5/97,5 dell'expectancy netta random e % run >= expectancy
reale (p_random).

Criterio "eccellente" (§4): expectancy netta >+0,20R/trade, PF netto
>1,3, OOS positivo, IC95% che non include zero su n>=150, max DD <15R,
robustezza su altri timeframe.

VALIDAZIONE IMPLEMENTAZIONE (prima della stesura del report, regole
invariate): due bug trovati e corretti, entrambi avrebbero falsato i
risultati. (1) A: il livello 1h includeva la candela 1h in corso, il
cui min/max contiene gia' le candele trigger -> sweep impossibile,
0 segnali ovunque. Ora: ultime 20 candele 1h completamente chiuse.
(2) B: il trend 4h usava la close della candela 4h in corso (= close
finale futura, look-ahead). Ora: ultima 4h completamente chiusa, sia
per il filtro sia per l'invalidazione in-trade. Le regole §3 non sono
state modificate: "precedenti 20 candele" e "chiusura 4h" si riferiscono
per definizione a candele chiuse.
"Buono ma non eccellente": expectancy netta +0,05..+0,20R, PF 1,1..1,3,
OOS positivo ma debole. "Rigettato": expectancy netta <=0 in OOS o
IC95% che include ampiamente zero con n>=150, o controllo che fa
uguale/meglio (filtro decorativo).
"""
import csv
import json
import math
import os
import random
import time
import urllib.request
from datetime import datetime, timezone, timedelta

SEED = 42
RISK_USD = 100.0  # 1R = 1% di capitale 10.000 USD
COST_RT = 0.0024  # fee 0,10%/lato + slippage 0,02%/lato, round-trip
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "engulfing-btc-strategies")
os.makedirs(DATA_DIR, exist_ok=True)

PERIODS = {
    "IS": (datetime(2026, 9, 1, tzinfo=timezone.utc),
           datetime(2026, 12, 1, tzinfo=timezone.utc)),
    "OOS1": (datetime(2026, 3, 1, tzinfo=timezone.utc),
             datetime(2026, 9, 1, tzinfo=timezone.utc)),
    "OOS2": (datetime(2026, 1, 1, tzinfo=timezone.utc),
             datetime(2026, 3, 1, tzinfo=timezone.utc)),
}
DOWNLOAD_START = datetime(2025, 9, 1, tzinfo=timezone.utc)
DOWNLOAD_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
TF_MIN = {"15m": 15, "30m": 30, "1h": 60, "4h": 240}


def download_tf(label):
    """Kline Binance Vision BTCUSDT, paginazione per startTime."""
    start_ms = int(DOWNLOAD_START.timestamp() * 1000)
    end_ms = int(DOWNLOAD_END.timestamp() * 1000)
    interval_ms = TF_MIN[label] * 60 * 1000
    rows, since_ms = [], start_ms
    for _ in range(200):
        url = ("https://data-api.binance.vision/api/v3/klines"
               f"?symbol=BTCUSDT&interval={label}"
               f"&startTime={since_ms}&limit=1000")
        req = urllib.request.Request(url, headers={"User-Agent": "AURELIUS-research/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            chunk = json.load(r)
        if not chunk:
            break
        rows.extend(chunk)
        last_open = int(chunk[-1][0])
        if last_open + interval_ms >= end_ms:
            break
        since_ms = last_open + interval_ms
        time.sleep(0.15)
    seen = {}
    for r in rows:
        seen[int(r[0])] = r
    out = []
    for ts_ms in sorted(seen):
        r = seen[ts_ms]
        if int(r[6]) < end_ms:
            out.append({"time": ts_ms // 1000, "open": float(r[1]),
                        "high": float(r[2]), "low": float(r[3]),
                        "close": float(r[4]), "volume": float(r[5])})
    path = os.path.join(DATA_DIR, f"btcusdt_{label}.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["time", "open", "high", "low", "close", "volume"])
        w.writeheader()
        for r in out:
            w.writerow(r)
    return out, path


# ---------- indicatori (solo candele chiuse <= indice i) ----------
def atr_series(candles, n=14):
    out = [None] * len(candles)
    trs = []
    for k, c in enumerate(candles):
        if k == 0:
            tr = c["high"] - c["low"]
        else:
            pc = candles[k - 1]["close"]
            tr = max(c["high"] - c["low"], abs(c["high"] - pc), abs(c["low"] - pc))
        trs.append(tr)
        if k >= n - 1:
            out[k] = sum(trs[k - n + 1:k + 1]) / n
    return out


def ema_series(candles, n):
    out = [None] * len(candles)
    k = 2.0 / (n + 1)
    e = None
    for i, c in enumerate(candles):
        if e is None:
            if i < n - 1:
                continue
            e = sum(x["close"] for x in candles[i - n + 1:i + 1]) / n
        else:
            e = c["close"] * k + e * (1 - k)
        out[i] = e
    return out


def sma(values, i, n):
    if i < n - 1:
        return None
    v = [x for x in values[i - n + 1:i + 1] if x is not None]
    return sum(v) / len(v) if len(v) == n else None


def engulfing(candles, i, body_atr_min=0.5, body_ratio=1.2, atrs=None):
    """Ritorna 'bull'/'bear'/None. Corpo2 copre corpo1, colore opposto,
    almeno un bordo stretto. Body1 > 0."""
    if i < 1 or atrs is None or atrs[i] is None or atrs[i] == 0:
        return None
    c1, c2 = candles[i - 1], candles[i]
    b1 = abs(c1["close"] - c1["open"])
    b2 = abs(c2["close"] - c2["open"])
    if b1 <= 0 or b2 < body_atr_min * atrs[i] or b2 < body_ratio * b1:
        return None
    if c1["close"] < c1["open"] and c2["close"] > c2["open"]:
        if c2["open"] <= c1["close"] and c2["close"] >= c1["open"] and \
                (c2["open"] < c1["close"] or c2["close"] > c1["open"]):
            return "bull"
    if c1["close"] > c1["open"] and c2["close"] < c2["open"]:
        if c2["open"] >= c1["close"] and c2["close"] <= c1["open"] and \
                (c2["open"] > c1["close"] or c2["close"] < c1["open"]):
            return "bear"
    return None


def volume_ok(candles, i, mult):
    if i < 20:
        return False
    vols = [c["volume"] for c in candles[i - 20:i]]
    return candles[i]["volume"] >= mult * (sum(vols) / len(vols))


def vwap_session(candles, idx_by_time, i):
    """VWAP di sessione UTC fino a i incluso (typical*vol / vol)."""
    c = candles[i]
    day = datetime.fromtimestamp(c["time"], tz=timezone.utc).date()
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    j = idx_by_time.get(int(start.timestamp()))
    if j is None:
        return None
    num = den = 0.0
    for k in range(j, i + 1):
        cc = candles[k]
        typ = (cc["high"] + cc["low"] + cc["close"]) / 3.0
        num += typ * cc["volume"]
        den += cc["volume"]
    return num / den if den > 0 else None


def profile_prev_day(candles_1h):
    """Per ogni giorno UTC: POC/VAH/VAL del giorno precedente.
    Step 0,05% del prezzo mediano del giorno; value area 70% volume."""
    by_day = {}
    for idx, c in enumerate(candles_1h):
        d = datetime.fromtimestamp(c["time"], tz=timezone.utc).date()
        by_day.setdefault(d, []).append(idx)
    prof = {}
    days = sorted(by_day)
    for di, d in enumerate(days):
        if di == 0:
            continue
        idxs = by_day[d]
        prev = by_day[days[di - 1]]
        tot_vol = sum(candles_1h[k]["volume"] for k in prev)
        if tot_vol <= 0:
            continue
        med = sorted(candles_1h[k]["close"] for k in prev)[len(prev) // 2]
        step = med * 0.0005
        bins = {}
        for k in prev:
            c = candles_1h[k]
            lo_b = int(math.floor(c["low"] / step))
            hi_b = int(math.floor(c["high"] / step))
            span = max(1, hi_b - lo_b + 1)
            for b in range(lo_b, hi_b + 1):
                bins[b] = bins.get(b, 0.0) + c["volume"] / span
        poc_b = max(bins, key=bins.get)
        ordered = sorted(bins, key=lambda b: -bins[b])
        acc, chosen = 0.0, []
        for b in ordered:
            acc += bins[b]
            chosen.append(b)
            if acc >= 0.70 * tot_vol:
                break
        prof[d] = {"poc": (poc_b + 0.5) * step,
                   "vah": (max(chosen) + 0.5) * step,
                   "val": (min(chosen) + 0.5) * step}
    return prof


# ---------- motore di simulazione ----------
def simulate_trade(candles, entry_idx, direction, entry_px, stop_px,
                   risk, time_exit_bars, trend_ema=None, trend_dir=None):
    """Simula un trade gia' entrato a entry_idx (open gia' noto).
    trend_ema: serie EMA da confrontare alla close di ogni barra per
    invalidazione trend (None = nessuna). Ritorna dict trade o None se
    l'open di ingresso ha gia' oltrepassato lo stop (da scartare)."""
    if direction == "long":
        if entry_px <= stop_px:
            return None
    else:
        if entry_px >= stop_px:
            return None
    tp_px = entry_px + (2 * risk if direction == "long" else -2 * risk)
    last = min(entry_idx + time_exit_bars - 1, len(candles) - 1)
    for j in range(entry_idx, last + 1):
        c = candles[j]
        if direction == "long":
            hit_tp = c["high"] >= tp_px
            hit_sl = c["low"] <= stop_px
        else:
            hit_tp = c["low"] <= tp_px
            hit_sl = c["high"] >= stop_px
        if hit_tp and hit_sl:
            return finish(candles, entry_idx, j, direction, entry_px, stop_px,
                          risk, "SL", -1.0)
        if hit_tp:
            return finish(candles, entry_idx, j, direction, entry_px, stop_px,
                          risk, "TP", 2.0)
        if hit_sl:
            return finish(candles, entry_idx, j, direction, entry_px, stop_px,
                          risk, "SL", -1.0)
        # invalidazione trend alla chiusura della barra (dopo TP/SL check)
        if trend_ema is not None and trend_ema[j] is not None:
            if direction == "long" and c["close"] < trend_ema[j]:
                return finish(candles, entry_idx, j, direction, entry_px,
                              stop_px, risk, "TIME", (c["close"] - entry_px) / risk,
                              reason="trend_invalid")
            if direction == "short" and c["close"] > trend_ema[j]:
                return finish(candles, entry_idx, j, direction, entry_px,
                              stop_px, risk, "TIME", (entry_px - c["close"]) / risk,
                              reason="trend_invalid")
    # time-exit alla close dell'ultima barra
    c = candles[last]
    r = (c["close"] - entry_px) / risk if direction == "long" else \
        (entry_px - c["close"]) / risk
    return finish(candles, entry_idx, last, direction, entry_px, stop_px,
                  risk, "TIME", r, reason="time_exit")


def finish(candles, entry_idx, exit_idx, direction, entry_px, stop_px,
           risk, outcome, r_gross, reason=""):
    cost_r = COST_RT * entry_px / risk if risk > 0 else 0.0
    return {"entry_time": candles[entry_idx]["time"],
            "exit_time": candles[exit_idx]["time"],
            "direction": direction, "entry": entry_px, "stop": stop_px,
            "risk": risk, "R_gross": r_gross, "cost_R": cost_r,
            "R_net": r_gross - cost_r, "outcome": outcome,
            "bars": exit_idx - entry_idx + 1, "reason": reason}


def build_stop(entry_px, extreme_px, atr_val, direction, max_atr_mult):
    """Stop oltre l'estremo +0,1 ATR, min 1,0 ATR, max max_atr_mult.
    Ritorna (stop_px, risk) o None se oltre il massimo."""
    raw = abs(entry_px - extreme_px) + 0.1 * atr_val
    risk = max(raw, 1.0 * atr_val)
    if risk > max_atr_mult * atr_val:
        return None
    stop_px = entry_px - risk if direction == "long" else entry_px + risk
    return stop_px, risk


# ---------- metriche ----------
def bootstrap_ci(values, seed=42, n_boot=2000):
    if len(values) < 5:
        return None, None
    rng = random.Random(seed)
    n = len(values)
    means = []
    for _ in range(n_boot):
        means.append(sum(rng.choice(values) for _ in range(n)) / n)
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def summarize(trades, label):
    closed = [t for t in trades if t["outcome"] in ("TP", "SL", "TIME")]
    n = len(closed)
    if n == 0:
        return {"label": label, "n_signals": 0, "n_trades": 0, "win_rate": None,
                "expectancy_R_gross": None, "expectancy_R_net": None,
                "ci95_low": None, "ci95_high": None, "profit_factor_net": None,
                "max_dd_R": None, "pct_TP": None, "pct_SL": None,
                "pct_TIME": None, "cost_R_per_trade": None,
                "pnl_net_usd": None, "n_long": 0, "n_short": 0}
    net = [t["R_net"] for t in closed]
    gross = [t["R_gross"] for t in closed]
    gp = sum(r for r in net if r > 0)
    gl = abs(sum(r for r in net if r < 0))
    pf = gp / gl if gl > 0 else (float("inf") if gp > 0 else None)
    cum, peak, mdd = 0.0, 0.0, 0.0
    for r in net:
        cum += r
        peak = max(peak, cum)
        mdd = max(mdd, peak - cum)
    lo, hi = bootstrap_ci(net)
    by_month = {}
    for t in closed:
        m = datetime.fromtimestamp(t["entry_time"], tz=timezone.utc).strftime("%Y-%m")
        by_month.setdefault(m, []).append(t["R_net"])
    return {"label": label, "n_trades": n,
            "win_rate": sum(1 for t in closed if t["outcome"] == "TP") / n * 100,
            "expectancy_R_gross": sum(gross) / n,
            "expectancy_R_net": sum(net) / n,
            "ci95_low": lo, "ci95_high": hi,
            "profit_factor_net": pf, "max_dd_R": mdd,
            "pct_TP": sum(1 for t in closed if t["outcome"] == "TP") / n * 100,
            "pct_SL": sum(1 for t in closed if t["outcome"] == "SL") / n * 100,
            "pct_TIME": sum(1 for t in closed if t["outcome"] == "TIME") / n * 100,
            "cost_R_per_trade": sum(t["cost_R"] for t in closed) / n,
            "pnl_net_usd": sum(net) * RISK_USD,
            "n_long": sum(1 for t in closed if t["direction"] == "long"),
            "n_short": sum(1 for t in closed if t["direction"] == "short"),
            "by_month": {m: {"n": len(v), "exp_net_R": sum(v) / len(v)}
                         for m, v in sorted(by_month.items())},
            "long_exp_net_R": (sum(t["R_net"] for t in closed if t["direction"] == "long") /
                               max(1, sum(1 for t in closed if t["direction"] == "long"))),
            "short_exp_net_R": (sum(t["R_net"] for t in closed if t["direction"] == "short") /
                                max(1, sum(1 for t in closed if t["direction"] == "short"))),
            }


def random_control(candles, atrs, ema_trend, period_idx, n_real, risk_atr_mult,
                   time_exit_bars, session_only, rng):
    """1000 run Monte Carlo. Ritorna dict con media/percentili expectancy
    netta random e % run >= expectancy reale (da confrontare fuori)."""
    if n_real == 0:
        return None
    eligible = []
    for i in period_idx:
        if i + 2 >= len(candles) or atrs[i] is None:
            continue
        if ema_trend is not None:
            if ema_trend[i] is None:
                continue
            direction = "long" if candles[i]["close"] > ema_trend[i] else "short"
        else:
            direction = rng.choice(["long", "short"])
        if session_only:
            h = datetime.fromtimestamp(candles[i]["time"], tz=timezone.utc).hour
            if not (7 <= h < 20):
                continue
        eligible.append((i, direction))
    if len(eligible) < n_real:
        return None
    exps = []
    for _ in range(1000):
        picks = rng.sample(eligible, n_real)
        trades = []
        for (i, direction) in picks:
            entry_idx = i + 1
            if entry_idx >= len(candles):
                continue
            entry_px = candles[entry_idx]["open"]
            risk = risk_atr_mult * atrs[i]
            stop_px = entry_px - risk if direction == "long" else entry_px + risk
            t = simulate_trade(candles, entry_idx, direction, entry_px,
                               stop_px, risk, time_exit_bars)
            if t:
                trades.append(t)
        if trades:
            exps.append(sum(t["R_net"] for t in trades) / len(trades))
    if not exps:
        return None
    exps.sort()
    return {"n_runs": len(exps), "mean_exp_net_R": sum(exps) / len(exps),
            "p2_5": exps[int(0.025 * len(exps))],
            "p97_5": exps[int(0.975 * len(exps))],
            "exps": exps}


# ---------- scans per ipotesi ----------
import bisect


def time_index(candles, ts):
    times = [c["time"] for c in candles]
    return bisect.bisect_right(times, ts) - 1


def scan_A(candles, candles_1h, atrs, atrs_1h, period, use_vwap=True):
    """Trigger TF = candles (15m/30m/1h). Livello sempre su 1h."""
    start, end = period
    trades, n_signals, n_skipped = [], 0, 0
    busy_until = -1
    last_stop = None  # (level_value, direction, idx_15m)
    times_1h = [c["time"] for c in candles_1h]
    idx_by_time = {c["time"]: k for k, c in enumerate(candles)}
    for i in range(60, len(candles) - 10):
        t = candles[i]["time"]
        if not (start.timestamp() <= t < end.timestamp()):
            continue
        if i < busy_until:
            continue
        d = engulfing(candles, i, 0.5, 1.2, atrs)
        if d is None:
            continue
        if not volume_ok(candles, i, 1.2):
            continue
        h = datetime.fromtimestamp(t, tz=timezone.utc).hour
        if not (7 <= h < 20):
            continue
        direction = "long" if d == "bull" else "short"
        # livello 1h: ultime 20 candele 1h COMPLETAMENTE CHIUSE prima della
        # close trigger. La candela 1h in corso (open <= t < close) NON
        # conta: includerla renderebbe lo sweep impossibile perche' il suo
        # min/max contiene gia' le candele trigger (bug trovato in
        # validazione: con la vecchia definizione A dava 0 segnali ovunque).
        j1 = bisect.bisect_right(times_1h, t) - 2
        if j1 < 19:
            continue
        lvl_bars = candles_1h[j1 - 19:j1 + 1]
        level = min(c["low"] for c in lvl_bars) if direction == "long" else \
            max(c["high"] for c in lvl_bars)
        # sweep entro ultime 6 candele trigger (inclusa engulfing)
        sweep_idx, sweep_extreme = None, None
        for j in range(max(0, i - 6), i + 1):
            cj = candles[j]
            if direction == "long":
                if cj["low"] < level - 0.1 * atrs[i] and cj["close"] > level:
                    if sweep_extreme is None or cj["low"] < sweep_extreme:
                        sweep_extreme, sweep_idx = cj["low"], j
            else:
                if cj["high"] > level + 0.1 * atrs[i] and cj["close"] < level:
                    if sweep_extreme is None or cj["high"] > sweep_extreme:
                        sweep_extreme, sweep_idx = cj["high"], j
        if sweep_idx is None:
            continue
        if last_stop is not None:
            lv, dd, idx_s = last_stop
            if dd == direction and abs(lv - level) < 0.1 * atrs[i] and i - idx_s <= 4:
                continue
        # reclaim VWAP
        entry_idx = None
        if use_vwap:
            for k in range(i, min(i + 4, len(candles))):
                v = vwap_session(candles, idx_by_time, k)
                if v is None:
                    continue
                ok = candles[k]["close"] > v if direction == "long" else \
                    candles[k]["close"] < v
                if ok:
                    entry_idx = k + 1
                    break
            if entry_idx is None:
                continue
        else:
            entry_idx = i + 1
        n_signals += 1
        if entry_idx >= len(candles):
            n_skipped += 1
            continue
        entry_px = candles[entry_idx]["open"]
        bs = build_stop(entry_px, sweep_extreme, atrs[i], direction, 2.5)
        if bs is None:
            n_skipped += 1
            continue
        stop_px, risk = bs
        tr = simulate_trade(candles, entry_idx, direction, entry_px, stop_px,
                            risk, 24)
        if tr is None:
            n_skipped += 1
            continue
        tr["risk_atr"] = risk / atrs[i]
        trades.append(tr)
        busy_until = entry_idx + tr["bars"]
        if tr["outcome"] == "SL":
            last_stop = (level, direction, i)
    return trades, n_signals, n_skipped


def scan_B(candles, candles_4h, atrs, ema50_4h, prof, period, use_poc=True):
    """Trigger 1h (o 30m robustezza). ema50_4h allineato per barra trigger."""
    start, end = period
    trades, n_signals, n_skipped = [], 0, 0
    busy_until = -1
    times_4h = [c["time"] for c in candles_4h]
    for i in range(60, len(candles) - 10):
        t = candles[i]["time"]
        if not (start.timestamp() <= t < end.timestamp()):
            continue
        if i < busy_until:
            continue
        # trend 4h: ultima 4h COMPLETAMENTE CHIUSA prima di t.
        # La 4h in corso non conta: usarne la close finale sarebbe
        # look-ahead (bug trovato in validazione).
        j4 = bisect.bisect_right(times_4h, t) - 2
        if j4 < 0 or ema50_4h[j4] is None:
            continue
        close4 = candles_4h[j4]["close"]
        d = engulfing(candles, i, 0.5, 1.2, atrs)
        if d is None:
            continue
        direction = "long" if d == "bull" else "short"
        if direction == "long" and not (close4 > ema50_4h[j4]):
            continue
        if direction == "short" and not (close4 < ema50_4h[j4]):
            continue
        if not volume_ok(candles, i, 1.2):
            continue
        if use_poc:
            day = datetime.fromtimestamp(t, tz=timezone.utc).date()
            p = prof.get(day)
            if p is None:
                continue
            c1, c2 = candles[i - 1], candles[i]
            body_lo = min(c2["open"], c2["close"])
            body_hi = max(c2["open"], c2["close"])
            levels = [p["val"], p["poc"]] if direction == "long" else \
                [p["vah"], p["poc"]]
            ok = any(body_lo - 0.25 * atrs[i] <= lv <= body_hi + 0.25 * atrs[i]
                     for lv in levels)
            if not ok:
                continue
        n_signals += 1
        entry_idx = i + 1
        if entry_idx >= len(candles):
            n_skipped += 1
            continue
        entry_px = candles[entry_idx]["open"]
        extreme = min(candles[i - 1]["low"], candles[i]["low"]) if direction == "long" \
            else max(candles[i - 1]["high"], candles[i]["high"])
        bs = build_stop(entry_px, extreme, atrs[i], direction, 2.5)
        if bs is None:
            n_skipped += 1
            continue
        stop_px, risk = bs
        # EMA4h allineata per invalidazione trend: per ogni barra trigger,
        # EMA della ultima 4h completamente chiusa prima di quella barra.
        trend_arr = []
        for k in range(len(candles)):
            jj = bisect.bisect_right(times_4h, candles[k]["time"]) - 2
            trend_arr.append(ema50_4h[jj] if jj >= 0 else None)
        tr = simulate_trade(candles, entry_idx, direction, entry_px, stop_px,
                            risk, 24, trend_ema=trend_arr)
        if tr is None:
            n_skipped += 1
            continue
        tr["risk_atr"] = risk / atrs[i]
        trades.append(tr)
        busy_until = entry_idx + tr["bars"]
    return trades, n_signals, n_skipped


def scan_C(candles, atrs, ema200, period, use_filters=True):
    """Trigger 1h primario (robustezza 30m/15m)."""
    start, end = period
    trades, n_signals, n_skipped = [], 0, 0
    busy_until = -1
    atr_sma50 = []
    for i in range(len(candles)):
        atr_sma50.append(sma([a if a is not None else 0 for a in atrs], i, 50))
    for i in range(220, len(candles) - 10):
        t = candles[i]["time"]
        if not (start.timestamp() <= t < end.timestamp()):
            continue
        if i < busy_until:
            continue
        if ema200[i] is None:
            continue
        ratio = 1.5 if use_filters else 1.2
        d = engulfing(candles, i, 0.5, ratio, atrs)
        if d is None:
            continue
        direction = "long" if d == "bull" else "short"
        if direction == "long" and not (candles[i]["close"] > ema200[i]):
            continue
        if direction == "short" and not (candles[i]["close"] < ema200[i]):
            continue
        if use_filters:
            if not volume_ok(candles, i, 1.5):
                continue
            if atrs[i] is None or atr_sma50[i] is None or atrs[i] <= atr_sma50[i]:
                continue
            c2 = candles[i]
            rng = c2["high"] - c2["low"]
            if rng <= 0:
                continue
            if direction == "long" and c2["close"] < c2["low"] + (2 / 3) * rng:
                continue
            if direction == "short" and c2["close"] > c2["low"] + (1 / 3) * rng:
                continue
            # conferma: candela successiva chiude oltre close engulfing
            conf = candles[i + 1]
            if direction == "long" and not (conf["close"] > c2["close"]):
                continue
            if direction == "short" and not (conf["close"] < c2["close"]):
                continue
            entry_idx = i + 2
        else:
            entry_idx = i + 1
        n_signals += 1
        if entry_idx >= len(candles):
            n_skipped += 1
            continue
        entry_px = candles[entry_idx]["open"]
        extreme = min(candles[i - 1]["low"], candles[i]["low"]) if direction == "long" \
            else max(candles[i - 1]["high"], candles[i]["high"])
        bs = build_stop(entry_px, extreme, atrs[i], direction, 2.0)
        if bs is None:
            n_skipped += 1
            continue
        stop_px, risk = bs
        tr = simulate_trade(candles, entry_idx, direction, entry_px, stop_px,
                            risk, 24, trend_ema=ema200)
        if tr is None:
            n_skipped += 1
            continue
        tr["risk_atr"] = risk / atrs[i]
        trades.append(tr)
        busy_until = entry_idx + tr["bars"]
    return trades, n_signals, n_skipped


def load_csv(path):
    out = []
    with open(path) as f:
        for r in csv.DictReader(f):
            out.append({"time": int(r["time"]), "open": float(r["open"]),
                        "high": float(r["high"]), "low": float(r["low"]),
                        "close": float(r["close"]), "volume": float(r["volume"])})
    return out


def median(vals):
    v = sorted(vals)
    return v[len(v) // 2] if v else None


# ---------- main ----------
def run():
    data = {}
    for label in ("15m", "30m", "1h", "4h"):
        path = os.path.join(DATA_DIR, f"btcusdt_{label}.csv")
        if os.path.exists(path):
            candles = load_csv(path)
            if candles and candles[-1]["time"] >= int(DOWNLOAD_END.timestamp()) - TF_MIN[label] * 60:
                print(label, "da CSV esistente:", len(candles))
                data[label] = candles
                continue
        try:
            candles, _ = download_tf(label)
            print(label, "scaricate:", len(candles), "dal",
                  datetime.fromtimestamp(candles[0]["time"], tz=timezone.utc),
                  "al", datetime.fromtimestamp(candles[-1]["time"], tz=timezone.utc))
        except Exception as e:
            print(label, "download fallito:", e, "-> uso CSV esistente")
            candles = load_csv(path)
        data[label] = candles
    ind = {}
    for label, candles in data.items():
        ind[label] = {"atrs": atr_series(candles, 14),
                      "ema200": ema_series(candles, 200),
                      "ema50": ema_series(candles, 50)}
    prof = profile_prev_day(data["1h"])
    results = {"frozen": "report.md §3-§4, 2026-12-08, seed 42",
               "source": "Binance Vision klines BTCUSDT spot",
               "cost_rt_pct": 0.24, "risk_usd": RISK_USD,
               "periods": {k: [v[0].isoformat(), v[1].isoformat()]
                           for k, v in PERIODS.items()},
               "hypotheses": {}}
    rng = random.Random(SEED)
    jobs = []
    for pname, period in PERIODS.items():
        # C primario 1h + controllo + robustezza
        jobs.append(("C", "1h", pname, period, "C"))
        jobs.append(("C0_controllo", "1h", pname, period, "C0"))
        jobs.append(("C", "30m", pname, period, "C_rob30"))
        jobs.append(("C", "15m", pname, period, "C_rob15"))
        # A primario 15m + controllo + robustezza
        jobs.append(("A", "15m", pname, period, "A"))
        jobs.append(("A0_controllo", "15m", pname, period, "A0"))
        jobs.append(("A", "30m", pname, period, "A_rob30"))
        jobs.append(("A", "1h", pname, period, "A_rob1h"))
        # B primario 1h + controllo + robustezza
        jobs.append(("B", "1h", pname, period, "B"))
        jobs.append(("B0_controllo", "1h", pname, period, "B0"))
        jobs.append(("B", "30m", pname, period, "B_rob30"))
    for hyp, tf, pname, period, key in jobs:
        candles = data[tf]
        atrs = ind[tf]["atrs"]
        if hyp.startswith("C"):
            trades, n_sig, n_skip = scan_C(candles, atrs, ind[tf]["ema200"],
                                           period, use_filters=(hyp == "C"))
            ema_trend, session_only = ind[tf]["ema200"], False
        elif hyp.startswith("A"):
            trades, n_sig, n_skip = scan_A(candles, data["1h"], atrs,
                                           ind["1h"]["atrs"], period,
                                           use_vwap=(hyp == "A"))
            ema_trend, session_only = None, True
        else:
            # B: trend EMA50 4h allineato
            times_4h = [c["time"] for c in data["4h"]]
            ema_trend = []
            for k in range(len(candles)):
                jj = bisect.bisect_right(times_4h, candles[k]["time"]) - 2
                ema_trend.append(ind["4h"]["ema50"][jj] if jj >= 0 else None)
            trades, n_sig, n_skip = scan_B(candles, data["4h"], atrs,
                                           ind["4h"]["ema50"], prof, period,
                                           use_poc=(hyp == "B"))
            session_only = False
        s = summarize(trades, f"{hyp}_{tf}_{pname}")
        s["n_signals"] = n_sig
        s["n_skipped"] = n_skip
        s["timeframe"] = tf
        s["period"] = pname
        # random control (1000 run)
        period_idx = [i for i, c in enumerate(candles)
                      if period[0].timestamp() <= c["time"] < period[1].timestamp()]
        risk_mult = median([t["risk_atr"] for t in trades]) if trades else None
        s["risk_atr_median"] = risk_mult
        rc = None
        if risk_mult is not None and s["n_trades"] and s["n_trades"] > 0:
            rc = random_control(candles, atrs, ema_trend, period_idx,
                                s["n_trades"], risk_mult, 24, session_only, rng)
        if rc is not None:
            exps = rc["exps"]
            s["random_mean_exp_net_R"] = rc["mean_exp_net_R"]
            s["random_p2_5"] = rc["p2_5"]
            s["random_p97_5"] = rc["p97_5"]
            s["random_p_ge_real"] = sum(1 for e in exps if e >= s["expectancy_R_net"]) / len(exps)
        else:
            s["random_mean_exp_net_R"] = None
            s["random_p_ge_real"] = None
        results["hypotheses"].setdefault(hyp, {})[f"{tf}_{pname}"] = s
        # salva trade
        tpath = os.path.join(DATA_DIR, f"trades_{hyp}_{tf}_{pname}.csv")
        with open(tpath, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["entry_time", "exit_time", "direction",
                                              "entry", "stop", "risk", "R_gross",
                                              "cost_R", "R_net", "outcome", "bars", "reason"])
            w.writeheader()
            for t in trades:
                w.writerow({k: t.get(k, "") for k in
                            ["entry_time", "exit_time", "direction", "entry", "stop",
                             "risk", "R_gross", "cost_R", "R_net", "outcome", "bars", "reason"]})
        print(f"{hyp} {tf} {pname}: segnali={n_sig} trade={s['n_trades']} "
              f"exp_net={s['expectancy_R_net']} PF={s['profit_factor_net']} "
              f"WR={s['win_rate']}")
    out = os.path.join(DATA_DIR, "strategies_abc_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print("Risultati:", out)
    return results


if __name__ == "__main__":
    run()
