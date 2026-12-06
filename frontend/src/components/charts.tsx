// Charts live in their own lazily-loaded module so Recharts (~118 KB gzip)
// never blocks the first paint of the dashboard.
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
import { rupees } from '../lib/format'

const TOOLTIP_STYLE = { borderRadius: 10, border: '1px solid #E2E8F0', fontSize: 12 }

export interface MonthlyPoint {
  label: string
  income: number
  expenses: number
  profit: number
}

export function MonthlyOverviewChart({ data }: { data: MonthlyPoint[] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 4, right: 4, left: -18, bottom: 0 }}>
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
          contentStyle={TOOLTIP_STYLE}
        />
        <Area type="monotone" dataKey="income" name="Income" stroke="#1B998B" strokeWidth={2} fill="url(#incomeFill)" />
        <Area type="monotone" dataKey="expenses" name="Expenses" stroke="#0B2545" strokeWidth={2} fill="url(#expenseFill)" />
      </AreaChart>
    </ResponsiveContainer>
  )
}

const PIE_COLORS = ['#0B2545', '#1B998B', '#3FBFAB', '#2E4B72', '#C3CFDF']

export function CategoryPieChart({ data }: { data: { name: string; value: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius={44} outerRadius={70} paddingAngle={2} stroke="none">
          {data.map((_, index) => (
            <Cell key={index} fill={PIE_COLORS[index % PIE_COLORS.length]} />
          ))}
        </Pie>
        <Tooltip formatter={(value: number) => rupees(value, true)} contentStyle={TOOLTIP_STYLE} />
      </PieChart>
    </ResponsiveContainer>
  )
}

export { PIE_COLORS }
