// The live site's stance map, reused as-is in the design preview (#2045). The owner asked for "like this": the
// dot-matrix map from the home topic card, where each state's boxes are filled by public comment: Spoke against (red),
// Spoke for (teal), Spoke, no side (plum), the AI's lighter "Against" tint, and greys for meetings with no stance on
// record (darker = more meetings). The data and the drawing are the production ones (HomeTopicStoryCard); only the
// links stay inside the preview, so choosing a state re-scopes this page through `?state=`.
import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchDataCenterMeetingMentions, fetchDataCenterPositions } from '../../api/dataCenters'
import { fetchTopicStanceMap, fetchTopicStates } from '../../api/topics'
import StoryStatesMap, { type StateQuote } from '../../components/home/StoryStatesMap'
import StoryCountyMap from '../../components/stance/StoryCountyMap'
import TopicCountyMap from '../../components/stance/TopicCountyMap'
import { useStoryScope } from '../../hooks/useStoryScope'
import { storyScopeLabel } from '../../utils/dataStory'
import { stanceFromPublicLean } from '../../utils/mapQuote'
import { CAPTION_COPY } from '../../utils/storyCaption'
import { dataCenterQuoteNote, topicPositions } from '../../utils/topicPositions'
import { topicStanceForMap } from '../../utils/topicStance'

const QUOTES_PER_STATE = 12

interface Props {
  topicId: number
  slug: string
  /** Fallback topic noun when the caption copy has none, e.g. "license plate cameras". */
  subject: string
  stateCode: string | null
  city: string | null
  /** A preview URL for a state, so the production map's links never leave the preview. */
  hrefFor: (stateCode: string) => string
  onPickState: (stateCode: string | null) => void
}

function pushQuote(out: Map<string, StateQuote[]>, code: string, q: StateQuote) {
  const list = out.get(code)
  if (!list) out.set(code, [q])
  else if (list.length < QUOTES_PER_STATE) list.push(q)
}

/** Data centers has its own feeds on the live site (HomeDataStories): meeting mentions for the counts and speakers'
 *  recorded sides for the colours, so the preview reads the same two. */
export default function StanceDotMap(props: Props) {
  return props.slug === 'data-centers' ? <DataCenterMap {...props} /> : <TopicMap {...props} />
}

function DataCenterMap({ stateCode, city, hrefFor, onPickState }: Props) {
  const placeScope = useStoryScope('data-centers', 'data centers', stateCode, city)
  const scope = placeScope.effective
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
  const statePlaces = useQuery({
    queryKey: ['home', 'story-map', 'meeting-mentions', 'state', scope.stateCode ?? ''],
    queryFn: () => fetchDataCenterMeetingMentions({ state: scope.stateCode, limit: 200 }),
    enabled: Boolean(scope.stateCode),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    for (const side of ['against', 'for', 'question'] as const) {
      for (const sq of speakers.data?.quotes?.[side] ?? []) {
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
      })
    }
    return out
  }, [national.data, speakers.data])
  const byPlace = statePlaces.data?.counts?.by_place
  if (scope.stateCode && byPlace && byPlace.length > 0) {
    return (
      <StoryCountyMap
        stateCode={scope.stateCode}
        scopeCity={city}
        scopeLabel={storyScopeLabel(scope)}
        byPlace={byPlace}
        onPickState={onPickState}
        passages={statePlaces.data?.items}
        chrome={false}
      />
    )
  }
  if (scope.stateCode && statePlaces.isPending) return <div className="c1-skel" style={{ aspectRatio: '4 / 3' }} />
  if (national.isError) return <p className="c1-empty">The map couldn't load right now.</p>
  return (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      byState={national.data?.counts?.by_state}
      quotes={quotes}
      stance={speakers.data?.available ? (speakers.data.by_state ?? []) : undefined}
      stanceLoading={speakers.isLoading}
      highlight={scope.stateCode ?? null}
      zoom={scope.stateCode ? { stateCode: scope.stateCode, pin: placeScope.pin } : null}
      href={hrefFor}
    />
  )
}

function TopicMap({
  topicId,
  slug,
  subject,
  stateCode,
  city,
  hrefFor,
  onPickState,
}: Props) {
  const noun = (CAPTION_COPY[slug]?.topic ?? subject).toLowerCase()
  const placeScope = useStoryScope(slug, noun, stateCode, city)
  const scope = placeScope.effective
  const states = useQuery({
    queryKey: ['topic-story', topicId, 'states', 3],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const stanceQ = useQuery({
    queryKey: ['topic-story', topicId, 'state-map'],
    queryFn: () => fetchTopicStanceMap(topicId),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const stance = useMemo(() => topicStanceForMap(stanceQ.data), [stanceQ.data])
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
        url: m.video_url ?? null,
        videoId: m.video_id ?? null,
        // Named only where the speaker introduced themselves on the record (#1231).
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_display_name ? (m.speaker_role ?? null) : null,
      }
      pushQuote(out, m.state_code, q)
    }
    return out
  }, [states.data])
  const positions = topicPositions(slug)

  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      byState={states.data?.states}
      quotes={quotes}
      highlight={scope.stateCode ?? null}
      zoom={scope.stateCode ? { stateCode: scope.stateCode, pin: placeScope.pin } : null}
      href={hrefFor}
      subject={noun}
      stance={stance && stance.length > 0 ? stance : undefined}
      stanceLoading={stanceQ.isLoading}
      stanceUnit="meetings"
      positions={positions}
    />
  )

  if (states.isError) return <p className="c1-empty">The map couldn't load right now.</p>
  if (!scope.stateCode) return statesMap
  return (
    <TopicCountyMap
      topicId={topicId}
      topicSlug={slug}
      stateCode={scope.stateCode}
      scopeCity={scope.city ?? null}
      scopeLabel={storyScopeLabel(scope)}
      subject={noun}
      positions={positions}
      onPickState={onPickState}
      chrome={false}
      fallback={statesMap}
    />
  )
}
