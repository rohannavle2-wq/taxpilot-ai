# Safari — what to re-check by hand

Playwright ran the full 39-case suite on **Chromium**. WebKit — the engine
behind Safari — could not be exercised in this build container: it launches,
then crashes on *any* navigation, including a plain text file served by the app.
That is a host limitation (WebKitGTK inside this restricted container), not an
app finding, and it is recorded in `docs/launch-report.md` rather than hidden.

Run it on a real machine before launch:

```bash
cd e2e
npx playwright install webkit
npx playwright test --project=webkit
```

Then open the deployed site in Safari (macOS) and on an iPhone, and check the
items below. Each one is a place where WebKit genuinely differs from Chromium.

## Layout and input

- [ ] **Form fields don't zoom on focus** (iPhone). The app sets `font-size:
      16px` on inputs below 640 px for exactly this; confirm it holds, including
      the date inputs (`type="date"`) which Safari renders with its own chrome.
- [ ] **`position: sticky` header** stays put while scrolling a long dashboard
      and does not jump when the address bar collapses.
- [ ] **100vh on iOS** — the mobile drawer uses `inset-y-0`, so it should not
      be cut off by the bottom bar. Check with the keyboard open.
- [ ] **Horizontal scroll containers** (invoice table) rubber-band correctly and
      do not scroll the page instead.
- [ ] **Tap highlight** — no grey flash on buttons (`-webkit-tap-highlight-color`
      is left at default; decide whether that is acceptable).

## Rendering

- [ ] **Backdrop blur** on the header (`backdrop-blur`) — Safari supports it but
      check the fallback on older iOS.
- [ ] **SVG icons** (lucide-react) render at the right size; no clipping.
- [ ] **Charts** (Recharts/SVG) — tooltips position correctly on touch, and
      the responsive container does not collapse to 0 height on rotate.
- [ ] **Colour** — the navy header and mint accents should not shift hue; Safari
      handles colour profiles differently on wide-gamut displays.
- [ ] **Number formatting** — `Intl.NumberFormat('en-IN')` gives `₹12,34,567.89`
      in Safari 14+; confirm on the oldest iOS you intend to support.

## Downloads

- [ ] **Invoice PDF download** — `Content-Disposition: attachment` with a Blob
      URL. On iOS Safari this opens the share sheet rather than the Files app;
      confirm the filename shows as `INV-2025-041.pdf`, not a UUID.
- [ ] **Report PDF export** from `/reports` behaves the same way.

## Behaviour

- [ ] **JWT refresh** — leave the tab idle past the 30-minute access-token
      lifetime, then click something. The client refreshes and replays the
      request; confirm no redirect to `/login`.
- [ ] **localStorage** still holds the session after Safari restores a tab
      (Safari can evict storage under memory pressure; expect a login prompt,
      not a broken screen).
- [ ] **Consent banner** — the "Accept / Decline" choice persists after a
      restart of the browser.
- [ ] **AI chat `Enter` to send** — Safari sometimes treats the key differently
      in a `textarea`; `Shift+Enter` must still make a newline.

## Known Safari-specific hazards already handled in code

| Hazard | Mitigation in this codebase |
|---|---|
| iOS zoom on focused inputs | `font-size: 16px` under 640 px |
| `Intl` `en-IN` grouping | used, not hand-built string maths |
| Date input styling | minimal custom chrome, native picker |
| `100vh` | avoided; `inset-y-0` for the drawer |
| Download filename | explicit `Content-Disposition` header |
