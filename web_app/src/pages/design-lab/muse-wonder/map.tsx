// Concept B — Map first (#2116): two views — "What's being decided" (stance map) and "Facts about my place" (explorer).
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaces } from '../../../api/topics'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { AddressSearch, LabShell, SectionHead, StoriesGrid, TakePart, TopicPills, UpcomingMeetings } from './shared'
import { lazy, Suspense } from 'react'
const LabStanceMap = lazy(() => import('./stance'))
const stanceFallback = <div className="mw-skel" style={{ minHeight: 320 }} aria-label="Loading map" />

import { TOPICS, placePhrase , useLabScope } from './data'
const PlaceExplorer = lazy(() => import('./explorer'))

export default function MapConcept() {
  const { state, city, setScope } = useLabScope()
  const [sp, setSp] = useSearchParams()
  const view = sp.get('view') === 'numbers' ? 'numbers' : 'decided'
  const topic = sp.get('topic') ?? 'data-centers'
  const topicDef = TOPICS.find((t) => t.id === topic) ?? TOPICS[0]
  const mapTopic = topicDef.topicId ? topicDef : TOPICS[0]
  const placesQ = useQuery({
    queryKey: ['mw', 'places', topicDef.id, state ?? ''],
    queryFn: () => fetchTopicPlaces(topicDef.topicId!, state!),
    enabled: Boolean(state) && view === 'decided' && 'topicId' in topicDef, staleTime: 5 * 60_000, retry: 1,
  })
  const setView = (v: string) => { const n = new URLSearchParams(sp); n.set('view', v); setSp(n, { preventScrollReset: true }) }
  return (
    <LabShell concept="map">
      <section className="mw-wrap pt-10 pb-4">
        <p className="mw-eyebrow">CommunityOne · Map first</p>
        <h1 className="mw-display font-bold mt-2" style={{ fontSize: 'clamp(32px,5vw,50px)', lineHeight: 1.08 }}>Explore {placePhrase(state, city)} on the map</h1>
        <p className="text-lg mt-2" style={{ color: 'var(--mw-muted)', maxWidth: 720 }}>Two honest views: what is being decided near you, and the Census facts about your place. The scope in the bar above is the scope in every figure.</p>
        <div className="mt-5" style={{ maxWidth: 720 }}><AddressSearch /></div>
        <form className="flex gap-2 mt-3" style={{ maxWidth: 720 }} role="search" aria-label="Search decisions" onSubmit={(e) => { e.preventDefault(); const v = new FormData(e.currentTarget).get('mq'); if (v) window.location.assign(`/design-lab/muse-wonder/search?q=${encodeURIComponent(String(v))}${state ? `&state=${state}` : ''}${state && city ? `&city=${encodeURIComponent(city)}` : ''}`) }}>
          <label className="sr-only" htmlFor="mw-map-q">Search the meeting record</label>
          <input id="mw-map-q" name="mq" type="search" placeholder="Have a specific question? Search the record — e.g. property tax" className="flex-1 rounded-full border px-5 py-3 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 48 }} />
          <button type="submit" className="mw-btn mw-btn-ghost justify-center">Search</button>
        </form>
        <div className="inline-flex gap-1 mt-6 rounded-full p-1" role="group" aria-label="Map views" style={{ background: '#e7e0d4' }}>
          <button type="button" className="mw-pill" style={view === 'decided' ? { background: '#fff', color: '#1c1917', borderColor: '#fff', boxShadow: '0 1px 3px rgba(28,25,23,.25)' } : { background: 'transparent', color: '#57534e', borderColor: 'transparent' }} aria-pressed={view === 'decided'} onClick={() => setView('decided')}>What&apos;s being decided</button>
          <button type="button" className="mw-pill" style={view === 'numbers' ? { background: '#fff', color: '#1c1917', borderColor: '#fff', boxShadow: '0 1px 3px rgba(28,25,23,.25)' } : { background: 'transparent', color: '#57534e', borderColor: 'transparent' }} aria-pressed={view === 'numbers'} onClick={() => setView('numbers')}>Facts about my place</button>
        </div>
      </section>

      {view === 'decided' ? (
        <>
          <section className="mw-wrap py-4">
            <TopicPills value={topic} onPick={(id) => { const n = new URLSearchParams(sp); n.set('topic', id); setSp(n, { preventScrollReset: true }) }} />
            <div className="mw-card p-3 sm:p-5 mt-4">
              <Suspense fallback={stanceFallback}><LabStanceMap topicId={mapTopic.topicId!} slug={mapTopic.id === 'license-plate-readers' ? 'license-plate-readers' : 'data-centers'} state={state} city={city} concept="map" /></Suspense>
            </div>
            <p className="text-sm mt-3" style={{ color: 'var(--mw-muted)' }}>Stance colours only: <strong style={{ color: '#B4443F' }}>spoke against</strong>, <strong style={{ color: '#0F766E' }}>spoke for</strong>, <strong style={{ color: '#6B4E75' }}>spoke, no side</strong>; greys mean no side known (darker = more meetings). Pick a state to see its counties and towns; pick a town to re-scope this page to it.</p>
          </section>
          {state && (
            <section className="mw-wrap py-4" aria-label="Places with meetings">
              <SectionHead eyebrow={`Governments in ${STATE_CODE_TO_NAME[state] ?? state}`} title="Governments with meetings" note={`Counted for all of ${STATE_CODE_TO_NAME[state] ?? state}, busiest first — the same governments the county map draws. Pick one to narrow this page to it.`} />
              {placesQ.isPending ? <div className="mw-skel" aria-label="Loading places" /> : placesQ.isError || !placesQ.data?.by_place?.length ? (
                <p className="mw-card p-5 text-sm">No governments with meetings on this topic are on record for {STATE_CODE_TO_NAME[state] ?? state} yet.</p>
              ) : (
                <div className="mw-story-grid">
                  {placesQ.data.by_place.slice(0, 8).map((p) => (
                    <article key={p.jurisdiction_id} className="mw-card p-4">
                      <h3 className="font-bold">{p.jurisdiction_name ?? 'Government'}</h3>
                      <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>{p.meetings.toLocaleString('en-US')} meetings on record{p.jurisdiction_type ? ` · ${p.jurisdiction_type}` : ''}</p>
                      {p.jurisdiction_name && <button type="button" className="mw-table-link text-sm mt-1" onClick={() => setScope(state, p.jurisdiction_name)}>See {p.jurisdiction_name} on this page →</button>}
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}
          <section className="mw-wrap py-4"><StoriesGrid state={state} city={city} /></section>
        </>
      ) : (
        <section className="mw-wrap py-4">
          <SectionHead eyebrow="Facts about my place" title="Census explorer" note="Blue shades are values, never a side. Pick a measure and year, then step United States → state → county → city." />
          <Suspense fallback={<div className="mw-skel" style={{ minHeight: 360 }} aria-label="Loading place explorer" />}><PlaceExplorer state={state} city={city} /></Suspense>
        </section>
      )}

      <section className="mw-wrap py-6 flex flex-col gap-4" id="mw-upcoming">
        <UpcomingMeetings state={state} city={city} />
        <TakePart state={state} city={city} />
        <p className="text-sm"><Link className="mw-table-link" to="/data-explorer/map/us/2024/median_household_income">Open the full data explorer →</Link></p>
      </section>
    </LabShell>
  )
}
