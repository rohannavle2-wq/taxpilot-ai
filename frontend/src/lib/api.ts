// Typed API client with transparent access-token refresh.

export interface User {
  id: string
  email: string
  full_name: string
  role: 'owner' | 'accountant' | 'viewer'
  business_name: string | null
  gstin: string | null
  state_code: string
  financial_year: string
  created_at: string
}

export interface Transaction {
  id: string
  txn_date: string
  kind: 'income' | 'expense'
  amount: string
  category: string
  counterparty: string | null
  gst_rate: string
  gst_amount: string
  is_interstate: boolean
  payment_mode: string | null
  notes: string | null
  source: string
  created_at: string
}

export interface InvoiceItem {
  id?: string
  description: string
  hsn_sac: string | null
  quantity: string
  unit_price: string
  gst_rate: string
  taxable_value?: string
  cgst?: string
  sgst?: string
  igst?: string
  line_total?: string
}

export interface Invoice {
  id: string
  number: string
  invoice_date: string
  due_date: string | null
  client_name: string
  client_gstin: string | null
  client_state_code: string
  place_of_supply_state: string
  is_gst: boolean
  subtotal: string
  cgst: string
  sgst: string
  igst: string
  total: string
  rounding_adjustment: string
  status: 'draft' | 'sent' | 'paid' | 'overdue'
  notes: string | null
  created_at: string
  items: InvoiceItem[]
}

export interface Dashboard {
  kpis: {
    total_income: string
    total_expenses: string
    net_profit: string
    estimated_tax: string | null
    estimated_tax_status: 'estimate' | 'needs_ca_review'
    gst_output: string
    gst_itc: string
    gst_net: string
    transaction_count: number
  }
  tax_status: string
  financial_year: string
  monthly: { month: string; income: number; expenses: number; profit: number }[]
  gst: {
    output_tax: string
    input_tax_credit: string
    net_payable: string
    carry_forward: string
    by_rate: { rate: string; taxable: string; tax: string }[]
    source: { title?: string; url?: string; schedule_label?: string }
  }
  recent_transactions: {
    id: string
    txn_date: string
    kind: string
    amount: string
    category: string
    counterparty: string | null
  }[]
  recent_invoices: {
    id: string
    number: string
    client_name: string
    total: string
    status: string
    invoice_date: string
  }[]
}

export interface Capability {
  id: string
  label: string
  state: 'live' | 'not_configured' | 'partial' | 'test' | 'off'
  note?: string | null
}

export interface ChatStatus {
  configured: boolean
  model: string | null
  provider: string
  corpus_documents: number
  notice: string | null
  how_to_enable: string[] | null
}

export interface ChatReply {
  ok: boolean
  configured: boolean
  reply: string | null
  citations: { title: string; url: string }[]
  calculation: {
    engine: string
    title: string
    inputs: Record<string, unknown>
    result: Record<string, unknown>
  } | null
  needs_ca_review: boolean
  notice: string | null
}

const ACCESS_KEY = 'taxpilot.access'
const REFRESH_KEY = 'taxpilot.refresh'

export class ApiError extends Error {
  status: number
  fields?: { field: string; message: string }[]
  constructor(status: number, message: string, fields?: { field: string; message: string }[]) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

async function raw(path: string, init: RequestInit): Promise<Response> {
  return fetch(path, {
    ...init,
    headers: {
      ...(init.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
      ...(tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {}),
      ...(init.headers || {}),
    },
  })
}

let refreshing: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  if (!tokens.refresh) return false
  if (!refreshing) {
    refreshing = fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: tokens.refresh }),
    })
      .then(async (r) => {
        if (!r.ok) return false
        const data = await r.json()
        tokens.set(data.access_token, data.refresh_token)
        return true
      })
      .catch(() => false)
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const response = await raw(path, init)

  if (response.status === 401 && retry && tokens.refresh) {
    if (await tryRefresh()) return request<T>(path, init, false)
    tokens.clear()
  }

  if (response.status === 204) return undefined as T

  const text = await response.text()
  let body: unknown = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }

  if (!response.ok) {
    const b = (body ?? {}) as { message?: string; error?: string; fields?: { field: string; message: string }[] }
    throw new ApiError(response.status, b.message || b.error || `Request failed (${response.status})`, b.fields)
  }
  return body as T
}

