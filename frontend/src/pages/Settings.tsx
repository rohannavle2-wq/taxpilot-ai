import { useEffect, useState } from 'react'
import { Check, Loader2 } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { shortDate } from '../lib/format'
import { Badge, Card, ErrorNote, InfoNote, SectionTitle, Spinner } from '../components/ui'

interface Capability {
  id: string
  label: string
  state: string
  note?: string | null
}

export default function Settings() {
  const { user, refreshUser } = useAuth()
  const [form, setForm] = useState({
    full_name: '',
    business_name: '',
    gstin: '',
    pan: '',
    state_code: '27',
    financial_year: 'FY2025-26',
  })
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [caps, setCaps] = useState<Capability[] | null>(null)
  const [rules, setRules] = useState<Record<string, unknown> | null>(null)
  const [audit, setAudit] = useState<Record<string, unknown>[]>([])

  useEffect(() => {
    if (!user) return
    setForm({
      full_name: user.full_name,
      business_name: user.business_name || '',
      gstin: user.gstin || '',
      pan: '',
      state_code: user.state_code,
      financial_year: user.financial_year,
    })
  }, [user])

  useEffect(() => {
    api.capabilities().then((d) => setCaps(d.features)).catch(() => undefined)
    api.rules().then(setRules).catch(() => undefined)
    api.audit().then((d) => setAudit(d.items)).catch(() => undefined)
  }, [])

  async function save(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      await api.updateMe({
        full_name: form.full_name,
        business_name: form.business_name || null,
        gstin: form.gstin || null,
        pan: form.pan || null,
        state_code: form.state_code,
        financial_year: form.financial_year,
      })
      await refreshUser()
      setSaved(true)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save your profile.')
    } finally {
      setBusy(false)
    }
  }

  const years = (rules?.financial_years as { financial_year: string; verified: boolean; verified_on?: string; blocking_reason?: string }[]) || []

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Settings</h1>
        <p className="mt-0.5 text-sm text-navy-500">Your business profile, rule versions and audit trail.</p>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card className="p-4 sm:p-5">
          <SectionTitle title="Business profile" subtitle="Used on invoices, GST splits and tax estimates." />
          <form className="space-y-3" onSubmit={save}>
            <div>
              <label className="label" htmlFor="name">
                Your name
              </label>
              <input id="name" className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="biz">
                Business name
              </label>
              <input id="biz" className="input" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor="gstin2">
                  GSTIN
                </label>
                <input
                  id="gstin2"
                  className="input uppercase"
                  maxLength={15}
                  value={form.gstin}
                  onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })}
                />
              </div>
              <div>
                <label className="label" htmlFor="pan">
                  PAN
                </label>
                <input
                  id="pan"
                  className="input uppercase"
                  maxLength={10}
                  value={form.pan}
                  onChange={(e) => setForm({ ...form, pan: e.target.value.toUpperCase() })}
                  placeholder="AAPFU0939F"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor="state2">
                  State code
                </label>
                <input id="state2" className="input" maxLength={2} value={form.state_code} onChange={(e) => setForm({ ...form, state_code: e.target.value })} />
              </div>
              <div>
                <label className="label" htmlFor="fy2">
                  Financial year
                </label>
                <select
                  id="fy2"
                  className="input"
                  value={form.financial_year}
                  onChange={(e) => setForm({ ...form, financial_year: e.target.value })}
                >
                  <option value="FY2025-26">FY 2025-26</option>
                  <option value="FY2026-27">FY 2026-27</option>
                </select>
              </div>
            </div>
            {error ? <ErrorNote>{error}</ErrorNote> : null}
            <div className="flex items-center gap-3">
              <button type="submit" className="btn-primary" disabled={busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save profile
              </button>
              {saved ? (
                <span className="flex items-center gap-1 text-xs font-medium text-mint-600">
                  <Check className="h-3.5 w-3.5" /> Saved
                </span>
              ) : null}
            </div>
            <p className="text-xs text-navy-500">
              GSTIN and PAN are encrypted at rest. They are only decrypted for your own invoices and
              reports.
            </p>
          </form>
        </Card>

        <Card className="p-4 sm:p-5">
          <SectionTitle title="What this deployment can do" subtitle="Live state, read from the API." />
          {caps === null ? (
            <Spinner label="Checking capabilities" />
          ) : (
            <div className="space-y-2">
              {caps.map((cap) => (
                <div key={cap.id} className="flex items-start justify-between gap-3 border-b border-navy-50 py-2 last:border-0">
                  <div className="min-w-0">
                    <p className="text-sm text-navy-800">{cap.label}</p>
                    {cap.note ? <p className="text-xs leading-relaxed text-navy-500">{cap.note}</p> : null}
                  </div>
                  <Badge tone={cap.state}>{cap.state.replace('_', ' ')}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card className="p-4 sm:p-5">
        <SectionTitle
          title="Rule versions"
          subtitle="Every rate file carries a source URL and a verification date. Unverified years refuse to compute."
        />
        <div className="space-y-3">
          {years.map((year) => (
            <div key={year.financial_year} className="rounded-lg border border-navy-100 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold text-navy-800">{year.financial_year}</p>
                <Badge tone={year.verified ? 'live' : 'warning'}>{year.verified ? 'verified' : 'needs CA review'}</Badge>
              </div>
              <p className="mt-1 text-xs text-navy-500">
                {year.verified ? `Verified ${year.verified_on}` : year.blocking_reason}
              </p>
            </div>
          ))}
          {rules ? (
            <p className="text-xs text-navy-500">{String(rules.policy)}</p>
          ) : null}
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="p-4 sm:p-5">
          <SectionTitle title="Audit log" subtitle="Append-only record of every financial change." />
        </div>
        {audit.length === 0 ? (
          <p className="px-4 pb-4 text-sm text-navy-500">No activity recorded yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="w-full min-w-[560px]">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="th">When</th>
                  <th className="th">Action</th>
                  <th className="th">Entity</th>
                  <th className="th">Reference</th>
                </tr>
              </thead>
              <tbody>
                {audit.slice(0, 12).map((row) => (
                  <tr key={String(row.id)} className="border-b border-navy-50 last:border-0">
                    <td className="td text-navy-500">{shortDate(String(row.created_at))}</td>
                    <td className="td">
                      <Badge tone={row.action === 'delete' ? 'overdue' : row.action === 'create' ? 'live' : 'neutral'}>
                        {String(row.action)}
                      </Badge>
                    </td>
                    <td className="td capitalize">{String(row.entity)}</td>
                    <td className="td max-w-[220px] truncate text-navy-500">{String(row.entity_id || '—')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <InfoNote>
        Roles: an owner can do everything; an accountant can write ledgers but not change settings; a
        viewer is read-only. Adding teammates needs an invite flow, which is not connected yet.
      </InfoNote>
    </div>
  )
}
