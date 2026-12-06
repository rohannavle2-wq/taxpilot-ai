import { Link } from 'react-router-dom'

const COPY = {
  privacy: {
    title: 'Privacy notice',
    intro:
      'This is a working draft for the demo deployment. It describes what the application actually does today — replace it with a reviewed notice before you take real customer data.',
    sections: [
      ['What we store', 'Your account details, your business details (GSTIN and PAN are encrypted at rest), the ledger entries, invoices and documents you upload, and an audit log of changes.'],
      ['Analytics', 'No analytics is loaded until you accept it. If you accept, Google Analytics 4 receives page views and the events listed in our event map. You can clear your choice by clearing site data.'],
      ['Who can see it', 'Only your own account. Every query is scoped to your user id; another customer cannot read, change or delete your records.'],
      ['AI answers', 'When the assistant is configured, your question and a summary of your books are sent to the model provider to generate an explanation. Numbers are computed on our server before the request, never by the model.'],
      ['Retention and deletion', 'Records stay until you delete them. Account deletion is not self-serve yet.'],
      ['Your rights', 'Write to the contact address to ask for a copy or deletion of your data.'],
    ],
  },
  terms: {
    title: 'Terms of use',
    intro:
      'Working draft for the demo deployment. TaxPilot produces calculations and explanations; it is not your tax adviser and it does not file returns.',
    sections: [
      ['Not tax advice', 'Everything here is arithmetic on the inputs you supply, based on published rules. It is not professional advice. Engage a chartered accountant for filing, notices and anything with legal consequences.'],
      ['Accuracy', 'Rates carry a source URL and a verification date. Where a rule could not be verified, the app refuses to compute and asks for CA review. You remain responsible for what you file.'],
      ['Acceptable use', 'Use the service for your own business records. Do not upload other people\'s data without their permission.'],
      ['Availability', 'This deployment is provided as-is for evaluation. No uptime commitment is made.'],
    ],
  },
}

export default function Legal({ kind }: { kind: 'privacy' | 'terms' }) {
  const copy = COPY[kind]
  return (
    <div className="min-h-screen bg-white px-6 py-12">
      <div className="mx-auto max-w-2xl">
        <Link to="/" className="text-sm font-semibold text-mint-600 hover:underline">
          ← TaxPilot AI
        </Link>
        <h1 className="mt-6 text-2xl font-bold tracking-tight text-navy-900">{copy.title}</h1>
        <p className="mt-3 text-sm leading-relaxed text-navy-600">{copy.intro}</p>
        <div className="mt-8 space-y-6">
          {copy.sections.map(([heading, body]) => (
            <section key={heading}>
              <h2 className="text-sm font-semibold text-navy-900">{heading}</h2>
              <p className="mt-1 text-sm leading-relaxed text-navy-600">{body}</p>
            </section>
          ))}
        </div>
        <p className="mt-10 text-xs text-navy-500">Last updated 6 December 2026.</p>
      </div>
    </div>
  )
}
