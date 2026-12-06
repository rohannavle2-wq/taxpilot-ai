import { useEffect, useState } from 'react'
import { AlertTriangle, Loader2, Plus, Trash2 } from 'lucide-react'
import { api, ApiError, type Transaction } from '../lib/api'
import { rupees, shortDate } from '../lib/format'
import { track } from '../lib/analytics'
import { Badge, Card, EmptyState, ErrorNote, InfoNote, Modal, SectionTitle, Spinner } from '../components/ui'

export default function Expenses() {
  const [rows, setRows] = useState<Transaction[] | null>(null)
  const [categories, setCategories] = useState<{ income: string[]; expense: string[] }>({
    income: [],
    expense: [],
  })
  const [unusual, setUnusual] = useState<{ flagged: Record<string, string>[]; method: string } | null>(null)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [filter, setFilter] = useState<'all' | 'income' | 'expense'>('all')
  const [form, setForm] = useState({
    txn_date: new Date().toISOString().slice(0, 10),
    kind: 'expense' as 'income' | 'expense',
    amount: '',
    category: '',
    counterparty: '',
    gst_rate: '18',
    notes: '',
  })
  const [hint, setHint] = useState<string | null>(null)

  async function load() {
    try {
      const [list, cats, anomaly] = await Promise.all([
        api.transactions(),
        api.categories(),
        api.unusual(),
      ])
      setRows(list)
      setCategories(cats)
      setUnusual(anomaly)
    } catch {
      setError('Could not load your ledger.')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  async function suggestCategory() {
    const text = form.counterparty || form.notes
    if (!text) return
    try {
      const result = await api.categorise(text, form.kind)
      setForm((prev) => ({ ...prev, category: result.category }))
      setHint(result.explanation)
    } catch {
      setHint(null)
    }
  }

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.createTransaction({
        txn_date: form.txn_date,
        kind: form.kind,
        amount: form.amount,
        category: form.category || null,
        counterparty: form.counterparty || null,
        gst_rate: form.gst_rate,
        notes: form.notes || null,
      })
      track('transaction_created', { kind: form.kind })
      setOpen(false)
      setForm({ ...form, amount: '', counterparty: '', notes: '', category: '' })
      setHint(null)
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save that entry.')
    } finally {
      setBusy(false)
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteTransaction(id)
      await load()
    } catch {
      setError('Could not delete that entry.')
    }
  }

  const visible = (rows || []).filter((row) => filter === 'all' || row.kind === filter)
  const totalIncome = (rows || [])
    .filter((r) => r.kind === 'income')
    .reduce((sum, r) => sum + Number(r.amount), 0)
  const totalExpense = (rows || [])
    .filter((r) => r.kind === 'expense')
    .reduce((sum, r) => sum + Number(r.amount), 0)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Expenses</h1>
          <p className="mt-0.5 text-sm text-navy-500">
            Income and expenses, auto-categorised, with GST recorded on each entry.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Add entry
        </button>
      </div>

      <div className="grid grid-cols-3 gap-3">
        {[
          ['Income', totalIncome, 'text-mint-600'],
          ['Expenses', totalExpense, 'text-navy-800'],
          ['Net', totalIncome - totalExpense, totalIncome - totalExpense >= 0 ? 'text-mint-600' : 'text-red-600'],
        ].map(([label, value, tone]) => (
          <Card key={label as string} className="p-3 sm:p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">{label}</p>
            <p className={`mt-1 text-base font-bold tabular-nums sm:text-lg ${tone}`}>
              {rupees(value as number, true)}
            </p>
          </Card>
        ))}
      </div>

      {error ? <ErrorNote>{error}</ErrorNote> : null}

      {unusual && unusual.flagged.length > 0 ? (
        <Card className="p-4 sm:p-5">
          <SectionTitle
            title="Unusual expenses"
            subtitle="Flagged by the anomaly check — review these before you close the month."
          />
          <div className="space-y-2">
            {unusual.flagged.slice(0, 4).map((flag) => (
              <div
                key={String(flag.transaction_id)}
                className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden />
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-amber-900">
                    {rupees(flag.amount, true)} · {flag.category}
                  </p>
                  <p className="text-xs leading-relaxed text-amber-800">{flag.reason}</p>
                </div>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-navy-500">Method: {unusual.method}</p>
        </Card>
      ) : null}

      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 p-3 sm:px-5 sm:pt-4">
          <div className="flex gap-1 rounded-lg bg-navy-100/70 p-1">
            {(['all', 'income', 'expense'] as const).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={`min-h-[34px] rounded-md px-3 text-xs font-medium capitalize ${
                  filter === key ? 'bg-white text-navy-900 shadow-sm' : 'text-navy-600'
                }`}
              >
                {key}
              </button>
            ))}
          </div>
          <span className="text-xs text-navy-500">{visible.length} entries</span>
        </div>

        {rows === null ? (
          <Spinner label="Loading entries" />
        ) : visible.length === 0 ? (
          <EmptyState
            title="Nothing recorded yet"
            body="Add income or an expense — categories are suggested automatically from the description."
            action={
              <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
                Add an entry
              </button>
            }
          />
        ) : (
          <div className="table-wrap pb-2">
            <table className="w-full min-w-[540px]">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="th">Date</th>
                  <th className="th">Type</th>
                  <th className="th">Counterparty</th>
                  <th className="th hidden md:table-cell">Category</th>
                  <th className="th hidden text-right sm:table-cell">GST rate</th>
                  <th className="th text-right">Amount</th>
                  <th className="th hidden text-right lg:table-cell">GST</th>
                  <th className="th" />
                </tr>
              </thead>
              <tbody>
                {visible.map((row) => (
                  <tr key={row.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                    <td className="td text-navy-500">{shortDate(row.txn_date)}</td>
                    <td className="td">
                      <Badge tone={row.kind}>{row.kind === 'income' ? 'Income' : 'Expense'}</Badge>
                    </td>
                    <td className="td max-w-[200px] truncate">{row.counterparty || '—'}</td>
                    <td className="td hidden text-navy-600 md:table-cell">{row.category}</td>
                    <td className="td hidden text-right sm:table-cell">{Number(row.gst_rate) > 0 ? `${Number(row.gst_rate)}%` : '—'}</td>
                    <td
                      className={`td text-right tabular-nums font-semibold ${
                        row.kind === 'income' ? 'text-mint-600' : 'text-navy-800'
                      }`}
                    >
                      {rupees(row.amount, true)}
                    </td>
                    <td className="td hidden text-right tabular-nums text-navy-500 lg:table-cell">
                      {Number(row.gst_amount) > 0 ? rupees(row.gst_amount, true) : '—'}
                    </td>
                    <td className="td">
                      <button
                        type="button"
                        className="rounded-md p-2 text-navy-400 hover:bg-red-50 hover:text-red-600"
                        aria-label="Delete entry"
                        onClick={() => remove(row.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <InfoNote>
        Amounts are stored net of GST, with the GST shown separately — so reports never count tax as
        income. Every create, edit and delete is written to the audit log.
      </InfoNote>

      <Modal open={open} onClose={() => setOpen(false)} title="Add income or expense">
        <form className="space-y-3.5" onSubmit={create}>
          <div className="grid grid-cols-2 gap-2">
            {(['expense', 'income'] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setForm({ ...form, kind })}
                className={`min-h-[44px] rounded-lg border px-3 text-sm font-medium capitalize ${
                  form.kind === kind
                    ? 'border-mint-500 bg-mint-50 text-mint-700'
                    : 'border-navy-200 bg-white text-navy-600'
                }`}
              >
                {kind}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="txn-date">
                Date
              </label>
              <input
                id="txn-date"
                type="date"
                required
                className="input"
                value={form.txn_date}
                onChange={(e) => setForm({ ...form, txn_date: e.target.value })}
              />
            </div>
            <div>
              <label className="label" htmlFor="amount">
                Amount (₹, net of GST)
              </label>
              <input
                id="amount"
                type="number"
                min={0.01}
                step="0.01"
                required
                className="input"
                value={form.amount}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="label" htmlFor="party">
              Paid {form.kind === 'expense' ? 'to' : 'by'}
            </label>
            <div className="flex gap-2">
              <input
                id="party"
                className="input"
                value={form.counterparty}
                onChange={(e) => setForm({ ...form, counterparty: e.target.value })}
                placeholder={form.kind === 'expense' ? 'Uber, AWS, landlord…' : 'Client name'}
                onBlur={suggestCategory}
              />
              <button type="button" className="btn-ghost shrink-0 px-3 text-xs" onClick={suggestCategory}>
                Suggest
              </button>
            </div>
            {hint ? <p className="mt-1.5 text-xs text-navy-500">{hint}</p> : null}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="category">
                Category
              </label>
              <select
                id="category"
                className="input"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              >
                <option value="">Auto-detect</option>
                {(form.kind === 'expense' ? categories.expense : categories.income).map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="rate">
                GST rate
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
              </select>
            </div>
          </div>

          <div>
            <label className="label" htmlFor="notes">
              Notes
            </label>
            <textarea
              id="notes"
              rows={2}
              className="input"
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
          </div>

          {error ? <ErrorNote>{error}</ErrorNote> : null}

          <div className="flex justify-end gap-2">
            <button type="button" className="btn-ghost" onClick={() => setOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={busy}>
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Save entry
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
