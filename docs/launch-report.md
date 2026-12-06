# TaxPilot AI — launch report

**Build date:** 6 December 2026 · **Branch:** `main` · **Repo:** `~/repos/taxpilot-ai`
**Preview:** running locally, `[preview:…]` link alongside this report
**Database the preview runs on:** SQLite (zero-setup). **PostgreSQL 16 was also
migrated, seeded and run end-to-end** — the full 39-case Playwright suite passes
against it. Switching is one environment variable.

---

## 1. What was built

A working MVP of the AI accounting and India-taxation product described in the
spec, in the spec's build order:

| # | Feature | State | Notes |
|---|---|---|---|
| 1 | Dashboard | **Working** | 4 KPI cards, income vs expense chart, GST panel, recent transactions/invoices, embedded assistant |
| 2 | Auth + DB | **Working** | JWT access+refresh, bcrypt, RBAC (owner/accountant/viewer), Alembic migration, seeded demo workspace |
| 3 | Accounting + tax engines | **Working** | GST, income tax (both regimes), ITC, P&L, balance sheet, cash flow, categorisation, anomaly detection |
| 4 | AI + RAG | **Working, unconfigured** | Full code path; without `GEMINI_API_KEY` the chat shows a real "not configured" state and still returns engine numbers |
| 5 | Documents + OCR | **Working** | PDF text layer via pdfplumber, images via Tesseract; field extraction with "what's missing" output |
| 6 | Reports + PDFs | **Working** | P&L / balance sheet / GST exports, GST invoice PDFs with amount-in-words |
| 7 | Tests | **Passing** | 52 pytest + 39 Playwright (Chromium) |

### The one architectural rule

No rupee amount ever comes from the language model. `backend/app/engines/` is
pure Python, `Decimal` only, with no network access. The model receives the
computed figures as read-only ground truth and may only quote them.

Energy went into making that rule *visible*: every estimate shows its slab
working, every rate cites a source with a verification date, and an unverified
year refuses to produce a number at all.

---

## 2. Pre-launch checklist — result per item

| # | Item | Result | Evidence |
|---|---|---|---|
| 1 | Mobile 375/390/768/1280, overflow, tap targets, tables | **Pass** | Playwright at all four widths asserts `scrollWidth − clientWidth ≤ 1px`; tap-target sweep ≥ 40 px; dashboard and invoices render as stacked cards under 640 px |
| 2 | Links crawl + 404 page | **Pass** | Test walks every in-app `href` across five pages and asserts no 4xx; unknown routes render a styled 404 |
| 3 | Contact form | **Pass** | Page + `POST /api/contact` + server-side validation + rate limit + honeypot + DB row + structured log; end-to-end Playwright test passes |
| 4 | Speed: splitting, lazy charts, bundle sizes, measured load | **Pass** | Route-level `React.lazy`, charts in their own lazy chunk, vendor split. Total JS 204.6 KB gzip; first paint needs ~70 KB. FCP 107 ms loopback / **1,468 ms on Slow 4G** |
| 5 | HTTPS padlock | **Config shipped, not live** | `Dockerfile`, `docker-compose.yml`, `ops/nginx/taxpilot.conf` with TLS 1.2/1.3, HSTS, OCSP stapling, ACME challenge + certbot service. **No host or domain was provided, so nothing is claimed to be live.** |
| 6 | Chrome + Safari | **Partial — Chromium pass, WebKit blocked** | 39/39 on Chromium. WebKit crashes on *any* navigation inside this sandbox (even a static text file) — a host limitation, not an app finding. Suite is committed and runnable; manual Safari list in `docs/safari-checklist.md` |
| 7 | Typos, `lang="en-IN"`, ₹ Indian grouping | **Pass** | `lang="en-IN"` on `<html>`; all money through `Intl.NumberFormat('en-IN')` → `₹12,34,567.89`; every user-facing string extracted and read; fixed "Counterparty" → "Party", normalised "AI Accountant" |
| 8 | Domain email DNS | **Delivered as a checklist** | `ops/dns/domain-email.md` — exact MX/SPF/DKIM/DMARC for Google Workspace and Zoho, in publish order, with `dig` verification commands |
| 9 | Google Analytics 4 | **Wired, inert** | `VITE_GA_MEASUREMENT_ID` read at build time; **no script loads until consent**; 14-event map in `ops/ga4/setup.md` and `src/lib/analytics.ts` |
| 10 | Submit to Google | **Pass** | `sitemap.xml`, `robots.txt` (API and private routes disallowed), canonical link, JSON-LD `Organization` + `WebSite` + `SoftwareApplication`, Search Console steps in §4 below |
| 11 | Link preview | **Pass** | OG + Twitter card on the document head; generated 1200×630 `og-image.png`; a test asserts the head tags **and** decodes the PNG header to confirm 1200×630 |
| 12 | Backups | **Pass — drill run** | `pg_dump -Fc` nightly cron with 7-daily + 4-weekly retention and `pg_restore -l` verification; **restore into a fresh database executed and row counts matched exactly** (details §3) |
| 13 | Payment page | **Pass** | Billing page with three plans; state is `off` → clearly labelled "Payments are not connected" with disabled buttons that say why; Stripe **test-mode** checkout implemented and gated by env |

