import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaces, fetchTopicStates, fetchTopicStanceMap } from '../../../api/topics'
import MapSkeleton, { NATIONAL_MAP_ASPECT } from '../../../components/stance/MapSkeleton'
import { fetchDataCenterPositions } from '../../../api/dataCenters'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { topicPositions } from '../../../utils/topicPositions'
import StoryStatesMap, { type StateQuote } from '../../../components/home/StoryStatesMap'
import TopicCountyMap from '../../../components/stance/TopicCountyMap'
import { stanceFromPublicLean } from '../../../utils/mapQuote'
import { BOX_COLORS, MEETING_GREYS } from '../../../components/home/storyColors'
import { base, cleanSnippet } from './data'
import './lab.css'

// Production stance maps, reused unmodified (#2116): StoryStatesMap for the nation, TopicCountyMap for a state.
// Both carry the stories page's layer switch (#2233): comments or data center locations, kept in ?layer=.
// Loaded lazily so a concept's first paint does not wait on the map code.
/* --------------------------------- stance map -------------------------------- */
export default function LabStanceMap({ topicId, slug, state, city, concept }: { topicId: number; slug: string; state: string | null; city: string | null; concept: string }) {
  const navigate = useNavigate()
  const isPhone = typeof window !== 'undefined' && window.matchMedia?.('(max-width: 640px)').matches
  const [showStateMap, setShowStateMap] = useState(false)
  // Warm the production maps' own topo files into this page's HTTP cache before mounting them, so the map
  // draws immediately instead of sitting on its loading box (the URLs are the maps' own, from lib/dotMatrix).
  const [topoWarm, setTopoWarm] = useState(false)
  useEffect(() => {
    let live = true
    Promise.allSettled([
      fetch('https://cdn.jsdelivr.net/npm/us-atlas@3/states-albers-10m.json'),
      fetch('https://cdn.jsdelivr.net/npm/us-atlas@3/counties-albers-10m.json'),
    ]).then(() => { if (live) setTopoWarm(true) })
    return () => { live = false }
  }, [])
  const statesQ = useQuery({ queryKey: ['mw', 'states', topicId], queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 3 }), staleTime: 5 * 60_000, retry: 1 })
  const stanceQ = useQuery({ queryKey: ['mw', 'stance', topicId], queryFn: () => fetchTopicStanceMap(topicId), staleTime: 5 * 60_000, retry: 1, enabled: slug !== 'data-centers' })
  const posQ = useQuery({ queryKey: ['mw', 'dc-pos'], queryFn: () => fetchDataCenterPositions({ limit: 10, perState: 3 }), staleTime: 5 * 60_000, retry: 1, enabled: slug === 'data-centers' })
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    if (slug === 'data-centers') {
      for (const side of ['against', 'for', 'question'] as const) for (const sq of posQ.data?.quotes?.[side] ?? []) {
        if (!sq.state_code || !sq.quote) continue
        const list = out.get(sq.state_code) ?? []; if (list.length >= 3) continue
        list.push({ place: [sq.jurisdiction_name, sq.state_code].filter(Boolean).join(', '), side, speakerName: sq.speaker_display_name ?? null, role: sq.speaker_role ?? null, item: sq.decision_headline ?? null, text: sq.quote, date: sq.meeting_date ?? null, meeting: null, url: sq.jump_url ?? sq.video_url ?? null, startSeconds: sq.start_seconds ?? null })
        out.set(sq.state_code, list)
      }
    }
    for (const m of statesQ.data?.newest ?? []) {
      if (!m.state_code || !m.excerpt) continue
      const list = out.get(m.state_code) ?? []; if (list.length >= 3) continue
      list.push({ place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '), band: stanceFromPublicLean(m.public_stance), text: cleanSnippet(m.excerpt), date: m.date ?? null, meeting: m.title ?? null, url: m.video_url ?? null, videoId: m.video_id ?? undefined, speakerName: m.speaker_display_name ?? null, role: m.speaker_display_name ? (m.speaker_role ?? null) : null })
      out.set(m.state_code, list)
    }
    return out
  }, [statesQ.data, posQ.data, slug])
  const stance = useMemo(() => {
    if (slug === 'data-centers') {
      return (posQ.data?.by_state ?? []).map((r) => ({ state_code: r.state_code, meetings: r.meetings, speakers_against: r.speakers_against, speakers_for: r.speakers_for, speakers_question: r.speakers_question, speakers_neutral: r.speakers_neutral, public_against_meetings: r.public_against_meetings, disagreement_meetings: r.disagreement_meetings }))
    }
    return (stanceQ.data?.by_state ?? []).map((r) => ({ state_code: r.state_code, meetings: r.meetings, speakers_against: r.public_against_meetings, speakers_for: r.public_for_meetings, speakers_question: 0, speakers_neutral: r.no_side_meetings, silent_meetings: r.silent_meetings, public_against_meetings: r.public_against_meetings, disagreement_meetings: r.disagreement_meetings }))
  }, [slug, posQ.data, stanceQ.data])
  const href = (code: string) => `${base(concept)}?state=${encodeURIComponent(code)}`
  const national = (
    <StoryStatesMap revealFullGrid phoneStateRow siteLayer={slug === 'data-centers'} byState={statesQ.data?.states} quotes={quotes} stance={stance.length ? stance : undefined} stanceLoading={stanceQ.isLoading || posQ.isLoading} stanceUnit={slug === 'data-centers' ? 'speakers' : 'meetings'} positions={topicPositions(slug)} highlight={state} href={href} subject={slug === 'data-centers' ? 'a data center' : 'Flock cameras'} />
  )
  if (statesQ.isPending || !topoWarm) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} label="Loading the map…" />
  if (statesQ.isError) {
    return (
      <div className="mw-map-error" role="status">
        <p className="m-0">The map couldn&apos;t load. The list below has the same numbers.</p>
        <button type="button" className="mw-btn mw-btn-ghost" onClick={() => statesQ.refetch()}>Try again</button>
      </div>
    )
  }
  const topStates = [...(statesQ.data?.states ?? [])].sort((a, b) => b.meetings - a.meetings).slice(0, 5)
  if (!state) {
    return (
      <>
        {national}
        <RankList strip title="Most meetings, by state" rows={topStates.map((r) => ({ key: r.state_code, name: r.state ?? STATE_CODE_TO_NAME[r.state_code] ?? r.state_code, n: r.meetings, href: href(r.state_code) }))} />
      </>
    )
  }
  const side = (
    <div className="min-w-0">
      <StateSide scopeCity={city} row={stance.find((r) => r.state_code === state)} state={state} unit={slug === 'data-centers' ? 'speakers' : 'meetings'} />
      <StatePlaces topicId={topicId} state={state} city={city} concept={concept} />
    </div>
  )
  if (isPhone && !showStateMap) {
    return (
      <div className="flex flex-col gap-3">
        {side}
        <button type="button" className="mw-btn mw-btn-ghost self-start" onClick={() => setShowStateMap(true)}>Show the {STATE_CODE_TO_NAME[state] ?? state} map</button>
      </div>
    )
  }
  return (
    <div className="mw-scoped-map">
      <div className="min-w-0">
      <TopicCountyMap topicId={topicId} topicSlug={slug} stateCode={state} scopeCity={city} scopeLabel={city ? `${city}, ${state}` : (STATE_CODE_TO_NAME[state] ?? state)} subject={slug === 'data-centers' ? 'a data center' : 'Flock cameras'} positions={topicPositions(slug)} onPickState={(code) => navigate(code ? `${base(concept)}?state=${code}` : base(concept))} onDrill={(c) => navigate(`${base(concept)}?state=${state}${c ? `&city=${encodeURIComponent(c)}` : ''}`)} fallback={national} chrome={false} />
      </div>
      {side}
    </div>
  )
}

