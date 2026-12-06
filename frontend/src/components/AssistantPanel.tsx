import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Loader2, Send, ShieldCheck, Sparkles } from 'lucide-react'
import { api, ApiError, type ChatReply, type ChatStatus } from '../lib/api'
import { rupees } from '../lib/format'
import { track } from '../lib/analytics'
import { ErrorNote, NeedsReview, NotConnected } from './ui'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: { title: string; url: string }[]
  calculation?: ChatReply['calculation']
  needsReview?: boolean
}

const SUGGESTIONS = [
  'How much income tax on 24 lakh salary?',
  'Explain CGST vs SGST on a local invoice',
  'What is a journal entry? Give a simple example',
  'GST on a ₹45,000 consulting invoice',
]

export default function AssistantPanel({ compact = false }: { compact?: boolean }) {
  const [status, setStatus] = useState<ChatStatus | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const listRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    api.chatStatus().then(setStatus).catch(() => setStatus(null))
    api
      .chatHistory()
      .then((data) =>
        setMessages(
          data.messages.map((m) => ({
            id: m.id,
            role: m.role === 'user' ? 'user' : 'assistant',
            content: m.content,
          })),
        ),
      )
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    // Scroll the message list only — never the page. `scrollIntoView` here
    // would drag the whole dashboard down to the panel on first paint.
    const list = listRef.current
    if (list) list.scrollTop = list.scrollHeight
  }, [messages, busy])

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    setInput('')
    setError(null)
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: question }])
    setBusy(true)
    track('ai_question_asked', { configured: status?.configured ?? false })
    try {
      const reply = await api.chat(question)
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: reply.reply || '',
          citations: reply.citations,
          calculation: reply.calculation,
          needsReview: reply.needs_ca_review,
        },
      ])
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The assistant could not answer just now.')
    } finally {
      setBusy(false)
    }
  }

  const unconfigured = status !== null && !status.configured

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 border-b border-navy-100 px-4 py-3">
        <Sparkles className="h-4 w-4 text-mint-500" aria-hidden />
        <p className="text-sm font-semibold text-navy-800">AI Accountant</p>
        {status ? (
          <span className="ml-auto flex items-center gap-1 text-[11px] text-navy-500">
            <ShieldCheck className="h-3.5 w-3.5 text-mint-500" aria-hidden />
            {status.configured ? 'Answers cite sources' : 'Chat not configured'}
          </span>
        ) : null}
      </div>

      <div
        ref={listRef}
        className={`flex-1 space-y-3 overflow-y-auto px-4 py-4 ${compact ? 'max-h-[320px] min-h-[220px]' : 'min-h-[380px]'}`}
      >
        {messages.length === 0 && !unconfigured ? (
          <div className="space-y-3">
            <p className="text-sm text-navy-600">
              Ask about GST, income tax, journal entries or your own books. Numbers come from the
              app&rsquo;s calculators; the assistant explains them and cites where the rule comes
              from.
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => send(s)}
                  className="rounded-full border border-navy-200 bg-white px-3 py-1.5 text-xs text-navy-700 hover:border-mint-400 hover:text-mint-600"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {unconfigured && messages.length === 0 ? (
          <div className="space-y-3">
            <NotConnected
              title="The AI assistant is not configured"
              needs={
                compact
                  ? 'Set GEMINI_API_KEY on the server to enable written answers. The calculators below still work.'
                  : status?.notice ||
                    'Set GEMINI_API_KEY in the server environment and restart the API to enable written explanations.'
              }
            />
            <p className="text-xs leading-relaxed text-navy-500">
              The calculators still work — try a tax or GST question and you will get the engine&rsquo;s
              numbers with the full working, just without the prose explanation.
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.slice(0, 3).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => send(s)}
                  className="rounded-full border border-navy-200 bg-white px-3 py-1.5 text-xs text-navy-700 hover:border-mint-400"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {messages.map((message) => (
          <div key={message.id} className={message.role === 'user' ? 'flex justify-end' : ''}>
            <div
              className={
                message.role === 'user'
                  ? 'max-w-[85%] rounded-2xl rounded-br-md bg-navy-800 px-3.5 py-2.5 text-sm text-white'
                  : 'max-w-full space-y-2'
              }
            >
              {message.role === 'user' ? (
                message.content
              ) : (
                <>
                  <div className="whitespace-pre-wrap rounded-2xl rounded-bl-md bg-navy-50 px-3.5 py-2.5 text-sm leading-relaxed text-navy-800">
                    {message.content}
                  </div>
                  {message.calculation ? <CalculationBlock calculation={message.calculation} /> : null}
                  {message.needsReview ? <NeedsReview /> : null}
                  {message.citations && message.citations.length > 0 ? (
                    <div className="space-y-1 pl-1">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                        Sources
                      </p>
                      {message.citations.map((c) => (
                        <a
                          key={c.url + c.title}
                          href={c.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="block text-xs text-mint-600 underline decoration-mint-400 underline-offset-2"
                        >
                          {c.title}
                        </a>
                      ))}
                    </div>
                  ) : null}
                </>
              )}
            </div>
          </div>
        ))}

        {busy ? (
          <div className="flex items-center gap-2 text-sm text-navy-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Thinking…
          </div>
        ) : null}
        {error ? <ErrorNote>{error}</ErrorNote> : null}
      </div>

      <form
        className="border-t border-navy-100 p-3"
        onSubmit={(event) => {
          event.preventDefault()
          void send(input)
        }}
      >
        <div className="flex items-end gap-2">
          <label className="sr-only" htmlFor="chat-input">
            Your question
          </label>
          <textarea
            id="chat-input"
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                void send(input)
              }
            }}
            placeholder="Ask about GST, tax, or your books…"
            className="input max-h-32 min-h-[44px] resize-y py-2.5"
          />
          <button
            type="submit"
            className="btn-accent min-h-[44px] px-3.5"
            disabled={busy || !input.trim()}
            aria-label="Send question"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
        {compact ? (
          <Link to="/assistant" className="tap mt-2 block w-full justify-center text-center text-[11px] text-mint-600 hover:underline">
            Open the full assistant
          </Link>
        ) : null}
      </form>
    </div>
  )
}

