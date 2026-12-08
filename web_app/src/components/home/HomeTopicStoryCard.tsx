import { useMediaQuery } from '../../hooks/useMediaQuery'
import HomeStoryCardBody, { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import StepUpScopeLine from './StepUpScopeLine'
import { useMemo, useState, type ReactNode } from 'react'
import BasisLine from '../stance/BasisLine'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../api/topics'
import { useTopicReading } from '../../hooks/useTopicReading'
import { DEFAULT_SIDE } from './readingKey'
import { quoteStanceNote, topicPositions } from '../../utils/topicPositions'
import { storyScopeLabel, type StoryScope } from '../../utils/dataStory'
import { prefetchStoryScope, useStoryScope } from '../../hooks/useStoryScope'
import { CAPTION_COPY, captionSubhead, captionText, isLongTitle, pickCaption, storyStartLabel, strongVerbNote } from '../../utils/storyCaption'
import '../../styles/story-actions.css'
import type { TopicStoryDef } from '../../utils/topicStories'
import MapDrillBar from '../stance/MapDrillBar'
import { useMapDrill } from '../../hooks/useMapDrill'
import type { StateQuote } from './StoryStatesMap'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import HomeStoryMap from './HomeStoryMap'
import { HomeKpiRows } from './HomeOutcomesScroller'
import { stanceFromPublicLean } from '../../utils/mapQuote'
import { useInsightYears } from '../chart/useInsightYears'
import { useInsightHeatConcern } from '../chart/useInsightHeatConcern'
import HomeStoryTitle, { type TopicControl, HomeStorySubhead } from './HomeStoryTitle'
import { storyStartHref } from '../../utils/storyNav'
import { track } from '../../lib/analytics'

/** A state's map passages, newest first, at most this many. */
const QUOTES_PER_STATE = 12

interface Props {
  def: TopicStoryDef
  /** The place asked (the URL's); the card speaks for the level `useStoryScope` resolves (#1285). */
  scope: StoryScope
  /** "?state=AL&city=…" (or empty): carried by every link. */
  query: string
  /** A place picked in the title's place control (#1206); see `HomeDataStories`. */
  onPlaceApply?: (stateCode: string | null, city: string | null) => void
  /** The topic word as a dropdown of every live story (#1350). */
  topicControl?: TopicControl
  /** The what-happens-next facts for the text column on a wide screen, under Start; the page shows them once (#2518). */
  whatNext?: ReactNode
}

/**
 * The home card for one topic story (#1013, #1133): its caption for the page's scope (#1125), its lede, Start the story,
 * and the map of meetings per state with each state's newest verbatim passage. Every figure is a real count.
 */
export default function HomeTopicStoryCard({ def, scope: asked, query, onPlaceApply, topicControl, whatNext }: Props) {
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  const topicNoun = CAPTION_COPY[def.slug]?.topic ?? def.subject.toLowerCase()
  // The place the story speaks for (#1285): too few meetings for the city (or state) steps up a level, and says why.
  const placeScope = useStoryScope(def.slug, topicNoun, asked.stateCode, asked.city)
  const scope: StoryScope = placeScope.effective
  const label = storyScopeLabel(scope)
  const natYears = useInsightYears(def.slug, scope.stateCode ?? undefined)
  const natHeatConcern = useInsightHeatConcern(def.slug, scope.stateCode ?? undefined)
  // The map's hover card goes in the text column, under Start (#1277), never over the map.
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const states = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 3],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // The same readings and Compare menu as the story page (#2038, #2042, #2077): the map, its key and the headline's counts
  // read one side and proposition, carried in the address.
  const [sp, setSp] = useSearchParams()
  const reading = useTopicReading({ topicId: def.topicId, sp, setSp })
  const facts = useQuery({
    queryKey: ['caption-facts', def.slug, scope.stateCode ?? '', scope.city ?? '', ...(reading.side !== DEFAULT_SIDE || reading.propositionParam ? [reading.side, reading.propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts(def.slug, scope.stateCode, scope.city, { side: reading.side, ...(reading.propositionParam ? { proposition: reading.propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const stance = reading.stance
  const stanceQ = reading.stanceQ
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
        // Where the public stood at the quoted meeting (#1230): the API picks a meeting where it took a side first.
        stanceNote: quoteStanceNote(def.slug, CAPTION_COPY[def.slug]?.topic ?? def.subject.toLowerCase(), m.public_stance),
        url: m.video_url ?? null,
        videoId: m.video_id ?? null,
        // Named only where the speaker introduced themselves on the record (#1231).
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_display_name ? (m.speaker_role ?? null) : null,
      }
      const list = out.get(m.state_code)
      if (!list) out.set(m.state_code, [q])
      else if (list.length < QUOTES_PER_STATE) list.push(q)
    }
    // At city level (#1285) the state shows only that city's passages: label and quotes move together.
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [states.data, def.slug, def.subject, scope.city, scope.stateCode])
  const caption = pickCaption(def.slug, facts.data, scope)
  const title = captionText(caption, topicNoun)
  // Start opens the story past its cover (#1222).
  const href = storyStartHref(def.slug, query)
  const qc = useQueryClient()
  const positions = topicPositions(def.slug)
  // The map drills on its own (#2304): `map_state` is the state the map shows; the story keeps its scope, and that state's
  // story is a separate link (MapDrillBar). A click on a county shows what was said there; it never opens the story.
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? scope.stateCode
  const mapOnly = mapDrill.state != null && mapDrill.state !== scope.stateCode
  const mapToCountry = () => (scope.stateCode && !mapOnly ? onPlaceApply?.(null, null) : mapDrill.open(null))

  return (
    <div className="home-story-card" data-scope-level={scope.city ? 'city' : scope.stateCode ? 'state' : 'national'}>
      {/* Keyed text only: the map keeps its boxes and recolours in place when the topic changes (#1416). */}
      <HomeStoryCardBody
        textKey={def.slug}
        head={<>
        <StepUpScopeLine resolved={placeScope.resolved} />
        <h1
          id="home-story-dc"
          className={`font-display home-story-headline${isLongTitle(title) ? ' is-long' : ''}`}
          aria-busy={facts.isPending || undefined}
          style={facts.isPending ? { visibility: 'hidden' } : undefined}
        >
          <HomeStoryTitle caption={caption} topic={topicNoun} scope={scope} onPlaceApply={onPlaceApply} topicControl={topicControl} />
        </h1>
        </>}
        rest={<>
        {/* A broader scope's title (#1222): the line under it names the place in scope (as its control); else the lede. */}
        <HomeStorySubhead
          caption={caption}
          topic={topicNoun}
          scope={scope}
          onPlaceApply={onPlaceApply}
          subhead={
            placeScope.resolved.heroLine ??
            placeScope.resolved.reason ??
            (caption.kind === 'wider_position' || caption.kind === 'wider_sentiment' ? captionSubhead(caption, def.slug, scope) : def.lede)
          }
        />
        <BasisLine text={caption.basis ?? 'Counted from local meeting recordings and transcripts that mention the topic.'} className="home-story-basis" hideLead={!scope.stateCode} />
        <div className="home-story-actions">
          <Link
            to={href}
            onClick={() => track('select_content', { content_type: 'story_start', item_id: def.slug })}
            className="home-story-start"
          >
            {storyStartLabel(def.slug, label, def.subject)}{'\u00a0'}<span aria-hidden="true">→</span>
          </Link>
        </div>
        {/* #2631: the numbers card first, then the hover card (the slot) below it. */}
        {!phone && !mapState && whatNext}
        <HomeStoryDrill slotRef={setCardSlot} />
        </>}
        map={
      <div className="home-story-map">
        {states.isError ? (
          <p className="text-sm text-stone-500">The map could not be loaded right now.</p>
        ) : (
          // The country is the square map; a state is the shape map, flown into from the squares (#2431).
          <HomeStoryMap
            topicId={def.topicId}
            mapState={mapState ?? null}
            onMapState={(code) => (code ? mapDrill.open(code) : mapToCountry())}
            bar={mapState ? <MapDrillBar stateCode={mapState} onCountry={mapToCountry} storyHref={mapOnly ? `/stories/${encodeURIComponent(def.slug)}?state=${encodeURIComponent(mapState)}&screen=overview` : null} /> : null}
            squares={{
              siteLayer: def.slug === 'data-centers',
              cameraLayer: def.slug === 'license-plate-readers',
              revealFullGrid: true,
              phoneStateRow: true,
              onDrillStart: (code) => prefetchStoryScope(qc, def.slug, code, null, def.topicId),
              strongVerbNote: strongVerbNote(def.slug),
              insightExtras: { years: natYears, ...natHeatConcern },
              byState: states.data?.states,
              quotes,
              highlight: scope.stateCode ?? null,
              href: (code) => `/stories/${encodeURIComponent(def.slug)}?state=${encodeURIComponent(code)}&screen=overview`,
              subject: topicNoun.toLowerCase(),
              stance: stance && stance.length > 0 ? stance : undefined,
              stanceLoading: stanceQ.isLoading,
              // The count for the scope in effect, the one the card's paragraph prints (#1760).
              officialsTotal: facts.data?.disagreement_meetings ?? null,
              stanceUnit: 'meetings',
              positions,
              positionReading: reading.positionReading,
              compareControl: reading.compareControl,
              readingNotes: reading.readingNotes,
              cardSlot,
            }}
            shape={{
              topicSlug: def.slug,
              // #2484: the what-happens-next rows in the drilled state's place card.
              kpis: mapState ? <HomeKpiRows topic={def.slug} subject={topicNoun.toLowerCase()} stateCode={mapState} city={null} label={STATE_CODE_TO_NAME[mapState] ?? mapState} dataCenterStory={false} /> : undefined,
              scopeCity: scope.stateCode && scope.stateCode === mapState ? scope.city ?? null : null,
              calloutInSlot: Boolean(mapState),
              siteLayer: def.slug === 'data-centers',
              cameraLayer: def.slug === 'license-plate-readers',
              byState: states.data?.states,
              quotes,
              stance: stance && stance.length > 0 ? stance : undefined,
              stanceLoading: stanceQ.isLoading,
              subject: topicNoun.toLowerCase(),
              positions,
              positionReading: reading.positionReading,
              side: reading.side,
              compare: reading.compare,
              neutral: reading.choice.neutral,
              officialsValidated: reading.officialsValidated,
              divergence: reading.divergence,
              proposition: reading.propositionParam,
              compareControl: reading.compareControl,
              readingNotes: reading.readingNotes,
              strongVerbNote: strongVerbNote(def.slug),
              highlight: scope.stateCode ?? null,
              cardSlot,
              href: (code) => `/stories/${encodeURIComponent(def.slug)}?state=${encodeURIComponent(code)}&screen=overview`,
            }}
          />
        )}
      </div>
        }
      />
    </div>
  )
}

/**
 * The drill-down line under the hero's buttons (#1176): says how to go deeper, so the reader knows the map is the way in.
 * The scope in effect is named by the title's place control (#1206; CLAUDE.md, scope label rule), so this line no longer
 * repeats it. It is also the slot the map's desktop hover card fills (#1277): the card replaces the line while a state is
 * hovered, and the slot keeps its height so the page doesn't jump.
 */
export function HomeStoryDrill({ slotRef, hint }: { slotRef?: (el: HTMLDivElement | null) => void; hint?: string }) {
  return (
    <div className="map-card-slot" ref={slotRef}>
      {hint && <p className="home-story-drill map-card-slot-hint">{hint}</p>}
    </div>
  )
}
