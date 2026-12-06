import { useEffect, useState, type ReactNode } from 'react'
import { AlertTriangle, Info, PlugZap, X } from 'lucide-react'
import { getConsent, setConsent, analyticsConfigured } from '../lib/analytics'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`card ${className}`}>{children}</div>
}

export function SectionTitle({
  title,
  subtitle,
  action,
}: {
  title: string
  subtitle?: string
  action?: ReactNode
}) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 className="text-base font-semibold text-navy-800">{title}</h2>
        {subtitle ? <p className="mt-0.5 text-sm text-navy-500">{subtitle}</p> : null}
      </div>
      {action}
    </div>
  )
}

export function KpiCard({
  label,
  value,
  hint,
  tone = 'default',
  status,
}: {
  label: string
  value: string
  hint?: string
  tone?: 'default' | 'positive' | 'warning'
  status?: ReactNode
}) {
  const valueTone =
    tone === 'positive' ? 'text-mint-600' : tone === 'warning' ? 'text-amber-700' : 'text-navy-800'
  return (
    <div className="card p-4 sm:p-5">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">{label}</p>
        {status}
      </div>
      <p className={`mt-2 text-xl font-bold tabular-nums sm:text-2xl ${valueTone}`}>{value}</p>
      {hint ? <p className="mt-1 text-xs leading-snug text-navy-500">{hint}</p> : null}
    </div>
  )
}

const BADGE_STYLES: Record<string, string> = {
  live: 'bg-mint-50 text-mint-600 ring-mint-100',
  paid: 'bg-mint-50 text-mint-600 ring-mint-100',
  sent: 'bg-blue-50 text-blue-700 ring-blue-100',
  draft: 'bg-navy-50 text-navy-600 ring-navy-100',
  overdue: 'bg-red-50 text-red-700 ring-red-100',
  income: 'bg-mint-50 text-mint-600 ring-mint-100',
  expense: 'bg-amber-50 text-amber-700 ring-amber-100',
  not_configured: 'bg-navy-50 text-navy-500 ring-navy-100',
  partial: 'bg-amber-50 text-amber-700 ring-amber-100',
  test: 'bg-purple-50 text-purple-700 ring-purple-100',
  neutral: 'bg-navy-50 text-navy-600 ring-navy-100',
  warning: 'bg-amber-50 text-amber-800 ring-amber-100',
}

export function Badge({
  children,
  tone = 'neutral',
}: {
  children: ReactNode
  tone?: keyof typeof BADGE_STYLES | string
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${
        BADGE_STYLES[tone] ?? BADGE_STYLES.neutral
      }`}
    >
      {children}
    </span>
  )
}

export function NeedsReview({ children }: { children?: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <p>{children ?? 'Needs CA review — this figure is not verified for this financial year.'}</p>
    </div>
  )
}

/** A feature that cannot work on this deployment: says so and what it needs. */
export function NotConnected({ title, needs }: { title: string; needs: string }) {
  return (
    <div className="rounded-lg border border-dashed border-navy-200 bg-navy-50/60 px-4 py-6 text-center">
      <PlugZap className="mx-auto h-5 w-5 text-navy-500" aria-hidden />
      <p className="mt-2 text-sm font-semibold text-navy-700">{title}</p>
      <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-navy-500">{needs}</p>
    </div>
  )
}

export function InfoNote({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-lg bg-navy-50 px-3 py-2.5 text-xs leading-relaxed text-navy-600">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  )
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center py-10 text-sm text-navy-500" role="status">
      <span className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-navy-200 border-t-mint-500" />
      {label}…
    </div>
  )
}

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string
  body: string
  action?: ReactNode
}) {
  return (
    <div className="px-4 py-12 text-center">
      <p className="text-sm font-semibold text-navy-700">{title}</p>
      <p className="mx-auto mt-1 max-w-sm text-sm text-navy-500">{body}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-800">
      {children}
    </div>
  )
}

export function Modal({
  open,
  onClose,
  title,
  children,
  wide = false,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  wide?: boolean
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = previous
    }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-navy-900/40 p-0 sm:items-center sm:p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:rounded-2xl ${
          wide ? 'sm:max-w-3xl' : 'sm:max-w-lg'
        }`}
      >
        <div className="mb-4 flex items-center justify-between gap-4">
          <h3 className="text-base font-semibold text-navy-800">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-navy-500 hover:bg-navy-50"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

/** Consent banner. Analytics stays off until the visitor opts in. */
export function ConsentBanner() {
  const [consent, setLocalConsent] = useState(getConsent())
  if (consent !== 'unset' || !analyticsConfigured()) return null
  return (
    <div className="fixed inset-x-0 bottom-0 z-40 border-t border-navy-100 bg-white/95 px-4 py-3 backdrop-blur">
      <div className="mx-auto flex max-w-5xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-xs leading-relaxed text-navy-600">
          We would like to use Google Analytics to understand which features are useful. No
          analytics is loaded until you accept. See the{' '}
          <a className="link" href="/privacy">
            privacy notice
          </a>
          .
        </p>
        <div className="flex shrink-0 gap-2">
          <button
            type="button"
            className="btn-ghost !min-h-[38px] px-3 text-xs"
            onClick={() => {
              setConsent('denied')
              setLocalConsent('denied')
            }}
          >
            Decline
          </button>
          <button
            type="button"
            className="btn-primary !min-h-[38px] px-3 text-xs"
            onClick={() => {
              setConsent('granted')
              setLocalConsent('granted')
            }}
          >
            Accept analytics
          </button>
        </div>
      </div>
    </div>
  )
}
