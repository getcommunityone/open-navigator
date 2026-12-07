// Concept A — Search first (#2116): ask a question, get an answer whose every claim links to its source.
import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { highlightSnippet } from '../../../lib/highlight'
import { fetchTopicStates, fetchTopicCaptionFacts } from '../../../api/topics'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { AddressSearch, LabShell, SectionHead, StoriesGrid, TakePart, TopicPills, UpcomingMeetings } from './shared'
import { TOPICS, cleanSnippet, humanDate, isWeakMatch, placePhrase, useLabScope } from './data'

const LabStanceMap = lazy(() => import('./stance'))
const PlaceExplorer = lazy(() => import('./explorer'))
const loadingMap = <div className="mw-skel" style={{ minHeight: 320 }} role="status" aria-label="Loading the map">Loading the map…</div>

interface Decision { title: string; subtitle?: string; description?: string; url?: string; metadata?: { meeting_date?: string; jurisdiction?: string; state_code?: string } }

/** "2,257 meetings on data centers. 1,235 on Flock cameras." from the same counts the story cards show. */
function LiveLine({ state, city }: { state: string | null; city: string | null }) {
  const dcCity = useQuery({ queryKey: ['mw', 'facts', 'data-centers', state ?? '', city ?? ''], queryFn: () => fetchTopicCaptionFacts('data-centers', state ?? undefined, city), enabled: Boolean(city), staleTime: 5 * 60_000, retry: 1 })
  const flCity = useQuery({ queryKey: ['mw', 'facts', 'license-plate-readers', state ?? '', city ?? ''], queryFn: () => fetchTopicCaptionFacts('license-plate-readers', state ?? undefined, city), enabled: Boolean(city), staleTime: 5 * 60_000, retry: 1 })
  const dc = useQuery({ queryKey: ['mw', 'story', 'data-centers', state ?? '', ''], queryFn: () => fetchTopicStates(100001, { ...(state ? { state } : {}), quotes_per_state: 5 }), staleTime: 5 * 60_000, retry: 1 })
  const fl = useQuery({ queryKey: ['mw', 'story', 'license-plate-readers', state ?? '', ''], queryFn: () => fetchTopicStates(100004, { ...(state ? { state } : {}), quotes_per_state: 5 }), staleTime: 5 * 60_000, retry: 1 })
  const a = dc.data?.total_meetings
  const b = fl.data?.total_meetings
  if (typeof a !== 'number' || typeof b !== 'number') return <p className="mw-live" aria-hidden="true">&nbsp;</p>
  // A city line uses the city's own counts; if either is missing, the state line is shown and labelled as wider.
  const ca = dcCity.data?.scope?.level === 'city' ? dcCity.data?.meetings : null
  const cb = flCity.data?.scope?.level === 'city' ? flCity.data?.meetings : null
  if (city && typeof ca === 'number' && typeof cb === 'number') {
    return <p className="mw-live">In {city}: <strong>{ca.toLocaleString('en-US')}</strong> {ca === 1 ? 'meeting' : 'meetings'} on data centers. <strong>{cb.toLocaleString('en-US')}</strong> on Flock cameras.</p>
  }
  const where = state ? `${city ? 'Across' : 'In'} ${STATE_CODE_TO_NAME[state] ?? state}${city ? ` (wider than ${city})` : ''}: ` : ''
  return <p className="mw-live">{where}<strong>{a.toLocaleString('en-US')}</strong> meetings on data centers. <strong>{b.toLocaleString('en-US')}</strong> on Flock cameras.</p>
}

