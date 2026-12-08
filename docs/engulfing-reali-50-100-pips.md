# Engulfing — situazioni REALI con target 50 / 100 pips
## Ricerca con candele reali, ultimi 30 giorni — Steven, XAUUSD prioritario, poi BTCUSD

**Data di lettura dei dati:** 2026-12-08, 03:18 UTC / 04:18 CET
**Ultima candela chiusa usata:** 2026-12-07 20:00–00:00 UTC (H4) / 2026-12-07 00:00 UTC (Daily)
**Stato:** ricerca, non consiglio di trading. Nessun guadagno promesso. Nessun prezzo inventato.

---

## 1. Definizioni — usate in modo coerente in tutto il report

- **XAUUSD (oro, proxy PAXG — vedi §2): 1 pip = 0,10 USD.**
  - 50 pips = **5,00 USD**
  - 100 pips = **10,00 USD**
- **BTCUSD: i "pips" non sono standard. Si usano punti USD e si chiamano punti, non pips.**
  - 50 punti = **50 USD**
  - 100 punti = **100 USD**

## 2. Fonti e metodo — regola congelata

### Fonti (pubbliche, gratuite)
| Fonte | URL usato | Cosa dà | Stato alla lettura |
|---|---|---|---|
| Kraken API pubblica | `https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=240` e `interval=1440` | BTCUSD OHLC, venue Kraken, coppia XXBTZUSD | OK, 720 candele chiuse H4 e Daily |
| CoinGecko API pubblica | `https://api.coingecko.com/api/v3/coins/pax-gold/ohlc?vs_currency=usd&days=30` | PAXG (oro tokenizzato) OHLC 4h, 180 candele | OK, 179 chiuse |
| CoinGecko API pubblica | `https://api.coingecko.com/api/v3/coins/tether-gold/ohlc?vs_currency=usd&days=30` | XAUT (oro tokenizzato) OHLC 4h, controllo incrociato | OK, 179 chiuse |
| metals.live | `https://api.metals.live/v1/spot/gold` | Spot oro — tentato come fonte XAUUSD diretta | **Non raggiungibile** da questo ambiente il 2026-12-08 03:18 UTC (curl: codice 000, nessuna risposta) |

**XAUUSD reale: nessuna candela OHLC affidabile trovata con fonti pubbliche gratuite in questa ricerca.** Per questo l'oro è trattato con il **proxy dichiarato PAXG** (1 PAXG ≈ 1 oncia troy d'oro), con controllo incrociato XAUT: gli stessi pattern si ritrovano su XAUT nelle stesse date con esiti uguali (vedi Appendice). PAXG/XAUT **non sono** XAUUSD spot né COMEX GC: hanno spread, liquidità e venue diversi. I livelli in USD sono quelli del proxy, non quelli del tuo broker XAUUSD.

### Regola congelata (TA-Lib CDLENGULFING + trend Nison)
- Candela 1 e candela 2 chiuse, mai in corso. L'ultima candela incompleta (2026-12-08 00:00–04:00 UTC) è esclusa.
- Bullish: candela 1 rossa (close < open), candela 2 verde (close > open), open₂ ≤ close₁ e close₂ ≥ open₁, con almeno un lato stretto.
- Bearish: speculare.
- Trend precedente chiaro: close₁ è sotto il close di 10 candele prima (bullish) o sopra (bearish).
- Corpo 2 / corpo 1 riportato come ratio. ATR(14) riportato come contesto di volatilità.
- **Entry primaria (conservativa):** break del massimo della candela engulfing (long) o del minimo (short).
- **Stop:** sotto il minimo del pattern (long) o sopra il massimo (short), cioè min(low₁, low₂) / max(high₁, high₂).
- **TP1:** entry ± 50 pips/punti. **TP2:** entry ± 100 pips/punti.
- **Entry aggressiva (solo riferimento):** chiusura della candela engulfing. Non usata per i conteggi degli esiti.
- **Esito:** valutato candela per candela, in ordine cronologico, solo su candele chiuse. Se stop e target sono toccati nella stessa candela senza sequenza determinabile → **AMBIGUOUS** (nessun caso così nei 6 selezionati). Se il prezzo tocca prima lo stop senza mai aver attivato l'entry → **NO_ENTRY_STOP_FIRST**, non una perdita.
- Costi, spread, commissioni, slippage e funding **non sono inclusi**: i prezzi sono mid OHLC di venue. L'esito è quindi un esito di prezzo, non un P&L netto.

