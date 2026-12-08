# Ipotesi D — BTC: stop fisso a 2x ATR — backtest reale con regole congelate

**Data congelamento regole:** 2026-12-08 (scritte nello script prima di guardare i risultati).
**Esecuzione:** 2026-12-08.
**Script:** `~/workspace/aurelius-capital/quant/engulfing_btc_hypothesis_d.py`
**Risultati grezzi:** `~/workspace/aurelius-capital/data/engulfing-btc-strategies/strategies_d_results.json`
**Trade:** `trades_D_1h_{IS,OOS1,OOS2}.csv`, `trades_D0_1h_{IS,OOS1,OOS2}.csv`
Questo è un report di ricerca educativa, non consulenza finanziaria. Nessun guadagno è promesso.

## Verdetto in breve

**Ipotesi D rigettata. Lo stop fisso a 2x ATR risolve il problema degli skip di C, ma non crea un edge.**

- **D (entry C + stop fisso 2x ATR): RIGETTATA.** 28 trade totali, expectancy netta ponderata **−0,21R**. In-sample: 4 trade, 4 persi, −1,05R. OOS1: −0,00R (PF 1,00). OOS2: −0,33R. Il controllo random la batte nel 91% delle run in-sample (p_random 0,913).
- **D0 (entry C0 + stop fisso 2x ATR): RIGETTATA.** 272 trade totali, expectancy netta ponderata **−0,12R** (IS −0,28R, OOS1 −0,11R, OOS2 +0,07R). Migliora la base C0 (−0,26R) di +0,14R/trade, ma resta negativa ovunque tranne OOS2, dove l'IC95% (−0,28; +0,43) include zero e p_random è 0,221. Max drawdown 28,0R (IS) e 30,4R (OOS1): oltre il limite di 15R del criterio "eccellente".
- **Nessuna variante supera il criterio "eccellente"** (§4 report strategie: expectancy netta >+0,20R, PF netto >1,3, OOS positivo, IC95% che non include zero su n≥150, max DD <15R).

## 1. Metodologia (regole congelate, unica modifica vs C/C0)

- **Strumento:** BTCUSDT spot, kline Binance Vision, stessi CSV locali del backtest ABC (2025-09-01 → 2026-11-30, candele chiuse).
- **Periodi:** in-sample 2026-09-01 → 2026-11-30; OOS1 2026-03-01 → 2026-08-31; OOS2 2026-01-01 → 2026-02-28.
- **Ingresso:** all'apertura della candela successiva alla chiusura che completa il segnale (D: i+2 dopo conferma; D0: i+1). Niente look-ahead.
- **D:** stessa entry di C (trend EMA200 1h, engulfing corpo ≥0,5x ATR, ≥1,5x corpo prec., close nel terzo favorevole, volume ≥1,5x SMA20, ATR14 > SMA50 ATR, conferma della candela successiva).
- **D0:** stessa entry di C0 (trend EMA200 1h, engulfing corpo ≥0,5x ATR, ≥1,2x corpo prec., nessun filtro conferma/volume/volatilità/terzo).
- **STOP — unica modifica:** stop = entry ∓ 2,0 x ATR14(1h) della barra trigger; risk = 2,0 x ATR. Nessun cap, nessuno skip per distanza stop. L'ATR della barra trigger è noto all'ingresso.
- **Target:** 2R fisso. **Time-exit:** 24 candele 1h. **Invalidazione trend:** close 1h oltre EMA200 contro il trade → uscita a mercato.
- **Costi:** 0,24% round-trip. **Size:** 1R = 1% capitale, max 1 trade aperto. **Stop e target nella stessa candela = stop** (regola conservativa).
- **Controlli:** Monte Carlo random 1000 run per variante/periodo (direzione = trend, risk 2,0x ATR, stessi target/time-exit/costi); bootstrap IC95% (2000 ricampionamenti, seed 42).

## 2. Risultati

Expectancy in R per trade (1R = 1% capitale). PF = profit factor netto. DD = max drawdown in R.

### 2.1 Ipotesi D — entry C, stop fisso 2x ATR, 1h

