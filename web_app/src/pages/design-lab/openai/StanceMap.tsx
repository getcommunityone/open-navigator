// The live stance map (#2115), unforked: StoryStatesMap for the nation, the home card's county map for a state. Fed the way
// HomeDataStories (data centers) and HomeTopicStoryCard (every other topic) feed them; only href and clicks point back here.
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { fetchDataCenterMeetingMentions, fetchDataCenterPositions } from '../../../api/dataCenters'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../../api/topics'
import { DEFAULT_SIDE } from '../../../components/home/readingKey'
import { useTopicReading } from '../../../hooks/useTopicReading'
import { useStoryScope } from '../../../hooks/useStoryScope'
import { useTopicStories } from '../../../hooks/useTopicStories'
import { useInsightYears } from '../../../components/chart/useInsightYears'
import { useInsightHeatConcern } from '../../../components/chart/useInsightHeatConcern'
import StoryStatesMap, { type StateQuote } from '../../../components/home/StoryStatesMap'
import TopicCountyMap from '../../../components/stance/TopicCountyMap'
import { HomeStoryDrill } from '../../../components/home/HomeTopicStoryCard'
import { scopedMeetingHref } from '../../../components/stance/quoteCardUtils'
import { dataCenterQuoteNote, quoteStanceNote, topicPositions } from '../../../utils/topicPositions'
import { stanceFromPublicLean } from '../../../utils/mapQuote'
import { storyScopeLabel } from '../../../utils/dataStory'
import { CAPTION_COPY, strongVerbNote } from '../../../utils/storyCaption'
import '../../../styles/stance.css'
import '../../../styles/story-actions.css'

const QUOTES_PER_STATE = 12
const DC_TOPIC_ID = 100001

/** The topics with a stance map: data centers and the live curated topic stories, by their story slug. */
export const MAP_TOPICS = [
  { key: 'data-centers', label: 'Data centers' },
  { key: 'license-plate-readers', label: 'Flock cameras' },
  { key: 'short-term-rentals', label: 'Short-term rentals' },
  { key: 'guns', label: 'Gun control' },
  { key: 'water-fluoridation', label: 'Water fluoridation' },
  { key: 'pickleball', label: 'Pickleball' },
] as const

interface Props {
  /** A story slug from `MAP_TOPICS`. */
  topic: string
  stateCode: string | null
  city: string | null
  /** The link each state on the national map opens: this page, re-scoped to the state. */
  hrefForState: (code: string) => string
  onPickState: (code: string | null) => void
  onPickCity: (city: string | null) => void
  /** Shown in the rail under the quote card (desktop) or under the map (phone). */
  aside?: React.ReactNode
  /** Stack the quote card under the map, for narrow columns. */
  stacked?: boolean
}

function pushQuote(out: Map<string, StateQuote[]>, code: string, q: StateQuote) {
  const list = out.get(code)
  if (!list) out.set(code, [q])
  else if (list.length < QUOTES_PER_STATE) list.push(q)
}

export default function StanceMap(props: Props) {
  return props.topic === 'data-centers' ? <DataCenterMap {...props} /> : <TopicMap {...props} />
}

function MapFrame({ children, slot, hint, aside, stacked }: { children: React.ReactNode; slot: (el: HTMLDivElement | null) => void; hint: string; aside?: React.ReactNode; stacked?: boolean }) {
  return (
    <div className={`lo-stance-map grid gap-4 ${stacked ? '' : 'lg:grid-cols-[minmax(0,1fr)_300px]'}`}>
      <div className="min-w-0">{children}</div>
      <div className="grid content-start gap-4 text-sm text-stone-700">
        <HomeStoryDrill slotRef={slot} hint={hint} />
        {aside}
      </div>
    </div>
  )
}