### Avvertenza centrale — leggi prima della tabella
Su H4, 50/100 pips/punti sono **minuscoli rispetto al rischio e alla volatilità**:
- BTC H4: ATR(14) nei casi trovati ≈ 850–1.685 USD; lo stop del pattern è 591–3.840 USD. TP1 da 50 USD è 0,01–0,08 volte il rischio (R/R 0,01–0,08).
- PAXG H4: ATR(14) ≈ 12–48 USD; lo stop è 36–123 USD. TP1 da 5 USD è 0,04–0,14 volte il rischio (R/R 0,04–0,14).

**Conseguenza:** se l'entry scatta, TP50 e TP100 vengono quasi sempre toccati nella stessa candela o in quella successiva, perché sono a pochi dollari dal massimo/minimo di ingresso. Un alto tasso di TP50/TP100 in questa ricerca **non dimostra che l'engulfing funzioni**: dimostra che il target è troppo vicino rispetto allo stop. Il confronto onesto è con il rischio (R/R), non con il tasso di successo grezzo. Vedi §5.

---

## 3. I 6 casi reali — ultimi 14 giorni (25 nov – 7 dic 2026)

Orari: la candela è indicata come intervallo inizio–fine UTC, con l'equivalente Europe/Rome. La "chiusura engulfing" è la fine della candela 2.

### Caso A — BTCUSD, H4, Bullish — 25 nov 2026
- **Venue:** Kraken, XXBTZUSD, H4
- **Candela 1:** 2026-11-25 12:00–16:00 UTC / 13:00–17:00 CET — O 58.572,60 / H 58.839,30 / L 57.210,70 / C 58.277,20
- **Candela 2 (engulfing):** 2026-11-25 16:00–20:00 UTC / 17:00–21:00 CET — O 58.273,00 / H 60.349,90 / L 58.040,50 / C 59.811,30
- Corpo 2 / corpo 1: 5,21. ATR(14): 1.389,84 USD. Trend 10 candele: −2.937,10 USD.
- **Livello osservato:** minimo di periodo 57.210,70 USD (low candela 1) — supporto osservato nella stessa serie H4, non livello istituzionale verificato.
- **Entry conservativa:** 60.349,90 (break del massimo engulfing). **Entry aggressiva (riferimento):** 59.811,30 (chiusura engulfing).
- **Stop:** 57.210,70. **Rischio:** 3.139,20 USD.
- **TP1 (50 punti):** 60.399,90. **TP2 (100 punti):** 60.449,90. **R/R netto TP1:** 0,02. **R/R netto TP2:** 0,03.
- **Esito:** entry scattata nella candela 2026-11-25 20:00–00:00 UTC (O 59.812,40 / H 60.478,60 / L 59.719,80 / C 60.368,60). **TP1 e TP2 toccati nella stessa candela di ingresso** (massimo 60.478,60 > TP2 60.449,90). **Esito: TP2_HIT.**
- Prezzo poi: candela successiva 2026-11-26 00:00–04:00 UTC, massimo 61.533,10.

