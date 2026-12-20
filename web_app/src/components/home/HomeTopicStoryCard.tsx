import { useMediaQuery } from '../../hooks/useMediaQuery'
import HomeStoryCardBody, { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import StepUpScopeLine from './StepUpScopeLine'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import BasisLine from '../stance/BasisLine'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../api/topics'
import { useQuestionReads } from '../../hooks/useQuestionReads'
import { withoutJevReadings } from './questionReads'
import { DEFAULT_SIDE } from './readingKey'
import { topicPositions } from '../../utils/topicPositions'
import { storyScopeLabel, type StoryScope } from '../../utils/dataStory'
import { prefetchStoryScope, useStoryScope } from '../../hooks/useStoryScope'
import { CAPTION_COPY, captionSubhead, heroCaption, heroTitleStyle, pickCaption, storyStartLabel } from '../../utils/storyCaption'
import '../../styles/story-actions.css'
import type { TopicStoryDef } from '../../utils/topicStories'
import MapDrillBar from '../stance/MapDrillBar'
import { useMapDrill } from '../../hooks/useMapDrill'
import type { StateQuote } from './StoryStatesMap'
import HomeStoryMap from './HomeStoryMap'
import { buildTopicMapProps } from './topicMapProps'
import { useInsightYears } from '../chart/useInsightYears'
import { useInsightHeatConcern } from '../chart/useInsightHeatConcern'
import HomeStoryTitle, { type TopicControl, HomeStorySubhead } from './HomeStoryTitle'
import { storyStartHref } from '../../utils/storyNav'
import { track } from '../../lib/analytics'
import { storyHref } from '../../utils/storyPath'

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
  const [kpiSlot, setKpiSlot] = useState<HTMLDivElement | null>(null)
  // The map drills on its own (#2304): `map_state` is the state the map shows; the story keeps its scope, and that state's
  // story is a separate link (MapDrillBar). A click on a county shows what was said there; it never opens the story.
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? scope.stateCode
  // #2960: the counts that colour the map come alone (no passages, about 0.1 s) and the map draws from them; the hover
  // quotes follow in their own request (1 to 10 s) and never hold the map back.
  // #3479: like HomeDataStories (#3408), per-state quotes feed only the national map's hover cards (a drilled map quotes
  // its counties, #2606), so skip downloading them while drilled into a state.
  const stateCounts = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 0],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 0 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const states = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 3],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 3 }),
    enabled: !mapState,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #3077: the map reads the checked Claude meeting reads (useQuestionReads, below), never Jev's (#3044); the caption keeps
  // its own default facts.
  const [sp, setSp] = useSearchParams()
  const facts = useQuery({
    queryKey: ['caption-facts', def.slug, scope.stateCode ?? '', scope.city ?? ''],
    queryFn: () => fetchTopicCaptionFacts(def.slug, scope.stateCode, scope.city, { side: DEFAULT_SIDE }),
    // #3077: no Jev reading reaches the caption (#3044); it says what our own records show.
    select: withoutJevReadings,
    staleTime: 5 * 60_000,
    retry: 1,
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
        // #3077: no "where the public stood" line: that was Jev's reading of the meeting (#3044).
        url: m.video_url ?? null,
        videoId: m.youtube_id ?? m.video_id ?? null,
        audioUrl: m.audio_url ?? null,
        // Where the topic first comes up in the recording (#2727): the card plays from there; null without timed captions.
        startSeconds: m.start_seconds ?? null,
        // Named only where the speaker introduced themselves on the record (#1231); keep role when known without a name (#3064).
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_role ?? null,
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
  }, [states.data, scope.city, scope.stateCode])
  const caption = pickCaption(def.slug, facts.data, scope)
  // #2604: the title shows at once with neutral words; the data words swap in when the facts arrive.
  const shown = heroCaption(facts.isPending, caption, scope)
  // Start opens the story past its cover (#1222).
  const href = storyStartHref(def.slug, query)
  const qc = useQueryClient()
  const positions = topicPositions(def.slug)
  // #2719: a drilled state is the page's place, so `scope` follows it; the way out of a drill is always the drill's own end,
  // which brings back the place the page had before.
  const mapOnly = mapDrill.state != null
  const reads = useQuestionReads({ topic: def.slug, subject: topicNoun.toLowerCase(), mapState: mapState ?? null, sp, setSp })
  const mapToCountry = () => (scope.stateCode && !mapOnly ? onPlaceApply?.(null, null) : mapDrill.open(null))

  return (
    <div className="home-story-card" data-scope-level={scope.city ? 'city' : scope.stateCode ? 'state' : 'national'}>
      {/* Keyed text only: the map keeps its boxes and recolours in place when the topic changes (#1416). */}
      <HomeStoryCardBody
        textKey={def.slug}
        head={<>
        <StepUpScopeLine resolved={placeScope.resolved} />
        <HomeStoryTitle
          id="home-story-dc"
          className="font-display home-story-headline"
          ariaBusy={facts.isPending || undefined}
          style={heroTitleStyle(facts.isPending)}
          caption={shown}
          topic={topicNoun}
          scope={scope}
          onPlaceApply={onPlaceApply}
          topicControl={topicControl}
        />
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
            (caption.kind === 'wider_position' ? captionSubhead(caption, def.slug, scope) : def.lede)
          }
        />
        <BasisLine pending={facts.isPending} text={caption.basis ?? 'Counted from local meeting recordings and transcripts that mention the topic.'} className="home-story-basis" hideLead={!scope.stateCode} foldLead={!phone} />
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
        {!phone && <HomeStoryKpiSlot slotRef={setKpiSlot} />}
        {!phone && whatNext}
        <HomeStoryDrill slotRef={setCardSlot} />
        </>}
        map={
      <div className="home-story-map">
        {stateCounts.isError && (Boolean(mapState) || states.isError) ? (
          <p className="text-sm text-stone-500">The map could not be loaded right now.</p>
        ) : (
          // The country is the square map; a state is the shape map, flown into from the squares (#2431).
          <HomeStoryMap
            topicId={def.topicId}
            mapState={mapState ?? null}
            onMapState={(code) => (code ? mapDrill.open(code) : mapToCountry())}
            bar={mapState ? <MapDrillBar county stateCode={mapState} onCountry={mapToCountry} storyHref={mapOnly ? storyHref(def.slug, mapState, 'screen=overview') : null} /> : null}
            {...buildTopicMapProps({
              slug: def.slug,
              subject: topicNoun.toLowerCase(),
              mapState: mapState ?? null,
              highlight: scope.stateCode ?? null,
              scopeCity: scope.stateCode && scope.stateCode === mapState ? scope.city ?? null : null,
              byState: stateCounts.data?.states ?? states.data?.states,
              quotes,
              cardSlot,
              kpiSlot,
              href: (code) => storyHref(def.slug, code, 'screen=overview'),
              reads,
              positions,
              insightExtras: { years: natYears, ...natHeatConcern },
              // The count for the scope in effect, the one the card's paragraph prints (#1760).
              officialsTotal: facts.data?.disagreement_meetings ?? null,
              onDrillStart: (code) => prefetchStoryScope(qc, def.slug, code, null, def.topicId),
            })}
          />
        )}
      </div>
        }
      />
    </div>
  )
}

