import { useState } from 'react'
import { Check, Loader2, Mail, MessageSquare } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { track } from '../lib/analytics'
import { Card, ErrorNote, InfoNote, SectionTitle } from '../components/ui'

export default function Contact() {
  const [form, setForm] = useState({ name: '', email: '', subject: '', message: '' })
  const [consent, setConsent] = useState(true)
  const [honeypot, setHoneypot] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setFieldErrors({})
    try {
      await api.contact({ ...form, consent, website: honeypot })
      track('contact_submitted')
      setSent(true)
      setForm({ name: '', email: '', subject: '', message: '' })
    } catch (err) {
      if (err instanceof ApiError && err.fields) {
        setFieldErrors(Object.fromEntries(err.fields.map((f) => [f.field, f.message])))
        setError('Please check the highlighted fields.')
      } else {
        setError(err instanceof ApiError ? err.message : 'Could not send your message.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Contact us</h1>
        <p className="mt-0.5 text-sm text-navy-500">
          Questions about GST, a migration from another tool, or a plan for your practice — tell us
          what you need.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          [Mail, 'Email', 'We reply within one business day.'],
          [MessageSquare, 'Onboarding', 'Bring your last GST return and we will map the opening balances.'],
          [Check, 'No sales calls', 'We answer by email unless you ask us to call.'],
        ].map(([Icon, title, body]) => {
          const I = Icon as typeof Mail
          return (
            <Card key={title as string} className="p-4">
              <I className="h-4 w-4 text-mint-500" aria-hidden />
              <p className="mt-2 text-sm font-semibold text-navy-800">{title as string}</p>
              <p className="mt-0.5 text-xs leading-relaxed text-navy-500">{body as string}</p>
            </Card>
          )
        })}
      </div>

      <Card className="p-4 sm:p-6">
        <SectionTitle title="Send a message" />
        {sent ? (
          <div className="rounded-lg border border-mint-200 bg-mint-50 px-4 py-5 text-sm text-mint-800">
            <p className="font-semibold">Message received.</p>
            <p className="mt-1">
              We have your note and will reply to the email you gave. If you need to add something,
              send another message.
            </p>
            <button type="button" className="btn-ghost mt-4" onClick={() => setSent(false)}>
              Send another
            </button>
          </div>
        ) : (
          <form className="space-y-3.5" onSubmit={submit} noValidate>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="c-name">
                  Your name
                </label>
                <input
                  id="c-name"
                  className="input"
                  required
                  value={form.name}
                  aria-invalid={Boolean(fieldErrors.name)}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
                {fieldErrors.name ? <p className="mt-1 text-xs text-red-600">{fieldErrors.name}</p> : null}
              </div>
              <div>
                <label className="label" htmlFor="c-email">
                  Email
                </label>
                <input
                  id="c-email"
                  type="email"
                  className="input"
                  required
                  value={form.email}
                  aria-invalid={Boolean(fieldErrors.email)}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
                {fieldErrors.email ? <p className="mt-1 text-xs text-red-600">{fieldErrors.email}</p> : null}
              </div>
            </div>
            <div>
              <label className="label" htmlFor="c-subject">
                Subject (optional)
              </label>
              <input
                id="c-subject"
                className="input"
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
              />
            </div>
            <div>
              <label className="label" htmlFor="c-message">
                Message
              </label>
              <textarea
                id="c-message"
                rows={5}
                className="input"
                required
                minLength={10}
                value={form.message}
                aria-invalid={Boolean(fieldErrors.message)}
                onChange={(e) => setForm({ ...form, message: e.target.value })}
                placeholder="At least 10 characters — tell us what you need."
              />
              {fieldErrors.message ? <p className="mt-1 text-xs text-red-600">{fieldErrors.message}</p> : null}
            </div>

            {/* Honeypot: hidden from people, tempting to bots. */}
            <div className="hidden" aria-hidden>
              <label htmlFor="website">Website</label>
              <input id="website" tabIndex={-1} autoComplete="off" value={honeypot} onChange={(e) => setHoneypot(e.target.value)} />
            </div>

            <label className="flex items-start gap-2 text-xs text-navy-600">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-navy-200 text-mint-500"
              />
              I agree to be contacted about this message. We do not add you to a mailing list.
            </label>

            {error ? <ErrorNote>{error}</ErrorNote> : null}

            <button type="submit" className="btn-primary" disabled={busy || !consent}>
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mail className="h-4 w-4" />}
              Send message
            </button>
          </form>
        )}
      </Card>

      <InfoNote>
        Messages are stored in the app&rsquo;s database with the time and IP for abuse prevention, and
        every submission is rate limited. Email notification on submission needs an SMTP address set
        by the operator.
      </InfoNote>
    </div>
  )
}
