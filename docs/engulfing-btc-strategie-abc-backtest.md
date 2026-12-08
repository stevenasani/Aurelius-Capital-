# Strategie BTC A / B / C — backtest reale con regole congelate

**Data congelamento regole:** 2026-12-08. **Esecuzione:** 2026-12-08.
**Fonte:** report `~/workspace/research_notes/btc-excellent-strategy-research-20261208-0331/report.md` §3 e §4.
Questo è un report di ricerca educativa, non consulenza finanziaria. Nessun guadagno è promesso.

## Verdetto in breve

**Nessuna delle tre ipotesi supera il criterio "eccellente" (§4: expectancy netta >+0,20R, profit factor netto >1,3, OOS positivo, IC95% che non include zero su n≥150, max DD <15R).**

- **A — Sweep + engulfing + reclaim VWAP: NON TESTABILE.** 15 segnali in 11 mesi, **1 solo trade** in totale. La quasi totalità dei candidati fallisce il reclaim VWAP entro 3 candele, e quelli che lo passano hanno stop oltre il cap di 2,5 ATR (rischio 2,7–5,2 ATR). Come congelata, la strategia è quasi mai negoziabile.
- **C — Engulfing + conferma + volume + trend EMA200: NON TESTABILE su 1h.** In-sample 1h: 4 segnali, **0 trade** (tutti con stop oltre il cap di 2,0 ATR dopo la candela di conferma). OOS1 1h: 4 trade, +0,55R netti — campione troppo piccolo per dire qualsiasi cosa (IC95% non calcolabile, p_random 0,114). Su 15m è invece **rigettata**: OOS1 −0,97R/trade, IC95% (−1,36; −0,52), win rate 0% su 8 trade.
- **B — Trend EMA50 4h + engulfing a VA/POC: RIGETTATA.** 1h: in-sample −0,14R (6 trade), OOS1 −0,25R (20 trade), OOS2 −0,21R (3 trade). Totale 29 trade: −0,22R/trade, PF netto 0,70. Il controllo senza POC fa **meglio** (totale −0,13R, 119 trade): il POC non aggiunge nulla, è decorativo.
- **Controllo C0 (engulfing + trend, senza conferma/volume): rigettato con forza.** 276 trade totali 1h: −0,26R/trade, PF 0,68, max DD 82,7R. In-sample e OOS1 hanno IC95% interamente negativi. L'engulfing con trend, da solo, perde netto in modo statisticamente distinguibile da zero.

## 1. Metodologia (regole congelate, report §3)

- **Strumento:** BTCUSDT spot, kline Binance Vision (`data-api.binance.vision`), stessa fonte del backtest precedente. Kraken OHLC non è paginabile oltre le ultime 720 candele; `api.binance.com` risponde 451 da questo ambiente. Dati scaricati 2025-09-01 → 2026-11-30: 15m 43.776 candele, 30m 21.888, 1h 10.944, 4h 2.736.
- **Periodi:** in-sample 2026-09-01 → 2026-11-30; OOS1 2026-03-01 → 2026-08-31; OOS2 2026-01-01 → 2026-02-28. Warm-up da settembre 2025 per EMA/ATR/profilo.
- **Ingresso:** all'apertura della candela successiva alla chiusura che completa il segnale. Niente look-ahead, niente ingressi intra-bar.
- **Costi:** fee 0,10% taker/lato + slippage 0,02%/lato = **0,24% round-trip** sul nozionale. Lordo e netto sempre separati. Costo in R = 0,0024 × prezzo entry / distanza stop.
- **Size:** rischio fisso 1R = 1% del capitale (100 USD su 10.000 USD), max 1 trade aperto, nessun pyramiding, segnali durante un trade aperto ignorati.
- **Stop e target nella stessa candela = stop** (regola conservativa).
- **Target primario 2R fisso** per tutte. Time-exit: A 24 candele 15m (6h); B e C 24 candele del timeframe trigger (1h = 24h).
- **Stop:** oltre l'estremo del pattern/sweep + 0,1× ATR(14); distanza minima 1,0× ATR (stop allargato); se oltre il cap (A/B 2,5× ATR, C 2,0× ATR) il trade è saltato e conteggiato come "skipped", non come perdita.
- **Controlli obbligatori:** (1) Monte Carlo random, 1.000 run per ipotesi/periodo, stessi stop/target/time-exit/costi, direzione = direzione del trend a quella barra (sessione 07–20 UTC per A), stop = multiplo mediano ATR reale; si riporta media random e % di run con expectancy ≥ reale (`p_random`). (2) Controllo senza filtro distintivo: A0 senza reclaim VWAP, B0 senza POC, C0 engulfing+trend senza conferma/volume/volatilità/terzo.
- **IC95%:** bootstrap (2.000 ricampionamenti) sull'expectancy netta; non calcolato con n<5.

