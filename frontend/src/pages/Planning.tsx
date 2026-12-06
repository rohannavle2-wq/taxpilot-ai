import { useEffect, useState } from 'react'
import { ArrowDownRight, ArrowUpRight, Loader2 } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { rupees } from '../lib/format'
import { track } from '../lib/analytics'
import { useAuth } from '../lib/auth'
import { Badge, Card, ErrorNote, InfoNote, NeedsReview, SectionTitle } from '../components/ui'

interface Regime {
  regime_label: string
  total_tax: string
  taxable_income: string
  deductions_applied: string
  warnings: string[]
}

const DEDUCTIONS = [
  ['80C', '80C — PF, PPF, ELSS, life insurance'],
  ['80CCD1B', '80CCD(1B) — extra NPS'],
  ['80D', '80D — health insurance'],
  ['24b', '24(b) — home loan interest'],
  ['80TTA', '80TTA — savings interest'],
] as const

export default function Planning() {
  const { user } = useAuth()
  const [form, setForm] = useState({ gross_income: '1800000', salaried: true, age: '30' })
  const [deductions, setDeductions] = useState<Record<string, string>>({})
  const [data, setData] = useState<Record<string, unknown> | null>(null)
  const [blocked, setBlocked] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [deadlines, setDeadlines] = useState<{ items: Record<string, unknown>[]; note: string } | null>(null)

  useEffect(() => {
    api.deadlines().then(setDeadlines).catch(() => undefined)
    void compare()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function compare(event?: React.FormEvent) {
    event?.preventDefault()
    setBusy(true)
    setError(null)
    setBlocked(null)
    const clean = Object.fromEntries(
      Object.entries(deductions).filter(([, value]) => value && Number(value) > 0),
    )
    try {
      const result = await api.compare({
        gross_income: form.gross_income,
        salaried: form.salaried,
        age: Number(form.age),
        financial_year: user?.financial_year || 'FY2025-26',
        deductions: Object.keys(clean).length ? clean : null,
      })
      setData(result)
      track('regime_compared')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setBlocked(err.message)
      } else {
        setError(err instanceof ApiError ? err.message : 'Could not compare regimes.')
      }
    } finally {
      setBusy(false)
    }
  }

  const oldRegime = data?.old_regime as Regime | undefined
  const newRegime = data?.new_regime as Regime | undefined
  const recommended = data?.recommended as string | undefined
  const savings = data?.savings as string | undefined

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Tax planning</h1>
        <p className="mt-0.5 text-sm text-navy-500">
          Old against new regime, deduction headroom, and the compliance calendar for{' '}
          {user?.financial_year || 'this year'}.
        </p>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="p-4 sm:p-5">
          <SectionTitle title="Your numbers" subtitle="Use your projected annual income." />
          <form className="space-y-3" onSubmit={compare}>
            <div>
              <label className="label" htmlFor="gross">
                Gross annual income (₹)
              </label>
              <input
                id="gross"
                type="number"
                min={0}
                className="input"
                value={form.gross_income}
                onChange={(e) => setForm({ ...form, gross_income: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor="age2">
                  Age
                </label>
                <input
                  id="age2"
                  type="number"
                  min={18}
                  className="input"
                  value={form.age}
                  onChange={(e) => setForm({ ...form, age: e.target.value })}
                />
              </div>
              <div className="flex items-end pb-1">
                <label className="flex items-center gap-2 text-sm text-navy-700">
                  <input
                    type="checkbox"
                    checked={form.salaried}
                    onChange={(e) => setForm({ ...form, salaried: e.target.checked })}
                    className="h-4 w-4 rounded border-navy-200 text-mint-500"
                  />
                  Salaried
                </label>
              </div>
            </div>
            <div className="space-y-1.5 rounded-lg bg-navy-50 p-3">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                Deductions (old regime only)
              </p>
              {DEDUCTIONS.map(([code, label]) => (
                <div key={code} className="flex items-center gap-2">
                  <label className="flex-1 text-xs text-navy-600" htmlFor={`d-${code}`}>
                    {label}
                  </label>
                  <input
                    id={`d-${code}`}
                    type="number"
                    min={0}
                    placeholder="0"
                    className="w-20 rounded-md border border-navy-200 px-2 py-1 text-right text-xs"
                    value={deductions[code] || ''}
                    onChange={(e) => setDeductions({ ...deductions, [code]: e.target.value })}
                  />
                </div>
              ))}
            </div>
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Compare regimes
            </button>
          </form>
        </Card>

        <div className="space-y-4 xl:col-span-2">
          {error ? <ErrorNote>{error}</ErrorNote> : null}
          {blocked ? <NeedsReview>{blocked}</NeedsReview> : null}

          {data && oldRegime && newRegime ? (
            <Card className="p-4 sm:p-5">
              <SectionTitle
                title="Old vs new regime"
                subtitle={
                  recommended
                    ? `The ${recommended === 'new_regime' ? 'new' : 'old'} regime is lower by ${rupees(savings || '0', true)}`
                    : undefined
                }
                action={<Badge tone={data.needs_ca_review ? 'warning' : 'live'}>{data.needs_ca_review ? 'needs CA review' : 'verified'}</Badge>}
              />
              <div className="grid gap-3 sm:grid-cols-2">
                {[
                  ['old_regime', oldRegime],
                  ['new_regime', newRegime],
                ].map(([key, regime]) => {
                  const r = regime as Regime
                  const best = recommended === key
                  return (
                    <div
                      key={key as string}
                      className={`rounded-xl border p-4 ${best ? 'border-mint-400 bg-mint-50/60' : 'border-navy-100'}`}
                    >
                      <div className="flex items-center justify-between">
                        <p className="text-sm font-semibold text-navy-800">{r.regime_label}</p>
                        {best ? (
                          <span className="flex items-center gap-1 text-[11px] font-bold text-mint-700">
                            <ArrowUpRight className="h-3 w-3" /> lower
                          </span>
                        ) : (
                          <span className="flex items-center gap-1 text-[11px] text-navy-500">
                            <ArrowDownRight className="h-3 w-3" /> higher
                          </span>
                        )}
                      </div>
                      <p className="mt-2 text-xl font-bold tabular-nums text-navy-900">{rupees(r.total_tax, true)}</p>
                      <p className="text-xs text-navy-500">total tax</p>
                      <dl className="mt-3 space-y-1 text-xs">
                        <div className="flex justify-between">
                          <dt className="text-navy-500">Taxable income</dt>
                          <dd className="tabular-nums font-medium">{rupees(r.taxable_income, true)}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt className="text-navy-500">Deductions applied</dt>
                          <dd className="tabular-nums font-medium">{rupees(r.deductions_applied, true)}</dd>
                        </div>
                      </dl>
                    </div>
                  )
                })}
              </div>
              <p className="mt-3 text-xs leading-relaxed text-navy-500">{String(data.explanation)}</p>
            </Card>
          ) : busy ? null : (
            <Card className="p-6 text-sm text-navy-500">
              Enter your income to see both regimes side by side. The comparison uses the same verified
              FY 2025-26 slabs as the tax calculator.
            </Card>
          )}

          <Card className="p-4 sm:p-5">
            <SectionTitle title="Compliance calendar" subtitle="Fixed due dates, with sources" />
            {deadlines ? (
              <div className="space-y-2">
                {deadlines.items.map((item) => (
                  <div
                    key={String(item.label)}
                    className="flex flex-wrap items-center justify-between gap-2 border-b border-navy-50 py-2 last:border-0"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-navy-800">{String(item.label)}</p>
                      <p className="text-xs text-navy-500">{String(item.due)}</p>
                    </div>
                    <Badge tone={item.verified ? 'live' : 'warning'}>
                      {item.verified ? 'verified' : 'confirm'}
                    </Badge>
                  </div>
                ))}
                <p className="pt-1 text-xs text-navy-500">{deadlines.note}</p>
              </div>
            ) : (
              <p className="text-sm text-navy-500">Loading…</p>
            )}
          </Card>
        </div>
      </div>

      <InfoNote>
        Planning figures are arithmetic on what you enter, not tax advice. A CA can weigh HRA, capital
        gains, business income and timing — the app deliberately does not guess those.
      </InfoNote>
    </div>
  )
}