### Caso B — BTCUSD, H4, Bullish — 29 nov 2026
- **Venue:** Kraken, XXBTZUSD, H4
- **Candela 1:** 2026-11-29 08:00–12:00 UTC / 09:00–13:00 CET — O 59.327,50 / H 59.327,50 / L 58.200,00 / C 59.041,00
- **Candela 2 (engulfing):** 2026-11-29 12:00–16:00 UTC / 13:00–17:00 CET — O 59.041,00 / H 60.133,20 / L 58.656,50 / C 59.921,10
- Corpo 2 / corpo 1: 3,07. ATR(14): 847,74 USD. Trend 10 candele: −805,30 USD.
- **Livello osservato:** minimo locale 58.200,00 USD (low candela 1).
- **Entry conservativa:** 60.133,20. **Entry aggressiva:** 59.921,10.
- **Stop:** 58.200,00. **Rischio:** 1.933,20 USD.
- **TP1:** 60.183,20. **TP2:** 60.233,20. **R/R TP1:** 0,03. **R/R TP2:** 0,05.
- **Esito:** entry scattata nella candela 2026-11-29 16:00–20:00 UTC (O 59.921,10 / H 60.933,10 / L 59.757,30 / C 60.394,50). **TP1 e TP2 toccati nella stessa candela di ingresso. Esito: TP2_HIT.**

### Caso C — BTCUSD, H4, Bullish — 30 nov 2026
- **Venue:** Kraken, XXBTZUSD, H4
- **Candela 1:** 2026-11-30 16:00–20:00 UTC / 17:00–21:00 CET — O 58.831,90 / H 59.378,80 / L 57.997,10 / C 58.030,90
- **Candela 2 (engulfing):** 2026-11-30 20:00–00:00 UTC / 21:00–01:00 CET — O 58.030,90 / H 59.729,00 / L 57.756,50 / C 59.538,00
- Corpo 2 / corpo 1: 1,88. ATR(14): 1.042,83 USD. Trend 10 candele: −1.214,60 USD.
- **Livello osservato:** area 57.210–58.200 USD toccata nei giorni precedenti (casi A e B) — supporto osservato, non verificato come livello istituzionale.
- **Entry conservativa:** 59.729,00. **Entry aggressiva:** 59.538,00.
- **Stop:** 57.756,50. **Rischio:** 1.972,50 USD.
- **TP1:** 59.779,00. **TP2:** 59.829,00. **R/R TP1:** 0,03. **R/R TP2:** 0,05.
- **Esito:** entry scattata nella candela 2026-12-01 00:00–04:00 UTC (O 59.538,00 / H 60.547,70 / L 59.200,10 / C 60.490,80). **TP1 e TP2 toccati nella stessa candela di ingresso. Esito: TP2_HIT.**

### Caso D — PAXG (proxy oro), H4, Bearish — 27 nov 2026 — L'UNICO STOP
- **Venue:** CoinGecko, pax-gold / USD, H4
- **Candela 1:** 2026-11-27 12:00–16:00 UTC / 13:00–17:00 CET — O 3.644,73 / H 3.669,28 / L 3.644,51 / C 3.659,38
- **Candela 2 (engulfing):** 2026-11-27 16:00–20:00 UTC / 17:00–21:00 CET — O 3.659,59 / H 3.659,62 / L 3.606,87 / C 3.614,06
- Corpo 2 / corpo 1: 3,11. ATR(14): 44,55 USD. Trend 10 candele: +117,57 USD.
- **Livello osservato:** massimo 3.669,28 USD (high candela 1) — resistenza osservata nella stessa serie.
- **Entry conservativa:** 3.606,87 (break del minimo engulfing). **Entry aggressiva:** 3.614,06.
- **Stop:** 3.669,28. **Rischio:** 62,41 USD (= 624,1 pips).
- **TP1 (50 pips = 5 USD):** 3.601,87. **TP2 (100 pips = 10 USD):** 3.596,87. **R/R TP1:** 0,08. **R/R TP2:** 0,16.
- **Esito:** entry scattata nella candela 2026-11-27 20:00–00:00 UTC (O 3.614,15 / H 3.643,82 / L 3.605,15 / C 3.642,32). TP1 **mancato di 3,28 USD** (minimo 3.605,15 > TP1 3.601,87). Il prezzo poi risale e **tocca lo stop** nella candela 2026-11-30 00:00–04:00 UTC (O 3.662,35 / H 3.687,26 / L 3.643,04 / C 3.683,18; massimo 3.687,26 > stop 3.669,28). **Esito: SL_HIT, prima di TP1.** TP50: no. TP100: no.

