# Engulfing su BTCUSD — Backtest reale 15m / 30m / 1h

Data lettura: 2026-12-08, ore 03:24 UTC circa.
Periodo: ultimi 90 giorni di candele chiuse, fino all'ultima candela chiusa
prima di 2026-12-08 03:30 UTC.
Asset: solo BTC. Niente XAUUSD in questo test.

## 1. Fonti e dati

- Fonte usata: **Binance Vision API pubblica klines, BTCUSDT spot** —
  `https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT`
- Perché non Kraken: Kraken OHLC pubblica restituisce solo le ultime 720
  candele e non permette paginazione all'indietro per 90 giorni (verificato:
  `since=2026-09-09` restituisce comunque 2026-11-30 → 2026-12-08).
  `api.binance.com` risponde HTTP 451 (Unavailable For Legal Reasons) da
  questo ambiente. Binance Vision è l'archivio pubblico ufficiale Binance
  con gli stessi dati klines.
- Venue: BTCUSDT spot Binance, non BTCUSD Kraken e non CFD. I risultati
  sono specifici di questa venue.

| Timeframe | Candele chiuse | Inizio (UTC) | Fine (UTC) | File |
|---|---|---|---|---|
| 15m | 8.640 | 2026-09-09 03:30 | 2026-12-08 03:15 | `data/engulfing-btc/btcusd_15m.csv` |
| 30m | 4.320 | 2026-09-09 03:30 | 2026-12-08 03:00 | `data/engulfing-btc/btcusd_30m.csv` |
| 1h | 2.159 | 2026-09-09 04:00 | 2026-12-08 02:00 | `data/engulfing-btc/btcusd_1h.csv` |

Nota: l'1h parte alle 04:00 perché le candele orarie si allineano all'ora
piena; la prima candela completa dopo il cutoff di inizio (03:30) è quella
delle 04:00. Totale 2.159 candele invece di 2.160.

## 2. Regole congelate

Scritte prima di vedere i risultati, identiche per i 3 timeframe.
Script: `quant/engulfing_btc_backtest.py` (seed 42).

- **Pattern:** TA-Lib `CDLENGULFING` — corpo della candela 2 copre il corpo
  della candela 1, colore opposto, almeno un bordo stretto.
- **Trend Nison:** close della candela 1 almeno 1 ATR(14) sotto/sopra la
  close di 10 candele prima, e nella metà inferiore/superiore del range
  dei 40 close precedenti.
- **Entry conservativa:** long al break del massimo del pattern
  (max dei due high), short al break del minimo (min dei due low).
  Solo sulle 20 candele successive alla chiusura del pattern.
  Se lo stop viene toccato prima dell'entry → **NO_ENTRY** (non un trade
  perso). Se entry e stop sono nella stessa candela → NO_ENTRY, sequenza
  intra-candela non determinabile da OHLC.
- **Stop:** sotto il minimo del pattern (long), sopra il massimo (short).
- **Varianti uscita, testate tutte e tre separatamente:**
  - **A) TP50/TP100 punti:** 50% a +50 punti, stop a breakeven, resto a
    +100 punti. Stop prima di TP50 = perdita piena (-1R).
  - **B) TP 1R:** tutto a 1x rischio.
  - **C) TP 2R:** tutto a 2x rischio.
- **Costi:** ipotesi esplicita **0,10% round-trip sul nozionale**.
  Sizing a rischio fisso: 1R = 100 USD.
  `costo_R = 0,001 × prezzo_entry / distanza_rischio`.
  Risultati lordi e netti riportati separatamente. I costi non sono stati
  verificati su Binance spot per questo conto: sono un'ipotesi dichiarata.
- **Nessun look-ahead:** segnali solo su candele chiuse, entry solo dopo.
- **Filtro volume:** volume della candela engulfing > media 20 candele.
  Risultati CON e SENZA filtro, separati.
- **Dopo l'entry,** se TP e SL sono entrambi nella stessa candela, esito
  **AMBIGUOUS**: uscita a entry (0R lordo), escluso da win rate e profit
  factor, conteggiato a parte.
- **Trade sovrapposti:** ogni segnale è simulato in modo indipendente,
  senza vincolo di capitale e senza limite di posizioni contemporanee.
  Il P&L totale somma 100 USD di rischio per trade, indipendentemente.

## 3. Segnali trovati

| Timeframe | Segnali | Bullish | Bearish |
|---|---|---|---|
| 15m | 501 | 255 | 246 |
| 30m | 244 | 120 | 124 |
| 1h | 123 | 76 | 47 |