function CalculationBlock({ calculation }: { calculation: NonNullable<ChatReply['calculation']> }) {
  const result = calculation.result as Record<string, string>
  const isTax = calculation.engine === 'income_tax'
  const steps = (result.steps as unknown as { label: string; amount: string; detail?: string }[]) || []

  return (
    <div className="rounded-xl border border-navy-100 bg-white p-3">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
        Calculated by the tax engine
      </p>
      {isTax ? (
        <div className="mt-2 space-y-1">
          {steps.map((step) => (
            <div key={step.label} className="flex items-baseline justify-between gap-3 text-xs">
              <span className="text-navy-600">{step.label}</span>
              <span className="tabular-nums font-medium text-navy-800">{rupees(step.amount, true)}</span>
            </div>
          ))}
          <div className="mt-2 flex items-baseline justify-between border-t border-navy-100 pt-2 text-sm font-semibold">
            <span>Total tax</span>
            <span className="tabular-nums text-mint-600">{rupees(result.total_tax, true)}</span>
          </div>
        </div>
      ) : (
        <div className="mt-2 space-y-1 text-xs">
          <Row label="Taxable value" value={result.taxable_value} />
          <Row label={`CGST`} value={result.cgst} />
          <Row label="SGST" value={result.sgst} />
          <Row label="IGST" value={result.igst} />
          <div className="mt-2 flex items-baseline justify-between border-t border-navy-100 pt-2 text-sm font-semibold">
            <span>Total</span>
            <span className="tabular-nums text-mint-600">{rupees(result.total, true)}</span>
          </div>
        </div>
      )}
    </div>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <span className="text-navy-600">{label}</span>
      <span className="tabular-nums font-medium text-navy-800">{rupees(value, true)}</span>
    </div>
  )
}