### Caso E — PAXG (proxy oro), H4, Bullish — 2 dic 2026
- **Venue:** CoinGecko, pax-gold / USD, H4
- **Candela 1:** 2026-12-02 04:00–08:00 UTC / 05:00–09:00 CET — O 3.589,74 / H 3.595,08 / L 3.566,18 / C 3.580,53
- **Candela 2 (engulfing):** 2026-12-02 08:00–12:00 UTC / 09:00–13:00 CET — O 3.580,33 / H 3.606,44 / L 3.580,13 / C 3.604,04
- Corpo 2 / corpo 1: 2,57. ATR(14): 29,31 USD. Trend 10 candele: −61,03 USD.
- **Livello osservato:** minimo locale 3.566,18 USD (low candela 1).
- **Entry conservativa:** 3.606,44. **Entry aggressiva:** 3.604,04.
- **Stop:** 3.566,18. **Rischio:** 40,26 USD (= 402,6 pips).
- **TP1 (50 pips):** 3.611,44. **TP2 (100 pips):** 3.616,44. **R/R TP1:** 0,12. **R/R TP2:** 0,25.
- **Esito:** entry scattata nella candela 2026-12-02 12:00–16:00 UTC (O 3.604,72 / H 3.627,23 / L 3.604,72 / C 3.626,03). **TP1 e TP2 toccati nella stessa candela di ingresso. Esito: TP2_HIT.**

### Caso F — PAXG (proxy oro), H4, Bearish — 7 dic 2026 — ANCORA APERTO, NON VINTO
- **Venue:** CoinGecko, pax-gold / USD, H4
- **Candela 1:** 2026-12-07 00:00–04:00 UTC / 01:00–05:00 CET — O 3.773,51 / H 3.785,07 / L 3.761,51 / C 3.779,73
- **Candela 2 (engulfing):** 2026-12-07 04:00–08:00 UTC / 05:00–09:00 CET — O 3.780,66 / H 3.790,40 / L 3.724,78 / C 3.735,16
- Corpo 2 / corpo 1: 7,32. ATR(14): 17,69 USD. Trend 10 candele: +32,85 USD.
- **Livello osservato:** massimo locale 3.790,40 USD (high candela 2) — resistenza osservata; il prezzo era salito fino a ~3.790 dopo il recupero di inizio dicembre.
- **Entry conservativa:** 3.724,78. **Entry aggressiva:** 3.735,16.
- **Stop:** 3.790,40. **Rischio:** 65,62 USD (= 656,2 pips).
- **TP1 (50 pips):** 3.719,78. **TP2 (100 pips):** 3.714,78. **R/R TP1:** 0,08. **R/R TP2:** 0,15.
- **Esito: ANCORA APERTO — NON presentarlo come vinto.** Entry scattata nella candela 2026-12-07 16:00–20:00 UTC (O 3.731,21 / H 3.758,66 / L 3.721,73 / C 3.732,92). TP1 **mancato di 1,95 USD** (minimo 3.721,73 > TP1 3.719,78). Ultima candela chiusa, 2026-12-07 20:00–00:00 UTC (O 3.733,09 / H 3.745,67 / L 3.723,73 / C 3.744,69): stop non toccato (massimo 3.745,67 < 3.790,40), TP1 non toccato. Posizione aperta al momento della lettura, con prezzo 3.744,69 USD, sopra l'entry.

---

## 4. Tabella riassuntiva dei 6 casi

