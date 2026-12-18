/**
 * /admin/website-lookup — work through Google AI Mode batches for governments missing a website (#2766).
 * The page reads in the order you work (#2797): 1. the batch's places and the Google link, 2. paste the answer,
 * 3. each website's check and review. The same loop runs from a Claude chat (MCP, #2798); see the guide.
 */
import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  fetchLookupBatch,
  fetchLookupSummary,
  recheckLookupBatch,
  reviewLookupAnswer,
  skipLookupBatch,
  submitLookupBatch,
} from '../api/websiteLookup'
import SavePageQueue from '../components/websiteLookup/SavePageQueue'
import { docsUrl } from '../utils/docsLinks'
import { batchAfterSubmit, lookupKeyAction, PASTE_FALLBACK, placeLabel, readClipboardText } from '../utils/websiteLookup'

const GUIDE_URL = docsUrl('/data-sources/google-website-lookup')

const SUMMARY_KEY = ['admin', 'website-lookup', 'summary'] as const
/** How long after a submit or re-check the summary keeps polling: a batch's check takes about a minute. */
const SUMMARY_LIVE_MS = 3 * 60 * 1000
const BATCH_KEY = ['admin', 'website-lookup', 'batch'] as const

function errorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown } } } | undefined
  const detail = e?.response?.data?.detail
  return typeof detail === 'string' ? detail : (e?.message ?? 'Something went wrong.')
}

function verdictCls(verdict: string): string {
  if (verdict === 'official') return 'bg-emerald-100 text-emerald-900'
  if (verdict === 'not_official') return 'bg-rose-100 text-rose-900'
  return 'bg-amber-100 text-amber-900'
}

function statusCls(status: string): string {
  if (status === 'verified') return 'bg-emerald-100 text-emerald-900'
  if (status === 'pending') return 'bg-slate-100 text-slate-700'
  if (status === 'blank') return 'bg-slate-100 text-slate-600'
  if (status === 'unreachable') return 'bg-amber-100 text-amber-900'
  return 'bg-rose-100 text-rose-900'
}

