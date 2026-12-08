#!/usr/bin/env python3
"""
Ipotesi D — BTC: stop fisso a 2x ATR invece che sull'estremo del pattern.
Regole CONGELATE QUI prima di guardare i risultati. Data: 2026-12-08.

Motivazione (dal report ABC, 2026-12-08): l'ipotesi C era non testabile
su 1h perche' dopo la candela di conferma lo stop sull'estremo superava
il cap di 2,0 ATR in 26 segnali su 30 (tutti saltati); il controllo C0
(engulfing + trend, senza filtri) aveva expectancy lorda +0,15R e netta
-0,26R su 276 trade: l'edge lordo veniva mangiato dai costi, e i costi
in R crescono quando lo stop e' stretto. D cambia UNA sola cosa, lo stop.

Regole D (identiche a C/C0 tranne lo stop):
- Strumento: BTCUSDT spot, kline Binance Vision, stessi CSV locali del
  backtest ABC (2025-09-01 .. 2026-11-30, candele chiuse).
- Periodi: IS 2026-09-01..2026-11-30; OOS1 2026-03-01..2026-08-31;
  OOS2 2026-01-01..2026-02-28. Warm-up da settembre 2025.
- Ingresso: all'apertura della candela successiva alla chiusura che
  completa il segnale (D: i+2, dopo conferma; D0: i+1). Niente look-ahead.
- D  = stessa entry di C: trend EMA200(1h), engulfing corpo >=0,5x ATR,
  >=1,5x corpo prec., close nel terzo favorevole, volume >=1,5x SMA20,
  ATR14 > SMA50 ATR, conferma della candela successiva.
- D0 = stessa entry di C0: trend EMA200(1h), engulfing corpo >=0,5x ATR,
  >=1,2x corpo prec., NESSUN filtro conferma/volume/volatilita'/terzo.
- STOP (unica modifica): stop = entry -/+ 2,0 x ATR14(1h) della barra
  trigger; risk = 2,0 x ATR. Nessun cap, nessuno skip per distanza stop.
  (ATR della barra trigger: informazione gia' nota all'ingresso.)
- Target: 2R fisso. Time-exit: 24 candele 1h. Invalidazione trend: close
  1h oltre EMA200 contro il trade -> uscita a mercato a quella close.
- Costi: 0,24% round-trip (fee 0,10%/lato + slippage 0,02%/lato).
  cost_R = 0,0024 x entry / risk. Lordo e netto sempre separati.
- Size: 1R = 1% capitale (100 USD su 10.000), max 1 trade aperto.
- Stop e target toccati nella stessa candela -> conta come STOP.
- Controlli: Monte Carlo random 1000 run per variante/periodo, stessi
  stop/target/time-exit/costi, direzione = trend, risk = 2,0x ATR
  (mediana reale = 2,0 per costruzione); bootstrap IC95% (2000 ricamp.).
- Criterio "eccellente" (report §4): expectancy netta >+0,20R, PF netto
  >1,3, OOS positivo, IC95% che non include zero su n>=150, max DD <15R.
- Seed: 42. Nessuna modifica alle regole dopo aver visto i risultati.
"""
import csv
import json
import os
import random
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engulfing_btc_strategies_abc as abc

SEED = 42
DATA_DIR = abc.DATA_DIR
PERIODS = abc.PERIODS


def scan_D(candles, atrs, ema200, period, use_filters=True):
    """Copia di scan_C con l'unica modifica: stop fisso 2,0x ATR."""
    start, end = period
    trades, n_signals, n_skipped = [], 0, 0
    busy_until = -1
    atr_sma50 = []
    for i in range(len(candles)):
        atr_sma50.append(abc.sma([a if a is not None else 0 for a in atrs], i, 50))
    for i in range(220, len(candles) - 10):
        t = candles[i]["time"]
        if not (start.timestamp() <= t < end.timestamp()):
            continue
        if i < busy_until:
            continue
        if ema200[i] is None:
            continue
        ratio = 1.5 if use_filters else 1.2
        d = abc.engulfing(candles, i, 0.5, ratio, atrs)
        if d is None:
            continue
        direction = "long" if d == "bull" else "short"
        if direction == "long" and not (candles[i]["close"] > ema200[i]):
            continue
        if direction == "short" and not (candles[i]["close"] < ema200[i]):
            continue
        if use_filters:
            if not abc.volume_ok(candles, i, 1.5):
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
        # UNICA MODIFICA vs C/C0: stop fisso a 2,0x ATR della barra trigger.
        risk = 2.0 * atrs[i]
        stop_px = entry_px - risk if direction == "long" else entry_px + risk
        tr = abc.simulate_trade(candles, entry_idx, direction, entry_px,
                                stop_px, risk, 24, trend_ema=ema200)
        if tr is None:
            n_skipped += 1
            continue
        tr["risk_atr"] = risk / atrs[i]
        trades.append(tr)
        busy_until = entry_idx + tr["bars"]
    return trades, n_signals, n_skipped