export default function SearchConcept() {
  const { state, city, label } = useLabScope()
  const [sp, setSp] = useSearchParams()
  const qParam = sp.get('q') ?? ''
  const [q, setQ] = useState(qParam)
  const topic = sp.get('topic') ?? 'data-centers'
  const topicDef = TOPICS.find((t) => t.id === topic) ?? TOPICS[0]!
  const mapTopic = topicDef.topicId && (topicDef.id === 'data-centers' || topicDef.id === 'license-plate-readers') ? topicDef : TOPICS[0]!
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
  const place = placePhrase(state, city)
  const [placeOpen, setPlaceOpen] = useState(false)
  useEffect(() => { const on = () => setPlaceOpen(true); window.addEventListener('mw-open-place', on); return () => window.removeEventListener('mw-open-place', on) }, [])
  const stateName = state ? (STATE_CODE_TO_NAME[state] ?? state) : ''
  return (
    <LabShell concept="search">
      <section className="mw-wrap mw-hero">
        <h1 className="mw-display mw-h1">What did your town decide, in the words actually said?</h1>
        <p className="mw-lede-lg">Search local government meetings {state ? `in ${place}` : 'across the United States'}. Every answer quotes the record and links to the source.</p>
        <form onSubmit={submit} role="search" aria-label="Search the record" className="mw-search">
          <label className="sr-only" htmlFor="mw-q">Search a topic</label>
          <input id="mw-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a topic…" />
          <button type="submit" className="mw-btn">Search the record</button>
        </form>
        <LiveLine state={state} city={city} />
        <nav aria-label="Popular searches" className="mw-pill-row mw-hero-chips">
          {['data center', 'Flock cameras', 'property tax', 'zoning', 'school budget', 'water fluoridation', 'short-term rentals'].map((t) => (
            <Link key={t} className="mw-pill" to={`?${(() => { const n = new URLSearchParams(sp); n.set('q', t); return n })()}`} onClick={() => setQ(t)}>{t}</Link>
          ))}
          <Link className="mw-pill mw-phone-only" to="/topics">All topics →</Link>
        </nav>
        <nav aria-label="On this page" className="mw-jump">
          {[['mw-stories', 'Stories'], ['mw-where', 'Map'], ['mw-upcoming', 'Meetings'], ['mw-facts', 'Census'], ['mw-take-part', 'Take part']].map(([id, l]) => <a key={id} href={`#${id}`}>{l}</a>)}
        </nav>
        {!state && (
          <div className="mw-place-prompt">
            {placeOpen ? <AddressSearch compact autoFocus onDone={() => setPlaceOpen(false)} /> : (
              <button type="button" className="mw-place-chip" onClick={() => setPlaceOpen(true)}><span aria-hidden="true">📍</span> See your town: enter a city or address</button>
            )}
          </div>
        )}
      </section>

      {qParam && (
        <section className="mw-wrap mw-section" aria-label="Answer">
          <SectionHead eyebrow={`Answer for ${place}`} title={`“${qParam}”`} note={resultsQ.data ? `${resultsQ.data.total_results.toLocaleString('en-US')} decisions on record in ${place} match. The strongest ${Math.min(6, resultsQ.data.total_results)}, each with its source:` : undefined} />
          {resultsQ.isPending ? <div className="mw-skel" aria-label="Searching" /> : resultsQ.isError ? (
            <p className="mw-card p-5 m-0">Search is unavailable right now. The stories below still work.</p>
          ) : results.length === 0 ? (
            <p className="mw-card p-5 m-0">No decisions on record in {place} match “{qParam}”. Broaden the place above, or try other words.</p>
          ) : (
            <ol className="mw-answers">
              {results.map((r, i) => {
                const quote = cleanSnippet(r.description)
                const where = [r.metadata?.jurisdiction, r.metadata?.state_code].filter(Boolean).join(', ')
                return (
                  <li key={i} className="mw-card p-5">
                    <p className="mw-eyebrow m-0">Source {i + 1}</p>
                    <h3 className="mw-h3 mt-1 mb-0">{r.title}</h3>
                    {quote && !isWeakMatch(quote) && <blockquote className="mw-quote mt-2 mb-0">{highlightSnippet(quote)}</blockquote>}
                    <p className="mw-source">{[where, humanDate(r.metadata?.meeting_date), 'Decision record'].filter(Boolean).join(' · ')}{r.url && <> · <Link className="mw-table-link" to={r.url}>Open the record</Link></>}</p>
                  </li>
                )
              })}
            </ol>
          )}
        </section>
      )}

      <section className="mw-wrap mw-section" id="mw-stories">
        <SectionHead eyebrow="Start with a story" title="Four topics towns are deciding" note={`Counts and quotes are for ${label === "National" ? "the United States" : label}. A card that uses a wider area says so. Follow adds a topic to your feed (free sign-in).`} />
        <StoriesGrid state={state} city={city} />
      </section>

      {/* #2116 round 17: in a town, who decides is the richest real local content, so it comes straight after the stories. */}
      {city && (
        <section className="mw-wrap mw-section">
          <TakePart state={state} city={city} />
        </section>
      )}

      <section className="mw-wrap mw-section" id="mw-where">
        <SectionHead eyebrow={state ? 'Where it came up' : 'Where people stand'} title={state ? `${mapTopic.label} in ${stateName}: which places took it up` : `${mapTopic.label}: who spoke for and against`} note={state ? 'Each circle is a government with meetings on this. Pick one to narrow this page to it.' : 'Pick a state to narrow this page to it.'} />
        <TopicPills only={['data-centers', 'license-plate-readers']} value={mapTopic.id} onPick={(id) => { const n = new URLSearchParams(sp); n.set('topic', id); setSp(n, { preventScrollReset: true }) }} />
        <div className="mw-card p-3 sm:p-5 mt-3">
          <Suspense fallback={loadingMap}><LabStanceMap topicId={mapTopic.topicId!} slug={mapTopic.id === 'license-plate-readers' ? 'license-plate-readers' : 'data-centers'} state={state} city={city} concept="search" /></Suspense>
        </div>
      </section>

      <section className="mw-wrap mw-section" id="mw-upcoming">
        <UpcomingMeetings state={state} city={city} />
      </section>

      <section className="mw-wrap mw-section" id="mw-facts">
        <SectionHead eyebrow={state ? 'Facts about your place' : 'Facts by state'} title={state ? `How ${city ?? stateName} compares` : 'How the states compare'} note="U.S. Census Bureau, American Community Survey. Pick a measure and a year." />
        <Suspense fallback={<div className="mw-skel" style={{ minHeight: 360 }} aria-label="Loading the place explorer" />}><PlaceExplorer state={state} city={city} /></Suspense>
      </section>

      {!city && (
        <section className="mw-wrap mw-section">
          <TakePart state={state} city={city} />
        </section>
      )}
    </LabShell>
  )
}
