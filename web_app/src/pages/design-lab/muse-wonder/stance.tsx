import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicStates, fetchTopicStanceMap } from '../../../api/topics'
import { fetchDataCenterPositions } from '../../../api/dataCenters'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { topicPositions } from '../../../utils/topicPositions'
import StoryStatesMap, { type StateQuote } from '../../../components/home/StoryStatesMap'
import TopicCountyMap from '../../../components/stance/TopicCountyMap'
import { stanceFromPublicLean } from '../../../utils/mapQuote'
import { base, cleanSnippet } from './data'
import './lab.css'

// Production stance maps, reused unmodified (#2116): StoryStatesMap for the nation, TopicCountyMap for a state.
// Loaded lazily so a concept's first paint does not wait on the map code.
/* --------------------------------- stance map -------------------------------- */
export default function LabStanceMap({ topicId, slug, state, city, concept }: { topicId: number; slug: string; state: string | null; city: string | null; concept: string }) {
  const navigate = useNavigate()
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
    <StoryStatesMap revealFullGrid phoneStateRow byState={statesQ.data?.states} quotes={quotes} stance={stance.length ? stance : undefined} stanceLoading={stanceQ.isLoading || posQ.isLoading} stanceUnit={slug === 'data-centers' ? 'speakers' : 'meetings'} positions={topicPositions(slug)} highlight={state} href={href} subject={slug === 'data-centers' ? 'a data center' : 'Flock cameras'} />
  )
  if (statesQ.isPending || !topoWarm) return <div className="mw-skel" style={{ minHeight: 320 }} aria-label="Loading map" />
  if (statesQ.isError) return <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>The map could not be loaded right now. The ranked stories below still work.</p>
  if (!state) return national
  return (
    <TopicCountyMap topicId={topicId} topicSlug={slug} stateCode={state} scopeCity={city} scopeLabel={city ? `${city}, ${state}` : (STATE_CODE_TO_NAME[state] ?? state)} subject={slug === 'data-centers' ? 'a data center' : 'Flock cameras'} positions={topicPositions(slug)} onPickState={(code) => navigate(code ? `${base(concept)}?state=${code}` : base(concept))} onDrill={(c) => navigate(`${base(concept)}?state=${state}${c ? `&city=${encodeURIComponent(c)}` : ''}`)} fallback={national} chrome={false} />
  )
}
