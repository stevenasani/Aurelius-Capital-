# Security Policy — AURELIUS Capital

## Scope

AURELIUS Capital is a **simulated, research-only** multi-agent system.
It is **not** a regulated fund, it executes **no real orders**, moves
**no real money**, and promises **no returns**.

## Reporting a vulnerability

If you find a security issue, **do not open a public issue**.
Write to the repository owner via GitHub (private report / direct
message) with:

- a description of the issue and its impact;
- steps to reproduce;
- the affected version / commit.

We will acknowledge the report and fix verified issues as soon as
possible. No bounty programme is offered.

## Secrets

- **Never commit a real API key, token, password or private key.**
- Keys are read only from environment variables
  (`FRED_API_KEY`, `AURELIUS_API_KEY`).
- `.env` is git-ignored. Only `.env.example` (empty values) is committed.
- Logs redact secret values (`backend/app/core/security.py`).

Before every push, check with:

```bash
grep -RniE '(api[_-]?key|password|secret|token)\s*[:=]\s*\S+' \
  --exclude-dir=.venv --exclude-dir=.pytest_cache \
  --exclude='*.pyc' .
```

Any real value found must be **revoked at the provider** first,
then removed from history — deleting the file is not enough.

## Deployment rules

- Do **not** expose the API on the public internet without setting
  `AURELIUS_API_KEY`. Without it, write endpoints (POST/PUT/DELETE)
  are open in local DEMO mode by design, and the server logs a
  warning at startup.
- Bind to `127.0.0.1` for local use. If you must bind elsewhere,
  put the service behind a reverse proxy with TLS and authentication.
- Keep dependencies updated: Dependabot is enabled
  (`.github/dependabot.yml`) and CI runs `pip-audit` on every push.

## Automated checks

- CI (`.github/workflows/ci.yml`): tests + `pip-audit`.
- CodeQL (`.github/workflows/codeql.yml`): static analysis on
  pushes and pull requests.
- GitHub secret scanning / push protection: enable them in the
  repository settings (Settings → Code security) — they are not
  configurable from the code itself.

## What this project will never ask for

No trading API key, broker password, withdrawal key, or bank
credential is ever required or requested by this code. Any request
for such a credential is not legitimate.