| Caso | Asset / TF | Tipo | Engulfing (chiusura UTC) | Entry | Stop | Rischio | TP1 | TP2 | R/R TP2 | Esito |
|---|---|---|---|---|---|---|---|---|---|---|
| A | BTCUSD H4 | Bullish | 25 nov, 20:00 | 60.349,90 | 57.210,70 | 3.139,20 USD | 60.399,90 | 60.449,90 | 0,03 | TP2_HIT |
| B | BTCUSD H4 | Bullish | 29 nov, 16:00 | 60.133,20 | 58.200,00 | 1.933,20 USD | 60.183,20 | 60.233,20 | 0,05 | TP2_HIT |
| C | BTCUSD H4 | Bullish | 30 nov, 00:00* | 59.729,00 | 57.756,50 | 1.972,50 USD | 59.779,00 | 59.829,00 | 0,05 | TP2_HIT |
| D | PAXG H4 | Bearish | 27 nov, 20:00 | 3.606,87 | 3.669,28 | 62,41 USD | 3.601,87 | 3.596,87 | 0,16 | SL_HIT prima di TP1 |
| E | PAXG H4 | Bullish | 2 dic, 12:00 | 3.606,44 | 3.566,18 | 40,26 USD | 3.611,44 | 3.616,44 | 0,25 | TP2_HIT |
| F | PAXG H4 | Bearish | 7 dic, 08:00 | 3.724,78 | 3.790,40 | 65,62 USD | 3.719,78 | 3.714,78 | 0,15 | APERTO, non vinto |

\* Caso C: candela engulfing 30 nov 20:00–00:00 UTC, chiusura a mezzanotte UTC (01:00 CET del 1 dic).