/**
 * #3107: where the map's meeting counts go on a wide screen: the top of the left panel, above "What happens next" (national)
 * or the drilled numbers card. A phone has none, and the map keeps the counts as its own (hidden) title.
 */
export function HomeStoryKpiSlot({ slotRef }: { slotRef: (el: HTMLDivElement | null) => void }) {
  return <div className="map-kpi-slot" ref={slotRef} />
}

/**
 * The drill-down line under the hero's buttons (#1176): says how to go deeper, so the reader knows the map is the way in.
 * The scope in effect is named by the title's place control (#1206; CLAUDE.md, scope label rule), so this line no longer
 * repeats it. It is also the slot the map's desktop hover card fills (#1277): the card replaces the line while a state is
 * hovered, and the slot keeps its height so the page doesn't jump.
 */
export function HomeStoryDrill({ slotRef, hint }: { slotRef?: (el: HTMLDivElement | null) => void; hint?: string }) {
  const [el, setEl] = useState<HTMLDivElement | null>(null)
  useCardRoom(el)
  const ref = useCallback(
    (node: HTMLDivElement | null) => {
      setEl(node)
      slotRef?.(node)
    },
    [slotRef],
  )
  return (
    <div className="map-card-slot" ref={ref}>
      {hint && <p className="home-story-drill map-card-slot-hint">{hint}</p>}
    </div>
  )
}

/** The least room the hover card keeps (px): its video and details, even on a very short screen (the page scrolls then). */
export const CARD_ROOM_MIN = 140
/** The gap kept under the card (px): its top margin in the slot and a little air above the screen's edge. */
const CARD_ROOM_GAP = 16

/** #3179: the room under the slot to the bottom of the screen, never below `CARD_ROOM_MIN`. */
export function cardRoom(viewportHeight: number, slotBottom: number): number {
  return Math.max(CARD_ROOM_MIN, Math.round(viewportHeight - slotBottom - CARD_ROOM_GAP))
}

/**
 * #3179 (owner: "not cut off the bottom content"): the hover card hangs under the slot, over the page; it may be no taller
 * than the room left on the screen, so its foot is never cut off. Kept in `--map-card-room` on the slot (QuoteCard.css),
 * measured again when the window is resized or scrolled and when the column above the slot changes height.
 */
function useCardRoom(slot: HTMLElement | null) {
  useEffect(() => {
    if (!slot || typeof window === 'undefined') return
    let frame = 0
    const measure = () => {
      frame = 0
      slot.style.setProperty('--map-card-room', `${cardRoom(window.innerHeight, slot.getBoundingClientRect().bottom)}px`)
    }
    const soon = () => {
      if (!frame) frame = window.requestAnimationFrame(measure)
    }
    measure()
    window.addEventListener('resize', soon)
    window.addEventListener('scroll', soon, { passive: true })
    // The column and each block in it: a stretched column keeps its height while a block above the slot grows.
    const column = slot.parentElement
    const ro = typeof ResizeObserver !== 'undefined' && column ? new ResizeObserver(soon) : null
    const watch = () => {
      if (ro && column) for (const node of [column, ...Array.from(column.children)]) if (node !== slot) ro.observe(node)
    }
    watch()
    // A block added to the column later (a portal's content, the sides row) is watched too.
    const mo =
      typeof MutationObserver !== 'undefined' && column
        ? new MutationObserver(() => {
            watch()
            soon()
          })
        : null
    if (mo && column) mo.observe(column, { childList: true })
    return () => {
      window.removeEventListener('resize', soon)
      window.removeEventListener('scroll', soon)
      ro?.disconnect()
      mo?.disconnect()
      if (frame) window.cancelAnimationFrame(frame)
    }
  }, [slot])
}
