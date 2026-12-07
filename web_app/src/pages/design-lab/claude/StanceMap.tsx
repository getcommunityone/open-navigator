// The live stance maps, unchanged, fed the way the home cards feed them (HomeDataStories for data centers,
// HomeTopicStoryCard for every other topic). Only the links differ: a state, county or town re-scopes this page.
import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import StoryStatesMap, { type StateQuote } from '../../../components/home/StoryStatesMap'
import TopicCountyMap from '../../../components/stance/TopicCountyMap'
import { DEFAULT_SIDE } from '../../../components/home/readingKey'
import { scopedMeetingHref } from '../../../components/stance/quoteCardUtils'
import { fetchDataCenterMeetingMentions, fetchDataCenterPositions } from '../../../api/dataCenters'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../../api/topics'
import { useTopicReading } from '../../../hooks/useTopicReading'
import { useStoryScope } from '../../../hooks/useStoryScope'
import { useInsightYears } from '../../../components/chart/useInsightYears'
import { useInsightHeatConcern } from '../../../components/chart/useInsightHeatConcern'
import { CAPTION_COPY, strongVerbNote } from '../../../utils/storyCaption'
import { storyScopeLabel } from '../../../utils/dataStory'
import { dataCenterQuoteNote, quoteStanceNote, topicPositions } from '../../../utils/topicPositions'
import { stanceFromPublicLean } from '../../../utils/mapQuote'
import type { TopicStoryDef } from '../../../utils/topicStories'
import type { LabScope } from './scope'

const QUOTES_PER_STATE = 12

interface MapProps {
  scope: LabScope
  /** The lab URL for a state picked on the national map. */
  stateHref: (code: string) => string
  /** A county or town ring picked on the state map (null city: the state), or a state picked from the county map. */
  onPlace: (stateCode: string | null, city: string | null) => void
  cardSlot: HTMLElement | null
}

function pushQuote(out: Map<string, StateQuote[]>, code: string, q: StateQuote) {
  const list = out.get(code)
  if (!list) out.set(code, [q])
  else if (list.length < QUOTES_PER_STATE) list.push(q)
}