---

## 3. The restore drill (actually run)

```
$ BACKUP_DIR=/tmp/taxpilot-backups ./ops/backup/backup.sh
[2026-12-06T05:37:36Z] dumping taxpilot to .../taxpilot-20261206T053736Z.dump
[2026-12-06T05:37:36Z] ok: .../taxpilot-20261206T053736Z.dump (24K)
[2026-12-06T05:37:36Z] done. dailies=1 weeklies=1

$ ./ops/backup/restore.sh .../taxpilot-20261206T053736Z.dump
restoring into fresh database taxpilot_restore_20261206053743
--- row counts in taxpilot_restore_20261206053743 ---
users|1   transactions|58   invoices|6   invoice_items|8   audit_log|2   alembic_version|1
```

Source database at the same moment: `users|1 transactions|58 invoices|6
invoice_items|8 audit_log|2 alembic_version|1` — **identical**. The drill
database was dropped afterwards.

Restore therefore works, and the script refuses to run without a typed
confirmation when restoring over the live database.

**Provider snapshots — you must enable these** (they are not something the app
can do):

- **DigitalOcean:** Databases → your cluster → Settings → *Trusted sources* on,
  then *Backups* → Enable (daily, 7-day retention). Managed failover is a paid
  add-on.
- **AWS RDS:** `BackupRetentionPeriod=7`, `PreferredBackupWindow=02:00-02:30`
  UTC, and enable *Automated minor version upgrade*. Add a manual snapshot
  before each deploy.
- **Hetzner / bare VM:** the cron in `ops/backup/` is your backup; also enable
  the provider's weekly server snapshot as a second line.

---

## 4. Steps only you can take

These need an account, a domain, a payment method or a legal identity. The app
cannot do them and does not pretend to.

### Host and domain — the padlock

1. Buy the domain (registrar of your choice) and point it at the server:
   `A @ → <IPv4>`, `A www → <IPv4>`, wait for `dig +short A yourdomain`.
2. Provision a Linux host (2 vCPU / 4 GB is comfortable), install Docker +
   compose plugin.
3. `git clone` the repo, `cp .env.example .env`.
4. Generate the two secrets and paste them into `.env`:
   `SECRET_KEY` (`secrets.token_urlsafe(48)`) and `FIELD_ENCRYPTION_KEY`
   (`Fernet.generate_key()`). **Back up the Fernet key** — without it the
   encrypted GSTIN/PAN columns are unrecoverable.
5. Set `DOMAIN`, `POSTGRES_PASSWORD`, `ENV=production`, `ACME_EMAIL`.
6. `docker compose up -d proxy && docker compose run --rm certbot && docker compose up -d --build`.
7. Open `https://yourdomain` and confirm the padlock and `HTTP/2 200`.
   Full sequence: `ops/deploy.md`.

### Google account items

- **GA4 property** — 5 steps in `ops/ga4/setup.md`; ends with a `G-XXXXXXXXXX`
  ID that goes into `VITE_GA_MEASUREMENT_ID` at build time.
- **Search Console** — add the property, verify by DNS TXT (the same zone you
  already control), submit `https://yourdomain/sitemap.xml`, request indexing
  for `/`. Then watch *Pages* for a week.
- **Google Workspace mailboxes** — see the DNS checklist; the DKIM key is
  generated inside the admin console, which needs your login.

### Stripe

- Create the account, complete KYC (business PAN, bank account).
- Test mode first: copy `sk_test_…` and a recurring test price ID into `.env`
  with `STRIPE_MODE=test`; walk the flow with card `4242 4242 4242 4242`.