def run():
    candles = abc.load_csv(os.path.join(DATA_DIR, "btcusdt_1h.csv"))
    print("1h da CSV esistente:", len(candles),
          "dal", datetime.fromtimestamp(candles[0]["time"], tz=timezone.utc),
          "al", datetime.fromtimestamp(candles[-1]["time"], tz=timezone.utc))
    atrs = abc.atr_series(candles, 14)
    ema200 = abc.ema_series(candles, 200)
    results = {"frozen": "ipotesi D, regole congelate 2026-12-08, seed 42",
               "source": "Binance Vision klines BTCUSDT spot (stessi CSV di ABC)",
               "cost_rt_pct": 0.24, "risk_usd": abc.RISK_USD,
               "change_vs_C_C0": "solo lo stop: fisso a 2,0x ATR(14) della barra trigger; target 2R, time-exit 24h, costi, periodi identici",
               "periods": {k: [v[0].isoformat(), v[1].isoformat()]
                           for k, v in PERIODS.items()},
               "hypotheses": {}}
    rng = random.Random(SEED)
    for hyp, use_filters in (("D", True), ("D0", False)):
        for pname, period in PERIODS.items():
            trades, n_sig, n_skip = scan_D(candles, atrs, ema200, period,
                                           use_filters=use_filters)
            s = abc.summarize(trades, f"{hyp}_1h_{pname}")
            s["n_signals"] = n_sig
            s["n_skipped"] = n_skip
            s["timeframe"] = "1h"
            s["period"] = pname
            s["risk_atr_median"] = 2.0
            period_idx = [i for i, c in enumerate(candles)
                          if period[0].timestamp() <= c["time"] < period[1].timestamp()]
            rc = None
            if s["n_trades"] and s["n_trades"] > 0:
                rc = abc.random_control(candles, atrs, ema200, period_idx,
                                        s["n_trades"], 2.0, 24, False, rng)
            if rc is not None:
                exps = rc["exps"]
                s["random_mean_exp_net_R"] = rc["mean_exp_net_R"]
                s["random_p2_5"] = rc["p2_5"]
                s["random_p97_5"] = rc["p97_5"]
                s["random_p_ge_real"] = sum(1 for e in exps if e >= s["expectancy_R_net"]) / len(exps)
            else:
                s["random_mean_exp_net_R"] = None
                s["random_p_ge_real"] = None
            results["hypotheses"].setdefault(hyp, {})[f"1h_{pname}"] = s
            tpath = os.path.join(DATA_DIR, f"trades_{hyp}_1h_{pname}.csv")
            with open(tpath, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["entry_time", "exit_time", "direction",
                                                  "entry", "stop", "risk", "R_gross",
                                                  "cost_R", "R_net", "outcome", "bars", "reason"])
                w.writeheader()
                for t in trades:
                    w.writerow({k: t.get(k, "") for k in
                                ["entry_time", "exit_time", "direction", "entry", "stop",
                                 "risk", "R_gross", "cost_R", "R_net", "outcome", "bars", "reason"]})
            print(f"{hyp} 1h {pname}: segnali={n_sig} skipped={n_skip} "
                  f"trade={s['n_trades']} exp_net={s['expectancy_R_net']} "
                  f"PF={s['profit_factor_net']} WR={s['win_rate']} "
                  f"costo/trade={s['cost_R_per_trade']}", flush=True)
    out = os.path.join(DATA_DIR, "strategies_d_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print("Risultati:", out)
    return results


if __name__ == "__main__":
    run()