**Conteggi sui 6 casi selezionati (solo questi, non una statistica generale):**
- Hanno toccato TP50: **4 su 6** (A, B, C, E)
- Hanno toccato TP100: **4 su 6** (A, B, C, E)
- Hanno toccato SL: **1 su 6** (D), **prima di TP50**
- SL dopo TP50: **0 su 6**
- Ancora aperti: **1 su 6** (F)
- Entry mai scattata: **0 su 6** (i 6 sono stati scelti tra i casi con entry scattata; vedi §5 per l'universo completo)

---

## 5. Universo completo rilevato — ultimi 30 giorni (8 nov – 7 dic 2026)

Regola identica, stesse fonti. Conteggio su tutte le candele chiuse, non solo sui 6 selezionati. XAUT non è contato due volte: è solo controllo incrociato del proxy oro.

| Universo | Casi rilevati | TP2 toccato (entry scattata) | SL prima di TP | NO_ENTRY (stop prima dell'entry) | Ancora aperto |
|---|---|---|---|---|---|
| BTCUSD H4, Kraken | 14 | 10 | 0 | 4 | 0 |
| BTCUSD Daily, Kraken | 1 | 0 | 0 | 1 | 0 |
| PAXG H4, CoinGecko | 8 | 5 | 1 | 1 | 1 |
| **Totale (BTC H4 + BTC Daily + PAXG H4)** | **23** | **15** | **1** | **6** | **1** |

Dettaglio BTC H4 (14): TP2 il 11, 13, 17, 18, 19, 23, 25, 29, 30 nov (due casi il 30 nov); NO_ENTRY il 15, 17, 24, 26 nov.
Dettaglio PAXG H4 (8): TP2 il 25, 30 nov e 1, 2, 3 dic; SL il 27 nov; NO_ENTRY il 13 nov; APERTO il 7 dic.

**Lettura onesta:** 15 TP2 su 23 non è una prova di edge. Con R/R 0,01–0,25, il target è così vicino all'entry che il prezzo lo tocca per semplice volatilità intraday. Inoltre 6 casi su 23 non hanno mai attivato l'entry perché lo stop è stato toccato prima — e quei casi non compaiono nel tasso di TP. Un backtest serio deve contare anche quelli, includere costi/spread e usare target proporzionati al rischio (per esempio 1R e 2R), come nella ricerca precedente sull'engulfing.

---

## 6. Cosa NON fare con questi casi

- Non usare TP 50/100 pips come target principale su H4/Daily con stop al pattern: il rapporto rischio/rendimento è 0,01–0,25, cioè rischi 400–6.000 pips per guadagnarne 50–100. Un solo stop cancella decine di TP100.
- Non entrare alla chiusura della candela engulfing senza conferma: nei casi A–C ed E, l'entry conservativa (break del massimo/minimo) ha comunque portato a TP2, ma con rischio pieno. L'entry aggressiva avrebbe avuto stop identico e TP più vicini — il problema R/R resta.
- Non trattare il caso F come vinto: è aperto, TP1 mancato di 1,95 USD, stop a 3.790,40 USD.
- Non applicare i prezzi PAXG al tuo XAUUSD: verifica sempre sul tuo feed (broker/COMEX) prima di qualsiasi valutazione.

## 7. Scenari di ricerca (non consigli operativi)

- **Scenario 1 — Target proporzionato al rischio:** rifare gli stessi 6 casi con TP a 1R e 2R (stop = rischio). Su H4 BTC, 1R è 1.900–3.100 USD, non 50 USD. Questo è il test che distingue il pattern dal rumore.
- **Scenario 2 — Conferma:** richiedere la chiusura della candela successiva oltre il massimo/minimo engulfing. Nel caso D, la conferma non avrebbe salvato lo stop; nel caso F, la conferma non è ancora scattata.
- **Scenario 3 — Solo a livello:** filtrare i casi ai soli pattern su minimo/massimo locale verificato nella stessa serie (tutti e 6 lo sono, per costruzione della selezione — da qui il bias di selezione dichiarato).

**Invalidazione di ogni scenario:** rottura dello stop del pattern. Per il caso F, aperto: invalidazione sopra 3.790,40 USD; TP1 sotto 3.719,78 USD.

---

## 8. Limiti

- Campione piccolo (6 casi selezionati, 23 rilevati) e periodo di 30 giorni in un mercato in forte calo e rimbalzo: non generalizzare.
- Proxy oro: PAXG/XAUT, non XAUUSD spot né COMEX GC. metals.live non raggiungibile alla lettura.
- Costi, spread, commissioni, slippage, funding: non inclusi. Con costi reali, i TP50/100 diventano ancora meno convenienti.
- Esiti valutati solo su candele chiuse H4/Daily: l'ordine intra-candela di stop e target non è osservabile a questa granularità; dove entrambi erano nella stessa candela, la regola AURELIUS prevede AMBIGUOUS (nessun caso nei 6 selezionati).
- Supporti/resistenze: livelli osservati nella stessa serie OHLC, non livelli istituzionali verificati con order flow o volume profile.
- Selezione: i 6 casi sono gli ultimi 14 giorni con entry scattata (più 1 aperto e 1 stop per contrasto). Non sono un campione casuale.

## Appendice — Controllo incrociato XAUT

XAUT (Tether Gold), stesse date H4: bullish 13 nov NO_ENTRY; bearish 17 nov AMBIGUOUS_ENTRY; bearish 24 nov TP2 (due casi); bearish 27 nov SL; bearish 30 nov TP2; bullish 1 dic TP2; bullish 2 dic TP2; bearish 3 dic AMBIGUOUS_ENTRY; bearish 7 dic APERTO. Esiti coerenti con PAXG, con due casi in più marcati AMBIGUOUS_ENTRY (stop ed entry toccati nella stessa candela, sequenza non determinabile a 4h). Questo conferma che il proxy oro non è un artefatto di PAXG da solo, ma non cambia i limiti del proxy.

## Fonti

- Kraken API pubblica — `https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=240` e `interval=1440` — lettura 2026-12-08 03:18 UTC.
- CoinGecko API pubblica — `https://api.coingecko.com/api/v3/coins/pax-gold/ohlc?vs_currency=usd&days=30` e `https://api.coingecko.com/api/v3/coins/tether-gold/ohlc?vs_currency=usd&days=30` — lettura 2026-12-08 03:18 UTC.
- metals.live — `https://api.metals.live/v1/spot/gold` — tentato 2026-12-08 03:18 UTC, non raggiungibile.
- Ricerca precedente sull'engulfing (definizione Nison, TA-Lib CDLENGULFING, backtest PatternsWizard / Synapse / Finabase) — vedi conversazione del 2026-12-08, con fonti citate lì.
