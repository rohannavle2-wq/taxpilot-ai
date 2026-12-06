# TaxPilot AI

An AI accounting and India-taxation workspace for freelancers, startups and
small businesses. Books, GST invoices, reports, and a tax assistant that shows
its working — built so that **no rupee amount is ever produced by a language
model**.

| | |
|---|---|
| Frontend | React 18 + TypeScript + Vite + Tailwind + Recharts |
| Backend | FastAPI + SQLAlchemy 2 + Alembic + Pydantic |
| Database | PostgreSQL 16 in production; SQLite for local/preview (same layer) |
| AI | Google Gemini, server-side, with a TF-IDF retrieval corpus of official sources |
| Tests | 52 pytest cases (engines, API, isolation) + 39 Playwright cases on Chromium |

## The one rule that shapes everything

Money maths lives in `backend/app/engines/` — pure Python, `Decimal` only,
deterministic, unit-tested against hand-computed answers. Tax rules live in
versioned YAML with a source URL and a verification date per rate. A rule file
that is not marked `verified` is **refused**: the API returns 409 and the UI
renders "needs CA review" instead of a number.

The language model receives the computed figures as read-only ground truth and
is instructed to quote them exactly. It never adds, subtracts or derives.

## Run it locally

```bash
# backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env            # optional; defaults work
alembic upgrade head
python -m app.seed                    # realistic demo workspace
uvicorn app.main:app --reload --port 8000

# frontend (separate terminal)
cd frontend
npm install
npm run dev                           # http://localhost:5173, proxies /api
```

Open <http://localhost:5173> and press **Explore with demo data**, or sign in
with `demo@taxpilot.ai` / `TaxPilotDemo2026`.

### Single-process preview (what the delivered preview runs)

```bash
cd frontend && npm run build          # writes frontend/dist
cd ../backend && uvicorn app.main:app --port 8000
# http://127.0.0.1:8000 serves the built SPA *and* the API
```

### Docker / production

```bash
cp .env.example .env      # fill in DOMAIN, POSTGRES_PASSWORD, SECRET_KEY, FIELD_ENCRYPTION_KEY
docker compose up -d --build
```

Full sequence, including DNS and TLS: [`ops/deploy.md`](ops/deploy.md).

## Tests

```bash
cd backend && pytest                       # 52 tests
cd e2e && npx playwright install chromium webkit
npx playwright test --project=chromium     # 39 tests
npx playwright test --project=webkit       # same suite on WebKit
```

## Layout

```
backend/
  app/engines/      money, gst, income_tax, statements, categorise  <- all maths
  app/rules/        versioned YAML: in_gst/*.yaml, in_income_tax/FY*.yaml
  app/ai/           corpus, rag (TF-IDF), intent (NL -> engine call), client
  app/routers/      auth, transactions, invoices, reports, tax, chat, documents, contact, billing, meta
  alembic/          migrations
  tests/            engine known-answers, API behaviour, per-user isolation
frontend/src/
  pages/            one file per screen, all route-level code split
  components/       layout, UI kit, assistant panel
  lib/              api client, auth, formatting (Indian digit grouping), analytics
e2e/                Playwright config + specs (layout, flows)
ops/                nginx TLS config, backup/restore, DNS email, GA4, deploy runbook
docs/               launch report, CA review list, architecture, Safari checklist
```

## Honest limits

- The app **does not file returns** and is not a substitute for a CA.
- FY 2026-27 rules are deliberately unverified — the calculator refuses that year.
- Image OCR needs Tesseract in the runtime image (it is installed there).
- Payments ship as a labelled "not connected" state; Stripe test mode exists but
  needs your keys.
- Registration is open in this build; an invite flow is not implemented.

See [`docs/launch-report.md`](docs/launch-report.md) for the full checklist with
pass/fail and the steps only the business owner can take.