export function DataCenterStanceMap({ scope: page, stateHref, onPlace, cardSlot }: MapProps) {
  const topicId = 100001
  const dcTopic = CAPTION_COPY['data-centers']!.topic
  const placeScope = useStoryScope('data-centers', dcTopic, page.stateCode, page.city)
  const scope = placeScope.effective
  const label = storyScopeLabel(scope)
  const [sp, setSp] = useSearchParams()
  const reading = useTopicReading({ topicId, sp, setSp })
  const dcFacts = useQuery({
    queryKey: ['caption-facts', 'data-centers', scope.stateCode ?? '', scope.city ?? '', ...(reading.side !== DEFAULT_SIDE || reading.propositionParam ? [reading.side, reading.propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts('data-centers', scope.stateCode, scope.city, { side: reading.side, ...(reading.propositionParam ? { proposition: reading.propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const national = useQuery({
    queryKey: ['home', 'story-map', 'meeting-mentions', 'quotes-per-state', 3],
    queryFn: () => fetchDataCenterMeetingMentions({ quotesPerState: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const speakers = useQuery({
    queryKey: ['home', 'story-map', 'positions', 'per-state', 3],
    queryFn: () => fetchDataCenterPositions({ limit: 10, perState: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const topicStates = useQuery({
    queryKey: ['topic-story', topicId, 'states', 3],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const positions = topicPositions('data-centers')
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    const sides = speakers.data?.quotes
    for (const side of ['against', 'for', 'question'] as const) {
      for (const sq of sides?.[side] ?? []) {
        if (!sq.state_code || !sq.quote) continue
        pushQuote(out, sq.state_code, {
          place: [sq.jurisdiction_name, sq.state_code].filter(Boolean).join(', '),
          side,
          speakerName: sq.speaker_display_name ?? null,
          role: sq.speaker_role ?? null,
          item: sq.decision_headline ?? null,
          text: sq.quote,
          date: sq.meeting_date ?? null,
          meeting: null,
          url: sq.jump_url ?? sq.video_url ?? null,
          startSeconds: sq.start_seconds ?? null,
        })
      }
    }
    for (const m of national.data?.items ?? []) {
      if (!m.state_code || !m.evidence) continue
      pushQuote(out, m.state_code, {
        place: [m.jurisdiction_name, m.state_code].filter(Boolean).join(', '),
        text: m.evidence,
        date: m.meeting_date ?? null,
        meeting: m.meeting_title ?? null,
        stanceNote: dataCenterQuoteNote(m.ai_public_lean, m.ai_official_action),
        url: m.jump_url ?? m.video_url ?? null,
        videoId: m.video_id ?? null,
        startSeconds: m.start_seconds ?? null,
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_display_name ? (m.speaker_role ?? null) : null,
        summary: m.meeting_summary ?? null,
        analysisUrl: scopedMeetingHref(m.meeting_url, { state: page.stateCode ?? null, city: scope.city }),
        relatedBills: m.related_bills ?? null,
      })
    }
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [national.data, speakers.data, page.stateCode, scope.city, scope.stateCode])
  const dcYears = useInsightYears('data-centers', scope.stateCode ?? undefined)
  const dcHeatConcern = useInsightHeatConcern('data-centers', scope.stateCode ?? undefined)
  const statePlaces = useQuery({
    queryKey: ['home', 'story-map', 'meeting-mentions', 'state', scope.stateCode ?? ''],
    queryFn: () => fetchDataCenterMeetingMentions({ state: scope.stateCode, limit: 200 }),
    enabled: Boolean(scope.stateCode),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const zoom = scope.stateCode
    ? {
        stateCode: scope.stateCode,
        pin: placeScope.pin,
        note: page.city && placeScope.pinKnown && !placeScope.pin ? `No map location on record for ${page.city}.` : null,
      }
    : null
  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      insightExtras={{ years: dcYears, ...dcHeatConcern }}
      byState={topicStates.data?.states}
      quotes={quotes}
      stance={reading.stance && reading.stance.length > 0 ? reading.stance : undefined}
      stanceLoading={reading.stanceQ.isLoading}
      stanceUnit="meetings"
      positions={positions}
      positionReading={reading.positionReading}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      officialsTotal={dcFacts.data?.disagreement_meetings ?? null}
      highlight={scope.stateCode ?? null}
      zoom={zoom}
      href={stateHref}
      strongVerbNote={strongVerbNote('data-centers')}
      cardSlot={cardSlot}
    />
  )
  if (national.isError || topicStates.isError) return <p className="c1-empty">The map couldn’t be loaded right now.</p>
  if (!scope.stateCode) return statesMap
  return (
    <TopicCountyMap
      topicId={topicId}
      topicSlug="data-centers"
      stateCode={scope.stateCode}
      scopeCity={page.city}
      scopeLabel={label}
      subject={dcTopic}
      positions={positions}
      passages={statePlaces.data?.items}
      cardSlot={cardSlot}
      onPickState={(code) => onPlace(code, null)}
      onDrill={(city) => onPlace(scope.stateCode!, city)}
      chrome={false}
      side={reading.side}
      compare={reading.compare}
      neutral={reading.choice.neutral}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      proposition={reading.propositionParam}
      fallback={statesMap}
    />
  )
}

export function TopicStanceMap({ def, scope: page, stateHref, onPlace, cardSlot }: MapProps & { def: TopicStoryDef }) {
  const topicNoun = CAPTION_COPY[def.slug]?.topic ?? def.subject.toLowerCase()
  const placeScope = useStoryScope(def.slug, topicNoun, page.stateCode, page.city)
  const scope = placeScope.effective
  const label = storyScopeLabel(scope)
  const natYears = useInsightYears(def.slug, scope.stateCode ?? undefined)
  const natHeatConcern = useInsightHeatConcern(def.slug, scope.stateCode ?? undefined)
  const states = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 3],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const [sp, setSp] = useSearchParams()
  const reading = useTopicReading({ topicId: def.topicId, sp, setSp })
  const facts = useQuery({
    queryKey: ['caption-facts', def.slug, scope.stateCode ?? '', scope.city ?? '', ...(reading.side !== DEFAULT_SIDE || reading.propositionParam ? [reading.side, reading.propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts(def.slug, scope.stateCode, scope.city, { side: reading.side, ...(reading.propositionParam ? { proposition: reading.propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    for (const m of states.data?.newest ?? []) {
      if (!m.state_code || !m.excerpt) continue
      const q: StateQuote = {
        place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '),
        band: stanceFromPublicLean(m.public_stance),
        text: m.excerpt,
        date: m.date ?? null,
        meeting: m.title ?? null,
        stanceNote: quoteStanceNote(def.slug, topicNoun, m.public_stance),
        url: m.video_url ?? null,
        videoId: m.video_id ?? null,
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_display_name ? (m.speaker_role ?? null) : null,
      }
      const list = out.get(m.state_code)
      if (!list) out.set(m.state_code, [q])
      else if (list.length < QUOTES_PER_STATE) list.push(q)
    }
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [states.data, def.slug, topicNoun, scope.city, scope.stateCode])
  const positions = topicPositions(def.slug)
  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      strongVerbNote={strongVerbNote(def.slug)}
      insightExtras={{ years: natYears, ...natHeatConcern }}
      byState={states.data?.states}
      quotes={quotes}
      highlight={scope.stateCode ?? null}
      zoom={
        scope.stateCode
          ? {
              stateCode: scope.stateCode,
              pin: placeScope.pin,
              note: page.city && placeScope.pinKnown && !placeScope.pin ? `No map location on record for ${page.city}.` : null,
            }
          : null
      }
      href={stateHref}
      subject={topicNoun.toLowerCase()}
      stance={reading.stance && reading.stance.length > 0 ? reading.stance : undefined}
      stanceLoading={reading.stanceQ.isLoading}
      officialsTotal={facts.data?.disagreement_meetings ?? null}
      stanceUnit="meetings"
      positions={positions}
      positionReading={reading.positionReading}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      cardSlot={cardSlot}
    />
  )
  if (states.isError) return <p className="c1-empty">The map couldn’t be loaded right now.</p>
  if (!scope.stateCode) return statesMap
  return (
    <TopicCountyMap
      topicId={def.topicId}
      topicSlug={def.slug}
      stateCode={scope.stateCode}
      scopeCity={scope.city ?? null}
      scopeLabel={label}
      subject={topicNoun.toLowerCase()}
      positions={positions}
      cardSlot={cardSlot}
      onPickState={(code) => onPlace(code, null)}
      onDrill={(city) => onPlace(scope.stateCode!, city)}
      chrome={false}
      side={reading.side}
      compare={reading.compare}
      neutral={reading.choice.neutral}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      proposition={reading.propositionParam}
      fallback={statesMap}
    />
  )
}