| Periodo | Segnali | Skipped | Trade | Win rate | Exp. lorda | Exp. netta | IC95% netta | PF netto | Max DD | Costo/trade | p_random |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IS set–nov 2026 | 4 | 0 | 4 | 0% | −0,86R | **−1,05R** | N/D (n<5) | 0,00 | 4,19R | 0,19R | 0,913 |
| OOS1 mar–ago 2026 | 19 | 0 | 19 | 26,3% | +0,20R | **−0,00R** | (−0,56; +0,58) | 1,00 | 6,09R | 0,20R | 0,214 |
| OOS2 gen–feb 2026 | 5 | 0 | 5 | 20,0% | −0,13R | **−0,33R** | (−1,00; +0,65) | 0,50 | 2,73R | 0,20R | 0,663 |
| **Totale** | **28** | **0** | **28** | – | – | **−0,21R** | – | – | – | **~0,20R** | – |

Long/short: IS long −0,94R / short −1,16R; OOS1 long +0,07R / short −0,10R; OOS2 long +0,56R / short −0,91R. Nessuna direzione con edge stabile.

### 2.2 Ipotesi D0 — entry C0, stop fisso 2x ATR, 1h

| Periodo | Segnali | Skipped | Trade | Win rate | Exp. lorda | Exp. netta | IC95% netta | PF netto | Max DD | Costo/trade | p_random |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IS set–nov 2026 | 74 | 0 | 74 | 21,6% | −0,00R | **−0,28R** | (−0,55; −0,00) | 0,59 | 27,95R | 0,28R | 0,799 |
| OOS1 mar–ago 2026 | 148 | 0 | 148 | 23,6% | +0,16R | **−0,11R** | (−0,31; +0,09) | 0,82 | 30,44R | 0,27R | 0,141 |
| OOS2 gen–feb 2026 | 50 | 0 | 50 | 32,0% | +0,33R | **+0,07R** | (−0,28; +0,43) | 1,12 | 9,48R | 0,26R | 0,221 |
| **Totale** | **272** | **0** | **272** | – | – | **−0,12R** | – | – | – | **~0,27R** | – |

Long/short: IS long −0,59R / short −0,12R; OOS1 long −0,08R / short −0,14R; OOS2 long −0,26R / short +0,25R. Entrambe le direzioni negative o indistinguibili da zero in IS e OOS1.

## 3. Confronto con C e C0 (stessi dati, stessi periodi)

| Variante | Trade 1h | Skipped | Exp. netta totale | Costo/trade | Max DD |
|---|---|---|---|---|---|
| C (stop su estremo, cap 2,0 ATR) | 4 | 26 su 30 segnali | +0,55R (n=4, non interpretabile) | 0,22R | 0,71R |
| **D (entry C, stop fisso 2x ATR)** | **28** | **0** | **−0,21R** | **0,19–0,20R** | **2,7–6,1R** |
| C0 (stop su estremo, cap 2,0 ATR) | 276 | 59 | −0,26R | 0,39–0,43R | 9,5–58,6R |
| **D0 (entry C0, stop fisso 2x ATR)** | **272** | **0** | **−0,12R** | **0,26–0,28R** | **9,5–30,4R** |

Cosa ha fatto lo stop fisso:
- **Ha eliminato gli skip** (C: 26/30 segnali saltati → D: 0; C0: 59 skip → D0: 0) e **ha ridotto il costo per trade** (C0: 0,39–0,43R → D0: 0,26–0,28R), perché uno stop più largo diluisce le fee in R.
- **Ha migliorato la base di +0,14R/trade** (C0 −0,26R → D0 −0,12R) e ridotto il max drawdown OOS1 (58,6R → 30,4R).
- **Non ha creato un edge:** il target 2R diventa 4x ATR di distanza, quindi il win rate crolla (C0: 29–44% → D0: 22–32%) e l'expectancy lorda resta vicina a zero (D0: −0,00R / +0,16R / +0,33R). Il guadagno sui costi non basta.

## 4. Lettura onesta

Lo stop era un problema reale di C (la conferma allontanava l'ingresso dallo stop), ma non era il problema principale: anche con lo stop "aggiustato", l'engulfing in trend non produce un vantaggio lordo sufficiente a coprire i costi. D0 è la variante migliore testata finora sulla base engulfing+trend, e resta negativa.

La direzione successiva indicata nel report ABC e non ancora testata è l'altra metà della proposta: **cambiare l'uscita — trailing stop / runner invece del target fisso 2R** — con le stesse regole di falsificazione. In alternativa, la conclusione onesta è chiudere questa linea di ricerca (engulfing BTC intraday) e spostare lo sforzo su un'altra famiglia di ipotesi.
