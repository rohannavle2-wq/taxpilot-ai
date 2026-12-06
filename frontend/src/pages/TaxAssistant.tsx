import { useEffect, useState } from 'react'
import { AlertTriangle, Calculator, Receipt } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { rupees } from '../lib/format'
import { track } from '../lib/analytics'
import { useAuth } from '../lib/auth'
import { Badge, Card, ErrorNote, InfoNote, NeedsReview, SectionTitle, Spinner } from '../components/ui'

type Tab = 'income' | 'gst'

interface Step {
  label: string
  amount: string
  detail?: string
  slabs?: { from: string; to: string | null; rate_percent: string; income_in_band: string; tax: string }[]
}

const DEDUCTIONS = [
  { code: '80C', label: '80C — PF, PPF, ELSS, life insurance, principal' },
  { code: '80CCD1B', label: '80CCD(1B) — extra NPS' },
  { code: '80D', label: '80D — health insurance' },
  { code: '80TTA', label: '80TTA — savings interest' },
  { code: '24b', label: '24(b) — home loan interest' },
]

export default function TaxAssistant() {
  const { user } = useAuth()
  const [tab, setTab] = useState<Tab>('income')

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Tax Assistant</h1>
        <p className="mt-0.5 text-sm text-navy-500">
          Deterministic calculators with the full working shown. The AI explains these numbers — it
          never produces them.
        </p>
      </div>

      <div className="flex gap-1 rounded-lg bg-navy-100/70 p-1 sm:w-fit">
        {(
          [
            ['income', 'Income tax', Calculator],
            ['gst', 'GST on a transaction', Receipt],
          ] as const
        ).map(([key, label, Icon]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-md px-3 text-sm font-medium transition sm:flex-none ${
              tab === key ? 'bg-white text-navy-900 shadow-sm' : 'text-navy-600 hover:text-navy-900'
            }`}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      {tab === 'income' ? <IncomeTax user={user?.financial_year || 'FY2025-26'} /> : <GstCalculator />}
    </div>
  )
}

function IncomeTax({ user }: { user: string }) {
  const [form, setForm] = useState({
    gross_income: '1800000',
    regime: 'new_regime',
    salaried: true,
    age: '30',
    special_rate_income: '0',
    financial_year: user,
  })
  const [deductions, setDeductions] = useState<Record<string, string>>({})
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [blocked, setBlocked] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(event?: React.FormEvent) {
    event?.preventDefault()
    setBusy(true)
    setError(null)
    setBlocked(null)
    const payload: Record<string, unknown> = {
      gross_income: form.gross_income,
      regime: form.regime,
      salaried: form.salaried,
      age: Number(form.age),
      special_rate_income: form.special_rate_income || '0',
      financial_year: form.financial_year,
    }
    const clean = Object.fromEntries(
      Object.entries(deductions).filter(([, value]) => value && Number(value) > 0),
    )
    if (Object.keys(clean).length > 0 && form.regime === 'old_regime') payload.deductions = clean

    try {
      const data = await api.estimate(payload)
      setResult(data)
      track('tax_estimate_run', { regime: form.regime, year: form.financial_year })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setBlocked(err.message || 'These rules are not verified yet — needs CA review.')
      } else {
        setError(err instanceof ApiError ? err.message : 'Could not run the estimate.')
      }
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    void run()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="grid gap-4 xl:grid-cols-5">
      <Card className="p-4 sm:p-5 xl:col-span-2">
        <SectionTitle title="Your inputs" subtitle="Nothing is stored — this is a what-if calculator." />
        <form className="space-y-3.5" onSubmit={run}>
          <div>
            <label className="label" htmlFor="fy">
              Financial year
            </label>
            <select
              id="fy"
              className="input"
              value={form.financial_year}
              onChange={(e) => setForm({ ...form, financial_year: e.target.value })}
            >
              <option value="FY2025-26">FY 2025-26 (verified rules)</option>
              <option value="FY2026-27">FY 2026-27 (needs CA review)</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="income">
              Gross annual income (₹)
            </label>
            <input
              id="income"
              type="number"
              min={0}
              step="1"
              className="input"
              value={form.gross_income}
              onChange={(e) => setForm({ ...form, gross_income: e.target.value })}
              inputMode="numeric"
            />
          </div>
          <div>
            <span className="label">Tax regime</span>
            <div className="grid grid-cols-2 gap-2">
              {[
                ['new_regime', 'New regime'],
                ['old_regime', 'Old regime'],
              ].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setForm({ ...form, regime: value })}
                  className={`min-h-[44px] rounded-lg border px-3 text-sm font-medium ${
                    form.regime === value
                      ? 'border-mint-500 bg-mint-50 text-mint-700'
                      : 'border-navy-200 bg-white text-navy-600 hover:border-navy-500'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="age">
                Age
              </label>
              <input
                id="age"
                type="number"
                min={18}
                max={120}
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
                Salary income
              </label>
            </div>
          </div>

          {form.regime === 'old_regime' ? (
            <div className="space-y-2 rounded-lg bg-navy-50 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-navy-500">
                Deductions claimed
              </p>
              {DEDUCTIONS.map((deduction) => (
                <div key={deduction.code} className="flex items-center gap-2">
                  <label className="flex-1 text-xs text-navy-600" htmlFor={deduction.code}>
                    {deduction.label}
                  </label>
                  <input
                    id={deduction.code}
                    type="number"
                    min={0}
                    placeholder="0"
                    className="w-24 rounded-md border border-navy-200 px-2 py-1.5 text-right text-xs"
                    value={deductions[deduction.code] || ''}
                    onChange={(e) => setDeductions({ ...deductions, [deduction.code]: e.target.value })}
                  />
                </div>
              ))}
            </div>
          ) : (
            <InfoNote>
              The new regime under section 115BAC does not allow 80C, 80D, HRA or home-loan interest.
              Only the standard deduction applies.
            </InfoNote>
          )}

          <button type="submit" className="btn-primary w-full" disabled={busy}>
            {busy ? 'Calculating…' : 'Estimate my tax'}
          </button>
        </form>
      </Card>

      <div className="space-y-4 xl:col-span-3">
        {error ? <ErrorNote>{error}</ErrorNote> : null}
        {blocked ? <NeedsReview>{blocked}</NeedsReview> : null}
        {result ? <EstimateResult data={result} /> : busy ? <Card><Spinner label="Running the slab calculation" /></Card> : null}
      </div>
    </div>
  )
}

function EstimateResult({ data }: { data: Record<string, unknown> }) {
  const steps = (data.steps as Step[]) || []
  const warnings = (data.warnings as string[]) || []
  const source = data.rule_source as { title?: string; url?: string } | undefined

  return (
    <Card className="overflow-hidden">
      <div className="border-b border-navy-100 bg-navy-50/60 px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
              {String(data.financial_year)} · {String(data.regime_label)}
            </p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">{rupees(String(data.total_tax), true)}</p>
            <p className="text-xs text-danger-500 text-navy-500">
              Total tax payable · effective rate {String(data.effective_rate_percent)}%
            </p>
          </div>
          <Badge tone={data.needs_ca_review ? 'warning' : 'live'}>
            {data.needs_ca_review ? 'needs CA review' : 'verified rules'}
          </Badge>
        </div>
      </div>

      <div className="divide-y divide-navy-50">
        {steps.map((step) => (
          <div key={step.label} className="px-4 py-2.5 sm:px-5">
            <div className="flex items-baseline justify-between gap-3">
              <div className="min-w-0">
                <p className="text-sm font-medium text-navy-800">{step.label}</p>
                {step.detail ? <p className="mt-0.5 text-xs text-navy-500">{step.detail}</p> : null}
              </div>
              <p className="shrink-0 tabular-nums text-sm font-semibold text-navy-800">
                {rupees(step.amount, true)}
              </p>
            </div>
            {step.slabs && step.slabs.length > 0 ? (
              <div className="mt-2 overflow-hidden rounded-lg border border-navy-100">
                <table className="w-full text-xs">
                  <thead className="bg-navy-50">
                    <tr>
                      <th className="th !py-1.5">Band</th>
                      <th className="th !py-1.5 text-right">Rate</th>
                      <th className="th !py-1.5 text-right">Income</th>
                      <th className="th !py-1.5 text-right">Tax</th>
                    </tr>
                  </thead>
                  <tbody>
                    {step.slabs.map((slab, index) => (
                      <tr key={index} className="border-t border-navy-50">
                        <td className="td !py-1.5 text-navy-600">
                          {rupees(slab.from, true)} – {slab.to ? rupees(slab.to, true) : 'above'}
                        </td>
                        <td className="td !py-1.5 text-right">{slab.rate_percent}%</td>
                        <td className="td !py-1.5 text-right tabular-nums">{rupees(slab.income_in_band, true)}</td>
                        <td className="td !py-1.5 text-right tabular-nums">{rupees(slab.tax, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        ))}
      </div>

      {warnings.length > 0 ? (
        <div className="space-y-2 border-t border-navy-100 bg-amber-50/60 px-4 py-3 sm:px-5">
          {warnings.map((warning) => (
            <p key={warning} className="flex gap-2 text-xs leading-relaxed text-amber-900">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
              {warning}
            </p>
          ))}
        </div>
      ) : null}

      <div className="border-t border-navy-100 px-4 py-3 text-xs text-navy-500 sm:px-5">
        Rules: {String(data.financial_year)}, verified {String(data.verified_on)}.
        {source?.url ? (
          <>
            {' '}
            <a href={source.url} target="_blank" rel="noopener noreferrer" className="link">
              {source.title}
            </a>
          </>
        ) : null}{' '}
        This is an estimate for planning, not a filed return.
      </div>
    </Card>
  )
}

function GstCalculator() {
  const [form, setForm] = useState({
    amount: '45000',
    gst_rate: '18',
    is_interstate: false,
    description: 'Consulting services',
    price_includes_gst: false,
  })
  const [result, setResult] = useState<Record<string, string> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [suggestion, setSuggestion] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(event?: React.FormEvent) {
    event?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const data = await api.gstCalculate({
        amount: form.amount,
        gst_rate: form.gst_rate || null,
        is_interstate: form.is_interstate,
        description: form.description,
        price_includes_gst: form.price_includes_gst,
      })
      setResult(data)
      track('gst_calculated', { interstate: form.is_interstate })
    } catch (err) {
      setResult(null)
      setError(err instanceof ApiError ? err.message : 'Could not calculate GST.')
    } finally {
      setBusy(false)
    }
  }

  async function suggest() {
    try {
      const data = await api.gstSuggest(form.description)
      setSuggestion(data)
    } catch {
      setSuggestion(null)
    }
  }

  return (
    <div className="grid gap-4 xl:grid-cols-5">
      <Card className="p-4 sm:p-5 xl:col-span-2">
        <SectionTitle title="Transaction" subtitle="GST is split by place of supply, not by your address." />
        <form className="space-y-3.5" onSubmit={run}>
          <div>
            <label className="label" htmlFor="amount">
              Amount (₹)
            </label>
            <input
              id="amount"
              type="number"
              min={1}
              step="0.01"
              className="input"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="rate">
                GST rate (%)
              </label>
              <select
                id="rate"
                className="input"
                value={form.gst_rate}
                onChange={(e) => setForm({ ...form, gst_rate: e.target.value })}
              >
                <option value="0">0%</option>
                <option value="0.25">0.25%</option>
                <option value="3">3%</option>
                <option value="5">5%</option>
                <option value="18">18%</option>
                <option value="40">40%</option>
                <option value="">Not sure</option>
              </select>
            </div>
            <div className="flex items-end pb-1">
              <label className="flex items-center gap-2 text-sm text-navy-700">
                <input
                  type="checkbox"
                  checked={form.is_interstate}
                  onChange={(e) => setForm({ ...form, is_interstate: e.target.checked })}
                  className="h-4 w-4 rounded border-navy-200 text-mint-500"
                />
                Inter-state
              </label>
            </div>
          </div>
          <div>
            <label className="label" htmlFor="desc">
              What is it?
            </label>
            <div className="flex gap-2">
              <input
                id="desc"
                className="input"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
              <button type="button" className="btn-ghost shrink-0 px-3 text-xs" onClick={suggest}>
                Suggest
              </button>
            </div>
            {suggestion ? (
              <p className="mt-1.5 text-xs leading-relaxed text-navy-500">
                {suggestion.found
                  ? `Advisory: ${String(suggestion.label)} is often ${String(suggestion.rate)}% (HSN/SAC ${String(
                      suggestion.hsn_sac,
                    )}). Confirm before invoicing.`
                  : String(suggestion.message)}
              </p>
            ) : null}
          </div>
          <label className="flex items-center gap-2 text-sm text-navy-700">
            <input
              type="checkbox"
              checked={form.price_includes_gst}
              onChange={(e) => setForm({ ...form, price_includes_gst: e.target.checked })}
              className="h-4 w-4 rounded border-navy-200 text-mint-500"
            />
            Amount already includes GST
          </label>
          <button type="submit" className="btn-primary w-full" disabled={busy}>
            {busy ? 'Calculating…' : 'Calculate GST'}
          </button>
        </form>
      </Card>

      <div className="space-y-4 xl:col-span-3">
        {error ? <ErrorNote>{error}</ErrorNote> : null}
        {result ? (
          <Card className="p-4 sm:p-5">
            <SectionTitle title="Result" subtitle={result.supply_type} />
            <dl className="divide-y divide-navy-50">
              {[
                ['Taxable value', result.taxable_value],
                [`CGST (${Number(result.gst_rate) / 2}%)`, result.cgst],
                [`SGST (${Number(result.gst_rate) / 2}%)`, result.sgst],
                ['IGST', result.igst],
                ['Total tax', result.total_tax],
              ].map(([label, value]) => (
                <div key={label} className="flex items-baseline justify-between py-2">
                  <dt className="text-sm text-navy-600">{label}</dt>
                  <dd className="tabular-nums text-sm font-medium text-navy-800">{rupees(value, true)}</dd>
                </div>
              ))}
              <div className="flex items-baseline justify-between py-2.5">
                <dt className="text-sm font-semibold text-navy-900">Invoice total</dt>
                <dd className="tabular-nums text-lg font-bold text-mint-600">{rupees(result.total, true)}</dd>
              </div>
            </dl>
            {result.needs_ca_review === 'true' ? <NeedsReview>{result.warnings}</NeedsReview> : null}
            <p className="mt-3 text-xs text-navy-500">
              Rate applied: {result.gst_rate}% · schedule in force on the transaction date. Check the
              HSN/SAC before issuing a tax invoice.
            </p>
          </Card>
        ) : (
          <Card className="p-6 text-sm text-navy-500">
            Enter an amount and a rate. If you leave the rate blank, the app will only use an advisory
            mapping and will flag the result.
          </Card>
        )}
      </div>
    </div>
  )
}
