import { useEffect, useState } from 'react'
import { Download, Loader2, Plus, Trash2 } from 'lucide-react'
import { api, ApiError, downloadPdf, type Invoice } from '../lib/api'
import { rupees, shortDate } from '../lib/format'
import { track } from '../lib/analytics'
import { useAuth } from '../lib/auth'
import { Card, EmptyState, ErrorNote, InfoNote, Modal, Spinner } from '../components/ui'

interface DraftItem {
  description: string
  hsn_sac: string
  quantity: string
  unit_price: string
  gst_rate: string
}

const emptyItem = (): DraftItem => ({
  description: '',
  hsn_sac: '9983',
  quantity: '1',
  unit_price: '',
  gst_rate: '18',
})

const STATES = [
  ['27', '27 — Maharashtra'],
  ['29', '29 — Karnataka'],
  ['07', '07 — Delhi'],
  ['33', '33 — Tamil Nadu'],
  ['24', '24 — Gujarat'],
  ['36', '36 — Telangana'],
  ['19', '19 — West Bengal'],
  ['09', '09 — Uttar Pradesh'],
]

export default function Invoices() {
  const { user } = useAuth()
  const [invoices, setInvoices] = useState<Invoice[] | null>(null)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState({
    client_name: '',
    client_gstin: '',
    client_state_code: user?.state_code || '27',
    invoice_date: new Date().toISOString().slice(0, 10),
    due_date: '',
    is_gst: true,
    notes: '',
  })
  const [items, setItems] = useState<DraftItem[]>([emptyItem()])

  async function load() {
    try {
      setInvoices(await api.invoices())
    } catch {
      setError('Could not load invoices.')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const existentialTotal = items.reduce((sum, item) => {
    const base = Number(item.quantity || 0) * Number(item.unit_price || 0)
    return sum + base * (1 + Number(item.gst_rate || 0) / 100)
  }, 0)

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.createInvoice({
        client_name: draft.client_name,
        client_gstin: draft.client_gstin || null,
        client_state_code: draft.client_state_code,
        place_of_supply_state: draft.client_state_code,
        invoice_date: draft.invoice_date,
        due_date: draft.due_date || null,
        is_gst: draft.is_gst,
        notes: draft.notes || null,
        items: items.map((item) => ({
          description: item.description,
          hsn_sac: item.hsn_sac || null,
          quantity: item.quantity,
          unit_price: item.unit_price,
          gst_rate: draft.is_gst ? item.gst_rate : '0',
        })),
      })
      track('invoice_created', { gst: draft.is_gst })
      setOpen(false)
      setItems([emptyItem()])
      setDraft({ ...draft, client_name: '', client_gstin: '', notes: '' })
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not create the invoice.')
    } finally {
      setBusy(false)
    }
  }

  async function setStatus(invoice: Invoice, status: string) {
    try {
      await api.setInvoiceStatus(invoice.id, status)
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not update the invoice.')
    }
  }

  async function remove(invoice: Invoice) {
    try {
      await api.deleteInvoice(invoice.id)
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete the invoice.')
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Invoices</h1>
          <p className="mt-0.5 text-sm text-navy-500">
            GST invoices with automatic CGST/SGST or IGST and a downloadable PDF.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> New invoice
        </button>
      </div>

      {error ? <ErrorNote>{error}</ErrorNote> : null}

      <Card className="overflow-hidden">
        {invoices === null ? (
          <Spinner label="Loading invoices" />
        ) : invoices.length === 0 ? (
          <EmptyState
            title="No invoices yet"
            body="Create your first GST invoice — the tax split is calculated from the place of supply."
            action={
              <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
                Create an invoice
              </button>
            }
          />
        ) : (
          <div className="table-wrap">
            <table className="w-full min-w-[560px]">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="th">Number</th>
                  <th className="th">Client</th>
                  <th className="th hidden md:table-cell">Date</th>
                  <th className="th">Status</th>
                  <th className="th hidden text-right sm:table-cell">Taxable</th>
                  <th className="th hidden text-right lg:table-cell">GST</th>
                  <th className="th text-right">Total</th>
                  <th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((invoice) => {
                  const gst =
                    Number(invoice.cgst) + Number(invoice.sgst) + Number(invoice.igst) || 0
                  return (
                    <tr key={invoice.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                      <td className="td font-medium text-navy-900">{invoice.number}</td>
                      <td className="td max-w-[200px] truncate">{invoice.client_name}</td>
                      <td className="td hidden text-navy-500 md:table-cell">{shortDate(invoice.invoice_date)}</td>
                      <td className="td">
                        <select
                          value={invoice.status}
                          onChange={(e) => setStatus(invoice, e.target.value)}
                          className="rounded-md border border-navy-200 bg-white px-2 py-1 text-xs capitalize"
                          aria-label={`Status for ${invoice.number}`}
                        >
                          <option value="draft">Draft</option>
                          <option value="sent">Sent</option>
                          <option value="paid">Paid</option>
                          <option value="overdue">Overdue</option>
                        </select>
                      </td>
                      <td className="td hidden text-right tabular-nums sm:table-cell">{rupees(invoice.subtotal, true)}</td>
                      <td className="td hidden text-right tabular-nums text-navy-500 lg:table-cell">{rupees(gst, true)}</td>
                      <td className="td text-right tabular-nums font-semibold">{rupees(invoice.total, true)}</td>
                      <td className="td">
                        <div className="flex justify-end gap-1">
                          <button
                            type="button"
                            className="rounded-md p-2 text-navy-500 hover:bg-navy-50 hover:text-navy-800"
                            aria-label={`Download ${invoice.number} as PDF`}
                            onClick={() => {
                              void downloadPdf(
                                `/api/invoices/${invoice.id}/pdf`,
                                `${invoice.number.replace(/\//g, '-')}.pdf`,
                              )
                              track('invoice_pdf_downloaded')
                            }}
                          >
                            <Download className="h-4 w-4" />
                          </button>
                          {invoice.status === 'draft' ? (
                            <button
                              type="button"
                              className="rounded-md p-2 text-red-500 hover:bg-red-50"
                              aria-label={`Delete ${invoice.number}`}
                              onClick={() => remove(invoice)}
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <InfoNote>
        An invoice that has been marked <strong>sent</strong> cannot be deleted — it is a tax
        document. Totals are rounded to the nearest rupee and the rounding line appears on the PDF.
      </InfoNote>

      <Modal open={open} onClose={() => setOpen(false)} title="New invoice" wide>
        <form className="space-y-4" onSubmit={create}>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="client">
                Client name
              </label>
              <input
                id="client"
                required
                className="input"
                value={draft.client_name}
                onChange={(e) => setDraft({ ...draft, client_name: e.target.value })}
              />
            </div>
            <div>
              <label className="label" htmlFor="gstin">
                Client GSTIN (optional)
              </label>
              <input
                id="gstin"
                className="input"
                value={draft.client_gstin}
                onChange={(e) => setDraft({ ...draft, client_gstin: e.target.value.toUpperCase() })}
                maxLength={15}
                placeholder="27AAPFU0939F1ZV"
              />
            </div>
            <div>
              <label className="label" htmlFor="state">
                Place of supply
              </label>
              <select
                id="state"
                className="input"
                value={draft.client_state_code}
                onChange={(e) => setDraft({ ...draft, client_state_code: e.target.value })}
              >
                {STATES.map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="label" htmlFor="date">
                  Invoice date
                </label>
                <input
                  id="date"
                  type="date"
                  className="input"
                  value={draft.invoice_date}
                  onChange={(e) => setDraft({ ...draft, invoice_date: e.target.value })}
                />
              </div>
              <div>
                <label className="label" htmlFor="due">
                  Due date
                </label>
                <input
                  id="due"
                  type="date"
                  className="input"
                  value={draft.due_date}
                  onChange={(e) => setDraft({ ...draft, due_date: e.target.value })}
                />
              </div>
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm text-navy-700">
            <input
              type="checkbox"
              checked={draft.is_gst}
              onChange={(e) => setDraft({ ...draft, is_gst: e.target.checked })}
              className="h-4 w-4 rounded border-navy-200 text-mint-500"
            />
            GST invoice
          </label>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <p className="label !mb-0">Line items</p>
              <button type="button" className="btn-ghost !min-h-[34px] px-2 text-xs" onClick={() => setItems([...items, emptyItem()])}>
                <Plus className="h-3.5 w-3.5" /> Add line
              </button>
            </div>
            {items.map((item, index) => (
              <div key={index} className="rounded-lg border border-navy-100 p-2.5">
                <div className="grid grid-cols-12 gap-2">
                  <input
                    className="input col-span-12 sm:col-span-5"
                    placeholder="Description"
                    value={item.description}
                    required
                    onChange={(e) => {
                      const next = [...items]
                      next[index] = { ...item, description: e.target.value }
                      setItems(next)
                    }}
                  />
                  <input
                    className="input col-span-4 sm:col-span-2"
                    placeholder="HSN"
                    value={item.hsn_sac}
                    onChange={(e) => {
                      const next = [...items]
                      next[index] = { ...item, hsn_sac: e.target.value }
                      setItems(next)
                    }}
                  />
                  <input
                    className="input col-span-2"
                    type="number"
                    min={0}
                    step="0.001"
                    placeholder="Qty"
                    value={item.quantity}
                    onChange={(e) => {
                      const next = [...items]
                      next[index] = { ...item, quantity: e.target.value }
                      setItems(next)
                    }}
                  />
                  <input
                    className="input col-span-4"
                    type="number"
                    min={0}
                    step="0.01"
                    placeholder="Rate ₹"
                    value={item.unit_price}
                    required
                    onChange={(e) => {
                      const next = [...items]
                      next[index] = { ...item, unit_price: e.target.value }
                      setItems(next)
                    }}
                  />
                  <select
                    className="input col-span-2"
                    value={item.gst_rate}
                    disabled={!draft.is_gst}
                    aria-label="GST rate"
                    onChange={(e) => {
                      const next = [...items]
                      next[index] = { ...item, gst_rate: e.target.value }
                      setItems(next)
                    }}
                  >
                    <option value="0">0%</option>
                    <option value="0.25">0.25%</option>
                    <option value="3">3%</option>
                    <option value="5">5%</option>
                    <option value="18">18%</option>
                    <option value="40">40%</option>
                  </select>
                  <button
                    type="button"
                    className="col-span-1 grid place-items-center rounded-md text-navy-400 hover:bg-red-50 hover:text-red-600"
                    aria-label="Remove line"
                    disabled={items.length === 1}
                    onClick={() => setItems(items.filter((_, i) => i !== index))}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between rounded-lg bg-navy-50 px-3 py-2.5">
            <span className="text-sm text-navy-600">Estimated total (with GST)</span>
            <span className="tabular-nums text-base font-bold text-navy-900">{rupees(existentialTotal, true)}</span>
          </div>

          <div>
            <label className="label" htmlFor="notes">
              Notes (optional)
            </label>
            <textarea
              id="notes"
              rows={2}
              className="input"
              value={draft.notes}
              onChange={(e) => setDraft({ ...draft, notes: e.target.value })}
            />
          </div>

          {error ? <ErrorNote>{error}</ErrorNote> : null}

          <div className="flex justify-end gap-2">
            <button type="button" className="btn-ghost" onClick={() => setOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={busy}>
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Create invoice
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
