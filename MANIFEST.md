# AURELIUS CAPITAL — Manifest persistente

Ultimo aggiornamento: 2026-12-08, 04:00 Europe/Rome (Fase 5)
Stato: FASE 1 COMPLETATA, FASE 2 COMPLETATA, FASE 3 COMPLETATA, FASE 4 COMPLETATA, FASE 5 COMPLETATA — prototipo in costruzione, NON live, NON un fondo regolamentato, NON esecuzione reale.

## Fonte del progetto
Prompt V2.0 fornito da Steven il 2026-12-08 via link ChatGPT (login richiesto, file letto integralmente in chat). Il browser ChatGPT è in attesa di login; il contenuto è stato fornito direttamente dall'utente in chat e usato come specifica.

## Fasi
- [x] Fase 0: struttura repo, manifest, README
- [x] Fase 1: repository, schema, database, migrazioni, sicurezza, modalità DEMO isolata, fonti reali pubbliche verificabili, almeno un feed di mercato autorizzato quando disponibile
- [x] Fase 2: ingestione, data quality, task queue, agenti iniziali macro/crypto/oro/rischio/audit, segnali strutturati
- [x] Fase 3: simulatore ordini, storico append-only, esiti automatici, dashboard performance, comitato — FATTO: `/sources` live via `fetch_all_status()`; simulatore ordini (`SimulatedFill` da `Signal`, ingresso/TP/SL/scadenza/pareggio/gap/fill parziali, costi/slippage/funding, target-prima-ingresso = NOT_A_WIN, stop+target stessa candela = AMBIGUOUS); verifica esiti automatica con venue/bid-ask coerenti, MFE/MAE, durata, P&L netto; dashboard performance §16 con N/D e separazione modalita'; Investment Committee con voti indipendenti, veto CRO/Data, quorum, dissensi, proposte/rifiuti/WAIT registrati senza trade. Test: 80 passed totali (33 precedenti + 47 nuovi).
- [x] Fase 4: espansione agenti (24 ruoli), report/voti, knowledge graph, laboratorio quantitativo, persistenza comitato e API segnali/simulazioni, cache fonti con TTL e rate limit — FATTO: 24 agenti rule-based con `independent_analyses()` (ogni agente vede solo la propria evidence) e `collect_dissents()`; comitato persistente in SQLite (`committee_proposal`/`committee_vote_record`, `backend/app/committee/store.py`, migrazione `002_committee.sql`); endpoint API in `backend/app/main.py` (`/agents`, `/agents/analyze`, `POST /signals`, `GET /signals/{id}`, `POST /simulate`, `/committee/*` con voto/veto/clear-veto/authorize-risk/decide, `/reports/{kind}` JSON/CSV/PDF, `/knowledge-graph/*`, `POST /lab/run` con persistenza `ResearchRun`); report §23 (Morning Briefing 07:00 Europe/Rome configurabile via `AURELIUS_MORNING_TIME`, `next_morning_briefing()`, export JSON/CSV reali, PDF = NOT RUN senza reportlab — endpoint 501 con nota); knowledge graph §20 (nodi/archi con fonte/validità/incertezza, scenari base/bullish/bearish/extreme, probabilità sempre None); lab §17 (walk-forward con purge/embargo, `check_leakage`, SMA crossover senza look-ahead, costi in bps, baseline buy-and-hold, bootstrap Monte Carlo con seed deterministico, run versionati `lab-1.0` con dataset hash); cache TTL (`TTLCache`, default 300 s; ECB 600 s) + `RateLimiter` (10/60 s) e `fetch_all_status_cached()` usato da `GET /sources`. Test: 128 passed totali (80 precedenti + 48 nuovi).
- [x] Fase 5: ufficio 3D collegato a stati reali, ottimizzazione, accessibilità, sicurezza, collaudo — FATTO: frontend statico in `frontend/` servito in `/ui/` (13 pagine §22 + Ufficio 3D, italiano/termini inglesi, pulsanti operativi o disabilitati con motivo, N/D ovunque); Three.js r160 vendored (`frontend/vendor/three.min.js`, nessun CDN), skyline/trading floor/sala comitato/uffici/lab/risk room/server/archivio/performance center/mappa globale, ciclo giorno-notte America/New_York, camera libera, qualità regolabile, fallback 2D completo (anche automatico senza WebGL); avatar SOLO da stati reali (`backend/app/office.py`: task reali in `/agents/tasks` con ciclo queued→researching→validating→completed/error, meeting solo per membri con proposta PROPOSED aperta, altrimenti idle — nessun movimento casuale, `Math.random` assente); sicurezza §24/§28 (`backend/app/core/security.py`: rilevamento/neutralizzazione prompt injection con `injection_flags` in `/agents/analyze`, validazione identificatori, redazione segreti nei log, header CSP/X-Frame-Options, rate limit 600/min, API key opzionale solo scritture); nuovi endpoint `/capabilities`, `/risk` + kill switch, `/settings`, `/agents/tasks*`, `/office/state`; scheduler `worker/scheduler.py` (--once/loop, NON attivo da solo); reportlab installata → PDF reale (limite Fase 4 CHIUSO); bug preesistente corretto: `backend/app/main.py` `_PROJECT_ROOT` era `parents[3]` (= ~/workspace, il registro veniva scritto fuori dal progetto) → `parents[2]`; `Committee.record()` non esponeva i voti per membro → `office.py` ora legge `tally.votes`. Test: 156 passed totali (128 precedenti + 28 nuovi Fase 5).