NO_ENTRY (stop prima dell'entry o scadenza 20 candele): 15m = 115,
30m = 63, 1h = 37, per la variante senza filtro. Circa il 23-30% dei
segnali non entra mai: è una parte rilevante del filtro conservativo,
non un dettaglio.

## 4. Risultati — variante A (TP50/TP100), senza filtro volume

La variante A è quella chiesta: chiude metà a +50, resto a +100 con stop
a breakeven dopo TP50.

| TF | Trade | Win rate | Profit factor | Expectancy lorda | Expectancy netta | P&L netto (1R=100$) | Max DD | TP50 | TP100 | Stop |
|---|---|---|---|---|---|---|---|---|---|---|
| 15m | 386 | 88,3% | 1,05 | +0,01R | **-0,37R** | -14.299$ | 143,0R | 88,3% | 4,4% | 11,7% |
| 30m | 181 | 91,7% | 0,93 | -0,01R | **-0,25R** | -4.460$ | 44,6R | 91,7% | 2,2% | 8,3% |
| 1h | 86 | 91,9% | 0,55 | -0,04R | **-0,20R** | -1.727$ | 17,3R | 91,9% | 0,0% | 8,1% |

Long / short, variante A:

| TF | Lato | Trade | Win rate | PF | Expectancy netta |
|---|---|---|---|---|---|
| 15m | Long | 198 | 88,9% | 0,97 | -0,33R |
| 15m | Short | 188 | 87,8% | 1,13 | -0,41R |
| 30m | Long | 88 | 93,2% | 1,03 | -0,20R |
| 30m | Short | 93 | 90,3% | 0,87 | -0,29R |
| 1h | Long | 50 | 92,0% | 0,53 | -0,19R |
| 1h | Short | 36 | 91,7% | 0,58 | -0,22R |

**Lettura:** il win rate dell'88-92% è ingannevole. TP50 viene toccato
quasi sempre perché 50 punti sono minuscoli rispetto allo stop del
pattern (centinaia di punti). Ma TP100 quasi mai: dopo TP50 la seconda
metà esce quasi sempre a breakeven, perché il prezzo torna all'entry
prima di fare +100. Il guadagno lordo per trade è quindi circa
+0,5 × 50 / rischio ≈ +0,05-0,10R, mentre una perdita piena è -1R.
L'expectancy lorda è ≈ 0. I costi (0,10% sul nozionale, con sizing a
rischio 100$) valgono circa 0,20-0,37R per trade e rendono la variante A
nettamente negativa su tutti i timeframe. Tempo medio in trade: 1,4-2,6
candele.

## 5. Risultati — variante C (TP 2R), senza filtro volume

| TF | Trade | Win rate | Profit factor | Expectancy lorda | Expectancy netta | P&L netto (1R=100$) | Max DD |
|---|---|---|---|---|---|---|---|
| 15m | 384 | 35,7% | 1,11 | +0,07R | **-0,31R** | -11.823$ | 120,1R |
| 30m | 180 | 36,7% | 1,16 | +0,10R | **-0,14R** | -2.538$ | 27,0R |
| 1h | 85 | 43,5% | 1,54 | +0,31R | **+0,14R** | +1.194$ | 10,2R |

Long / short, variante C:

| TF | Lato | Trade | Win rate | PF | Expectancy netta |
|---|---|---|---|---|---|
| 15m | Long | 196 | 31,1% | 0,90 | -0,40R |
| 15m | Short | 188 | 40,4% | 1,36 | -0,21R |
| 30m | Long | 87 | 27,6% | 0,76 | -0,37R |
| 30m | Short | 93 | 45,2% | 1,65 | +0,07R |
| 1h | Long | 50 | 36,0% | 1,13 | -0,07R |
| 1h | Short | 35 | 54,3% | 2,38 | +0,44R |

**Lettura:** a 2R il pattern è migliore in termini lordi (expectancy
lorda positiva su tutti i timeframe), ma i costi lo mangiano su 15m e
30m. Solo l'1h resta netta positiva (+0,14R/trade), trainata quasi
interamente dagli short (+0,44R, 35 trade) contro long quasi piatti
(-0,07R, 50 trade). Il periodo include il crollo di BTC di novembre-
dicembre 2026: gli short su 1h hanno avuto il vento in poppa del regime
ribassista. Con 85 trade totali non è una prova robusta di edge.

## 6. Risultati — variante B (TP 1R), senza filtro volume

| TF | Trade | Win rate | PF | Expectancy lorda | Expectancy netta | P&L netto |
|---|---|---|---|---|---|---|
| 15m | 381 | 51,4% | 1,06 | +0,03R | -0,35R | -13.340$ |
| 30m | 181 | 50,8% | 1,03 | +0,02R | -0,22R | -4.062$ |
| 1h | 84 | 58,3% | 1,40 | +0,17R | +0,00R | +19$ |

A 1R l'expectancy lorda è vicina a zero ovunque; netta è negativa o
nulla. Tempo medio in trade: 15m ≈ 10 candele, 30m ≈ 9, 1h ≈ 10.

## 7. Filtro volume (engulfing con volume > media 20)