export default function WebsiteLookupAdminPage() {
  const qc = useQueryClient()
  const [batchNo, setBatchNo] = useState<number | null>(null)
  const [jump, setJump] = useState('')
  const [paste, setPaste] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [checkingNote, setCheckingNote] = useState<string | null>(null)
  // #2767: the page's second queue, "Save a page", replaces the Google batches view while it is open.
  const [view, setView] = useState<'google' | 'save'>('google')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // #3542: the summary polls only while sites are being checked: the shown batch says it is checking, or a batch was
  // submitted or re-checked in the last few minutes (its check runs on the server). Never in a background tab.
  const [checkLiveUntil, setCheckLiveUntil] = useState(0)
  const [batchChecking, setBatchChecking] = useState(false)
  const markCheckLive = () => setCheckLiveUntil(Date.now() + SUMMARY_LIVE_MS)
  const summary = useQuery({
    queryKey: SUMMARY_KEY,
    queryFn: fetchLookupSummary,
    refetchInterval: () => (batchChecking || Date.now() < checkLiveUntil ? 15000 : false),
    refetchIntervalInBackground: false,
  })

  // Start on the next batch to do (or batch 1) once the summary loads.
  useEffect(() => {
    if (batchNo == null && summary.data) setBatchNo(summary.data.next_batch_no ?? 1)
  }, [batchNo, summary.data])

  const batch = useQuery({
    queryKey: [...BATCH_KEY, batchNo],
    queryFn: () => fetchLookupBatch(batchNo as number),
    enabled: batchNo != null,
    refetchInterval: (q) => (q.state.data?.checking ? 3000 : false),
    refetchIntervalInBackground: false,
  })
  const wasChecking = useRef(false)
  useEffect(() => {
    const checking = Boolean(batch.data?.checking)
    if (wasChecking.current && !checking) void qc.invalidateQueries({ queryKey: SUMMARY_KEY }) // the check just ended
    wasChecking.current = checking
    setBatchChecking(checking)
  }, [batch.data?.checking, qc])

  const refresh = () => {
    qc.invalidateQueries({ queryKey: SUMMARY_KEY })
    qc.invalidateQueries({ queryKey: BATCH_KEY })
  }

  const submit = useMutation({
    mutationFn: (v: { n: number; text: string }) => submitLookupBatch(v.n, v.text),
    onSuccess: async (_data, v) => {
      setPaste('')
      setMessage(null)
      setCheckingNote(`Batch ${v.n} saved. Its sites are being checked in the background.`)
      markCheckLive()
      // Move on to the next batch that still needs a lookup; the check of this one runs on the server.
      let next: number | null = null
      try {
        const fresh = await fetchLookupSummary()
        next = fresh.next_batch_no ?? null
      } catch {
        next = null
      }
      setBatchNo(batchAfterSubmit(v.n, next))
      refresh()
    },
    onError: (err) => setMessage(errorText(err)),
  })
  const skip = useMutation({
    mutationFn: (n: number) => skipLookupBatch(n),
    onSuccess: () => {
      setMessage('Batch skipped.')
      refresh()
    },
    onError: (err) => setMessage(errorText(err)),
  })
  const recheck = useMutation({
    mutationFn: (n: number) => recheckLookupBatch(n),
    onSuccess: () => {
      setMessage('Re-checking unreachable websites…')
      markCheckLive()
      setTimeout(refresh, 800)
    },
    onError: (err) => setMessage(errorText(err)),
  })

  const review = useMutation({
    mutationFn: (v: { id: number; verdict: 'official' | 'not_official' }) => reviewLookupAnswer(v.id, v.verdict),
    onSuccess: refresh,
    onError: (err) => setMessage(errorText(err)),
  })

  const s = summary.data
  const b = batch.data
  const total = s?.total_batches ?? 0
  const finished = s ? s.done + s.skipped + s.covered : 0
  const pct = total ? Math.round((finished / total) * 100) : 0
  const pasteAndSubmit = async () => {
    if (batchNo == null || submit.isPending) return
    const text = await readClipboardText(navigator.clipboard)
    if (!text) {
      setMessage(PASTE_FALLBACK)
      textareaRef.current?.focus()
      return
    }
    submit.mutate({ n: batchNo, text })
  }

  // Keys: g opens Google, v pastes and submits. Ignored while typing or with a modifier held.
  const keyState = useRef({ googleUrl: null as string | null, pasteAndSubmit, saveView: false })
  keyState.current = { googleUrl: b?.google_url ?? null, pasteAndSubmit, saveView: view === 'save' }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (keyState.current.saveView) return // #2767: the batch keys never act behind the Save a page view
      const action = lookupKeyAction(e)
      if (action === 'google') {
        const url = keyState.current.googleUrl
        if (url) window.open(url, '_blank', 'noopener')
      } else if (action === 'paste') {
        e.preventDefault()
        void keyState.current.pasteAndSubmit()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const go = (n: number) => {
    if (n >= 1 && (!total || n <= total)) {
      setBatchNo(n)
      setPaste('')
      setMessage(null)
      setCheckingNote(null)
    }
  }

  const btn = 'rounded border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50'

  if (view === 'save') return <SavePageQueue onBack={() => setView('google')} />

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-hidden rounded-lg border border-slate-300/80 bg-white p-3 shadow-sm sm:p-4">
      <div className="shrink-0 space-y-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">Website lookup</h2>
          <a
            href={GUIDE_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs font-medium text-teal-800 hover:underline"
          >
            How this works ↗
          </a>
          <button type="button" className={btn} onClick={() => setView('save')}>
            Save a page →
          </button>
        </div>
        <p className="text-xs text-slate-600">
          Three steps per batch: open the places in Google AI Mode, paste its answer, then read each website's check.
          Prefer a chat? The guide shows how to run the same steps from Claude.
        </p>
        {s && (
          <div>
            <div className="h-2 w-full overflow-hidden rounded bg-slate-200" aria-hidden>
              <div className="h-full bg-teal-600" style={{ width: `${pct}%` }} />
            </div>
            <p className="mt-1 text-[11px] text-slate-600">
              {s.done.toLocaleString()} done, {s.skipped.toLocaleString()} skipped,{' '}
              {s.covered.toLocaleString()} already covered by other sources, {s.todo.toLocaleString()} to do
              of {total.toLocaleString()} batches. Answers so far: {s.verified.toLocaleString()} verified,{' '}
              {s.rejected.toLocaleString()} rejected.
            </p>
          </div>
        )}
        {summary.isError && <p className="text-xs text-rose-700" role="alert">{errorText(summary.error)}</p>}
        {!summary.isLoading && total === 0 && (
          <p className="text-sm text-slate-600">
            No batches yet. Build them with{' '}
            <code className="rounded bg-slate-100 px-1">python -m ingestion.website_lookup.cli --build-batches</code>.
          </p>
        )}
        {batchNo != null && total > 0 && (
          <div className="flex flex-wrap items-end gap-2 text-xs">
            <button type="button" className={btn} disabled={batchNo <= 1} onClick={() => go(batchNo - 1)}>
              Previous
            </button>
            <span className="px-1 font-semibold text-slate-900">
              Batch {batchNo} of {total.toLocaleString()}
              {b ? ` (${b.status})` : ''}
            </span>
            <button type="button" className={btn} disabled={batchNo >= total} onClick={() => go(batchNo + 1)}>
              Next
            </button>
            <button
              type="button"
              className={btn}
              disabled={s?.next_batch_no == null}
              onClick={() => s?.next_batch_no != null && go(s.next_batch_no)}
            >
              Next to do
            </button>
            <form
              className="flex items-end gap-1"
              onSubmit={(e) => {
                e.preventDefault()
                go(parseInt(jump, 10))
                setJump('')
              }}
            >
              <input
                className="w-20 rounded border border-slate-300 px-2 py-1.5"
                inputMode="numeric"
                placeholder="Batch #"
                value={jump}
                onChange={(e) => setJump(e.target.value.replace(/\D/g, ''))}
              />
              <button type="submit" className={btn}>Go</button>
            </form>
          </div>
        )}
        {message && (
          <p className="rounded border border-slate-200 bg-slate-50 px-2 py-1.5 text-xs text-slate-800" role="status">
            {message}
          </p>
        )}
        {checkingNote && <p className="text-xs text-slate-600">{checkingNote}</p>}
        {batch.isError && <p className="text-xs text-rose-700" role="alert">{errorText(batch.error)}</p>}
      </div>

      {b && batchNo != null && (
        <div className="min-h-0 flex-1 space-y-3 overflow-auto">
          <section aria-labelledby="lookup-step-1" className="space-y-2">
            <h3 id="lookup-step-1" className="text-sm font-semibold text-slate-900">
              1. Look up these places
            </h3>
            <div className="flex flex-wrap items-center gap-2">
              {b.google_url ? (
                <a
                  href={b.google_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800"
                >
                  Open in Google (g)
                </a>
              ) : (
                <span className="rounded bg-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600">
                  Nothing left to look up
                </span>
              )}
              <span className="text-[11px] text-slate-600">
                {b.place_lines.length} places
                {b.covered_ids.length > 0 &&
                  ` · ${b.covered_ids.length} left out because they already have a website`}
              </span>
            </div>
            {b.place_lines.length > 0 && (
              <ul className="grid grid-cols-1 gap-x-4 text-xs text-slate-700 sm:grid-cols-2 lg:grid-cols-3">
                {b.place_lines.map((line) => (
                  <li key={line} className="truncate" title={line}>
                    {placeLabel(line)}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="lookup-step-2" className="space-y-2">
            <h3 id="lookup-step-2" className="text-sm font-semibold text-slate-900">
              2. Paste Google&apos;s answer
            </h3>
            <textarea
              ref={textareaRef}
              className="h-32 w-full rounded border border-slate-300 p-2 font-mono text-xs"
              placeholder="Copy Google's whole answer and paste it here (id,website lines)"
              value={paste}
              onChange={(e) => setPaste(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className="rounded bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50"
                disabled={submit.isPending}
                onClick={() => void pasteAndSubmit()}
              >
                Paste and submit (v)
              </button>
              <button
                type="button"
                className={btn}
                disabled={!paste.trim() || submit.isPending}
                onClick={() => submit.mutate({ n: batchNo, text: paste })}
              >
                {b.status === 'done' ? 'Re-submit' : 'Submit'}
              </button>
              <button type="button" className={btn} disabled={skip.isPending} onClick={() => skip.mutate(batchNo)}>
                Skip this batch
              </button>
            </div>
          </section>

          <section aria-labelledby="lookup-step-3" className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 id="lookup-step-3" className="text-sm font-semibold text-slate-900">
                3. Check each website
              </h3>
              <span className="text-[11px] text-slate-600">
                Passed sites can also be judged from a Claude chat with the website-lookup tools (lookup_review_queue,
                lookup_record_reviews).
              </span>
              {b.answers.length > 0 && (
                <button type="button" className={btn} disabled={recheck.isPending} onClick={() => recheck.mutate(batchNo)}>
                  Re-check unreachable
                </button>
              )}
            </div>
          {b.answers.length === 0 ? (
            <p className="text-xs text-slate-600">Results show here after you submit Google&apos;s answer.</p>
          ) : (
            <>
              <p className="text-[11px] text-slate-600">
                {b.checking ? 'Checking… ' : ''}
                {Object.entries(b.status_counts)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join(', ')}
              </p>
              <table className="w-full border-collapse text-left text-xs">
                <thead className="sticky top-0 bg-slate-100 text-[11px] text-slate-600">
                  <tr>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Place</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Website</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Check</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Review</th>
                  </tr>
                </thead>
                <tbody>
                  {b.answers.map((a) => (
                    <tr key={a.jurisdiction_id} className="border-b border-slate-100 align-top">
                      <td className="px-2 py-1.5">
                        {a.name ?? a.jurisdiction_id}
                        {a.state_code ? `, ${a.state_code}` : ''}
                        <div className="font-mono text-[10px] text-slate-500">{a.jurisdiction_id}</div>
                      </td>
                      <td className="px-2 py-1.5">
                        {a.website_url ? (
                          <a href={a.website_url} target="_blank" rel="noopener noreferrer" className="text-teal-800 hover:underline">
                            {a.website_url}
                          </a>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="px-2 py-1.5">
                        <span className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${statusCls(a.check_status)}`}>
                          {a.check_status === 'pending' ? 'checking…' : a.check_status}
                        </span>
                        {a.check_detail && <span className="ml-1 text-[10px] text-slate-500">{a.check_detail}</span>}
                      </td>
                      <td className="px-2 py-1.5">
                        {a.review_verdict && (
                          <div>
                            <span className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${verdictCls(a.review_verdict)}`}>
                              {a.review_verdict}
                            </span>
                            <span className="ml-1 text-[10px] text-slate-500">
                              {a.reviewed_by ? `by ${a.reviewed_by}` : ''}
                            </span>
                            {a.review_reason && a.review_reason !== a.reviewed_by && (
                              <div className="max-w-xs text-[10px] text-slate-600">{a.review_reason}</div>
                            )}
                          </div>
                        )}
                        {a.check_status === 'verified' && a.answer_id != null && (
                          <div className="mt-1 flex gap-1">
                            <button
                              type="button"
                              className={btn}
                              disabled={review.isPending}
                              onClick={() => review.mutate({ id: a.answer_id as number, verdict: 'official' })}
                            >
                              Official
                            </button>
                            <button
                              type="button"
                              className={btn}
                              disabled={review.isPending}
                              onClick={() => review.mutate({ id: a.answer_id as number, verdict: 'not_official' })}
                            >
                              Not official
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          </section>
        </div>
      )}
    </div>
  )
}