interface RankRow { key: string; name: string; n: number; href: string; current?: boolean; type?: string | null; rank?: number; gapBefore?: boolean }
function RankList({ title, rows, strip = false, footer }: { title: string; rows: RankRow[]; strip?: boolean; footer?: ReactNode }) {
  if (!rows.length) return null
  return (
    <div className={`mw-rank${strip ? ' mw-rank-strip mt-4' : ''}`}>
      <h3 className="mw-h4 m-0 mb-2">{title}</h3>
      <ol className="m-0 p-0" style={{ listStyle: 'none' }}>
        {rows.map((r, i) => (
          <li key={r.key}>
            {r.gapBefore && <div className="mw-rank-gap" aria-hidden="true">…</div>}
            <a className="mw-rank-row" href={r.href} aria-current={r.current ? 'true' : undefined}>
              <span><span className="mw-mono mw-rank-n">{r.rank ?? i + 1}</span> {r.name}{r.type && <span className="mw-type">{r.type}</span>}</span>
              <span className="mw-mono">{r.n.toLocaleString('en-US')}</span>
            </a>
          </li>
        ))}
      </ol>
      {footer}
    </div>
  )
}

/** The state-wide side split, from the same rows the national map colours (labelled as state-wide, never as the city's). */
function StateSide({ row, state, unit, scopeCity }: { scopeCity?: string | null; row?: { speakers_against: number; speakers_for: number; speakers_question?: number; speakers_neutral?: number }; state: string; unit: 'speakers' | 'meetings' }) {
  const stateName = STATE_CODE_TO_NAME[state] ?? state
  if (!row) return null
  const total = row.speakers_against + row.speakers_for + (row.speakers_question ?? 0) + (row.speakers_neutral ?? 0)
  if (!total) return <p className="mw-note mt-0 mb-3">No side recorded anywhere in {stateName} yet.</p>
  const pct = (n: number) => `${(n / total) * 100}%`
  return (
    <div className="mb-4">
      <p className="m-0 text-[15px]"><span className="mw-chip-wide" style={{ display: 'table', marginBottom: 4 }}>All of {stateName}{scopeCity ? `, not just ${scopeCity}` : ''}</span>{row.speakers_against} of {total} {unit} against, {row.speakers_for} for.</p>
      <div className="mw-side-bar" role="img" aria-label={`${row.speakers_against} against, ${row.speakers_for} for, ${total - row.speakers_against - row.speakers_for} no side, of ${total} ${unit} in ${stateName}`}>
        <span style={{ width: pct(row.speakers_against), background: BOX_COLORS.against }} />
        <span style={{ width: pct(row.speakers_for), background: BOX_COLORS.for }} />
        <span style={{ flex: 1, background: MEETING_GREYS[0] }} />
      </div>
    </div>
  )
}

