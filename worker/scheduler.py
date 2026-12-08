"""Scheduler dei report — AURELIUS CAPITAL (Fase 5, §23).

NON è attivo da solo: nessuno scheduler gira in background finché
l'utente non avvia esplicitamente questo processo. Lo script:
- calcola il prossimo Morning Briefing (07:00 Europe/Rome, configurabile
  via AURELIUS_MORNING_TIME) con la stessa logica di
  ``backend/app/reports/generator.py``;
- con ``--once`` scarica subito il report ``morning`` dal backend
  (richiede il backend in esecuzione) e lo salva in
  ``data/reports/aurelius-morning-<data>.json``;
- in modalità loop attende il prossimo run e lo esegue, poi riprogramma.

Uso:
    python -m worker.scheduler --once --base-url http://127.0.0.1:8000
    python -m worker.scheduler --base-url http://127.0.0.1:8000   # loop
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.reports.generator import next_morning_briefing  # noqa: E402


def fetch_report(base_url: str, kind: str = "morning") -> dict:
    """Scarica un report JSON dal backend (nessun dato inventato)."""
    url = f"{base_url.rstrip('/')}/reports/{kind}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return json.loads(resp.read().decode("utf-8"))


def save_report(report: dict, out_dir: Path | None = None) -> Path:
    out_dir = out_dir or (PROJECT_ROOT / "data" / "reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"aurelius-{report.get('kind', 'morning')}-{stamp}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def run_once(base_url: str) -> Path:
    """Esegue un singolo run del Morning Briefing e lo salva. Ritorna il path."""
    report = fetch_report(base_url, "morning")
    return save_report(report)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AURELIUS report scheduler")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--once", action="store_true",
                        help="esegue un solo run e termina")
    args = parser.parse_args(argv)
    if args.once:
        path = run_once(args.base_url)
        print(f"report salvato: {path}")
        return 0
    print("scheduler attivo (loop). Interrompere con Ctrl-C per fermarlo.")
    while True:
        nxt = next_morning_briefing()
        wait = max(0.0, (nxt - datetime.now(timezone.utc)).total_seconds())
        print(f"prossimo Morning Briefing: {nxt.isoformat()} (attesa {wait:.0f}s)")
        time.sleep(wait)
        try:
            path = run_once(args.base_url)
            print(f"report salvato: {path}")
        except Exception as exc:  # noqa: BLE001 - il loop continua al prossimo run
            print(f"run fallito (verrà ritentato al prossimo orario): {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
