import { useEffect, useRef, useState } from 'react'
import { FileUp, Loader2, ScanLine, Trash2 } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { rupees, shortDate } from '../lib/format'
import { track } from '../lib/analytics'
import { Badge, Card, EmptyState, ErrorNote, InfoNote, Spinner } from '../components/ui'

interface Doc {
  id: string
  filename: string
  content_type: string
  size_bytes: number
  status: string
  created_at: string
  extracted: {
    gstins?: string[]
    dates?: string[]
    amounts?: string[]
    largest_amount?: string | null
    invoice_number?: string | null
    missing?: string[]
    issues?: string[]
    summary?: string
    confidence?: string
    needs_ca_review?: boolean
    extraction_method?: string
    next_step?: string
  } | null
}

export default function Documents() {
  const [docs, setDocs] = useState<Doc[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)

  async function load() {
    try {
      setDocs((await api.documents()) as unknown as Doc[])
    } catch {
      setError('Could not load your documents.')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  async function upload(file: File) {
    setBusy(true)
    setError(null)
    try {
      await api.upload(file)
      track('document_uploaded', { type: file.type })
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not read that file.')
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-navy-900 sm:text-2xl">Document analyzer</h1>
        <p className="mt-0.5 text-sm text-navy-500">
          Upload an invoice or receipt and get the figures, the GSTINs, and what is missing.
        </p>
      </div>

      <Card className="p-4 sm:p-6">
        <div
          className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-navy-200 bg-navy-50/50 px-4 py-10 text-center"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            const file = e.dataTransfer.files?.[0]
            if (file) void upload(file)
          }}
        >
          <ScanLine className="h-8 w-8 text-navy-400" aria-hidden />
          <p className="mt-3 text-sm font-semibold text-navy-800">Drop a PDF or photo of a bill</p>
          <p className="mt-1 max-w-sm text-xs text-navy-500">
            PDFs with a text layer are read directly. Images use Tesseract OCR. Nothing leaves your
            workspace.
          </p>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf,image/*"
            className="sr-only"
            id="doc-upload"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) void upload(file)
            }}
          />
          <label htmlFor="doc-upload" className="btn-primary mt-4 cursor-pointer">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
            {busy ? 'Reading…' : 'Choose a file'}
          </label>
        </div>
        {error ? <div className="mt-3"><ErrorNote>{error}</ErrorNote></div> : null}
      </Card>

      {docs === null ? (
        <Spinner label="Loading documents" />
      ) : docs.length === 0 ? (
        <Card>
          <EmptyState title="No documents yet" body="Upload a bill to see the extracted fields here." />
        </Card>
      ) : (
        <div className="space-y-3">
          {docs.map((doc) => (
            <Card key={doc.id} className="p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-sm font-semibold text-navy-900">{doc.filename}</p>
                    <Badge tone={doc.status === 'extracted' ? 'live' : 'warning'}>{doc.status}</Badge>
                    {doc.extracted?.needs_ca_review ? <Badge tone="warning">needs review</Badge> : null}
                  </div>
                  <p className="mt-0.5 text-xs text-navy-500">
                    {shortDate(doc.created_at)} · {(doc.size_bytes / 1024).toFixed(0)} KB ·{' '}
                    {doc.extracted?.extraction_method || 'stored'}
                  </p>
                </div>
                <button
                  type="button"
                  className="rounded-md p-2 text-navy-400 hover:bg-red-50 hover:text-red-600"
                  aria-label={`Delete ${doc.filename}`}
                  onClick={async () => {
                    try {
                      await api.deleteDocument(doc.id)
                      await load()
                    } catch {
                      setError('Could not delete that document.')
                    }
                  }}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              {doc.extracted ? (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg bg-navy-50 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                      Extracted
                    </p>
                    <dl className="mt-1.5 space-y-1 text-xs">
                      <Row label="Invoice no." value={doc.extracted.invoice_number || '—'} />
                      <Row
                        label="Largest amount"
                        value={doc.extracted.largest_amount ? rupees(doc.extracted.largest_amount, true) : '—'}
                      />
                      <Row label="GSTINs" value={(doc.extracted.gstins || []).join(', ') || '—'} />
                      <Row label="Dates" value={(doc.extracted.dates || []).slice(0, 2).join(', ') || '—'} />
                    </dl>
                  </div>
                  <div className="rounded-lg bg-amber-50/70 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-amber-800">
                      Check before booking
                    </p>
                    {(doc.extracted.missing || []).length === 0 &&
                    (doc.extracted.issues || []).length === 0 ? (
                      <p className="mt-1.5 text-xs text-amber-900">Nothing flagged on this document.</p>
                    ) : (
                      <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs text-amber-900">
                        {(doc.extracted.missing || []).map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                        {(doc.extracted.issues || []).map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    )}
                    {doc.extracted.next_step ? (
                      <p className="mt-2 text-xs text-amber-900">{doc.extracted.next_step}</p>
                    ) : null}
                  </div>
                </div>
              ) : null}

              {doc.extracted?.summary ? (
                <p className="mt-2 text-xs text-navy-500">{doc.extracted.summary}</p>
              ) : null}
            </Card>
          ))}
        </div>
      )}

      <InfoNote>
        Extraction is heuristic — text patterns for GSTIN, dates and amounts. It tells you what it
        could not find instead of inventing a value. Confirm the rate before filing.
      </InfoNote>
    </div>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-2">
      <dt className="text-navy-500">{label}</dt>
      <dd className="truncate text-right font-medium text-navy-800">{value}</dd>
    </div>
  )
}
