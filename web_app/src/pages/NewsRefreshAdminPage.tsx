/**
 * /admin/news-refresh — a person runs a Google News search and pastes the results; we save the stories (#3199).
 * Steps: 1. pick a topic and a state and open the search (our server never fetches it), 2. paste the results,
 * 3. check the preview (untick a row to leave it out) and save. Reads ?topic=&state= on load.
 */
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchPasteTopics, previewPaste, savePaste, type PastePreview, type PastePreviewStory } from '../api/newsPaste'
import { STATE_CODES } from '../lib/usStates'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { docsUrl } from '../utils/docsLinks'
import { defaultSelection, googleNewsUrl, newsQuery, storyDateLabel } from '../utils/newsPaste'

const GUIDE_URL = docsUrl('/development/news-paste-refresh')
const DEFAULT_TOPIC = 'data-centers'
const DEFAULT_STATE = 'AL'

function errorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown } } } | undefined
  const detail = e?.response?.data?.detail
  return typeof detail === 'string' ? detail : (e?.message ?? 'Something went wrong.')
}

/** Where the place came from, in plain words: "Lowndes County (headline)". */
export function PlaceCell({ story }: { story: Pick<PastePreviewStory, 'jurisdiction_name' | 'place_field' | 'place_match'> }) {
  if (!story.jurisdiction_name) return <span className="text-slate-500">State-level</span>
  const where = story.place_field === 'title' ? 'headline' : 'snippet'
  return (
    <span>
      {story.jurisdiction_name}
      <span className="block text-[10px] text-slate-500">
        “{story.place_match}” in the {where}
      </span>
    </span>
  )
}

