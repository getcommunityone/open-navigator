import HomeStoryCardBody from './HomeStoryCardBody'
import { HOME_CARD_QUERY } from '../../utils/homeWindow'
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicStates } from '../../api/topics'
import type { YoyResponse, YoyTopic } from '../../api/topicsYoy'
import { changeLabel, relChange, topicDestination, yearBLabel } from '../../utils/topicsYoy'
import PlaceControl from '../stance/PlaceControl'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import MapDrillBar from '../stance/MapDrillBar'
import { useMapDrill } from '../../hooks/useMapDrill'
import type { StateQuote } from './StoryStatesMap'
import HomeStoryMap from './HomeStoryMap'
import { buildTopicMapProps } from './topicMapProps'
import { useQuestionReads } from '../../hooks/useQuestionReads'
import { HomeStoryDrill, HomeStoryKpiSlot } from './HomeTopicStoryCard'
import { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { TopicSelect, type TopicControl } from './HomeStoryTitle'
import '../../styles/story-actions.css'
import '../../styles/home-place.css'
import { track } from '../../lib/analytics'

const QUOTES_PER_STATE = 12
const fmt = (n: number) => n.toLocaleString('en-US')
const pct = (x: number) => `${(x * 100).toFixed(x < 0.1 ? 1 : 0)}%`

interface Props {
  topic: YoyTopic
  /** The `/api/topics/yoy` response the topic came from: its scope is the place every number here speaks for. */
  yoy: YoyResponse
  onPlaceApply?: (stateCode: string | null, city: string | null) => void
  topicControl?: TopicControl
}

/**
 * The home hero for a topic with no data story yet (#1416): a rising or heated topic from the pills. Its headline is
 * built from the real yoy counts for the place, the map is the topic's own meetings (county map at state scope, state
 * map nationally), and the one action opens its meetings in Browse topics, so the pill is never a dead end. Where
 * nothing was recorded, it says so.
 */
export default function HomeCandidateTopicCard({ topic, yoy, onPlaceApply, topicControl }: Props) {
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const [kpiSlot, setKpiSlot] = useState<HTMLDivElement | null>(null)
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  const scope = yoy.scope
  const stateCode = scope.state_code ?? undefined
  const city = scope.city
  const place = city ? `${city}, ${stateCode}` : (scope.state ?? 'America')
  const subject = topic.name.toLowerCase()
  const [openPlace, setOpenPlace] = useState(false)
  const [sp, setSp] = useSearchParams()
  // The map drills on its own (#2304): `map_state` is the state the map shows; that state's meetings are a separate link.
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? stateCode ?? null
  // #2960: the counts alone first (about 0.1 s) so the map draws; the hover quotes follow in their own request.
  // #3479: per-state quotes feed only the national map's hover cards; skip downloading them while drilled into a state.
  const stateCounts = useQuery({
    queryKey: ['topic-story', topic.topic_id, 'states', 0],
    queryFn: () => fetchTopicStates(topic.topic_id, { quotes_per_state: 0 }),
    staleTime: 5 * 60_000,
    ...HOME_CARD_QUERY,
  })
  const states = useQuery({
    queryKey: ['topic-story', topic.topic_id, 'states', 3],
    queryFn: () => fetchTopicStates(topic.topic_id, { quotes_per_state: 3 }),
    enabled: !mapState,
    staleTime: 5 * 60_000,
    ...HOME_CARD_QUERY,
  })
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    for (const m of states.data?.newest ?? []) {
      if (!m.state_code || !m.excerpt) continue
      const q: StateQuote = {
        place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '),
        text: m.excerpt,
        date: m.date ?? null,
        meeting: m.title ?? null,
        url: m.video_url ?? null,
        videoId: m.youtube_id ?? m.video_id ?? null,
        audioUrl: m.audio_url ?? null,
        // Where the topic first comes up in the recording (#2727): the card plays from there; null without timed captions.
        startSeconds: m.start_seconds ?? null,
        // Keep role when known without a name (#3064); QuoteCard displays role alone.
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_role ?? null,
      }
      const list = out.get(m.state_code)
      if (!list) out.set(m.state_code, [q])
      else if (list.length < QUOTES_PER_STATE) list.push(q)
    }
    if (city && stateCode) {
      const c = city.toLowerCase()
      out.set(stateCode, (out.get(stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [states.data, city, stateCode])

  const yearLabel = yearBLabel(yoy)
  const none = topic.meetings_a === 0 && topic.meetings_b === 0
  const change = topic.comparable && topic.share_a != null && topic.share_b != null ? relChange(topic.share_a, topic.share_b) : null
  const subhead = none
    ? `Nothing in the ${fmt(yoy.recorded_a + yoy.recorded_b)} meetings recorded here in ${yoy.year_a} and ${yoy.year_b} discussed it.`
    : change != null && topic.share_a != null && topic.share_b != null
      ? `That is ${pct(topic.share_b)} of the meetings recorded here, ${topic.share_b >= topic.share_a ? 'up' : 'down'} from ${pct(topic.share_a)} in ${yoy.year_a} (${changeLabel(change)}).`
      : `${fmt(topic.meetings_a)} in ${yoy.year_a}. Too few meetings to compare the two years.`
  const heat =
    typeof topic.heat_mean === 'number' && (topic.heat_rated ?? 0) > 0
      ? ` Speakers' heat on it averages ${topic.heat_mean.toFixed(1)} of 5 (${fmt(topic.heat_rated ?? 0)} speakers rated).`
      : ''
  const href = topicDestination(topic, stateCode, city)
  const where = (code: string) => `/browse-topics?${new URLSearchParams({ topic_id: String(topic.topic_id), state: code }).toString()}`
  // #3077: the checked Claude meeting reads, never Jev's (#3044); a topic Pass 2 asks no questions about shades by meetings.
  const reads = useQuestionReads({ topic: String(topic.topic_id), subject, mapState, sp, setSp })
  // #2719: a drilled state is the page's place, so `scope` follows it; the way out of a drill is always the drill's own end,
  // which brings back the place the page had before.
  const mapOnly = mapDrill.state != null
  const mapToCountry = () => (stateCode && !mapOnly ? onPlaceApply?.(null, null) : mapDrill.open(null))
  const topicWord = topicControl ? <TopicSelect word={topic.name} control={topicControl} /> : topic.name
  const placeBlank = onPlaceApply ? (
    <span className="home-place-nowrap">
      <PlaceControl variant="blank" themeClassName="home-place" display={place} stateCode={stateCode} city={city} open={openPlace} onOpenChange={setOpenPlace} onApply={onPlaceApply} />
    </span>
  ) : (
    place
  )

  const plainTitle = none
    ? `No recorded meeting in ${place} has discussed ${topic.name} in ${yearLabel}.`
    : `${topic.name} came up in ${fmt(topic.meetings_b)} ${topic.meetings_b === 1 ? 'meeting' : 'meetings'} in ${place}, ${yearLabel}.`

  return (
    <div
      className="home-story-card"
      data-hero-topic={topic.slug}
      data-hero-kind="meetings"
      data-scope-level={city ? 'city' : stateCode ? 'state' : 'national'}
    >
      <HomeStoryCardBody
        textKey={topic.slug}
        head={<>
        <p className="font-mono-x home-story-eyebrow">Meetings · {topic.name}</p>
        <h2 className="sr-only">{plainTitle}</h2>
        <div id="home-story-dc" className="font-display home-story-headline" data-sentence-controls="">
          {none ? (
            <>No recorded meeting in {placeBlank} has discussed {topicWord} in {yearLabel}.</>
          ) : (
            <>
              {topicWord} came up in {fmt(topic.meetings_b)} {topic.meetings_b === 1 ? 'meeting' : 'meetings'} in {placeBlank}, {yearLabel}.
            </>
          )}
        </div>
        </>}
        rest={<>
        <p className="home-story-subhead">{subhead}</p>
        <p className="home-story-basis">
          Counted from local meeting recordings and transcripts that mention the topic.{heat}
        </p>
        <div className="home-story-actions">
          <Link to={href} className="home-story-start" onClick={() => track('select_content', { content_type: 'story_start', item_id: topic.slug })}>
            See {subject} meetings <span aria-hidden="true">→</span>
          </Link>
        </div>
        {!phone && <HomeStoryKpiSlot slotRef={setKpiSlot} />}
        <HomeStoryDrill slotRef={setCardSlot} />
        </>}
        map={
      <div className="home-story-map">
        {stateCounts.isError && (Boolean(mapState) || states.isError) ? (
          <p className="text-sm text-stone-500">
            The map could not be loaded right now.{' '}
            <button
              type="button"
              className="underline font-semibold"
              onClick={() => {
                void stateCounts.refetch()
                if (!mapState) void states.refetch()
              }}
            >
              Try again
            </button>
          </p>
        ) : (
          // The country is the square map; a state is the shape map, flown into from the squares (#2431).
          <HomeStoryMap
            topicId={topic.topic_id}
            mapState={mapState}
            onMapState={(code) => (code ? mapDrill.open(code) : mapToCountry())}
            bar={mapState ? <MapDrillBar county stateCode={mapState} onCountry={mapToCountry} storyHref={mapOnly ? where(mapState) : null} linkWords={`See ${STATE_CODE_TO_NAME[mapState] ?? mapState}’s meetings`} /> : null}
            {...buildTopicMapProps({
              slug: topic.slug,
              subject,
              mapState,
              highlight: stateCode ?? null,
              scopeCity: stateCode && stateCode === mapState ? city ?? null : null,
              byState: stateCounts.data?.states ?? states.data?.states,
              quotes,
              cardSlot,
              kpiSlot,
              href: where,
              // #2717: the same county reading the story cards use; where none is served the counties stay grey by meetings.
              reads,
              rows: { city: stateCode && stateCode === mapState ? city ?? null : null },
            })}
          />
        )}
      </div>
        }
      />
    </div>
  )
}

