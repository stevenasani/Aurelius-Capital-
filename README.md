# AURELIUS CAPITAL — AI Institutional Hedge Fund (simulato)

Strumento di ricerca e paper trading multi-agente. **Non è un fondo regolamentato, non esegue ordini reali, non promette rendimenti.**

Riferimenti qualitativi: Bloomberg Terminal, LSEG, BlackRock Aladdin, Bridgewater, Renaissance Technologies — senza replicarne tecnologie proprietarie.

## Modalità
- `LIVE INTELLIGENCE`: dati reali alla frequenza autorizzata
- `PAPER TRADING`: simulazione su feed reali
- `HISTORICAL REPLAY`: dati point-in-time
- `DEMO`: dati sintetici con etichetta permanente, isolata da statistiche reali

Le modalità condividono componenti, **non** statistiche né record.

## Avvio rapido (Fase 1)
```bash
cp .env.example .env
# compila solo le chiavi che possiedi; senza chiave la fonte resta unavailable
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
# http://127.0.0.1:8000/health
# http://127.0.0.1:8000/ui/         (frontend statico, Fase 5: 13 pagine §22 + Ufficio 3D)
# http://127.0.0.1:8000/sources       (stato LIVE dei connettori, Fase 3)
# http://127.0.0.1:8000/performance  (metriche §16 dai trade verificati, Fase 3)
# http://127.0.0.1:8000/capabilities (capacità reali: PDF, scheduler, Three.js, API key)
# http://127.0.0.1:8000/office/state (stati reali degli avatar, Fase 5)
pytest -q   # 156 test (Fase 5 completata: 128 precedenti + 28 nuovi)
```

## Frontend (Fase 5)
Frontend statico in `frontend/` (HTML/CSS/JS, nessuna build): servito da FastAPI
in `/ui/`, chiama solo le API reali. Pagine: Overview, Terminale, Agenti,
Comitato, Opportunità, Storico, Performance, Report, Knowledge Graph,
Laboratorio, Rischio, Stato Dati, Ufficio 3D, Impostazioni — interfaccia
italiana con termini finanziari inglesi. Ogni pulsante è operativo oppure
disabilitato con motivo (es. PDF se reportlab assente, scheduler da avviare
da terminale). Three.js r160 vendored in `frontend/vendor/` (nessun CDN):
ufficio 3D Manhattan con skyline, trading floor, sala comitato, uffici,
lab quant, risk room, sala server, archivio, performance center, mappa
globale; ciclo giorno/notte secondo America/New_York; telecamera libera
(trascina/ruota, rotella zoom, frecce); qualità 3D regolabile; modalità 2D
completa per mobile/dispositivi meno potenti (anche automatica se WebGL
assente). **Gli avatar riflettono solo stati reali** (task in
`/agents/tasks`, proposte di comitato aperte → meeting, altrimenti idle):
nessun movimento o attività simulata. Click su un avatar: ruolo, attività,
fonti, report, voti, task, errori.

## Sicurezza (Fase 5, §24/§28)
`backend/app/core/security.py`: rilevamento e neutralizzazione di prompt
injection nei contenuti esterni (segnalato in `/agents/analyze` come
`injection_flags`, mai eseguito), validazione identificatori (allowlist),
redazione segreti nei log, header di sicurezza (CSP, X-Frame-Options DENY,
nosniff), rate limit API per IP (default 600/min, env
`AURELIUS_RATE_LIMIT_PER_MINUTE`, `/health` esente), chiave API opzionale
(env `AURELIUS_API_KEY`, header `x-api-key`, richiesta solo per le
scritture quando impostata). Nessuna chiave esposta al browser né nei log.

## Scheduler report (Fase 5, §23)
Nessuno scheduler è attivo da solo. Avvio esplicito:
```bash
python -m worker.scheduler --once --base-url http://127.0.0.1:8000
python -m worker.scheduler --base-url http://127.0.0.1:8000  # loop, prossimo run 07:00 Europe/Rome
```
Salva il Morning Briefing in `data/reports/aurelius-morning-<timestamp>.json`.