export const api = {
  // auth
  login: (email: string, password: string) =>
    request<{ access_token: string; refresh_token: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: Record<string, unknown>) =>
    request<{ access_token: string; refresh_token: string }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  demo: () =>
    request<{ access_token: string; refresh_token: string }>('/api/auth/demo', { method: 'POST' }),
  me: () => request<User>('/api/auth/me'),
  updateMe: (payload: Record<string, unknown>) =>
    request<User>('/api/auth/me', { method: 'PATCH', body: JSON.stringify(payload) }),

  // dashboard & reports
  dashboard: () => request<Dashboard>('/api/reports/dashboard'),
  pnl: () => request<Record<string, unknown>>('/api/reports/pnl'),
  balanceSheet: () => request<Record<string, unknown>>('/api/reports/balance-sheet'),
  cashFlow: () => request<Record<string, unknown>>('/api/reports/cash-flow'),
  gstSummary: () => request<Record<string, unknown>>('/api/reports/gst-summary'),

  // transactions
  transactions: (query = '') => request<Transaction[]>(`/api/transactions${query}`),
  createTransaction: (payload: Record<string, unknown>) =>
    request<Transaction>('/api/transactions', { method: 'POST', body: JSON.stringify(payload) }),
  updateTransaction: (id: string, payload: Record<string, unknown>) =>
    request<Transaction>(`/api/transactions/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteTransaction: (id: string) =>
    request<void>(`/api/transactions/${id}`, { method: 'DELETE' }),
  categorise: (description: string, kind: string) =>
    request<{ category: string; explanation: string; confidence: string }>('/api/transactions/categorise', {
      method: 'POST',
      body: JSON.stringify({ description, kind }),
    }),
  categories: () => request<{ income: string[]; expense: string[] }>('/api/transactions/categories'),
  unusual: () =>
    request<{ flagged: Record<string, string>[]; count: number; method: string }>('/api/transactions/unusual'),

  // invoices
  invoices: () => request<Invoice[]>('/api/invoices'),
  invoice: (id: string) => request<Invoice>(`/api/invoices/${id}`),
  createInvoice: (payload: Record<string, unknown>) =>
    request<Invoice>('/api/invoices', { method: 'POST', body: JSON.stringify(payload) }),
  setInvoiceStatus: (id: string, status: string) =>
    request<Invoice>(`/api/invoices/${id}/status?new_status=${status}`, { method: 'PATCH' }),
  deleteInvoice: (id: string) => request<void>(`/api/invoices/${id}`, { method: 'DELETE' }),
  nextInvoiceNumber: () => request<{ number: string }>('/api/invoices/meta/next-number'),

  // tax
  estimate: (payload: Record<string, unknown>) =>
    request<Record<string, unknown>>('/api/tax/estimate', { method: 'POST', body: JSON.stringify(payload) }),
  compare: (payload: Record<string, unknown>) =>
    request<Record<string, unknown>>('/api/tax/compare', { method: 'POST', body: JSON.stringify(payload) }),
  gstCalculate: (payload: Record<string, unknown>) =>
    request<Record<string, string>>('/api/tax/gst/calculate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  gstSuggest: (description: string) =>
    request<Record<string, unknown>>(`/api/tax/gst/suggest?description=${encodeURIComponent(description)}`),
  rules: () => request<Record<string, unknown>>('/api/tax/rules'),
  deadlines: () => request<{ items: Record<string, unknown>[]; note: string }>('/api/tax/deadlines'),

  // chat
  chatStatus: () => request<ChatStatus>('/api/chat/status'),
  chat: (message: string) =>
    request<ChatReply>('/api/chat', { method: 'POST', body: JSON.stringify({ message }) }),
  chatHistory: () =>
    request<{ messages: { id: string; role: string; content: string; created_at: string }[] }>(
      '/api/chat/history',
    ),
  clearChat: () => request<void>('/api/chat/history', { method: 'DELETE' }),

  // documents
  documents: () => request<Record<string, unknown>[]>('/api/documents'),
  upload: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Record<string, unknown>>('/api/documents', { method: 'POST', body: form })
  },
  deleteDocument: (id: string) => request<void>(`/api/documents/${id}`, { method: 'DELETE' }),

  // meta
  health: () => request<Record<string, unknown>>('/api/meta/health'),
  capabilities: () => request<{ features: Capability[] }>('/api/meta/capabilities'),
  audit: () => request<{ items: Record<string, unknown>[] }>('/api/meta/audit'),
  billing: () =>
    request<{
      state: string
      badge: string
      plans: { id: string; name: string; price_inr: string; interval: string; features: string[]; recommended?: boolean }[]
      message: string
      live_charges_enabled: boolean
    }>('/api/billing/status'),
  checkout: (planId: string) =>
    request<{ checkout_url: string }>(`/api/billing/checkout?plan_id=${planId}`, { method: 'POST' }),
  contact: (payload: Record<string, unknown>) =>
    request<{ ok: boolean; message: string }>('/api/contact', { method: 'POST', body: JSON.stringify(payload) }),
}

export function authedFileUrl(path: string): string {
  return path
}

/** Download a PDF that needs the auth header, then hand it to the browser. */
export async function downloadPdf(path: string, filename: string): Promise<void> {
  const response = await raw(path, { method: 'GET' })
  if (!response.ok) throw new ApiError(response.status, 'Could not generate that PDF')
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