- Going live is a separate, deliberate change: live keys, a registered webhook
  endpoint, GST on your own subscription invoices, and RBI-compliant recurring
  mandates. **The app ships with `STRIPE_MODE=off` and cannot take a live
  charge as delivered.**

### Other

- **CA sign-off** on the rules — `docs/NEEDS-CA-REVIEW.md` has a sign-off sheet
  and lists exactly what blocks what.
- **Gemini API key** — Google AI Studio; paste into `GEMINI_API_KEY`. Until
  then the chat's "not configured" state is what customers see, which is
  honest but not launch-ready.
- **Email delivery** — an SMTP relay (Postmark, SES, Zoho) with your domain's
  DKIM. The contact form stores every message regardless.

---

## 5. What is stubbed, and why

| Thing | State | Why it is this way |
|---|---|---|
| **AI chat** | Fully implemented, **unconfigured** | No API key exists in this environment. Ships with a real "not configured" state rather than a broken widget. Add `GEMINI_API_KEY` and it works. |
| **Payments** | Labelled "not connected"; Stripe test path coded | Live charges need your Stripe account and KYC. A fake "Pay" button would be worse than an honest one. |
| **WebKit / Safari** | Suite written, cannot run here | WebKitGTK crashes on navigation in this container. Committed and runnable elsewhere; manual list provided. |
| **Postgres in the preview** | SQLite for the preview, Postgres verified | SQLite survives a sandbox restart more reliably for a long-lived preview. Both paths were migrated, seeded and tested. |
| **FY 2026-27 rules** | Refused by design | Finance Act 2026 was not verifiable from here. The engine returns 409 and the UI shows "needs CA review" — the behaviour the spec asks for. |
| **Email sending** | Stored, not sent | Needs your relay credentials. Storing + logging is real; pretending to send is not. |
| **Invite flow / teams** | Not built | RBAC roles exist and are enforced; the invite UI needs an email provider first. |
| **GST returns filing** | Not built | Out of MVP scope; the app summarises, it does not file. |
| **`git push` to a remote** | Not done | No Git remote or credentials in this environment. Commits are on `main`; a `git bundle` is delivered alongside so you can push in one command: `git clone taxpilot-ai.bundle taxpilot-ai && cd taxpilot-ai && git remote add origin <your repo> && git push -u origin main`. |

---

## 6. Numbers you can hold me to

- **52** pytest cases, all passing. Includes hand-computed known answers per
  engine: e.g. ₹20,00,000 salary → ₹1,92,400 tax (new regime); ₹15,00,000 with
  80C → ₹2,10,600 old vs ₹97,500 new; 999 @ 5 % splits CGST/SGST to the paisa.
- **39** Playwright cases, all passing on Chromium, run twice: once on SQLite,
  once on PostgreSQL.
- **GST arithmetic** is validated against the string of rates actually in force
  on the transaction date — an invoice dated 2024 accepts 12 %, one dated today
  rejects it. That is tested.
- **Per-user isolation** is tested from the attacker's side: read, write, delete,
  PDF download and audit-log access all return 404 for another user's rows.
- **Audit log** covers every financial create, update and delete, and is
  append-only by construction (no update path in the API).

---

## 7. Run commands

```bash
# local development
cd backend && pip install -r requirements.txt && alembic upgrade head
python -m app.seed && uvicorn app.main:app --reload --port 8000   # API :8000
cd frontend && npm install && npm run dev                          # UI :5173

# single-process preview (what the delivered link runs)
cd frontend && npm run build && cd ../backend && uvicorn app.main:app --port 8000

# tests
cd backend && pytest
cd e2e && npx playwright test --project=chromium

# production
docker compose up -d --build
```

Demo login: `demo@taxpilot.ai` / `TaxPilotDemo2026` (or the "Explore with demo
data" button).

---

## 8. What I would do next, in order

1. CA sign-off on the FY 2025-26 table, then unlock FY 2026-27 by filling its
   YAML — that is a data change, not a code change.
2. Deploy to a real host the first week; the padlock and the DNS mail records
   are the two things that cannot be verified from here.
3. Add `GEMINI_API_KEY` and review ten real answers against the corpus before
   letting customers see them.
4. Invite flow + refresh-token revocation, then Redis-backed rate limiting when
   you go beyond a single worker.
5. Only then turn on Stripe — after GST registration for your own invoices.