| TF | Variante | Trade | Win rate | PF | Expectancy netta | P&L netto |
|---|---|---|---|---|---|---|
| 15m | A vol | 140 | 92,1% | 1,15 | -0,28R | -3.947$ |
| 15m | C vol | 139 | 36,0% | 1,12 | -0,22R | -3.011$ |
| 30m | A vol | 62 | 90,3% | 0,52 | -0,22R | -1.387$ |
| 30m | C vol | 61 | 34,4% | 1,05 | -0,14R | -878$ |
| 1h | A vol | 35 | 94,3% | 0,63 | -0,14R | -503$ |
| 1h | C vol | 35 | 48,6% | 1,89 | **+0,33R** | +1.171$ |

Il filtro volume riduce i trade a circa un terzo, alza leggermente il
win rate della variante A ma non cambia il segno dell'expectancy.
Sull'1h a 2R il filtro migliora i numeri (48,6% win, PF 1,89,
+0,33R netti), ma con **35 trade** è un campione troppo piccolo per
concludere: è un'ipotesi da validare fuori campione, non un edge.

## 8. Baseline random (stesso trend, stessa struttura)

200 entry casuali per timeframe, con lo stesso filtro di trend e la
stessa struttura entry/stop (massimo/minimo di 2 candele casuali),
seed 42. Varianti A e C.

| TF | Variante | Trade random | Win rate | PF | Expectancy netta |
|---|---|---|---|---|---|
| 15m | A random | 200 | 89,0% | 1,02 | -0,35R |
| 15m | C random | 200 | 41,5% | 1,42 | -0,10R |
| 30m | A random | 200 | 94,0% | 1,13 | -0,21R |
| 30m | C random | 200 | 31,0% | 0,90 | -0,30R |
| 1h | A random | 200 | 90,0% | 0,49 | -0,23R |
| 1h | C random | 195 | 35,4% | 1,10 | -0,09R |

**Confronto:** nella variante A il pattern è indistinguibile dal caso
(win rate 88-92% contro 89-94% random, expectancy netta -0,20/-0,37R
contro -0,21/-0,35R random). Il "win rate alto" della variante A non è
un edge del pattern: è la volatilità intraday che tocca +50 punti
quasi sempre, a prescindere dalla forma delle candele.
Nella variante C il pattern batte il random solo sull'1h (43,5% vs
35,4%, PF 1,54 vs 1,10, expectancy netta +0,14R vs -0,09R) e sul 30m
in PF, ma con campioni piccoli e un regime ribassista favorevole agli
short. Non è una prova di edge robusto.

## 9. Conclusione onesta

- **Variante A (TP50/TP100): nessun edge.** Win rate 88-92%, ma
  expectancy netta negativa su tutti i timeframe (-0,20 / -0,25 /
  -0,37R per trade). Il TP100 si realizza solo nello 0-4,4% dei trade:
  la seconda metà esce quasi sempre a breakeven. I costi, con sizing a
  rischio fisso, valgono più del guadagno lordo.
- **Variante B (1R): nessun edge.** Expectancy netta da -0,35R a 0,00R.
- **Variante C (2R): edge non dimostrato.** Lorda positiva ovunque,
  netta positiva solo sull'1h (+0,14R, 85 trade), trainata dagli short
  in un periodo ribassista. Sul 15m e 30m è netta negativa.
  Il filtro volume migliora l'1h a 2R (+0,33R) ma su 35 trade.
- **Il pattern da solo, su BTC intraday 15m/30m/1h, non mostra un edge
  netto verificabile in questi 90 giorni.** L'unico segnale debole è
  l'1h a 2R, da validare su un periodo fuori campione e su un altro
  regime di mercato prima di considerarlo.

## 10. Limiti

- Campione: 90 giorni, un solo regime (crollo BTC novembre-dicembre
  2026 incluso). Nessuna validazione fuori campione.
- Costi 0,10% round-trip sono un'ipotesi dichiarata, non misurati su
  Binance spot; su futures/CFD con spread diverso i numeri netti
  cambiano, quelli lordi no.
- Trade simulati in modo indipendente, sovrapposti, senza vincolo di
  capitale; il P&L totale non è quello di un conto reale.
- TP50/TP100 in punti USD assoluti, non in ATR: su 15m lo stop medio è
  molto più grande di 100 punti, quindi il rapporto rischio/rendimento
  della variante A è strutturalmente sfavorevole (≈ 0,03-0,10R di
  guadagno atteso contro 1R di rischio).
- Sequenza intra-candela non determinabile da OHLC: i casi ambigui
  sono esclusi (15m B: 4, C: 1; 30m C: 1; 1h B: 1), non forzati.
- Niente XAUUSD, niente timeframe oltre 15m/30m/1h, niente supporto/
  resistenza o struttura di mercato come filtro aggiuntivo.
- Nessun consiglio di trading. Nessun guadagno promesso.

## 11. File

- Script: `quant/engulfing_btc_backtest.py`
- Dati: `data/engulfing-btc/btcusd_15m.csv`, `btcusd_30m.csv`,
  `btcusd_1h.csv`, `backtest_results.json`
- Questo report: `docs/engulfing-btc-15m-30m-1h-backtest.md`

Per riprodurre: `python3 quant/engulfing_btc_backtest.py`
(riscarica le candele da Binance Vision e rigenera i risultati).
