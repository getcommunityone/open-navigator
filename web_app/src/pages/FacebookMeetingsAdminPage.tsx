/**
 * /admin/facebook-meetings — save a government's public Facebook meeting, one video at a time (#3473, #3465).
 * The page walks the steps in order: 1. the meeting we have no recording of, 2. find its video on the
 * government's Facebook page, 3. paste that one video's link and click Download. The person starts every
 * download; the page never goes looking for videos itself. The same tools run from a Claude chat (MCP).
 */
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchDownload, fetchUnheldMeetings, isFacebookVideoLink, startDownload, type DownloadJob, type UnheldMeeting } from '../api/facebookMeetings'
import { docsUrl } from '../utils/docsLinks'
import PanelSkeleton from '../components/loading/PanelSkeleton'

const GUIDE_URL = docsUrl('/development/facebook-meeting-downloader')

function errorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown } } } | undefined
  const detail = e?.response?.data?.detail
  return typeof detail === 'string' ? detail : (e?.message ?? 'Something went wrong.')
}

/** "license-plate-readers.p2-limits" → "License plate readers". */
function topicLabel(slug: string | null): string {
  if (!slug) return ''
  const topic = slug.split('.')[0].replace(/-/g, ' ')
  return topic.charAt(0).toUpperCase() + topic.slice(1)
}

function meetingTitle(m: UnheldMeeting): string {
  return [m.place ?? m.place_text, m.body_text].filter(Boolean).join(' · ')
}

/** A Facebook video search the person opens themselves, to find the government's own upload. */
function facebookSearchUrl(m: UnheldMeeting): string {
  const q = [m.body_text ?? m.place_text ?? m.place, m.meeting_date].filter(Boolean).join(' ')
  return `https://www.facebook.com/search/videos/?q=${encodeURIComponent(q)}`
}

function minutes(seconds: number | null): string {
  return seconds == null ? '' : `${Math.round(seconds / 60)} min`
}

