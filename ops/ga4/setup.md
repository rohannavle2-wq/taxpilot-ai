# Google Analytics 4 — setup, consent and event map

The tag is wired but inert: `VITE_GA_MEASUREMENT_ID` is read at **build time**,
and no script loads until the visitor accepts analytics in the consent banner
(`src/lib/analytics.ts`). An empty ID is a silent no-op, never a broken tag.

## 1. Create the property (5 steps, needs your Google account)

1. Go to <https://analytics.google.com> → **Admin** (gear, bottom left).
2. **Create → Property**. Name it `TaxPilot`, set timezone **India (GMT+5:30)**
   and currency **INR**.
3. Choose **Web** as the platform, enter `https://taxpilot.example.com`
   (your real domain), and name the stream `TaxPilot Web`.
4. Copy the **Measurement ID** — it looks like `G-XXXXXXXXXX`.
5. Turn on **Enhanced measurement** but leave *Site search* off (the app has no
   query-string pages); enable *File downloads* (invoice PDFs are a real signal).

## 2. Where the ID goes

```bash
# local dev
echo 'VITE_GA_MEASUREMENT_ID=G-XXXXXXXXXX' >> frontend/.env.local

# docker build (baked into the bundle)
VITE_GA_MEASUREMENT_ID=G-XXXXXXXXXX docker compose build app
```

The ID is public by design — it is visible in the page source. It is **not** a
secret. Do not put it in the backend `.env`.

## 3. Consent behaviour

| Visitor state | What happens |
|---|---|
| No choice yet | No GA script, no cookies, no data. Banner shown. |
| **Accept** | Script injected, `analytics_storage: granted`, events start. |
| **Decline** | Nothing loads, ever, for that browser. |
| Withdrew (clear site data) | Banner returns on next visit. |

This is consent-mode by construction rather than by configuration: the tag
cannot fire before the click because it is not in the document.

## 4. Event map

Every event carries `app: "taxpilot"` plus the parameters below. Implemented
list is in `frontend/src/lib/analytics.ts` (`AnalyticsEvent`).

| Event | Fires when | Parameters | Why it matters |
|---|---|---|---|
| `sign_up` | account created | — | top of funnel |
| `login` | successful sign-in | — | return rate |
| `demo_started` | "Explore with demo data" | — | best early signal of intent |
| `transaction_created` | an entry is saved | `kind` | activation |
| `invoice_created` | invoice created | `gst` (bool) | core value moment |
| `invoice_pdf_downloaded` | PDF button | — | proof the invoice was usable |
| `report_pdf_downloaded` | report export | `report` | accountant hand-off |
| `tax_estimate_run` | estimate computed | `regime`, `year` | engagement with tax |
| `regime_compared` | planning comparison | — | planning adoption |
| `gst_calculated` | GST calculator run | `interstate` | quick-win usage |
| `ai_question_asked` | chat message sent | `configured` | AI adoption; `false` means the not-configured path was used |
| `document_uploaded` | file uploaded | `type` | OCR usage |
| `contact_submitted` | contact form sent | — | lead intent |
| `checkout_started` | billing button | `plan`, `mode` | monetisation |

## 5. Mark conversions

In GA4 → **Admin → Events → Create event** (or mark as key event):
`sign_up`, `invoice_created`, `contact_submitted`, `checkout_started`.
`demo_started` is worth tracking as a key event too — it is the closest proxy
for "understood the product".

## 6. Verify it actually works

1. Open the site in an incognito window, accept the banner.
2. GA4 → **Reports → Realtime**. You should see 1 active user.
3. Run `invoice_created` (create an invoice) and watch it appear within ~30s.
4. **Decline** in a fresh incognito window and confirm in DevTools → Network
   that no request to `googletagmanager.com` happens at all.

## 7. What only you can do

Create the property and copy the measurement ID (it needs your Google login).
Everything after that is a build variable.