const TYPE_LABEL: Record<string, string> = { city: 'city', town: 'town', village: 'village', county: 'county', township: 'township', school_district: 'school district' }
function StatePlaces({ topicId, state, city, concept }: { topicId: number; state: string; city: string | null; concept: string }) {
  const placesQ = useQuery({ queryKey: ['mw', 'places', topicId, state], queryFn: () => fetchTopicPlaces(topicId, state), staleTime: 5 * 60_000, retry: 1 })
  const all = [...(placesQ.data?.by_place ?? [])].filter((p) => p.jurisdiction_name).sort((a, b) => b.meetings - a.meetings)
  const stateName = STATE_CODE_TO_NAME[state] ?? state
  if (placesQ.isPending) return <div className="mw-skel" aria-label="Loading places" />
  if (!all.length) return <p className="mw-note m-0">No governments in {stateName} have meetings on this yet.</p>
  const isCity = (name: string, type: string | null) => Boolean(city && name.toLowerCase() === city.toLowerCase() && type !== 'county')
  const ownIdx = city ? all.findIndex((p) => isCity(p.jurisdiction_name!, p.jurisdiction_type)) : -1
  const top = all.slice(0, 5)
  const picked = ownIdx >= 5 ? [...top.map((p) => ({ p, rank: all.indexOf(p) + 1 })), { p: all[ownIdx]!, rank: ownIdx + 1, gap: true }] : top.map((p) => ({ p, rank: all.indexOf(p) + 1 }))
  const own = ownIdx >= 0 ? all[ownIdx]! : null
  const sided = own ? own.speakers_against + own.speakers_for + own.speakers_neutral : 0
  const ownLine = city && (
    own ? (
      <p className="mw-note mt-3 mb-0">
        <strong>{city}</strong>: {own.meetings.toLocaleString('en-US')} {own.meetings === 1 ? 'meeting' : 'meetings'} on this.{' '}
        {sided === 0 ? 'No one’s side was recorded at these meetings yet.' : `The public mostly opposed at ${own.speakers_against}, supported at ${own.speakers_for}, and was split or neutral at ${own.speakers_neutral}.`}
      </p>
    ) : <p className="mw-note mt-3 mb-0">No {city} meetings on this yet.</p>
  )
  return (
    <RankList
      title={`Most meetings in ${stateName}`}
      footer={ownLine}
      rows={picked.map(({ p, rank, gap }: { p: (typeof all)[number]; rank: number; gap?: boolean }) => ({ key: p.jurisdiction_id, rank, gapBefore: gap, type: p.jurisdiction_type ? (TYPE_LABEL[p.jurisdiction_type] ?? p.jurisdiction_type.replace(/_/g, ' ')) : null, name: p.jurisdiction_name!, n: p.meetings, current: isCity(p.jurisdiction_name!, p.jurisdiction_type), href: `${base(concept)}?state=${state}&city=${encodeURIComponent(p.jurisdiction_name!)}` }))}
    />
  )
}
