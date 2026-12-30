/**
 * #2767: "Save a page" on /admin/website-lookup — directory pages our crawler can't read (a bot check, a 403, dropped
 * connections), saved one at a time by a person. Open the page in your own browser, wait until it loads, copy its
 * HTML (view-source, select all, copy) or its text, paste it here and Submit. Nothing here fetches the page: getting
 * past a bot check by automated means is never allowed (AGENTS.md), so a pasted bot-check page is refused.
 *
 * #5754: a government's own website that turned our reader away is a task too. For those a person can also give the
 * right address, when the one we hold is old.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  fetchNextSavePage,
  fetchPreviousSavePage,
  fetchSavePageTask,
  reopenSavePage,
  setSavePageAddress,
  skipSavePage,
  submitSavePage,
  type SavePageView,
} from '../../api/websiteLookup'
import PanelSkeleton from '../loading/PanelSkeleton'
import { apiErrorText, matchedLabel, pastedPage, placesFor, progressLabel, safePageUrl, yieldLabel, type SavedPlaces } from '../../utils/savePageQueue'

const KEY = ['admin', 'website-lookup', 'save-page'] as const

type Cursor = { mode: 'next'; after: number } | { mode: 'task'; id: number } | { mode: 'previous'; before: number }

function load(c: Cursor): Promise<SavePageView> {
  if (c.mode === 'task') return fetchSavePageTask(c.id)
  if (c.mode === 'previous') return fetchPreviousSavePage(c.before)
  return fetchNextSavePage(c.after)
}

export default function SavePageQueue({ onBack }: { onBack: () => void }) {
  const qc = useQueryClient()
  const [cursor, setCursor] = useState<Cursor>({ mode: 'next', after: 0 })
  const [paste, setPaste] = useState('')
  const [address, setAddress] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  // #2767: the places the last save's links name. Kept here because the refetch after a save (a plain GET) has none.
  const [saved, setSaved] = useState<SavedPlaces | null>(null)

  const view = useQuery({ queryKey: [...KEY, cursor], queryFn: () => load(cursor) })
  const task = view.data?.task ?? null
  const progress = view.data?.progress

  const show = (v: SavePageView) => {
    if (v.task) {
      qc.setQueryData([...KEY, { mode: 'task', id: v.task.task_id }], v)
      setCursor({ mode: 'task', id: v.task.task_id })
    }
    void qc.invalidateQueries({ queryKey: KEY })
  }
  const move = (c: Cursor) => {
    setSaved(null)
    setCursor(c)
    setPaste('')
    setAddress('')
    setMessage(null)
  }

  const submit = useMutation({
    mutationFn: ({ id, html }: { id: number; html: string }) => submitSavePage(id, html),
    onSuccess: (v) => {
      setPaste('')
      setMessage(null)
      setSaved(v.task ? { taskId: v.task.task_id, places: v.matched_places ?? null } : null)
      show(v)
    },
    onError: (err) => setMessage(apiErrorText(err)),
  })
  const moveTo = useMutation({
    mutationFn: ({ id, url }: { id: number; url: string }) => setSavePageAddress(id, url),
    onSuccess: (v) => {
      setAddress('')
      setMessage(null)
      show(v)
    },
    onError: (err) => setMessage(apiErrorText(err)),
  })
  const skip = useMutation({
    mutationFn: (id: number) => skipSavePage(id),
    onSuccess: (v) => move({ mode: 'next', after: v.task?.task_id ?? 0 }),
    onError: (err) => setMessage(apiErrorText(err)),
  })
  const reopen = useMutation({
    mutationFn: (id: number) => reopenSavePage(id),
    onSuccess: (v) => {
      setSaved(null)
      show(v)
    },
    onError: (err) => setMessage(apiErrorText(err)),
  })

  const btn = 'rounded border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50'
  const busy = submit.isPending || moveTo.isPending || skip.isPending || reopen.isPending
  const link = safePageUrl(task?.url)
  const other = safePageUrl(task?.other_url)
  const yielded = task ? yieldLabel(task) : null
  // #2767: only the answer to a save carries the places; a later look at the task shows the link count alone.
  const matches = placesFor(task, saved, view.data?.matched_places)
  const matched = task ? matchedLabel(matches, task.state_code) : null

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-y-auto rounded-lg border border-slate-300/80 bg-white p-3 shadow-sm sm:p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-900">Save a page</h2>
        <button type="button" className={btn} onClick={onBack}>
          ← Google batches
        </button>
      </div>
      <p className="text-xs text-slate-600">
        Websites that turn our reader away. Open the link and wait for the page. Then press Ctrl+A and Ctrl+C there, come
        back and press Ctrl+V in the box. We read the rest from what you paste.
      </p>
      {progress && <p className="text-[11px] text-slate-600">{progressLabel(progress)}</p>}
      {view.isError && <p className="text-xs text-rose-700" role="alert">{apiErrorText(view.error)}</p>}
      {view.isLoading && <PanelSkeleton what="the next page to save" minHeight={160} />}
      {!view.isLoading && !view.isError && !task && (
        <p className="text-sm text-slate-600">
          {cursor.mode === 'previous' ? 'This is the first page in the queue.' : 'No pages left to save.'} Add pages
          with <code className="rounded bg-slate-100 px-1">python -m scrapers.state_directories.save_page_queue build</code>.
        </p>
      )}
      {task && (
        <section className="space-y-2 rounded border border-slate-200 p-3" aria-label="Page to save">
          <div className="flex flex-wrap items-baseline gap-2 text-xs">
            <span className="font-semibold text-slate-900">Task {task.task_id}</span>
            {task.state_code && <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">{task.state_code}</span>}
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">{task.status}</span>
            {task.reason && <span className="text-slate-500">Why: {task.reason}</span>}
          </div>
          {link ? (
            <a href={link} target="_blank" rel="noopener noreferrer" className="block break-all text-sm font-medium text-teal-800 hover:underline">
              {task.url} ↗
            </a>
          ) : (
            <p className="break-all text-sm text-slate-700">{task.url}</p>
          )}
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Look for:</span> {task.look_for}
          </p>
          {yielded && (
            <p className="text-xs text-emerald-800" role="status">
              {yielded}
              {link && (
                <>
                  {' '}
                  <a href={link} target="_blank" rel="noopener noreferrer" className="underline">
                    Source page
                  </a>
                </>
              )}
            </p>
          )}
          {matched && (
            <div className="text-xs text-emerald-800" data-testid="save-page-matches">
              <p>{matched}</p>
              {matches && matches.length > 0 && (
                <ul className="mt-1 list-disc pl-5">
                  {matches.map((m) => {
                    const href = safePageUrl(m.link_url)
                    return (
                      <li key={m.jurisdiction_id}>
                        {href ? (
                          <a href={href} target="_blank" rel="noopener noreferrer" className="underline">
                            {m.name}
                          </a>
                        ) : (
                          m.name
                        )}
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
          )}
          {task.status !== 'done' && (
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault()
                if (!paste.trim()) {
                  setMessage('Paste the page first.')
                  return
                }
                submit.mutate({ id: task.task_id, html: paste })
              }}
            >
              <label className="block text-xs font-medium text-slate-700" htmlFor="save-page-paste">
                Paste the page here
              </label>
              <textarea
                id="save-page-paste"
                className="h-40 w-full rounded border border-slate-300 p-2 font-mono text-[11px]"
                value={paste}
                onChange={(e) => setPaste(e.target.value)}
                onPaste={(e) => {
                  const page = pastedPage(e.clipboardData.getData('text/html'), e.clipboardData.getData('text/plain'))
                  if (!page) return
                  e.preventDefault()
                  setPaste(page)
                }}
              />
              <div className="flex flex-wrap gap-2">
                <button type="submit" className={btn} disabled={busy}>
                  Submit
                </button>
                {task.status === 'todo' && (
                  <button type="button" className={btn} disabled={busy} onClick={() => skip.mutate(task.task_id)}>
                    Skip
                  </button>
                )}
                {task.status === 'skipped' && (
                  <button type="button" className={btn} disabled={busy} onClick={() => reopen.mutate(task.task_id)}>
                    Back to the queue
                  </button>
                )}
              </div>
            </form>
          )}
          {task.kind === 'government_site' && task.status !== 'done' && (
            <form
              className="space-y-2 border-t border-slate-200 pt-2"
              onSubmit={(e) => {
                e.preventDefault()
                if (address.trim()) moveTo.mutate({ id: task.task_id, url: address })
              }}
            >
              <label className="block text-xs font-medium text-slate-700" htmlFor="save-page-address">
                Not the official website? Put the right address here instead.
              </label>
              <div className="flex flex-wrap gap-2">
                <input
                  id="save-page-address"
                  className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1.5 text-xs"
                  inputMode="url"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                />
                <button type="submit" className={btn} disabled={busy || !address.trim()}>
                  Use this address
                </button>
              </div>
              {other && (
                <p className="text-xs text-slate-600">
                  We also have{' '}
                  <a href={other} target="_blank" rel="noopener noreferrer" className="break-all text-teal-800 underline">
                    {task.other_url} ↗
                  </a>
                  . If that is the official one,{' '}
                  <button type="button" className="text-teal-800 underline" disabled={busy} onClick={() => setAddress(task.other_url ?? '')}>
                    put it in the box
                  </button>
                  .
                </p>
              )}
            </form>
          )}
          {message && <p className="text-xs text-rose-700" role="alert">{message}</p>}
        </section>
      )}
      <div className="flex flex-wrap gap-2 text-xs">
        <button
          type="button"
          className={btn}
          disabled={!task}
          onClick={() => task && move({ mode: 'previous', before: task.task_id })}
        >
          Previous
        </button>
        <button type="button" className={btn} onClick={() => move({ mode: 'next', after: task?.task_id ?? 0 })}>
          Next to do
        </button>
      </div>
    </div>
  )
}
