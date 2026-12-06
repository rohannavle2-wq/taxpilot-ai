import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ArrowRight, BookOpenCheck, Loader2 } from 'lucide-react'
import { ApiError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { track } from '../lib/analytics'
import { ErrorNote } from '../components/ui'

type Mode = 'login' | 'register'

export default function Login() {
  const { user, login, register, demo, loading } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [mode, setMode] = useState<Mode>('login')
  const [busy, setBusy] = useState<'demo' | 'form' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState({
    email: 'demo@taxpilot.ai',
    password: 'TaxPilotDemo2026',
    full_name: '',
    business_name: '',
  })

  const from = (location.state as { from?: string } | null)?.from || '/'

  useEffect(() => {
    if (!loading && user) navigate(from, { replace: true })
  }, [loading, user, from, navigate])

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    setBusy('form')
    try {
      if (mode === 'login') {
        await login(form.email, form.password)
        track('login')
      } else {
        await register({
          email: form.email,
          password: form.password,
          full_name: form.full_name,
          business_name: form.business_name || null,
        })
        track('sign_up')
      }
      navigate(from, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
    } finally {
      setBusy(null)
    }
  }

  async function startDemo() {
    setError(null)
    setBusy('demo')
    try {
      await demo()
      track('demo_started')
      navigate('/', { replace: true })
    } catch {
      setError('Could not open the demo workspace. Is the API running?')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col justify-center px-6 py-10 sm:px-12">
        <div className="mx-auto w-full max-w-sm">
          <Link to="/" className="mb-8 flex items-center gap-2.5">
            <BookOpenCheck className="h-7 w-7 text-mint-500" aria-hidden />
            <span className="text-xl font-bold tracking-tight text-navy-800">TaxPilot AI</span>
          </Link>

          <h1 className="text-2xl font-bold tracking-tight text-navy-900">
            {mode === 'login' ? 'Sign in to your books' : 'Create your workspace'}
          </h1>
          <p className="mt-1.5 text-sm text-navy-500">
            {mode === 'login'
              ? 'Your books, GST and tax estimates in one place.'
              : 'Set up in under a minute. No card needed.'}
          </p>

          <form className="mt-6 space-y-4" onSubmit={submit}>
            {mode === 'register' ? (
              <>
                <div>
                  <label className="label" htmlFor="full_name">
                    Your name
                  </label>
                  <input
                    id="full_name"
                    className="input"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    required
                    autoComplete="name"
                  />
                </div>
                <div>
                  <label className="label" htmlFor="business_name">
                    Business name (optional)
                  </label>
                  <input
                    id="business_name"
                    className="input"
                    value={form.business_name}
                    onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                    autoComplete="organization"
                  />
                </div>
              </>
            ) : null}

            <div>
              <label className="label" htmlFor="email">
                Email
              </label>
              <input
                id="email"
                type="email"
                className="input"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
                autoComplete="email"
                autoCapitalize="none"
                spellCheck={false}
              />
            </div>
            <div>
              <label className="label" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                type="password"
                className="input"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                required
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                minLength={mode === 'register' ? 10 : undefined}
              />
              {mode === 'register' ? (
                <p className="mt-1 text-xs text-navy-500">
                  At least 10 characters, with a letter and a digit.
                </p>
              ) : null}
            </div>

            {error ? <ErrorNote>{error}</ErrorNote> : null}

            <button type="submit" className="btn-primary w-full" disabled={busy !== null}>
              {busy === 'form' ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {mode === 'login' ? 'Sign in' : 'Create workspace'}
            </button>
          </form>

          <div className="my-5 flex items-center gap-3">
            <span className="h-px flex-1 bg-navy-100" />
            <span className="text-xs text-navy-500">or</span>
            <span className="h-px flex-1 bg-navy-100" />
          </div>

          <button type="button" onClick={startDemo} className="btn-ghost w-full" disabled={busy !== null}>
            {busy === 'demo' ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Explore with demo data
            <ArrowRight className="h-4 w-4" />
          </button>

          <p className="mt-5 text-center text-sm text-navy-500">
            {mode === 'login' ? "Don't have an account? " : 'Already have one? '}
            <button
              type="button"
              className="link"
              onClick={() => {
                setMode(mode === 'login' ? 'register' : 'login')
                setError(null)
              }}
            >
              {mode === 'login' ? 'Create one' : 'Sign in'}
            </button>
          </p>

          <p className="mt-6 text-center text-[11px] leading-relaxed text-navy-500">
            Demo credentials are pre-filled: demo@taxpilot.ai. Sample data only — never enter real
            client information in the demo.
          </p>
        </div>
      </div>

      <div className="hidden flex-col justify-center bg-navy-800 px-12 py-10 lg:flex">
        <div className="max-w-md">
          <p className="text-xs font-semibold uppercase tracking-widest text-mint-400">
            Built for Indian businesses
          </p>
          <h2 className="mt-3 text-3xl font-bold leading-tight text-white">
            Your books and your tax maths, done properly.
          </h2>
          <ul className="mt-8 space-y-4 text-sm text-navy-100">
            {[
              'Every rupee calculated by a deterministic engine — the AI explains, it never guesses your numbers.',
              'GST splits, invoices and PDFs that match the rules in force on the invoice date.',
              'Income tax for the old and new regime, with the slab working shown.',
              'Rates carry a source URL and a verification date. Unverified years say "needs CA review".',
            ].map((line) => (
              <li key={line} className="flex gap-3">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-mint-400" />
                <span>{line}</span>
              </li>
            ))}
          </ul>
          <p className="mt-10 text-xs text-navy-200">
            {typeof window !== 'undefined' ? '' : ''}
            TaxPilot AI does not file returns. Estimates are arithmetic on your inputs, not tax
            advice.
          </p>
        </div>
      </div>
    </div>
  )
}
