# Performance — measured, not asserted

Hardware: this build sandbox (shared vCPU container, loopback HTTP).
Network: two profiles — unthrottled loopback and Chrome DevTools "Slow 4G"
(1.6 Mbps down / 750 kbps up / 150 ms RTT).

## What was done

1. **Route-level code splitting** — every screen in `src/App.tsx` is a
   `React.lazy` import. The login screen ships alone; the dashboard, tax
   assistant, reports and the rest are separate chunks.
2. **Lazy charts** — Recharts (~118 KB gzip) is its own module
   (`components/charts.tsx`) loaded with `React.lazy` *after* first paint, so it
   never blocks the dashboard shell. A spinner holds the chart's height so
   there is no layout shift when it lands.
3. **Vendor split** — React and router are their own chunk
   (`manualChunks`), so a change in app code does not invalidate the framework
   bytes in the browser cache.
4. **Hashed asset caching** — nginx sets `immutable, max-age=31536000` on
   `/assets/` and `no-store` on `index.html`, so a deploy can never leave a
   visitor on stale JS.
5. **Fonts** — one family (Inter), two weights actually used, `preconnect` to
   the font host, `display=swap` so text renders immediately.

## Bundle sizes (built, `frontend/dist`)

| Chunk | Raw | Gzip |
|---|---:|---:|
| `charts` (Recharts, lazy) | 445.8 KB | **118.2 KB** |
| `react` (React + router) | 164.9 KB | **53.9 KB** |
| `index` (app shell, auth, api) | 34.0 KB | **10.5 KB** |
| `TaxAssistant` | 13.1 KB | 4.1 KB |
| `Dashboard` | 12.4 KB | 3.7 KB |
| `Reports` | 10.4 KB | 3.2 KB |
| `Invoices` | 10.2 KB | 3.2 KB |
| CSS (all) | 30.6 KB | **5.7 KB** |
| **Total JS** | 900 KB on disk | **204.6 KB gzip** |

First paint needs only `index` + `react` + CSS ≈ **70 KB gzip**. The chart
library arrives afterwards, off the critical path.

## Measured load — dashboard, authenticated, 390 px viewport

| Metric | Loopback | Slow 4G |
|---|---:|---:|
| TTFB | 5 ms | 4 ms¹ |
| First contentful paint | **107 ms** | **1,468 ms** |
| DOMContentLoaded | 85 ms | — |
| `load` event | 86 ms | 1,449 ms |
| Requests | 18 | 18 |

¹ TTFB is loopback, so it does not model real network latency; the FCP figure
under Slow 4G is the one worth reading.

**What this means in practice:** on a throttled phone the shell and KPI
skeletons paint in about 1.5 s on a 1.6 Mbps pipe, and the charts fill in after.
On a normal 4G connection this should be around 0.6–0.9 s. No number here is a
Lighthouse score claimed from a different machine — re-run `e2e/perf2.mjs`
against the deployed host for production figures.

## Known limits

- The chart chunk is the largest single file (118 KB gzip). Splitting it
  further means swapping Recharts for a smaller renderer; judged not worth the
  rewrite for a dashboard that needs it on one screen.
- Server responses are local; add a CDN in front of `/assets/` when the app is
  hosted, and the static bytes stop competing with the API.
- `pytest` and `playwright` runs are single-worker by design here; CI can
  parallelise `fullyParallel: true`.

## Re-running the measurement

```bash
cd e2e
node perf.mjs      # loopback, navigation timing + transfer sizes
node perf2.mjs     # Slow 4G profile via CDP
```