## Architettura
```
backend/app/
  core/       config, modes, models, security
  connectors/ FRED, CoinGecko, ECB, CFTC, SEC EDGAR (progressivi)
  agents/     24 ruoli logici (§3), giudizi indipendenti, dissensi conservati (Fase 4)
  quant/      VWAP, ATR, ER, volume profile, backtest walk-forward, lab §17 (Fase 4)
  risk/       limiti, VaR/ES, kill switch, veto CRO / Data Integrity
  registry/   event sourcing append-only, hash chain, verifica esiti
  execution/  simulatore ordini, fill parziali, costi, verifica esiti (Fase 3)
  performance/ metriche §16 con N/D e separazione modalita' (Fase 3)
  committee/  Investment Committee, voti indipendenti, veto CRO/Data, persistenza DB (Fase 4)
  connectors/ cache TTL + rate limit (Fase 4); /sources usa la matrice in cache
  reports/    Morning Briefing 07:00 Europe/Rome (configurabile), weekly/monthly, export JSON/CSV; PDF solo se reportlab installato (Fase 4)
  knowledge/  knowledge graph e scenari base/rialzista/ribassista/estremo, probabilita' sempre N/D (Fase 4)
  api/        endpoint in backend/app/main.py: /agents, /agents/analyze, /signals, /simulate, /committee/*, /reports/*, /knowledge-graph/*, /lab/run (Fase 4)
frontend/     React/Next.js + Three.js (Fase 5, collegato a stati reali)
  index.html/styles.css/app.js — SPA statica, 13 pagine §22 + Ufficio 3D, solo API reali
  office3d.js — Three.js r160 vendored, camera libera, qualità regolabile, fallback 2D
  vendor/three.min.js — Three.js r160 locale (nessun CDN)
worker/       ingestione, scheduler, report 07:00 Europe/Rome (Fase 5: scheduler.py, --once/loop, NON attivo da solo)
  core/security.py — prompt injection, validazione ID, redazione segreti, header, rate limit, API key (Fase 5)
  office.py — stato reale ufficio: task reali + comitato aperto, mai simulato (Fase 5)
tests/        unitari, integrazione, e2e, sicurezza — §28 (156 test, Fase 5)
```

## Regole non negoziabili
- Ogni record ha source_id, URL, timestamp UTC, provenance, qualità, verifica, freschezza.
- N/D per assenze. Mai inventare valori, notizie, posizioni, probabilità.
- Target toccato prima dell'ingresso non è una vincita. Stop e target nella stessa candela senza sequenza = AMBIGUOUS.
- Win rate, profit factor, Sharpe ecc. solo su campioni adeguati, denominatori nulli = N/D.
- Capitale virtuale default 10.000.000 USD, rischio per trade 0,25%, perdita giornaliera max 0,75%.
- Nessuna API key esposta al browser. Nessun ordine reale.

## Fonti (§5)
FRED/ALFRED, BLS, BEA, US Treasury, BCE, Eurostat, IMF, BIS, OECD, World Bank, ISTAT, BoE, BoJ, PBoC, CFTC COT, SEC EDGAR, CME/COMEX, ICE, Cboe, World Gold Council, LBMA, EIA, IEA, OPEC, SSRN, NBER, Crossref, OpenAlex. Adattatori a pagamento solo con licenza valida. Matrice fonti in `/sources` con stato connected/partial/unavailable, ultimo dato valido, latenza, costo.

## Limitazioni attuali
Fase 5 completata (156 test). Comitato persistente in SQLite (`data/aurelius.db`, 0 proposte); `/sources` con cache TTL (300 s); PDF reale con reportlab installata (verificato: `%PDF-1.3`, 200). Feed a pagamento assenti. Dati tick/footprint assenti → Gold Desk in BASIC. Ufficio 3D collegato a stati reali (task/comitato); rendering 3D in browser reale NOT RUN in questo ambiente (nessun browser headless disponibile) — verificato caricamento Three.js r160 in Node VM e fallback 2D. Scheduler NON attivo di default (va avviato esplicitamente). Comitato: 7 membri votanti di default. Lab: solo SMA crossover. Vedere MANIFEST.md per stato reale e test PASS/FAIL/NOT RUN.