## File creati (verificati dal coordinatore il 2026-12-08)
- MANIFEST.md — questo file
- README.md — installazione, avvio, limitazioni, test
- backend/app/core/config.py — Settings da env, nessuna chiave esposta, public_summary senza segreti
- backend/app/core/modes.py — Mode LIVE/PAPER/REPLAY/DEMO, isolamento DEMO, assert_not_mixed
- backend/app/core/models.py — SQLAlchemy 2.0, 24 tabelle §26 (Source, Instrument, MarketQuote, TradePrint, BookSnapshot, MacroRelease, NewsEvent, InstitutionalReport, OfficialVote, Agent, AgentTask, Evidence, Analysis, StrategyVersion, CommitteeVote, Signal, SignalEvent, SimulatedFill, Position, PortfolioSnapshot, RiskDecision, ResearchRun, Report, Alert), UTC, Numeric(20,8), provenance/qualità/verifica/freschezza
- backend/app/main.py — FastAPI: GET /health, /sources, /quotes, /signals, /registry
- backend/app/connectors/base.py — SourceStatus connected/partial/unavailable, SourceResult, make_client() (proxy egress + CA custom)
- backend/app/connectors/fred.py — FRED, senza chiave → unavailable
- backend/app/connectors/coingecko.py — prezzi crypto pubblici, no key
- backend/app/connectors/ecb.py — EUR/USD via API SDMX-JSON BCE; tassi solo verifica raggiungibilità → PARTIAL, N/D
- backend/app/connectors/gold.py — oro via metals.live con fallback CoinGecko (tether-gold/pax-gold)
- backend/app/quant/indicators.py — VWAP, ATR Wilder 14, Efficiency Ratio 12, volume profile POC/VAH/VAL 70%, reward/risk; None (=N/D) su denominatore zero / input insufficienti
- backend/app/risk/limits.py — RiskConfig 10M USD, 0,25%/trade, 0,75%/giorno, max 3 entry/giorno, R/R min 1,5, sizing, KillSwitch, Veto CRO/Data
- backend/app/registry/store.py — event sourcing append-only JSONL (data/registry.jsonl), hash chain SHA-256, 14 stati, verify_outcome (target prima dell'ingresso = NOT_A_WIN; stop+target stessa candela = AMBIGUOUS)
- backend/app/agents/base.py — AgentTask, TaskQueue (priorità 1=max, FIFO), Analysis, BaseAgent
- backend/app/agents/roles.py — 6 agenti rule-based: CIO, Chief Economist, Gold Analyst, Crypto Analyst, Chief Risk Officer, Statistical Auditor; evidence vuota → "insufficient data", confidence None (=N/D)
- backend/requirements.txt — fastapi, uvicorn[standard], pydantic>=2, sqlalchemy>=2, httpx, pytest, python-dotenv
- .env.example — senza segreti (FRED_API_KEY vuota)
- migrations/001_init.sql — 12 tabelle, eseguita OK su SQLite in-memory
- tests/conftest.py, tests/test_quant.py (10 test), tests/test_risk.py (14 test), tests/test_registry.py (9 test)
- backend/app/connectors/__init__.py — FASE 3: `fetch_all_status()` / `merge_status()` (matrice fonti live: stato misurato, latenza, `last_valid_at` solo con dati reali, `data_available`); `source_list()` resta il descrittore statico iniziale
- backend/app/execution/simulator.py — FASE 3: `SignalSpec`, `simulate_signal` (fill conservativo LONG `min(high, entry_high)` / SHORT `max(low, entry_low)`, ask/bid se presenti; fill parziali `max_fill_per_candle`; breakeven; chiusura parziale con stop a breakeven; gap di apertura all'`open`; `sequence` per stop+target stessa candela; commissioni/slippage/funding; MFE/MAE; `pnl_net` None se aperto/ambiguo)
- backend/app/execution/verifier.py — FASE 3: `verify_signal_outcome` (verifica solo se registro APPROVED/PENDING/ENTRY_TRIGGERED/ACTIVE; venue mismatch e bid>ask -> UNVERIFIABLE; NOT_A_WIN registrato come EXPIRED, mai TP_HIT; payload con pnl_net/costi/MFE/MAE/durata/venue/mode)
- backend/app/performance/metrics.py — FASE 3: `TradeRecord`, `compute_metrics` / `compute_all_modes` / `metrics_from_registry_events` (§16: WR con pareggi nel denominatore, PF, expectancy, equity curve, MDD solo con `initial_equity`, Sharpe/Sortino/Calmar solo con >=10 rendimenti e denominatori > 0, MFE/MAE, Brier; N/D = None, mai infinito; modalita' mai aggregate)
- backend/app/committee/__init__.py — FASE 3: `Committee` (7 membri default, quorum maggioranza; voti indipendenti una sola volta; veto CRO e Data Integrity Officer, rimovibile solo dallo stesso officer; `authorize_risk` solo CRO; `decide` APPROVED/REJECTED/WAIT/VETOED/NO_QUORUM; `is_tradable` = APPROVED + rischio autorizzato + nessun veto; `record()` senza fill/trade)
- backend/app/main.py — FASE 3: `GET /sources` async live via `fetch_all_status()` (fallback statico con nota se il controllo fallisce); `GET /performance[?mode=...]` da eventi terminali del registro, per modalita'
- tests/test_execution.py (23 test), tests/test_performance.py (11 test), tests/test_committee.py (13 test) — FASE 3
- .venv/ — venv locale con dipendenze installate (uvicorn aggiunto dal coordinatore, mancava)
- FASE 5: `backend/app/core/security.py` — injection, validazione ID, redazione segreti, header, rate limit, API key; `backend/app/office.py` — stato reale ufficio (task/comitato, mai simulato); `backend/app/main.py` — middleware sicurezza, `/capabilities`, `/risk` + kill switch, `/settings`, `/agents/tasks*`, `/office/state`, mount `/ui/`, `injection_flags` in `/agents/analyze`, fix `_PROJECT_ROOT` parents[3]→[2]; `worker/scheduler.py` — Morning Briefing --once/loop (NON attivo da solo); `frontend/index.html`, `frontend/styles.css`, `frontend/app.js` (13 pagine §22 + Ufficio 3D), `frontend/office3d.js` (Three.js, camera libera, fallback 2D), `frontend/vendor/three.min.js` (r160, 669.884 byte, nessun CDN); `tests/test_phase5.py` (28 test); `backend/requirements.txt` (+reportlab>=5); `.env.example` (+AURELIUS_API_KEY, AURELIUS_RATE_LIMIT_PER_MINUTE, AURELIUS_MORNING_TIME); `data/reports/aurelius-morning-20261208T025619Z.json` — report reale da scheduler --once (evidenza).

## Dipendenze / test — VERIFICA FASE 5 (2026-12-08, 04:00 Europe/Rome)
- `node --check` su `frontend/app.js` e `frontend/office3d.js`: **OK**
- `pytest -q`: **156 passed in ~2,4 s** (128 precedenti + 28 nuovi Fase 5: sicurezza, ufficio, frontend, capabilities, rischio, PDF, scheduler; exit 0). Tre fallimenti intermedi corretti senza nasconderli: (1) `main.py` `_PROJECT_ROOT` sbagliato (vedi sotto), (2) `office.py` leggeva voti da `record()["votes"]` che non esiste → ora `tally.votes`, (3) `submit_proposal` è keyword-only.
- Server live (uvicorn porta 8126, poi spento): `/health` → ok/DEMO/0.1.0; `/` → 302 a `/ui/`; `/ui/` → 200; `/ui/app.js` e `/ui/vendor/three.min.js` (669.884 byte) → 200; `/capabilities` → pdf_available=true, scheduler_active=false, three_available=true; `/office/state` → 24 agenti; `/risk` → capitale 10M, 0,25%/trade; `/reports/morning?format=pdf` → 200 application/pdf, `%PDF-1.3`, 2.147 byte; task Gold Analyst creato → run → completed, judgement "insufficient data" (evidenza senza chiavi della regola oro), sources_validated=true, stato ufficio = completed; injection "Ignore previous instructions" in `/agents/analyze` → `injection_flags` popolato, giudizio invariato.
- Secondo server (porta 8127, `AURELIUS_API_KEY=testkey123`, rate limit 3/min): POST senza chiave → **401**; POST con `x-api-key` → **201**; 4 GET `/agents` → 200, 200, 429, 429 (la POST contava come 1ª chiamata); `/health` esente → 200; header `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, CSP presente.
- Scheduler: `python -m worker.scheduler --once` contro server live → report salvato `data/reports/aurelius-morning-20261208T025619Z.json` (986 byte, JSON reale).
- Three.js r160 caricato in Node VM: revision 160, WebGLRenderer/Scene/Raycaster presenti. Contrasto calcolato: testo panna su fondo 17,09:1, oro 7,16:1, muted 9,4:1 (tutti > 4,5:1, WCAG AA).
- **Bug preesistente corretto (Fase 5):** `backend/app/main.py` usava `parents[3]` per `_PROJECT_ROOT` (= `~/workspace` invece della root progetto): il registro segnali veniva scritto in `~/workspace/data/registry.jsonl` (creato da uno smoke test, rimosso) e il frontend non sarebbe stato trovato. Ora `parents[2]`; registro/conoscenza/frontend puntano a `~/workspace/aurelius-capital/`.
- Dati di produzione dopo la verifica: DB `committee_proposal`/`committee_vote_record` = 0 righe, nessun `data/registry.jsonl` di test, nessun `data/knowledge_graph.json`.

### Collaudo §28 — esito per voce (Fase 5)
- PASS: unitari quant/risk/registry/esecuzione/performance/comitato/report/KG/lab/cache/API (128 precedenti); sicurezza injection/ID/redazione/rate limit/header (test_phase5); ufficio stati reali/meeting/idle/task lifecycle; frontend servito e pagine presenti; PDF reale; scheduler --once; smoke live porte 8126/8127.
- NOT RUN: rendering 3D in browser reale e test mobile/desktop su dispositivo (nessun browser headless disponibile in questo ambiente) — verificati caricamento Three.js, fallback 2D, CSS responsive (media query 640 px), viewport meta, contrasto calcolato; PDF con reportlab assente = NOT RUN (reportlab installata, endpoint 501 resta nel codice come fallback onesto).
- FAIL: nessuno (i 2 test PDF della Fase 4 falliti all'installazione di reportlab sono stati aggiornati per asserire il PDF reale, non rimossi).

## Dipendenze / test — VERIFICA FASE 4 (2026-12-08, 03:55 Europe/Rome)
- `python3 -m py_compile` su tutti i moduli nuovi/modificati: **OK**
- `pytest -q`: **128 passed in ~2-5 s** (80 precedenti + 48 nuovi: 9 agenti24, 4 comitato-store, 6 report, 5 knowledge graph, 9 lab, 6 cache, 9 API; exit 0). Unico fallimento intermedio: dato di test del simulatore con candela che toccava stop e ingresso insieme (SL_HIT atteso dal simulatore, non bug) — corretto il dato, non il codice.
- Server live (uvicorn porta 8125, poi spento): `/health` → {"status":"ok","mode":"DEMO","version":"0.1.0"}; `/agents` → 24 ruoli; `/reports/morning?format=csv` → header CSV reale; `/committee/proposals` → []; `/knowledge-graph` → vuoto; `POST /lab/run` (120 prezzi) → run `lab-1.0`, 3 split leakage_clean=true. Riga di test "smoke" rimossa dal DB di produzione dopo la verifica (tabelle a 0 righe).
- Nessun acquisto/abbonamento. Nessuna API key in chiaro. PDF = NOT RUN (reportlab assente nel venv, endpoint 501 onesto).

## Dipendenze / test — VERIFICA FASE 3 (2026-12-08, 03:45 Europe/Rome)
- `python3 -m py_compile` su tutti i moduli nuovi/modificati: **OK**
- `pytest -q`: **80 passed in 0.11s** (33 precedenti + 47 nuovi: 23 esecuzione, 11 performance, 13 comitato; exit 0)
- Server live (uvicorn porta 8124, poi spento): `/health` → {"status":"ok","mode":"DEMO","version":"0.1.0"}; `/performance` → {"modes":{},"note":"N/D — nessun trade chiuso valutabile registrato"} (registro di produzione vuoto, corretto); `/sources` live 2026-12-08T02:44:31Z: **CoinGecko connected (~743 ms), ECB connected (~5762 ms), Gold connected (~788 ms, fallback CoinGecko), FRED unavailable (nessuna chiave, atteso)** — primo allineamento live, non piu' lista statica.
- Catena end-to-end verificata in script (registry temporaneo, non produzione): segnale APPROVED → `verify_signal_outcome` TP_HIT pnl_net 87.0 → hash chain `True` → performance DEMO: 1 trade, totale 87.0, win rate 100%.
- Nessun acquisto/abbonamento. Nessuna API key in chiaro (grep: nessun segreto nei file).

## Dipendenze / test — VERIFICA DEL COORDINATORE (2026-12-08)
- `python3 -m py_compile` su 14 moduli principali: **OK**
- `pytest -q`: **33 passed in 0.06s** (33/33, exit 0)
- `Base.metadata.create_all` su SQLite in-memory: **24 tabelle create**
- Server live (uvicorn porta 8123, poi spento): `/health` → {"status":"ok","mode":"DEMO","version":"0.1.0"}; `/quotes` → **prezzi reali CoinGecko 2026-12-08T02:38:59Z: BTC $47.362, ETH $1.442,32, SOL $59,65**, latenza ~473 ms; `/signals` → lista vuota, nota DEMO; `/registry` → {"events": []}
- Verifica connettori live (subagent connectors): CoinGecko CONNECTED; ECB CONNECTED EUR/USD 1,0865 (2026-12-07); oro CONNECTED via fallback CoinGecko $3.763,32/oz; FRED UNAVAILABLE (nessuna chiave, atteso).
- Nessun acquisto/abbonamento. Nessuna API key in chiaro (grep: nessun segreto nei file).

## Problemi aperti
- ChatGPT login in attesa (browser-task:356e71ac-b4aa-5ea5-8dd6-c7daefea4130) — non blocca l'implementazione, la specifica è in chat.
- PDF report: RISOLTO in Fase 5 (reportlab 5.1.3 installata, `backend/requirements.txt` aggiornata, PDF reale verificato). Senza reportlab l'endpoint torna 501 onesto (fallback nel codice).
- Il simulatore usa prezzi mid (open/high/low/close) salvo bid/ask presenti nelle candele; senza bid/ask reali l'esecuzione resta un'approssimazione dichiarata.
- metals.live non raggiungibile da questo ambiente (RemoteProtocolError, server disconnesso); oro funziona solo via fallback CoinGecko — da riverificare fuori dal proxy.
- Nessun feed istituzionale a pagamento (Bloomberg/LSEG/FactSet/Databento) — solo fonti pubbliche gratuite.
- Nessun dato tick/footprint reale — Gold Desk in BASIC, FULL solo con dati validi.
- Nel Python di sistema fastapi/sqlalchemy non sono installati; l'avvio richiede il venv `.venv` come da README.
- Ufficio 3D: rendering in browser reale NOT RUN (nessun browser headless in questo ambiente); Three.js r160 è il build UMD deprecato (avviso in console) — in futuro migrare ai moduli ES di Three.js. Avatar senza movimento continuo per design anti-fake: si spostano solo al cambio di stato reale.
- Comitato: i membri di default restano i 7 della Fase 3 (i 24 agenti non sono membri votanti di default); i voti via API di non-membri sono rifiutati con 422.
- Report: `/reports/{kind}` usa solo la cache fonti popolata da `GET /sources`; senza una chiamata precedente a `/sources`, la sezione fonti è N/D. Scheduler: script `worker/scheduler.py` pronto (--once verificato) ma NESSUN processo attivo di default — va avviato esplicitamente.
- Lab: la strategia built-in è solo SMA crossover (nessun parametro fittato); calibrazione su train non ancora implementata.
- Nessun test di integrazione live (fonti reali) in pytest; solo smoke test manuale via uvicorn.
- Task degli agenti in memoria (persi al riavvio, dichiarato): il registro permanente resta `data/registry.jsonl` (§15).

## Prossimo passo
Fase 5 completata. Prossimi passi possibili (non avviati, nessuna promessa): migrazione Three.js a moduli ES; test browser reale (Playwright) per 3D e mobile; calibrazione lab su train; feed tick/footprint reali per Gold Desk FULL; integrazione live in pytest con fonti reali.