### 1.1 Due correzioni di implementazione (regole invariate)

Durante la validazione, prima della stesura di questo report, sono stati trovati e corretti due bug che avrebbero falsato i risultati. Le regole §3 non sono state modificate: "precedenti 20 candele" e "chiusura 4h" si riferiscono per definizione a candele chiuse.

1. **A — livello 1h:** la prima versione includeva la candela 1h in corso nel calcolo del min/max 20h. Il suo min/max contiene già le candele trigger, quindi uno sweep era impossibile: A dava 0 segnali ovunque. Ora il livello usa le ultime 20 candele 1h **completamente chiuse**.
2. **B — trend 4h:** la prima versione usava la close della candela 4h in corso, cioè la close finale futura = **look-ahead**. Ora si usa l'ultima 4h completamente chiusa, sia per il filtro sia per l'invalidazione in-trade. I numeri B della prima run sono stati scartati.

### 1.2 Regole per ipotesi (sintesi; il testo integrale è nel report §3)

- **A:** livello = min/max precedenti 20 candele 1h (chiuse). Sweep 15m: low < livello − 0,1× ATR15 e close > livello (mirror short), entro 6 candele 15m prima del trigger. Engulfing: corpo ≥0,5× ATR15, ≥1,2× corpo precedente, volume ≥1,2× SMA20. Reclaim VWAP di sessione UTC entro 3 candele. Sessione 07:00–20:00 UTC. Stop oltre estremo sweep +0,1× ATR, min 1,0×, max 2,5× ATR. Dopo uno stop, stesso livello ignorato 4 candele 15m.
- **B:** trend 4h: long solo sopra EMA50(4h), short solo sotto. Livello: POC/VAH/VAL del profilo volume del giorno UTC precedente (value area 70%, step 0,05%). Long a/near VAL o POC, short a/near VAH o POC (corpo entro 0,25× ATR1h). Engulfing 1h: corpo ≥0,5× ATR, ≥1,2× precedente, volume ≥1,2× SMA20. Stop oltre estremo +0,1× ATR, min 1,0×, max 2,5× ATR. Invalidazione: close 1h oltre EMA50(4h) contro il trade = uscita a mercato.
- **C:** trend 1h: long sopra EMA200(1h), short sotto. Engulfing 1h: corpo ≥0,5× ATR, ≥1,5× precedente, close nel terzo superiore/inferiore del range. Volume ≥1,5× SMA20. ATR14 sopra SMA50 degli ATR. Conferma: candela successiva chiude oltre la close dell'engulfing (una sola candela ammessa). Stop oltre estremo +0,1× ATR, min 1,0×, max 2,0× ATR. Invalidazione: close 1h oltre EMA200 contro il trade = uscita a mercato.

## 2. Risultati — ipotesi primarie

Expectancy in R per trade (1R = 1% capitale). PF = profit factor netto. DD = max drawdown in R (curva cumulata netta).

### 2.1 Ipotesi C — 1h (primaria)

| Periodo | Segnali | Skipped | Trade | L/S | Win rate | Exp. lorda | Exp. netta | IC95% netta | PF netto | Max DD | TP/SL/TIME % | Costo/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS set–nov 2026 | 4 | 4 | 0 | – | N/D | N/D | N/D | N/D | N/D | N/D | – | N/D |
| OOS1 mar–ago 2026 | 21 | 17 | 4 | 1/3 | 25,0% | +0,77R | +0,55R | N/D (n<5) | 4,08 | 0,71R | 25/0/75 | 0,22R |
| OOS2 gen–feb 2026 | 5 | 5 | 0 | – | N/D | N/D | N/D | N/D | N/D | N/D | – | N/D |
| **Totale** | **30** | **26** | **4** | 1/3 | 25,0% | +0,76R | +0,55R | N/D | 4,08 | 0,71R | 25/0/75 | 0,22R |

