# Architecture

## Shape

```
browser ──HTTPS──> nginx (TLS, HSTS, gzip, immutable asset cache)
                     │
                     ├── /assets/*  ──> FastAPI static (built SPA)
                     └── /api/*     ──> FastAPI ──> SQLAlchemy ──> PostgreSQL
                                          │
                                          ├── engines/   pure Decimal maths
                                          ├── rules/     versioned YAML
                                          └── ai/        Gemini + TF-IDF RAG
```

One container serves the API and the built SPA in production, so there is no
CORS surface to misconfigure and no second deploy target. In development the
Vite dev server proxies `/api` to `:8000`.

## Why the maths is separate from the model

The single most important design decision: **`app/engines/` is the only place a
rupee amount is produced.** It has no network access, no model, no randomness
and no floats.

```
question ──> ai/intent.py (regex + heuristics)
                │
                ├─ detected a calculation? ──> engines/*  ──> exact numbers
                │                                    │
                └──────────────────────────┬──────────┘
                                           ▼
                          prompt: "quote these figures exactly"
                                           ▼
                                    Gemini (prose only)
```

If the model is unreachable or unconfigured, the numbers still appear — the UI
renders the engine result with the working, minus the explanation. That is a
deliberate degradation path, not a fallback hack.

## Money

- `Decimal` everywhere, `getcontext().prec = 28`.
- Rupees quantised to 2 dp with `ROUND_HALF_UP` (the invoicing convention).
- Invoice totals rounded to the whole rupee with the adjustment recorded as its
  own line, so the PDF foots.
- CGST/SGST split: `sgst = tax − cgst`, which guarantees `cgst + sgst == tax`
  even after rounding.
- Database columns are `NUMERIC(14,2)`; SQLite stores them as text/real but the
  engine re-quantises on read, so a round-trip never drifts.

## Rules as data

`app/rules/in_income_tax/FY2025-26.yaml` and `app/rules/in_gst/*.yaml` hold
every rate with `source_url` and `verified_on`. The loader
(`app/rules/__init__.py`) refuses a file whose `verification.status` is not
`verified`, raising `RulesNotVerifiedError`, which the API maps to HTTP 409.

Consequence: **adding a financial year is a data change, not a code change**,
and an unverified year cannot leak into an answer.

## AI layer

- `ai/corpus.py` — hand-curated excerpts of official sources, each with a URL
  and publisher. Only official domains.
- `ai/rag.py` — TF-IDF + cosine similarity in pure Python (no numpy, no FAISS).
  Deterministic: the same question retrieves the same passages on every machine,
  which matters when an answer is cited back to a taxpayer. Swappable behind
  `Retriever.search` if the corpus grows.
- `ai/client.py` — Gemini `generateContent` over httpx. Key is server-side only.
  No key → `AINotConfigured` → the route returns an explicit "not configured"
  payload with the steps to fix it.
- `ai/intent.py` — turns "how much tax on 24 lakh salary" into a real engine
  call, then renders the result as a read-only block the model must quote.

## Security

| Concern | Implementation |
|---|---|
| Passwords | bcrypt, cost 12; minimum 10 chars with letter + digit enforced server-side |
| Sessions | JWT access (30 min) + refresh (14 days), separate `typ` claims, HS256 |
| Sensitive fields | GSTIN / PAN encrypted at rest with Fernet (`EncryptedString` type) |
| RBAC | `owner` / `accountant` / `viewer`, enforced by dependency (`writer`, `owner_only`) |
| Tenant isolation | every query filtered by `user_id`; a foreign id returns **404**, never 403, so ids cannot be probed |
| Audit | `audit_log` row on every financial create/update/delete, append-only |
| Rate limits | auth 10/min, AI 20/min, contact 5/min, register 5/min, per IP |
| Uploads | size cap (12 MB), content-type check, text extraction only — files are never executed |
| Headers | `nosniff`, `X-Frame-Options: DENY`, referrer policy, permissions policy, HSTS in production |
| Secrets | env only, `.env.example` documents every one; production refuses to boot with a dev `SECRET_KEY` |

Known gaps, stated plainly: rate limiting is in-process (single worker); a
multi-worker deployment needs Redis. Refresh tokens are not revocable
server-side (no deny-list). Registration is open — an invite flow is not built.

## Data model

`users` → `transactions`, `invoices` → `invoice_items`, `documents`,
`chat_messages`, `audit_log`, `contact_messages`. All child tables cascade on
user delete, so "delete my account" is a single statement when that flow lands.

## Testing strategy

1. **Engine known-answers** — expected values computed by hand from the slab
   table and written into the test as a literal, with the arithmetic in a
   comment. The test does not call the engine to derive its own expectation.
2. **API behaviour** — validation, auth, RBAC, 409 for unverified rules, PDF
   bytes (`%PDF` magic), honest degradation for chat.
3. **Isolation** — a second user must get 404 on read, write and PDF for
   another user's rows, and must not see their audit log.
4. **Playwright** — layout at 375/390/768/1280, overflow, tap targets, every
   route, head metadata, link crawl, and the end-to-end flows a customer takes.