export default function FacebookMeetingsAdminPage() {
  const qc = useQueryClient()
  const [params, setParams] = useSearchParams()
  const stateCode = (params.get('state') ?? 'AL').toUpperCase().slice(0, 2)
  const [stateInput, setStateInput] = useState(stateCode)
  const [index, setIndex] = useState(0)
  const [url, setUrl] = useState('')
  const [jobId, setJobId] = useState<string | null>(null)
  const listKey = ['admin', 'facebook-meetings', stateCode]

  const list = useQuery({ queryKey: listKey, queryFn: () => fetchUnheldMeetings(stateCode) })
  const meetings = useMemo(() => list.data?.meetings ?? [], [list.data])
  const current: UnheldMeeting | undefined = meetings[Math.min(index, Math.max(meetings.length - 1, 0))]
  // #3510: when Google's link is already a Facebook video (the government's own page is an official source), step 3
  // starts filled with it; the person checks it is the government's page and clicks Download.
  const googleVideo = current && isFacebookVideoLink(current.link) ? current.link : null
  useEffect(() => {
    setUrl(googleVideo ?? '')
  }, [current?.meeting_lookup_id, googleVideo])

  useEffect(() => {
    setIndex(0)
    setStateInput(stateCode)
  }, [stateCode])

  const job = useQuery<DownloadJob>({
    queryKey: ['admin', 'facebook-meetings', 'job', jobId],
    queryFn: () => fetchDownload(jobId as string),
    enabled: jobId != null,
    // #3542: poll while the download runs; stop once it ends or the status call fails, and never in a background tab.
    refetchInterval: (q) =>
      q.state.status !== 'error' && (q.state.data?.state === 'running' || !q.state.data) ? 3000 : false,
    refetchIntervalInBackground: false,
  })

  // A finished save drops the meeting from the list: refresh it once the job ends.
  useEffect(() => {
    if (job.data?.state === 'saved') {
      setUrl('')
      qc.invalidateQueries({ queryKey: listKey })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job.data?.state])

  const download = useMutation({
    mutationFn: startDownload,
    onSuccess: (j) => setJobId(j.job_id),
  })

  const running = download.isPending || job.data?.state === 'running'

  function choose(i: number) {
    setIndex(i)
    setUrl('')
    setJobId(null)
    download.reset()
  }

  function submit() {
    if (!current?.jurisdiction_id || !current.meeting_date || !url.trim()) return
    setJobId(null)
    download.mutate({
      url: url.trim(),
      jurisdiction_id: current.jurisdiction_id,
      meeting_date: current.meeting_date,
      meeting_lookup_id: current.meeting_lookup_id,
    })
  }

  return (
    <div className="max-w-3xl space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-900">Facebook meetings · {stateCode}</h2>
        <a href={GUIDE_URL} className="text-sm text-primary-700 underline" target="_blank" rel="noreferrer">
          How this works
        </a>
      </div>
      <p className="text-sm text-slate-600">
        Meetings Google named that we have no recording of. Find each one on the government&apos;s Facebook page, paste the
        video&apos;s link and click Download. One video at a time; if Facebook asks you to log in or shows a bot check, the
        download stops.
      </p>

      <form
        className="flex items-center gap-2 text-sm"
        onSubmit={(e) => {
          e.preventDefault()
          setParams({ state: stateInput.toUpperCase().slice(0, 2) })
        }}
      >
        <label htmlFor="fb-state" className="text-slate-700">
          State
        </label>
        <input
          id="fb-state"
          value={stateInput}
          onChange={(e) => setStateInput(e.target.value.toUpperCase())}
          maxLength={2}
          className="w-14 rounded border border-slate-300 px-2 py-1"
        />
        <button type="submit" className="rounded border border-slate-300 px-3 py-1 hover:bg-slate-50">
          Show
        </button>
        {list.data && <span className="text-slate-600">{list.data.count} left</span>}
      </form>

      {list.isLoading && <PanelSkeleton what="the Facebook meetings" minHeight={220} />}
      {list.isError && <p className="text-sm text-rose-700">{errorText(list.error)}</p>}
      {list.data && meetings.length === 0 && (
        <p className="text-sm text-slate-600">No meetings left to find for {stateCode}.</p>
      )}

      {current && (
        <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>
              Meeting {Math.min(index, meetings.length - 1) + 1} of {meetings.length} · #{current.meeting_lookup_id}
            </span>
            <span className="flex gap-2">
              <button type="button" onClick={() => choose(index - 1)} disabled={index <= 0 || running} className="underline disabled:opacity-40">
                Previous
              </button>
              <button
                type="button"
                onClick={() => choose(index + 1)}
                disabled={index >= meetings.length - 1 || running}
                className="underline disabled:opacity-40"
              >
                Skip
              </button>
            </span>
          </div>

          <div>
            <h3 className="font-semibold text-slate-900">1. {meetingTitle(current)}</h3>
            <p className="text-sm text-slate-700">
              {current.meeting_date ?? 'Date unknown'}
              {current.proposition_slug ? ` · ${topicLabel(current.proposition_slug)}` : ''}
            </p>
            {current.link && (
              <a href={current.link} target="_blank" rel="noreferrer" className="text-sm text-primary-700 underline break-all">
                What Google found
              </a>
            )}
          </div>

          <div>
            <h3 className="font-semibold text-slate-900">2. Find the video</h3>
            <a
              href={facebookSearchUrl(current)}
              target="_blank"
              rel="noreferrer"
              className="inline-block rounded bg-slate-800 px-3 py-1.5 text-sm text-white hover:bg-slate-700"
            >
              Search Facebook videos
            </a>
            <p className="mt-1 text-xs text-slate-500">
              Use the government&apos;s own upload. Copy the link of the video itself (it has /videos/ or /watch in it), not the
              page or a post.
            </p>
          </div>

          <form
            className="space-y-2"
            onSubmit={(e) => {
              e.preventDefault()
              submit()
            }}
          >
            <label htmlFor="fb-url" className="block font-semibold text-slate-900">
              3. Paste the video link
            </label>
            <input
              id="fb-url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.facebook.com/…/videos/…"
              className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
              disabled={running}
            />
            {googleVideo && url.trim() === googleVideo && (
              <p className="text-xs text-slate-600" data-filled-from-google="">
                Filled in from the video Google found. Open it first and check it&apos;s on the government&apos;s own page.
              </p>
            )}
            <button
              type="submit"
              disabled={running || !url.trim() || !current.jurisdiction_id || !current.meeting_date}
              className="rounded bg-primary-700 px-4 py-1.5 text-sm font-medium text-white hover:bg-primary-800 disabled:opacity-40"
            >
              {running ? 'Saving…' : 'Download'}
            </button>
            {!current.jurisdiction_id && (
              <p className="text-sm text-amber-800">This meeting has no matched place yet, so it can&apos;t be saved.</p>
            )}
          </form>

          {download.isError && <p className="text-sm text-rose-700">{errorText(download.error)}</p>}
          {running && <p className="text-sm text-slate-600">Saving the audio. A full meeting takes a few minutes.</p>}
          {job.data?.state === 'saved' && (
            <p className="rounded bg-emerald-50 p-2 text-sm text-emerald-900">
              Saved {job.data.place} {job.data.meeting_date} ({minutes(job.data.duration_seconds)}). It goes into the next
              read. The list has moved on to the next meeting.
            </p>
          )}
          {job.data?.state === 'stopped' && (
            <p className="rounded bg-rose-50 p-2 text-sm text-rose-900">Stopped: {job.data.reason}</p>
          )}
        </section>
      )}

      {meetings.length > 1 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-slate-700">All {meetings.length} meetings</summary>
          <ol className="mt-2 space-y-1">
            {meetings.map((m, i) => (
              <li key={m.meeting_lookup_id}>
                <button type="button" onClick={() => choose(i)} disabled={running} className="text-left underline disabled:opacity-40">
                  {m.meeting_date} · {meetingTitle(m)}
                </button>
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  )
}