export default function NewsRefreshAdminPage() {
  const qc = useQueryClient()
  const [params, setParams] = useSearchParams()
  const topic = params.get('topic') || DEFAULT_TOPIC
  const state = (params.get('state') || DEFAULT_STATE).toUpperCase()
  const [query, setQuery] = useState('')
  const [queryEdited, setQueryEdited] = useState(false)
  const [paste, setPaste] = useState('')
  const [preview, setPreview] = useState<PastePreview | null>(null)
  const [keep, setKeep] = useState<Set<number>>(new Set())
  const [message, setMessage] = useState<string | null>(null)

  const topics = useQuery({ queryKey: ['admin', 'news-paste', 'topics'], queryFn: fetchPasteTopics, staleTime: 60 * 60_000 })
  const topicName = topics.data?.find((t) => t.slug === topic)?.name ?? ''
  const stateName = STATE_CODE_TO_NAME[state] ?? state

  // The search follows the topic and state until the person edits it.
  useEffect(() => {
    if (!queryEdited && topicName) setQuery(newsQuery(topicName, stateName))
  }, [topicName, stateName, queryEdited])

  const setScope = (key: 'topic' | 'state', value: string) => {
    const next = new URLSearchParams(params)
    next.set(key, value)
    setParams(next, { replace: true })
    setQueryEdited(false)
    setPreview(null)
    setMessage(null)
  }

  const body = { topic_slug: topic, state_code: state, query, text: paste }

  const run = useMutation({
    mutationFn: () => previewPaste(body),
    onSuccess: (p) => {
      setPreview(p)
      setKeep(defaultSelection(p.stories))
      setMessage(null)
    },
    onError: (err) => setMessage(errorText(err)),
  })

  const save = useMutation({
    mutationFn: (stories: PastePreviewStory[]) => savePaste(body, stories),
    onSuccess: (r) => {
      const parts = [`Saved ${r.saved} ${r.saved === 1 ? 'story' : 'stories'}`]
      if (r.duplicates) parts.push(`${r.duplicates} already saved`)
      if (r.not_in_paste) parts.push(`${r.not_in_paste} not found in the paste`)
      setMessage(`${parts.join(', ')}. They show on the site after the next dbt build of news_story.`)
      setPreview(null)
      setPaste('')
      qc.invalidateQueries({ queryKey: ['news'] })
    },
    onError: (err) => setMessage(errorText(err)),
  })

  const chosen = useMemo(() => (preview?.stories ?? []).filter((s) => keep.has(s.position)), [preview, keep])
  const link = googleNewsUrl(query)
  const toggle = (pos: number) =>
    setKeep((prev) => {
      const next = new Set(prev)
      if (next.has(pos)) next.delete(pos)
      else next.add(pos)
      return next
    })

  const btn = 'rounded bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50'
  const sel = 'rounded border border-slate-300 px-2 py-1.5 text-xs'

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-auto rounded-lg border border-slate-300/80 bg-white p-3 shadow-sm sm:p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-900">News refresh</h2>
        <a href={GUIDE_URL} target="_blank" rel="noopener noreferrer" className="text-xs font-medium text-teal-800 hover:underline">
          How this works ↗
        </a>
      </div>
      <p className="text-xs text-slate-600">
        Search Google News yourself, copy the results page and paste it here. We read the stories from the text, match
        each to a county, city or town by name, and save the ones you keep. We never fetch Google.
      </p>

      <section aria-labelledby="news-step-1" className="space-y-2">
        <h3 id="news-step-1" className="text-sm font-semibold text-slate-900">1. Search Google News</h3>
        <div className="flex flex-wrap items-end gap-2 text-xs">
          <label className="flex flex-col gap-0.5">
            <span className="text-[11px] text-slate-600">Topic</span>
            <select className={sel} value={topic} onChange={(e) => setScope('topic', e.target.value)}>
              {(topics.data ?? [{ slug: topic, name: topic }]).map((t) => (
                <option key={t.slug} value={t.slug}>{t.name}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-0.5">
            <span className="text-[11px] text-slate-600">State</span>
            <select className={sel} value={state} onChange={(e) => setScope('state', e.target.value)}>
              {STATE_CODES.map((c) => (
                <option key={c} value={c}>{STATE_CODE_TO_NAME[c] ?? c}</option>
              ))}
            </select>
          </label>
          <label className="flex min-w-[14rem] flex-1 flex-col gap-0.5">
            <span className="text-[11px] text-slate-600">Search words</span>
            <input
              className={sel}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value)
                setQueryEdited(true)
              }}
            />
          </label>
          {link ? (
            <a href={link} target="_blank" rel="noopener noreferrer" className={btn}>
              Open Google News ↗
            </a>
          ) : null}
        </div>
        {topics.isError && <p className="text-xs text-rose-700" role="alert">{errorText(topics.error)}</p>}
      </section>

      <section aria-labelledby="news-step-2" className="space-y-2">
        <h3 id="news-step-2" className="text-sm font-semibold text-slate-900">2. Paste the results page</h3>
        <textarea
          className="h-32 w-full rounded border border-slate-300 p-2 font-mono text-xs"
          placeholder="Select all on the Google News results page, copy, and paste here"
          value={paste}
          onChange={(e) => setPaste(e.target.value)}
        />
        <button type="button" className={btn} disabled={!paste.trim() || run.isPending} onClick={() => run.mutate()}>
          {run.isPending ? 'Reading…' : 'Preview'}
        </button>
      </section>

      {message && (
        <p className="rounded border border-slate-200 bg-slate-50 px-2 py-1.5 text-xs text-slate-800" role="status">
          {message}
        </p>
      )}

      {preview && (
        <section aria-labelledby="news-step-3" className="space-y-2">
          <h3 id="news-step-3" className="text-sm font-semibold text-slate-900">3. Check and save</h3>
          {preview.stories.length === 0 ? (
            <p className="text-xs text-slate-600">No stories found in the paste. Copy the whole Google News results page and try again.</p>
          ) : (
            <>
              <p className="text-[11px] text-slate-600">
                {preview.stories.length} stories found for {topicName || topic} in {stateName}. Untick a story to leave it
                out. Each story links to a search for its headline, not to the article.
              </p>
              <table className="w-full border-collapse text-left text-xs">
                <thead className="bg-slate-100 text-[11px] text-slate-600">
                  <tr>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Keep</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Publisher</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Headline and snippet</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Published</th>
                    <th className="border-b border-slate-300 px-2 py-1.5 font-semibold">Place</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.stories.map((s) => (
                    <tr key={s.position} className="border-b border-slate-100 align-top">
                      <td className="px-2 py-1.5">
                        <input
                          type="checkbox"
                          aria-label={`Keep: ${s.title}`}
                          checked={keep.has(s.position)}
                          onChange={() => toggle(s.position)}
                        />
                      </td>
                      <td className="px-2 py-1.5">{s.publisher ?? '—'}</td>
                      <td className="max-w-xl px-2 py-1.5">
                        <span className="font-medium text-slate-900">{s.title}</span>
                        {s.snippet && <span className="block text-[11px] text-slate-600">{s.snippet}</span>}
                        <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-[10px] text-teal-800 hover:underline">
                          Search for this headline ↗
                        </a>
                        {s.duplicate && <span className="ml-2 rounded bg-amber-100 px-1 text-[10px] text-amber-900">already saved</span>}
                        {s.notes.map((n) => (
                          <span key={n} className="block text-[10px] text-amber-800">{n}</span>
                        ))}
                      </td>
                      <td className="whitespace-nowrap px-2 py-1.5">
                        {storyDateLabel(s.story_at, s.story_at_precision) ?? <span className="text-slate-500">No date</span>}
                        {s.age_text && <span className="block text-[10px] text-slate-500">“{s.age_text}”</span>}
                      </td>
                      <td className="px-2 py-1.5">
                        <PlaceCell story={s} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {preview.skipped_lines.length > 0 && (
            <details className="text-[11px] text-slate-600">
              <summary>{preview.skipped_lines.length} lines skipped (not part of a story)</summary>
              <p className="mt-1 font-mono">{preview.skipped_lines.join(' · ')}</p>
            </details>
          )}
          <button type="button" className={btn} disabled={chosen.length === 0 || save.isPending} onClick={() => save.mutate(chosen)}>
            {save.isPending ? 'Saving…' : `Save ${chosen.length} ${chosen.length === 1 ? 'story' : 'stories'}`}
          </button>
        </section>
      )}
    </div>
  )
}
