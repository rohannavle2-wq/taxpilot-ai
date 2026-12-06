import { useEffect, useState } from 'react'
import { Check, CreditCard, Loader2 } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { rupees } from '../lib/format'
import { track } from '../lib/analytics'
import { Badge, Card, ErrorNote, InfoNote, NotConnected, SectionTitle, Spinner } from '../components/ui'

interface Billing {
  state: string
  badge: string
  plans: { id: string; name: string; price_inr: string; interval: string; features: string[]; recommended?: boolean }[]
  message: string
  live_charges_enabled: boolean
}

export default function Billing() {
  const [data, setData] = useState<Billing | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  useEffect(() => {
    api.billing().then(setData).catch(() => setError('Could not load billing.'))
  }, [])

  async function startCheckout(planId: string) {
    setBusy(planId)
    setError(null)
    try {
      const result = await api.checkout(planId)
      track('checkout_started', { plan: planId, mode: 'test' })
      if (result.checkout_url) window.location.href = result.checkout_url
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start checkout.')
    } finally {
      setBusy(null)
    }
  }

  if (!data) return error ? <ErrorNote>{error}</ErrorNote> : <Spinner label="Loading plans" />

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Billing</h1>
          <p className="mt-0.5 text-sm text-navy-500">Plans for individuals, growing businesses and practices.</p>
        </div>
        <Badge tone={data.state === 'test' ? 'test' : 'not_configured'}>{data.badge}</Badge>
      </div>

      {data.state !== 'test' ? (
        <NotConnected
          title="Payments are not connected on this deployment"
          needs={data.message}
        />
      ) : (
        <div className="rounded-lg border border-purple-200 bg-purple-50 px-3 py-2.5 text-sm text-purple-900">
          Stripe TEST mode. Use card 4242 4242 4242 4242 with any future expiry. No real money moves,
          and no live charge can be taken from this page.
        </div>
      )}

      {error ? <ErrorNote>{error}</ErrorNote> : null}

      <div className="grid gap-4 sm:grid-cols-3">
        {data.plans.map((plan) => (
          <Card
            key={plan.id}
            className={`flex flex-col p-5 ${plan.recommended ? 'ring-2 ring-mint-400' : ''}`}
          >
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-navy-800">{plan.name}</p>
              {plan.recommended ? <Badge tone="live">popular</Badge> : null}
            </div>
            <p className="mt-2 text-2xl font-bold tabular-nums text-navy-900">
              {Number(plan.price_inr) === 0 ? 'Free' : rupees(plan.price_inr, true)}
              {Number(plan.price_inr) > 0 ? <span className="text-sm font-normal text-navy-500">/{plan.interval}</span> : null}
            </p>
            <ul className="mt-4 flex-1 space-y-1.5">
              {plan.features.map((feature) => (
                <li key={feature} className="flex gap-2 text-xs text-navy-600">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-mint-500" aria-hidden />
                  {feature}
                </li>
              ))}
            </ul>
            <button
              type="button"
              className={`mt-5 w-full ${plan.recommended ? 'btn-accent' : 'btn-ghost'}`}
              disabled={data.state !== 'test' || busy !== null || Number(plan.price_inr) === 0}
              onClick={() => startCheckout(plan.id)}
            >
              {busy === plan.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <CreditCard className="h-4 w-4" />}
              {Number(plan.price_inr) === 0 ? 'Included' : data.state === 'test' ? 'Pay (test)' : 'Not connected'}
            </button>
          </Card>
        ))}
      </div>

      <Card className="p-4 sm:p-5">
        <SectionTitle title="What the buttons do" />
        <ul className="space-y-1.5 text-sm text-navy-600">
          <li>
            <strong>Not connected</strong> — the button is disabled and says why. No dead-looking control
            that silently fails.
          </li>
          <li>
            <strong>TEST mode</strong> — a Stripe test checkout session is created server-side; the card is
            never charged for real.
          </li>
          <li>
            <strong>Live mode</strong> — not offered. Enabling it needs a Stripe account, KYC and a
            deliberate config change by the owner.
          </li>
        </ul>
      </Card>

      <InfoNote>
        Taking money in India also means GST on your own subscription invoices, a payment-gateway
        merchant account and RBI-compliant recurring mandates. Those are business decisions, not
        engineering ones.
      </InfoNote>
    </div>
  )
}