function DataCenterMap({ stateCode, city, hrefForState, onPickState, onPickCity, aside, stacked }: Props) {
  const topic = CAPTION_COPY['data-centers']!.topic
  const placeScope = useStoryScope('data-centers', topic, stateCode, city)
  const scope = placeScope.effective
  const label = storyScopeLabel(scope)
  const [sp, setSp] = useSearchParams()
  const reading = useTopicReading({ topicId: DC_TOPIC_ID, sp, setSp })
  const dcFacts = useQuery({
    queryKey: ['caption-facts', 'data-centers', scope.stateCode ?? '', scope.city ?? '', ...(reading.side !== DEFAULT_SIDE || reading.propositionParam ? [reading.side, reading.propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts('data-centers', scope.stateCode, scope.city, { side: reading.side, ...(reading.propositionParam ? { proposition: reading.propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const years = useInsightYears('data-centers', scope.stateCode ?? undefined)
  const heatConcern = useInsightHeatConcern('data-centers', scope.stateCode ?? undefined)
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
    queryKey: ['topic-story', DC_TOPIC_ID, 'states', 3],
    queryFn: () => fetchTopicStates(DC_TOPIC_ID, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const statePlaces = useQuery({
    queryKey: ['home', 'story-map', 'meeting-mentions', 'state', scope.stateCode ?? ''],
    queryFn: () => fetchDataCenterMeetingMentions({ state: scope.stateCode, limit: 200 }),
    enabled: Boolean(scope.stateCode),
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
        analysisUrl: scopedMeetingHref(m.meeting_url, { state: stateCode ?? null, city: scope.city }),
        relatedBills: m.related_bills ?? null,
      })
    }
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [national.data, speakers.data, stateCode, scope.city, scope.stateCode])
  const zoom = scope.stateCode
    ? { stateCode: scope.stateCode, pin: placeScope.pin, note: city && placeScope.pinKnown && !placeScope.pin ? `No map location on record for ${city}.` : null }
    : null
  const stance = reading.stance
  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      insightExtras={{ years, ...heatConcern }}
      byState={topicStates.data?.states}
      quotes={quotes}
      stance={stance && stance.length > 0 ? stance : undefined}
      stanceLoading={reading.stanceQ.isLoading}
      stanceUnit="meetings"
      positions={positions}
      positionReading={reading.positionReading}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      officialsTotal={dcFacts.data?.disagreement_meetings ?? null}
      highlight={scope.stateCode ?? null}
      zoom={zoom}
      href={hrefForState}
      strongVerbNote={strongVerbNote('data-centers')}
      cardSlot={cardSlot}
    />
  )
  return (
    <MapFrame slot={setCardSlot} aside={aside} stacked={stacked} hint={scope.stateCode ? 'Tap or click a county or town on the map to narrow this page to it.' : 'Tap or click a state on the map, or pick one below, to narrow this page to it.'}>
      {national.isError || topicStates.isError ? (
        <p className="text-sm text-stone-600">The map could not be loaded right now.</p>
      ) : scope.stateCode ? (
        <TopicCountyMap
          topicId={DC_TOPIC_ID}
          topicSlug="data-centers"
          stateCode={scope.stateCode}
          scopeCity={city}
          scopeLabel={label}
          subject={topic}
          positions={positions}
          passages={statePlaces.data?.items}
          cardSlot={cardSlot}
          onPickState={onPickState}
          onDrill={onPickCity}
          chrome={false}
          side={reading.side}
          compare={reading.compare}
          neutral={reading.choice.neutral}
          compareControl={reading.compareControl}
          readingNotes={reading.readingNotes}
          proposition={reading.propositionParam}
          fallback={statesMap}
        />
      ) : (
        statesMap
      )}
    </MapFrame>
  )
}

function TopicMap({ topic, stateCode, city, hrefForState, onPickState, onPickCity, aside, stacked }: Props) {
  const { stories } = useTopicStories()
  const def = stories[topic]
  if (!def) return <p className="lo-empty">Loading the map…</p>
  return <TopicMapFor def={def} stateCode={stateCode} city={city} hrefForState={hrefForState} onPickState={onPickState} onPickCity={onPickCity} aside={aside} stacked={stacked} />
}

function TopicMapFor({
  def,
  stateCode,
  city,
  hrefForState,
  onPickState,
  onPickCity,
  aside,
  stacked,
}: Omit<Props, 'topic'> & { def: NonNullable<ReturnType<typeof useTopicStories>['stories'][string]> }) {
  const topicNoun = CAPTION_COPY[def.slug]?.topic ?? def.subject.toLowerCase()
  const placeScope = useStoryScope(def.slug, topicNoun, stateCode, city)
  const scope = placeScope.effective
  const label = storyScopeLabel(scope)
  const years = useInsightYears(def.slug, scope.stateCode ?? undefined)
  const heatConcern = useInsightHeatConcern(def.slug, scope.stateCode ?? undefined)
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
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
      pushQuote(out, m.state_code, {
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
      })
    }
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [states.data, def.slug, topicNoun, scope.city, scope.stateCode])
  const positions = topicPositions(def.slug)
  const stance = reading.stance
  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      strongVerbNote={strongVerbNote(def.slug)}
      insightExtras={{ years, ...heatConcern }}
      byState={states.data?.states}
      quotes={quotes}
      highlight={scope.stateCode ?? null}
      zoom={
        scope.stateCode
          ? { stateCode: scope.stateCode, pin: placeScope.pin, note: city && placeScope.pinKnown && !placeScope.pin ? `No map location on record for ${city}.` : null }
          : null
      }
      href={hrefForState}
      subject={topicNoun.toLowerCase()}
      stance={stance && stance.length > 0 ? stance : undefined}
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
  return (
    <MapFrame slot={setCardSlot} aside={aside} stacked={stacked} hint={scope.stateCode ? 'Tap or click a county or town on the map to narrow this page to it.' : 'Tap or click a state on the map, or pick one below, to narrow this page to it.'}>
      {states.isError ? (
        <p className="text-sm text-stone-600">The map could not be loaded right now.</p>
      ) : scope.stateCode ? (
        <TopicCountyMap
          topicId={def.topicId}
          topicSlug={def.slug}
          stateCode={scope.stateCode}
          scopeCity={scope.city ?? null}
          scopeLabel={label}
          subject={topicNoun.toLowerCase()}
          positions={positions}
          cardSlot={cardSlot}
          onPickState={onPickState}
          onDrill={onPickCity}
          chrome={false}
          side={reading.side}
          compare={reading.compare}
          neutral={reading.choice.neutral}
          compareControl={reading.compareControl}
          readingNotes={reading.readingNotes}
          proposition={reading.propositionParam}
          fallback={statesMap}
        />
      ) : (
        statesMap
      )}
    </MapFrame>
  )
}
