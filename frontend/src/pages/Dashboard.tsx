import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowUpRight, Download, FileText, Receipt, TrendingUp } from 'lucide-react'
import { api, downloadPdf, type Dashboard as DashboardData } from '../lib/api'
import { monthLabel, rupees, rupeesCompact, shortDate } from '../lib/format'
import { track } from '../lib/analytics'
import AssistantPanel from '../components/AssistantPanel'
import { Badge, Card, EmptyState, InfoNote, KpiCard, NeedsReview, SectionTitle, Spinner } from '../components/ui'

const PIE_COLORS = ['#0B2545', '#1B998B', '#3FBFAB', '#2E4B72', '#C3CFDF']

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch(() => setError('Could not load your dashboard. Is the API running?'))
  }, [])

  if (error) return <Card className="p-6 text-sm text-red-700">{error}</Card>
  if (!data) return <Spinner label="Loading your books" />

  const { kpis, monthly, gst, recent_transactions } = data
  const chartData = monthly.map((m) => ({ ...m, label: monthLabel(m.month) }))
  const expenseMix = buildExpenseMix(recent_transactions)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Dashboard</h1>
          <p className="mt-0.5 text-sm text-navy-500">
            {data.financial_year} · figures net of GST · {kpis.transaction_count} entries recorded
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/invoices" className="btn-ghost !min-h-[40px] px-3 text-xs">
            <FileText className="h-3.5 w-3.5" /> New invoice
          </Link>
          <Link to="/expenses" className="btn-primary !min-h-[40px] px-3 text-xs">
            <Receipt className="h-3.5 w-3.5" /> Add entry
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <KpiCard label="Total income" value={rupeesCompact(kpis.total_income)} hint={rupees(kpis.total_income)} />
        <KpiCard
          label="Total expenses"
          value={rupeesCompact(kpis.total_expenses)}
          hint={rupees(kpis.total_expenses)}
          tone="warning"
        />
        <KpiCard
          label="Net profit"
          value={rupeesCompact(kpis.net_profit)}
          hint={rupees(kpis.net_profit)}
          tone={Number(kpis.net_profit) >= 0 ? 'positive' : 'warning'}
        />
        <KpiCard
          label="Estimated tax"
          value={kpis.estimated_tax ? rupeesCompact(kpis.estimated_tax) : 'Needs CA review'}
          hint={
            kpis.estimated_tax
              ? 'New regime, salaried, on recorded income'
              : 'Rules for this year are not verified'
          }
          tone={kpis.estimated_tax ? 'default' : 'warning'}
          status={
            kpis.estimated_tax ? (
              <Badge tone="neutral">estimate</Badge>
            ) : (
              <Badge tone="warning">unverified</Badge>
            )
          }
        />
      </div>

      {kpis.estimated_tax_status === 'needs_ca_review' ? (
        <NeedsReview>
          The income-tax figure is hidden because the rules for {data.financial_year} have not been
          verified against an official source. Everything else on this page is computed from your
          ledger.
        </NeedsReview>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="p-4 sm:p-5 xl:col-span-2">
          <SectionTitle
            title="Monthly financial overview"
            subtitle="Income against expenses, net of GST"
            action={
              <span className="flex items-center gap-1 text-xs text-navy-500">
                <TrendingUp className="h-3.5 w-3.5" /> {chartData.length} months
              </span>
            }
          />
          {chartData.length === 0 ? (
            <EmptyState title="No entries yet" body="Add an income or expense to start the chart." />
          ) : (
            <div className="h-[240px] w-full sm:h-[280px]">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#1B998B" stopOpacity={0.28} />
                      <stop offset="100%" stopColor="#1B998B" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="expenseFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#0B2545" stopOpacity={0.18} />
                      <stop offset="100%" stopColor="#0B2545" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#2E4B72' }} tickLine={false} axisLine={false} />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#2E4B72' }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(value: number) => `${Math.round(value / 100000)}L`}
                  />
                  <Tooltip
                    formatter={(value: number, name: string) => [rupees(value, true), name]}
                    contentStyle={{ borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }}
                  />
                  <Area
                    type="monotone"
                    dataKey="income"
                    name="Income"
                    stroke="#1B998B"
                    strokeWidth={2}
                    fill="url(#incomeFill)"
                  />
                  <Area
                    type="monotone"
                    dataKey="expenses"
                    name="Expenses"
                    stroke="#0B2545"
                    strokeWidth={2}
                    fill="url(#expenseFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-4 sm:p-5">
          <SectionTitle title="GST overview" subtitle={gst.source?.schedule_label || 'Current position'} />
          <div className="space-y-3">
            <div className="flex items-baseline justify-between">
              <span className="text-sm text-navy-600">Output tax collected</span>
              <span className="tabular-nums text-sm font-semibold">{rupees(gst.output_tax, true)}</span>
            </div>
            <div className="flex items-baseline justify-between">
              <span className="text-sm text-navy-600">Input tax credit</span>
              <span className="tabular-nums text-sm font-semibold">{rupees(gst.input_tax_credit, true)}</span>
            </div>
            <div className="flex items-baseline justify-between border-t border-navy-100 pt-3">
              <span className="text-sm font-semibold text-navy-800">Net payable</span>
              <span className="tabular-nums text-base font-bold text-mint-600">
                {rupees(gst.net_payable, true)}
              </span>
            </div>
            {Number(gst.carry_forward) > 0 ? (
              <p className="text-xs text-navy-500">
                Carrying forward {rupees(gst.carry_forward, true)} of credit.
              </p>
            ) : null}
            {gst.by_rate.length > 0 ? (
              <div className="space-y-1.5 pt-1">
                {gst.by_rate.slice(0, 3).map((row) => (
                  <div key={row.rate} className="flex items-center gap-2 text-xs">
                    <span className="w-10 shrink-0 font-semibold text-navy-700">{row.rate}%</span>
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-navy-50">
                      <div
                        className="h-full rounded-full bg-mint-500"
                        style={{
                          width: `${Math.min(
                            100,
                            (Number(row.tax) / Math.max(1, Number(gst.output_tax))) * 100,
                          )}%`,
                        }}
                      />
                    </div>
                    <span className="w-16 shrink-0 text-right tabular-nums text-navy-600">
                      {rupeesCompact(row.tax)}
                    </span>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
          <Link
            to="/reports"
            className="-mb-2 mt-2 flex min-h-[40px] items-center gap-1 text-xs font-semibold text-mint-600 hover:underline"
          >
            Open GST summary <ArrowUpRight className="h-3 w-3" />
          </Link>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between px-4 pt-4 sm:px-5">
            <SectionTitle title="Recent transactions" subtitle="Latest entries from your ledger" />
            <Link to="/expenses" className="tap -my-2 text-xs font-semibold text-mint-600 hover:underline">
              View all
            </Link>
          </div>
          {recent_transactions.length === 0 ? (
            <EmptyState
              title="No transactions yet"
              body="Add your first income or expense to see it here."
              action={
                <Link to="/expenses" className="btn-primary">
                  Add an entry
                </Link>
              }
            />
          ) : (
            <div>
            {/* Mobile: stacked rows so nothing is clipped. */}
            <ul className="divide-y divide-navy-50 sm:hidden">
              {recent_transactions.map((txn) => (
                <li key={txn.id} className="flex items-center gap-3 px-4 py-3">
                  <Badge tone={txn.kind}>{txn.kind === 'income' ? 'In' : 'Out'}</Badge>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-navy-800">
                      {txn.counterparty || txn.category}
                    </p>
                    <p className="text-xs text-navy-500">
                      {txn.category} · {shortDate(txn.txn_date)}
                    </p>
                  </div>
                  <p
                    className={`shrink-0 tabular-nums text-sm font-semibold ${
                      txn.kind === 'income' ? 'text-mint-600' : 'text-navy-800'
                    }`}
                  >
                    {txn.kind === 'income' ? '+' : '−'}
                    {rupees(txn.amount, true)}
                  </p>
                </li>
              ))}
            </ul>
            <div className="table-wrap hidden pb-2 sm:block">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-navy-100">
                    <th className="th">Date</th>
                    <th className="th">Description</th>
                    <th className="th">Category</th>
                    <th className="th text-right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_transactions.map((txn) => (
                    <tr key={txn.id} className="border-b border-navy-50 last:border-0">
                      <td className="td text-navy-500">{shortDate(txn.txn_date)}</td>
                      <td className="td max-w-[220px] truncate">
                        <span className="flex items-center gap-2">
                          <Badge tone={txn.kind}>{txn.kind === 'income' ? 'In' : 'Out'}</Badge>
                          <span className="truncate">{txn.counterparty || txn.category}</span>
                        </span>
                      </td>
                      <td className="td text-navy-500">{txn.category}</td>
                      <td
                        className={`td text-right tabular-nums font-semibold ${
                          txn.kind === 'income' ? 'text-mint-600' : 'text-navy-800'
                        }`}
                      >
                        {txn.kind === 'income' ? '+' : '−'}
                        {rupees(txn.amount, true)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </div>
          )}
        </Card>

        <Card className="overflow-hidden">
          <div className="px-4 pt-4 sm:px-5">
            <SectionTitle title="Spend by category" subtitle="Where the money went" />
          </div>
          {expenseMix.length === 0 ? (
            <EmptyState title="No expenses yet" body="Your category mix appears once you record expenses." />
          ) : (
            <>
              <div className="h-[180px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={expenseMix}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={44}
                      outerRadius={70}
                      paddingAngle={2}
                      stroke="none"
                    >
                      {expenseMix.map((_, index) => (
                        <Cell key={index} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value: number) => rupees(value, true)}
                      contentStyle={{ borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-1.5 px-4 pb-4">
                {expenseMix.map((slice, index) => (
                  <div key={slice.name} className="flex items-center gap-2 text-xs">
                    <span
                      className="h-2 w-2 shrink-0 rounded-full"
                      style={{ background: PIE_COLORS[index % PIE_COLORS.length] }}
                    />
                    <span className="flex-1 truncate text-navy-600">{slice.name}</span>
                    <span className="tabular-nums text-navy-800">{rupeesCompact(slice.value)}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="flex flex-col overflow-hidden xl:col-span-2">
          <div className="px-4 pt-4 sm:px-5">
            <SectionTitle title="Recent invoices" subtitle="Issued from this workspace" />
          </div>
          {data.recent_invoices.length === 0 ? (
            <EmptyState
              title="No invoices yet"
              body="Create a GST invoice and download the PDF."
              action={
                <Link to="/invoices" className="btn-primary">
                  Create an invoice
                </Link>
              }
            />
          ) : (
            <div>
            <ul className="divide-y divide-navy-50 sm:hidden">
              {data.recent_invoices.map((invoice) => (
                <li key={invoice.id} className="flex items-center gap-3 px-4 py-3">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-navy-800">{invoice.number}</p>
                    <p className="truncate text-xs text-navy-500">
                      {invoice.client_name} · {shortDate(invoice.invoice_date)}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="tabular-nums text-sm font-semibold text-navy-800">
                      {rupees(invoice.total, true)}
                    </p>
                    <Badge tone={invoice.status}>{invoice.status}</Badge>
                  </div>
                </li>
              ))}
            </ul>
            <div className="table-wrap hidden sm:block">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-navy-100">
                    <th className="th">Number</th>
                    <th className="th">Client</th>
                    <th className="th">Date</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_invoices.map((invoice) => (
                    <tr key={invoice.id} className="border-b border-navy-50 last:border-0">
                      <td className="td font-medium text-navy-800">{invoice.number}</td>
                      <td className="td max-w-[180px] truncate">{invoice.client_name}</td>
                      <td className="td text-navy-500">{shortDate(invoice.invoice_date)}</td>
                      <td className="td">
                        <Badge tone={invoice.status}>{invoice.status}</Badge>
                      </td>
                      <td className="td text-right tabular-nums font-semibold">{rupees(invoice.total, true)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </div>
          )}
          <div className="mt-auto p-3 sm:p-4">
            <button
              type="button"
              className="btn-ghost w-full text-xs"
              onClick={() => {
                void downloadPdf('/api/reports/export/pnl.pdf', 'profit-and-loss.pdf')
                track('report_pdf_downloaded', { report: 'pnl', source: 'dashboard' })
              }}
            >
              <Download className="h-3.5 w-3.5" /> Download profit &amp; loss PDF
            </button>
          </div>
        </Card>

        <Card className="overflow-hidden">
          <AssistantPanel compact />
        </Card>
      </div>

      <InfoNote>
        Figures are computed from the entries in this workspace, net of GST. Income tax uses the
        verified FY 2025-26 slab table with the standard deduction; it is an estimate, not a filed
        return. TaxPilot does not file returns on your behalf.
      </InfoNote>
    </div>
  )
}

function buildExpenseMix(rows: DashboardData['recent_transactions']) {
  const totals = new Map<string, number>()
  for (const row of rows) {
    if (row.kind !== 'expense') continue
    totals.set(row.category, (totals.get(row.category) || 0) + Number(row.amount))
  }
  return [...totals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([name, value]) => ({ name, value }))
}