Random control OOS1: media random −0,22R, p_random = 0,114 (l'11,4% delle run random fa ≥ reale). **Non testabile**: 4 trade in 11 mesi non distinguono nulla. I 4 segnali in-sample sono stati tutti saltati perché, dopo la candela di conferma, la distanza entry–stop superava il cap di 2,0 ATR (2,3–3,5 ATR). È un difetto strutturale delle regole congelate: la conferma allontana l'ingresso dallo stop.

Robustezza C: 30m IS 0 trade (6 segnali, 6 skipped), OOS1 3 trade −0,29R; **15m OOS1 8 trade −0,97R, IC95% (−1,36; −0,52), win rate 0%, PF 0,04**; 15m OOS2 5 trade −0,86R. Su 15m l'ipotesi è rigettata, non solo non testabile.

### 2.2 Ipotesi A — 15m (primaria)

| Periodo | Segnali | Skipped | Trade | L/S | Win rate | Exp. lorda | Exp. netta | IC95% netta | PF netto | Max DD | TP/SL/TIME % | Costo/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS set–nov 2026 | 1 | 1 | 0 | – | N/D | N/D | N/D | N/D | N/D | N/D | – | N/D |
| OOS1 mar–ago 2026 | 10 | 10 | 0 | – | N/D | N/D | N/D | N/D | N/D | N/D | – | N/D |
| OOS2 gen–feb 2026 | 4 | 3 | 1 | 1/0 | 0% | −1,00R | −1,43R | N/D | 0,00 | 1,43R | 0/100/0 | 0,43R |
| **Totale** | **15** | **14** | **1** | 1/0 | 0% | −1,00R | −1,43R | N/D | 0,00 | 1,43R | 0/100/0 | 0,43R |

Diagnosi (conteggio separato sui candidati sweep+engulfing, prima del filtro trade aperti): in OOS1, 24 candidati non hanno mai fatto reclaim VWAP entro 3 candele; i 10 che lo hanno fatto avevano tutti stop oltre il cap di 2,5 ATR (rischio 2,7–5,2 ATR, mediana ~4 ATR). In IS: 11 candidati senza reclaim, 1 con stop troppo largo. **Come congelata, A è quasi mai negoziabile**: il reclaim VWAP arriva tardi e lo stop allo sweep è troppo lontano dall'ingresso.

Robustezza A: 30m IS 3 trade −0,06R; 30m OOS1 1 trade −1,32R; 1h OOS1 2 trade +0,23R. Tutti campioni ≤3 trade: nessuna conclusione possibile.

### 2.3 Ipotesi B — 1h (primaria)

| Periodo | Segnali | Skipped | Trade | L/S | Win rate | Exp. lorda | Exp. netta | IC95% netta | PF netto | Max DD | TP/SL/TIME % | Costo/trade | p_random |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS set–nov 2026 | 6 | 0 | 6 | 2/4 | 33,3% | +0,26R | −0,14R | (−1,01; +0,81) | 0,78 | 2,54R | 33/50/17 | 0,40R | 0,460 |
| OOS1 mar–ago 2026 | 20 | 0 | 20 | 9/11 | 30,0% | +0,12R | −0,25R | (−0,82; +0,39) | 0,68 | 8,82R | 30/50/20 | 0,37R | 0,562 |
| OOS2 gen–feb 2026 | 5 | 2 | 3 | 0/3 | 33,3% | 0,00R | −0,21R | N/D | 0,74 | 1,26R | 33/67/0 | 0,21R | 0,544 |
| **Totale** | **31** | **2** | **29** | 11/18 | 31,0% | +0,14R | **−0,22R** | – | **0,70** | 10,08R | 31/52/17 | 0,37R | – |

Long/short (totale, da trade CSV): long −0,40R/trade (11 trade), short −0,11R/trade (18 trade) — entrambe negative, dettaglio per periodo in JSON. Per mese (1h, expectancy netta): IS set −0,47R (3), ott +0,36R (1), nov +0,10R (2); OOS1 da −1,31R (lug, 3 trade) a +0,58R (mag, 3 trade) — nessun mese con n≥5 positivo in modo stabile.

Robustezza B 30m: IS 12 trade −0,29R; OOS1 33 trade −0,33R; OOS2 2 trade −1,44R. Totale 47 trade −0,37R, PF 0,58. Coerente con 1h: negativa ovunque.

## 3. Controlli senza filtro distintivo

| Controllo | Periodo | Trade | Exp. netta | IC95% | PF netto | Win rate | vs ipotesi |
|---|---|---|---|---|---|---|---|
| C0 engulfing+trend 1h | IS | 76 | **−0,38R** | (−0,67; −0,05) | 0,56 | 28,9% | C: 0 trade (non confrontabile) |
| C0 engulfing+trend 1h | OOS1 | 152 | **−0,30R** | (−0,52; −0,09) | 0,64 | 32,2% | C: +0,55R su 4 trade |
| C0 engulfing+trend 1h | OOS2 | 48 | +0,04R | (−0,37; +0,45) | 1,05 | 43,8% | C: 0 trade |
| C0 engulfing+trend 1h | **Totale** | **276** | **−0,26R** | – | **0,68** | 33,3% | max DD 82,7R |
| A0 sweep senza VWAP 15m | IS | 9 | −0,46R | (−1,17; +0,39) | 0,39 | 11,1% | A: 0 trade |
| A0 sweep senza VWAP 15m | OOS1 | 28 | −0,03R | (−0,53; +0,47) | 0,95 | 32,1% | A: 0 trade |
| A0 sweep senza VWAP 15m | OOS2 | 9 | −0,56R | (−1,23; +0,18) | 0,35 | 0% | A: 1 trade −1,43R |
| A0 sweep senza VWAP 15m | **Totale** | **46** | **−0,22R** | – | **0,69** | 21,7% | max DD 14,4R |
| B0 senza POC 1h | IS | 29 | −0,21R | (−0,68; +0,32) | 0,72 | 27,6% | B: −0,14R (6 trade) |
| B0 senza POC 1h | OOS1 | 70 | −0,23R | (−0,54; +0,08) | 0,70 | 30,0% | B: −0,25R (20 trade) |
| B0 senza POC 1h | OOS2 | 20 | +0,35R | (−0,24; +0,94) | 1,76 | 40,0% | B: −0,21R (3 trade) |
| B0 senza POC 1h | **Totale** | **119** | **−0,13R** | – | **0,82** | 31,1% | max DD 30,4R |

Lettura dei controlli:

- **C0** è il risultato più solido del test: con 276 trade, l'engulfing con trend EMA200 ma senza conferma/volume è negativo netto in IS e OOS1 con IC95% interamente sotto zero. I filtri di C non possono essere valutati perché C quasi non trada; ma la base da cui C parte è negativa, e i 4 trade C in OOS1 non bastano a ribaltarla.
- **A0** (sweep+engulfing senza VWAP) è negativo in tutti i periodi (totale −0,22R). Il reclaim VWAP non può essere valutato: A non trada quasi mai, e A0 mostra che toglierlo non crea edge.
- **B0** fa meglio di B in totale (−0,13R vs −0,22R) e in OOS1 (−0,23R vs −0,25R). Il filtro POC **non aggiunge nulla**: se il totale fosse positivo, l'ipotesi sarebbe comunque rigettata per filtro decorativo (§4). L'unico periodo positivo di B0 (OOS2, +0,35R, 20 trade) ha IC95% che include zero e p_random 0,061.

## 4. Controlli random (1.000 run Monte Carlo)

Media expectancy netta random per ipotesi/periodo (stessi stop/target/time-exit/costi, direzione = trend):

- **B 1h:** IS media random −0,18R (p_random 0,460); OOS1 −0,21R (0,562); OOS2 −0,09R (0,544). B è indistinguibile dal random.
- **B0 1h:** IS −0,20R (0,506); OOS1 −0,23R (0,492); OOS2 −0,09R (0,061).
- **C0 1h:** IS −0,28R (0,740); OOS1 −0,33R (0,417); OOS2 −0,20R (0,121). C0 è peggio o uguale al random.
- **A0 15m:** IS −0,80R (0,229); OOS1 −0,58R (0,018 — A0 batte il random in OOS1, ma resta a −0,03R netti: battere un random molto negativo non è un edge); OOS2 −0,45R (0,595).
- **C 15m OOS1:** media random −0,66R, p_random 0,735 — C 15m è peggio del random.

Nota: le medie random sono negative ovunque (−0,1R … −0,8R) perché con stop ~1 ATR i costi (0,24% round-trip) valgono 0,2–0,6R per trade. Qualsiasi strategia deve prima battere i costi, poi il caso.

## 5. Perché i costi dominano (la matematica, non un'opinione)

Costo medio per trade misurato: C 1h 0,22R; B 1h 0,37R; A 15m 0,43R; C 15m 0,41–0,56R; C0 1h 0,39–0,43R. Con BTC a 60.000–120.000 USD, 0,24% round-trip sono 144–288 USD di costi per trade, mentre lo stop è ~1 ATR (1h: ~500–1.000 USD; 15m: ~200–400 USD). Il costo è quindi 0,2–0,6R **prima** di qualsiasi movimento di prezzo. Esempio: C0 totale ha expectancy **lorda +0,15R** e netta **−0,26R** — l'edge lordo, se c'è, è interamente mangiato dai costi. Questo è coerente con il backtest precedente (engulfing solo, TP 2R 1h +0,14R netti su 85 trade con costi 0,10% round-trip: con i costi pieni 0,24% di questo test, quel +0,14R diventerebbe negativo).

## 6. Verdetto finale per ipotesi

| Ipotesi | Verdetto | Motivo |
|---|---|---|
| **A** | **Non testabile** (come congelata) | 1 trade in 11 mesi. VWAP reclaim quasi mai entro 3 candele; quando arriva, stop >2,5 ATR. Il controllo A0 è negativo ovunque. |
| **B** | **Rigettata** | Expectancy netta negativa in IS (−0,14R) e OOS1 (−0,25R), PF 0,70 su 29 trade, indistinguibile dal random. Il controllo senza POC fa meglio: il filtro è decorativo. |
| **C** | **Non testabile su 1h/30m; rigettata su 15m** | 1h: 0 trade in-sample, 4 trade in OOS1. La conferma allontana l'ingresso e fa superare il cap stop di 2,0 ATR. 15m OOS1: −0,97R, IC95% negativo, WR 0%. |
| **Nessuna** | **Non "eccellente", non "buona"** | Nessuna ipotesi ha expectancy netta >+0,05R in OOS con campione adeguato. |

**Prossime direzioni (dal report §5, da congelare e testare una alla volta, non da adottare):** (i) stessa C ma con uscita trailing/runner invece di 2R fisso; (ii) C con stop fisso 2× ATR invece di stop sull'estremo; (iii) filtro di esclusione per news macro (CPI/FOMC/NFP) invece di filtri di ingresso aggiuntivi. Ognuna va testata con lo stesso protocollo, una alla volta.

## 7. Limiti

- **Campione:** A e C hanno n troppo piccolo per qualsiasi conclusione; B ha n=29 totali, IC95% larghi (±0,6–0,9R). Il protocollo §4 richiede n≥150 per ±0,2R: nessuna ipotesi ci arriva.
- **Regime:** i tre periodi coprono gen–nov 2026 (rialzo gen–ago, downtrend volatile set–nov). Un solo anno, un solo strumento.
- **Costi ipotizzati:** fee 0,10%/lato + slippage 0,02%/lato sono ipotesi esplicite, non misurati su un conto reale. Con fee reali più alte i risultati peggiorano; con fee maker più basse migliorano — ma l'ordine di grandezza (0,2–0,6R/trade) resta.
- **Sequenza intra-candela:** OHLC non dice l'ordine di stop/target nella stessa candela; per regola congelata conta come stop (conservativo). I trade "TIME" escono alla close dell'ultima barra.
- **Trade sovrapposti esclusi:** max 1 trade aperto; i segnali durante un trade sono ignorati e non contano come segnali persi.
- **Non eseguiti:** robustezza su ETHUSDT e analisi di sensibilità ±25% dei parametri (§4.2 punti 5–6) — non eseguite in questo test, per non introdurre gradi di libertà dopo i risultati. Restano da fare solo come test pre-dichiarati su una futura ipotesi.
- **Profilo volume B:** approssimazione con step 0,05% e distribuzione uniforme del volume dentro la candela 1h; POC/VAH/VAL sono stime, non il profilo tick reale.
- **VWAP A:** VWAP di sessione UTC su typical price × volume del timeframe trigger.

## 8. File

- Script riproducibile: `~/workspace/aurelius-capital/quant/engulfing_btc_strategies_abc.py` (regole in testa, seed 42, niente risultati hardcoded)
- Dati grezzi: `~/workspace/aurelius-capital/data/engulfing-btc-strategies/btcusdt_15m.csv`, `btcusdt_30m.csv`, `btcusdt_1h.csv`, `btcusdt_4h.csv` (2025-09-01 → 2026-11-30, timestamp UTC)
- Risultati aggregati: `~/workspace/aurelius-capital/data/engulfing-btc-strategies/strategies_abc_results.json`
- Trade per ipotesi/periodo: `~/workspace/aurelius-capital/data/engulfing-btc-strategies/trades_<ipotesi>_<tf>_<periodo>.csv`
- Questo report: `~/workspace/aurelius-capital/docs/engulfing-btc-strategie-abc-backtest.md`
