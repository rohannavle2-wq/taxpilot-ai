import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Download } from 'lucide-react'
import { api, downloadPdf } from '../lib/api'
import { monthLabel, rupees, rupeesCompact } from '../lib/format'
import { track } from '../lib/analytics'
import { Badge, Card, InfoNote, NeedsReview, SectionTitle, Spinner } from '../components/ui'

type Tab = 'pnl' | 'balance' | 'cash' | 'gst'

const TABS: [Tab, string][] = [
  ['pnl', 'Profit & loss'],
  ['balance', 'Balance sheet'],
  ['cash', 'Cash flow'],
  ['gst', 'GST summary'],
]

interface PnlLine {
  label: string
  amount: string
  share_percent: string
}

export default function Reports() {
  const [tab, setTab] = useState<Tab>('pnl')
  const [pnl, setPnl] = useState<Record<string, unknown> | null>(null)
  const [balance, setBalance] = useState<Record<string, unknown> | null>(null)
  const [cash, setCash] = useState<Record<string, unknown> | null>(null)
  const [gst, setGst] = useState<Record<string, unknown> | null>(null)

  useEffect(() => {
    api.pnl().then(setPnl).catch(() => undefined)
  }, [])
  useEffect(() => {
    if (tab === 'balance' && !balance) api.balanceSheet().then(setBalance).catch(() => undefined)
    if (tab === 'cash' && !cash) api.cashFlow().then(setCash).catch(() => undefined)
    if (tab === 'gst' && !gst) api.gstSummary().then(setGst).catch(() => undefined)
  }, [tab, balance, cash, gst])

  const exportKind = tab === 'gst' ? 'gst' : tab === 'balance' ? 'balance-sheet' : 'pnl'

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Financial reports</h1>
          <p className="mt-0.5 text-sm text-navy-500">
            Built from your ledger, net of GST, with a PDF you can hand to your CA.
          </p>
        </div>
        <button
          type="button"
          className="btn-ghost"
          onClick={() => {
            void downloadPdf(`/api/reports/export/${exportKind}.pdf`, `${exportKind}.pdf`)
            track('report_pdf_downloaded', { report: exportKind })
          }}
        >
          <Download className="h-4 w-4" /> Export PDF
        </button>
      </div>

      <div className="flex gap-1 overflow-x-auto rounded-lg bg-navy-100/70 p-1">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`min-h-[40px] shrink-0 rounded-md px-3.5 text-sm font-medium ${
              tab === key ? 'bg-white text-navy-900 shadow-sm' : 'text-navy-600 hover:text-navy-900'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'pnl' ? <Pnl data={pnl} /> : null}
      {tab === 'balance' ? <BalanceSheet data={balance} /> : null}
      {tab === 'cash' ? <CashFlow data={cash} /> : null}
      {tab === 'gst' ? <GstSummary data={gst} /> : null}

      <InfoNote>
        These are management statements assembled from recorded entries, not a statutory audit.
        Depreciation, stock valuation and opening balances must be entered explicitly.
      </InfoNote>
    </div>
  )
}

function Pnl({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <Card><Spinner label="Building the statement" /></Card>
  const revenue = data.revenue as { total: string; lines: PnlLine[] }
  const expenses = data.expenses as { total: string; lines: PnlLine[] }
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card className="p-4 sm:p-5">
        <SectionTitle title="Profit & loss" subtitle={`${String(data.transaction_count)} entries`} />
        <div className="space-y-4">
          <div>
            <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-navy-500">Revenue</p>
            {revenue.lines.length === 0 ? (
              <p className="text-sm text-navy-500">No income recorded.</p>
            ) : (
              revenue.lines.map((line) => (
                <div key={line.label} className="flex justify-between py-1 text-sm">
                  <span className="text-navy-600">{line.label}</span>
                  <span className="tabular-nums text-navy-800">{rupees(line.amount, true)}</span>
                </div>
              ))
            )}
            <div className="mt-1 flex justify-between border-t border-navy-100 pt-1.5 text-sm font-semibold">
              <span>Total revenue</span>
              <span className="tabular-nums">{rupees(revenue.total, true)}</span>
            </div>
          </div>
          <div>
            <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-navy-500">Expenses</p>
            {expenses.lines.map((line) => (
              <div key={line.label} className="flex justify-between py-1 text-sm">
                <span className="text-navy-600">{line.label}</span>
                <span className="tabular-nums text-navy-800">{rupees(line.amount, true)}</span>
              </div>
            ))}
            <div className="mt-1 flex justify-between border-t border-navy-100 pt-1.5 text-sm font-semibold">
              <span>Total expenses</span>
              <span className="tabular-nums">{rupees(expenses.total, true)}</span>
            </div>
          </div>
          <div className="flex justify-between rounded-lg bg-mint-50 px-3 py-2.5">
            <span className="text-sm font-semibold text-mint-700">Net profit</span>
            <span className="tabular-nums text-base font-bold text-mint-700">{rupees(String(data.net_profit), true)}</span>
          </div>
        </div>
      </Card>

      <Card className="p-4 sm:p-5">
        <SectionTitle title="Expense mix" subtitle={`Net margin ${String(data.net_margin_percent)}%`} />
        {expenses.lines.length === 0 ? (
          <p className="py-10 text-center text-sm text-navy-500">No expenses to chart yet.</p>
        ) : (
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={expenses.lines.map((l) => ({ name: l.label, value: Number(l.amount) }))}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={60}
                  outerRadius={100}
                  paddingAngle={2}
                  stroke="none"
                >
                  {expenses.lines.map((_, i) => (
                    <Cell key={i} fill={['#0B2545', '#1B998B', '#3FBFAB', '#2E4B72', '#C3CFDF', '#157F73'][i % 6]} />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value: number) => rupees(value, true)}
                  contentStyle={{ borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
        <div className="mt-2 space-y-1">
          {expenses.lines.slice(0, 5).map((line, index) => (
            <div key={line.label} className="flex items-center gap-2 text-xs">
              <span
                className="h-2 w-2 rounded-full"
                style={{ background: ['#0B2545', '#1B998B', '#3FBFAB', '#2E4B72', '#C3CFDF'][index % 5] }}
              />
              <span className="flex-1 truncate text-navy-600">{line.label}</span>
              <span className="tabular-nums text-navy-500">{line.share_percent}%</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}

function BalanceSheet({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <Card><Spinner label="Building the balance sheet" /></Card>
  const assets = data.assets as { lines: { label: string; amount: string }[]; total: string }
  const liabilities = data.liabilities as { lines: { label: string; amount: string }[]; total: string }
  const equity = data.equity as { lines: { label: string; amount: string }[]; total: string }
  return (
    <div className="space-y-4">
      {data.needs_ca_review ? (
        <NeedsReview>
          The sheet does not balance to the rupee: a difference of {rupees(String(data.difference), true)}.
          Fixed assets, loans or capital introduced are probably missing — add them as adjustments.
        </NeedsReview>
      ) : null}
      <div className="grid gap-4 xl:grid-cols-3">
        {[
          ['Assets', assets],
          ['Liabilities', liabilities],
          ['Equity', equity],
        ].map(([title, group]) => {
          const g = group as { lines: { label: string; amount: string }[]; total: string }
          return (
            <Card key={title as string} className="p-4 sm:p-5">
              <SectionTitle title={title as string} />
              {g.lines.map((line) => (
                <div key={line.label} className="flex justify-between gap-2 py-1.5 text-sm">
                  <span className="text-navy-600">{line.label}</span>
                  <span className="shrink-0 tabular-nums text-navy-800">{rupees(line.amount, true)}</span>
                </div>
              ))}
              <div className="mt-2 flex justify-between border-t border-navy-100 pt-2 text-sm font-semibold">
                <span>Total</span>
                <span className="tabular-nums">{rupees(g.total, true)}</span>
              </div>
            </Card>
          )
        })}
      </div>
      <Card className="p-4 sm:p-5">
        <p className="text-sm text-navy-600">
          As at {String(data.as_of)} · difference {rupees(String(data.difference), true)} ·{' '}
          {data.balances ? <Badge tone="live">balances</Badge> : <Badge tone="warning">does not balance</Badge>}
        </p>
      </Card>
    </div>
  )
}

function CashFlow({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <Card><Spinner label="Building the cash flow" /></Card>
  const series = data.series as { month: string; inflow: string; outflow: string; net: string }[]
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-3">
        {[
          ['Inflow', data.total_inflow, 'text-mint-600'],
          ['Outflow', data.total_outflow, 'text-navy-800'],
          ['Net', data.net_cash_flow, 'text-navy-900'],
        ].map(([label, value, tone]) => (
          <Card key={label as string} className="p-3 sm:p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">{String(label)}</p>
            <p className={`mt-1 text-base font-bold tabular-nums ${tone as string}`}>{rupeesCompact(String(value))}</p>
          </Card>
        ))}
      </div>
      <Card className="p-4 sm:p-5">
        <SectionTitle title="Cash flow by month" subtitle="Inflow against outflow" />
        <div className="h-[300px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={series.map((s) => ({ ...s, label: monthLabel(s.month), inflowN: Number(s.inflow), outflowN: Number(s.outflow) }))}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#2E4B72' }} tickLine={false} axisLine={false} />
              <YAxis
                tick={{ fontSize: 11, fill: '#2E4B72' }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v: number) => `${Math.round(v / 100000)}L`}
              />
              <Tooltip
                formatter={(value: number, name: string) => [rupees(value, true), name]}
                contentStyle={{ borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }}
              />
              <Bar dataKey="inflowN" name="Inflow" fill="#1B998B" radius={[4, 4, 0, 0]} />
              <Bar dataKey="outflowN" name="Outflow" fill="#0B2545" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-3 h-[140px]">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={series.map((s) => ({ ...s, label: monthLabel(s.month), netN: Number(s.net) }))}>
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#2E4B72' }} tickLine={false} axisLine={false} />
              <YAxis hide />
              <Tooltip
                formatter={(value: number) => [rupees(value, true), 'Net']}
                contentStyle={{ borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }}
              />
              <Line type="monotone" dataKey="netN" stroke="#1B998B" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  )
}

function GstSummary({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <Card><Spinner label="Building the GST summary" /></Card>
  const byRate = (data.by_rate as { rate: string; taxable: string; tax: string }[]) || []
  const source = data.source as { title?: string; url?: string; schedule_label?: string } | undefined
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card className="p-4 sm:p-5">
        <SectionTitle title="GST position" subtitle={source?.schedule_label} />
        {[
          ['Output tax on sales', data.output_tax],
          ['Input tax credit on purchases', data.input_tax_credit],
          ['Net payable', data.net_payable],
          ['Carry-forward credit', data.carry_forward],
        ].map(([label, value]) => (
          <div key={label as string} className="flex justify-between border-b border-navy-50 py-2 last:border-0">
            <span className="text-sm text-navy-600">{String(label)}</span>
            <span className="tabular-nums text-sm font-semibold text-navy-800">{rupees(String(value), true)}</span>
          </div>
        ))}
        {source?.url ? (
          <a href={source.url} target="_blank" rel="noopener noreferrer" className="tap -my-2 mt-1 text-xs text-mint-600 hover:underline">
            Source: {source.title}
          </a>
        ) : null}
      </Card>
      <Card className="p-4 sm:p-5">
        <SectionTitle title="Breakup by rate" subtitle="Taxable value and tax per slab" />
        {byRate.length === 0 ? (
          <p className="py-8 text-center text-sm text-navy-500">No GST-rated entries recorded.</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr>
                <th className="th">Rate</th>
                <th className="th text-right">Taxable value</th>
                <th className="th text-right">Tax</th>
              </tr>
            </thead>
            <tbody>
              {byRate.map((row) => (
                <tr key={row.rate} className="border-t border-navy-50">
                  <td className="td font-semibold">{row.rate}%</td>
                  <td className="td text-right tabular-nums">{rupees(row.taxable, true)}</td>
                  <td className="td text-right tabular-nums">{rupees(row.tax, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
