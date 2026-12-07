// Concept A — Search first (#2116): ask a question, get an answer whose every claim links to its source.
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { highlightSnippet } from '../../../lib/highlight'
import { AddressSearch, LabShell, SectionHead, StoriesGrid, TakePart, TopicPills, UpcomingMeetings } from './shared'
import { lazy, Suspense } from 'react'
const LabStanceMap = lazy(() => import('./stance'))
const stanceFallback = <div className="mw-skel" style={{ minHeight: 320 }} aria-label="Loading map" />

import { TOPICS, cleanSnippet, placePhrase , useLabScope } from './data'

interface Decision { title: string; subtitle?: string; description?: string; url?: string }

export default function SearchConcept() {
  const { state, city, label } = useLabScope()
  const [sp, setSp] = useSearchParams()
  const qParam = sp.get('q') ?? ''
  const [q, setQ] = useState(qParam)
  const topic = sp.get('topic') ?? 'data-centers'
  const topicDef = TOPICS.find((t) => t.id === topic) ?? TOPICS[0]
  const mapTopic = topicDef.topicId ? topicDef : TOPICS[0]
  const resultsQ = useQuery({
    queryKey: ['mw', 'answer', qParam, state ?? '', city ?? ''],
    queryFn: async () => {
      const params: Record<string, string | number> = { q: qParam, types: 'decisions', limit: 6 }
      if (state) params.state = state
      if (state && city) params.city = city
      const r = await api.get('/search/', { params })
      return r.data as { total_results: number; results: { decisions: Decision[] } }
    },
    enabled: Boolean(qParam), staleTime: 5 * 60_000, retry: 1,
  })
  const results = resultsQ.data?.results.decisions ?? []
  const submit = (e: React.FormEvent) => { e.preventDefault(); const n = new URLSearchParams(sp); if (q.trim()) n.set('q', q.trim()); else n.delete('q'); setSp(n, { preventScrollReset: true }) }
  return (
    <LabShell concept="search">
      <section className="mw-wrap pt-10 pb-6 text-center" style={{ maxWidth: 860 }}>
        <p className="mw-eyebrow">CommunityOne · Search first</p>
        <h1 className="mw-display font-bold mt-2" style={{ fontSize: 'clamp(34px,6vw,56px)', lineHeight: 1.05 }}>What did your town decide —<br />in the words actually said?</h1>
        <p className="text-lg mt-3" style={{ color: 'var(--mw-muted)' }}>Ask about a decision in {placePhrase(state, city)}. Every answer quotes the meeting record and links to its source. No summaries without evidence.</p>
        <form onSubmit={submit} role="search" aria-label="Search decisions" className="flex flex-col sm:flex-row gap-2 mt-6">
          <label className="sr-only" htmlFor="mw-q">Search decisions</label>
          <input id="mw-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Try “property tax”, “Flock cameras” or “data center”…" className="flex-1 rounded-full border px-5 py-3 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 52, fontSize: 17 }} />
          <button type="submit" className="mw-btn justify-center" style={{ minHeight: 52 }}>Search the record</button>
        </form>
        <div className="text-left mt-5 mw-card p-4"><p className="font-semibold mb-2">Or start with your place</p><AddressSearch /></div>
      </section>

      {qParam && (
        <section className="mw-wrap pb-4" style={{ maxWidth: 860 }} aria-label="Answer">
          <SectionHead eyebrow={`Answer for ${placePhrase(state, city)}`} title={`“${qParam}”`} note={resultsQ.data ? `${resultsQ.data.total_results.toLocaleString('en-US')} decisions on record in ${placePhrase(state, city)} match. Showing the ${Math.min(6, resultsQ.data.total_results)} strongest below, each with its evidence and source.` : undefined} />
          {resultsQ.isPending ? <div className="mw-skel" aria-label="Searching" /> : resultsQ.isError ? (
            <p className="mw-card p-5 text-sm">Search is unavailable right now. The stories below still work.</p>
          ) : results.length === 0 ? (
            <p className="mw-card p-5 text-sm">No decisions on record in {placePhrase(state, city)} match “{qParam}”. That is the honest answer for this scope — broaden to the state or National above, or try different words.</p>
          ) : (
            <ol style={{ listStyle: 'none', padding: 0 }} className="flex flex-col gap-3 m-0">
              {results.map((r, i) => (
                <li key={i} className="mw-card p-5">
                  <p className="mw-eyebrow">Source {i + 1} · Decision record</p>
                  <h3 className="font-bold text-lg mt-1">{r.title}</h3>
                  {r.subtitle && <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>{r.subtitle}</p>}
                  {r.description && <p className="mw-quote mt-2">{highlightSnippet(cleanSnippet(r.description))}&rdquo;</p>}
                  {r.url && <Link className="mw-table-link text-sm" to={r.url}>Open the source record →</Link>}
                </li>
              ))}
            </ol>
          )}
        </section>
      )}

      <section className="mw-wrap py-6">
        <SectionHead eyebrow="Start with a story" title="Four topics every town is deciding" note={`Counts and quotes are for ${label}; a wider count always says so on the card.`} />
        <TopicPills value={topic} onPick={(id) => { const n = new URLSearchParams(sp); n.set('topic', id); setSp(n, { preventScrollReset: true }) }} />
        <div className="mt-4"><StoriesGrid state={state} city={city} /></div>
      </section>

      <section className="mw-wrap py-6">
        <SectionHead eyebrow="Where people stand" title={`${mapTopic.label} across the map`} note="Pick a state to re-scope this page. Colour means a side only — never “more”." />
        <div className="mw-card p-3 sm:p-5">
          <Suspense fallback={stanceFallback}><LabStanceMap topicId={mapTopic.topicId!} slug={mapTopic.id === 'license-plate-readers' ? 'license-plate-readers' : 'data-centers'} state={state} city={city} concept="search" /></Suspense>
        </div>
      </section>

      <section className="mw-wrap py-6 flex flex-col gap-4" id="mw-upcoming">
        <UpcomingMeetings state={state} city={city} />
        <TakePart state={state} city={city} />
      </section>
    </LabShell>
  )
}
