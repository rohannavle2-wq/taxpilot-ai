import { Link } from 'react-router-dom'
import { BookOpen, Calculator, ShieldCheck } from 'lucide-react'
import AssistantPanel from '../components/AssistantPanel'
import { Card, InfoNote, SectionTitle } from '../components/ui'

const TOPICS = [
  {
    icon: Calculator,
    title: 'Numbers come from the engine',
    body: 'Ask “tax on 24 lakh” and the calculator runs first. The assistant explains those exact figures — it is not allowed to do the arithmetic itself.',
  },
  {
    icon: BookOpen,
    title: 'Citations, not confidences',
    body: 'Every claim about a rate, limit or deadline links to the official source it came from. If the source is not in the corpus, you will be told so.',
  },
  {
    icon: ShieldCheck,
    title: 'It will say “get a CA”',
    body: 'Notices, audits, cross-border income and anything with legal consequences get a recommendation to see a chartered accountant rather than a guess.',
  },
]

export default function Assistant() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">AI Accountant</h1>
        <p className="mt-0.5 text-sm text-navy-500">
          Accounting and India-tax questions, answered with the app&rsquo;s own calculators behind them.
        </p>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="flex h-[560px] flex-col overflow-hidden xl:col-span-2">
          <AssistantPanel />
        </Card>

        <div className="space-y-4">
          <Card className="p-4 sm:p-5">
            <SectionTitle title="How this assistant works" />
            <div className="space-y-4">
              {TOPICS.map((topic) => {
                const Icon = topic.icon
                return (
                  <div key={topic.title} className="flex gap-3">
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-mint-500" aria-hidden />
                    <div>
                      <p className="text-sm font-semibold text-navy-800">{topic.title}</p>
                      <p className="mt-0.5 text-xs leading-relaxed text-navy-500">{topic.body}</p>
                    </div>
                  </div>
                )
              })}
            </div>
          </Card>

          <Card className="p-4 sm:p-5">
            <SectionTitle title="Try this" />
            <ul className="space-y-2 text-sm text-navy-600">
              <li>“Show me a journal entry for paying rent with GST.”</li>
              <li>“How much tax on ₹18,00,000 under the old regime with 80C?”</li>
              <li>“Is GST 18% or 5% on a restaurant bill?”</li>
              <li>“What is input tax credit, in one paragraph?”</li>
            </ul>
            <Link to="/tax" className="tap mt-2 text-xs font-semibold text-mint-600 hover:underline">
              Open the tax calculators instead →
            </Link>
          </Card>

          <InfoNote>
            The assistant cannot file returns, move money, or see another customer&rsquo;s books. It only
            reads the data in your own workspace.
          </InfoNote>
        </div>
      </div>
    </div>
  )
}
