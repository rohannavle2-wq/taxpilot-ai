// GA4 behind VITE_GA_MEASUREMENT_ID, gated on consent.
//
// No script is injected and nothing is sent until the visitor accepts
// analytics in the cookie banner. The measurement ID is baked at build time,
// so an unset ID is a silent no-op rather than a broken tag.

declare global {
  interface Window {
    dataLayer?: unknown[]
    gtag?: (...args: unknown[]) => void
  }
}

const MEASUREMENT_ID = import.meta.env.VITE_GA_MEASUREMENT_ID as string | undefined
const CONSENT_KEY = 'taxpilot.analytics-consent'

export type Consent = 'granted' | 'denied' | 'unset'

export function analyticsConfigured(): boolean {
  return Boolean(MEASUREMENT_ID && MEASUREMENT_ID.startsWith('G-'))
}

export function getConsent(): Consent {
  const value = localStorage.getItem(CONSENT_KEY)
  return value === 'granted' || value === 'denied' ? value : 'unset'
}

export function setConsent(consent: 'granted' | 'denied'): void {
  localStorage.setItem(CONSENT_KEY, consent)
  window.dispatchEvent(new Event('taxpilot:consent'))
  if (consent === 'granted') loadTag()
}

let loaded = false

function loadTag(): void {
  if (loaded || !analyticsConfigured()) return
  loaded = true
  const id = MEASUREMENT_ID as string

  const script = document.createElement('script')
  script.async = true
  script.src = `https://www.googletagmanager.com/gtag/js?id=${id}`
  document.head.appendChild(script)

  window.dataLayer = window.dataLayer || []
  window.gtag = function gtag(...args: unknown[]) {
    window.dataLayer!.push(args)
  }
  window.gtag('js', new Date())
  window.gtag('consent', 'default', { analytics_storage: 'granted' })
  window.gtag('config', id, { send_page_view: false })
}

export function initAnalytics(): void {
  if (getConsent() === 'granted') loadTag()
}

/**
 * Event map — keep this list in sync with ops/ga4/event-map.md.
 * Called from real user actions only; never on page load for engagement.
 */
export type AnalyticsEvent =
  | 'sign_up'
  | 'login'
  | 'demo_started'
  | 'invoice_created'
  | 'invoice_pdf_downloaded'
  | 'transaction_created'
  | 'report_pdf_downloaded'
  | 'tax_estimate_run'
  | 'regime_compared'
  | 'gst_calculated'
  | 'ai_question_asked'
  | 'document_uploaded'
  | 'contact_submitted'
  | 'checkout_started'

export function track(event: AnalyticsEvent, params: Record<string, unknown> = {}): void {
  if (!analyticsConfigured() || getConsent() !== 'granted' || !window.gtag) return
  window.gtag('event', event, { ...params, app: 'taxpilot' })
}
