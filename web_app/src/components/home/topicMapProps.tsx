import { HEALTH_SLUG, JOBS_SLUG, SHELTERS_SLUG, TRAFFIC_SLUG, ENTERTAINMENT_SLUG, stationKindOf } from '../stance/mapLayer'
import type { ReactNode } from 'react'
import { HomeKpiRows } from './HomeOutcomesScroller'
import type { ShapeProps, SquaresProps } from './HomeStoryMap'
import type { TopicReading } from '../../hooks/useTopicReading'
import type { HomeReads } from '../../hooks/useQuestionReads'
import type { TopicPositions } from '../../utils/topicPositions'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { sidesFirstQuotes } from './questionReads'

/**
 * #2717 (owner, 8 Dec 2026: "the logic for all the topics to work similarly"): the props every home topic card hands its
 * map (`HomeStoryMap`), built in one place, so the data center card, the topic story cards and the candidate topic card
 * cannot drift apart. National squares drill into the state's counties, shaded by the topic's reading (grey by meetings
 * where the topic has none, per map-colour-rule.md), with the meeting KPIs (#2716), the county hover card, the numbers card
 * rows in the slot, and the locations layer where the topic has one. A card that has no reading yet (a candidate topic)
 * passes none, and the counties stay grey by meetings: nothing is invented.
 */
export interface TopicMapInput {
  slug: string
  /** The topic as a short lowercase phrase ("jobs and workforce"). */
  subject: string
  /** The state the map is drilled into (the URL's `map_state`, else the page's own state), or null for the country. */
  mapState: string | null
  /** The state of the page's scope, marked on the national map. */
  highlight: string | null
  /** The page's city, only when it lies in the drilled state (its county is outlined). */
  scopeCity: string | null
  byState: SquaresProps['byState']
  quotes: SquaresProps['quotes']
  cardSlot: HTMLElement | null
  /** #3107: the top of the left panel, where the map's meeting counts show on a wide screen; null: above the map. */
  kpiSlot?: HTMLElement | null
  href: (code: string) => string
  strongVerbNote: string | null
  /** #3077: the checked Claude meeting reads (Question menu, colours, headline). When given they replace `reading`: the home
   *  map never shows Jev's public readings (#3044). */
  reads?: HomeReads
  /** The topic's reading (side, compare, stance); absent: grey by meetings. */
  reading?: Pick<TopicReading, 'positionReading' | 'side' | 'compare' | 'choice' | 'officialsValidated' | 'divergence' | 'propositionParam' | 'compareControl' | 'readingNotes' | 'stance' | 'stanceQ' | 'survey' | 'surveyPending'>
  positions?: TopicPositions
  /** The title's extra findings and the paragraph's own count (data center and story cards). */
  insightExtras?: SquaresProps['insightExtras']
  officialsTotal?: number | null
  /** A state is pointed at: warm what the story's scope needs. */
  onDrillStart?: (code: string) => void
  /** The numbers card rows for the drilled state's place card; the builder renders them for `mapState`. */
  rows?: { city?: string | null; dataCenterStory?: boolean }
}

export function buildTopicMapProps(i: TopicMapInput): { squares: SquaresProps; shape: ShapeProps } {
  const reads = i.reads
  const r = reads ? undefined : i.reading
  // #3077: with the reads, [] (nothing coloured) is kept, so the map shades by meetings instead of waiting for a reading.
  const stance = reads ? reads.stance : r?.stance && r.stance.length > 0 ? r.stance : undefined
  const stanceLoading = reads ? reads.loading : r?.stanceQ.isLoading ?? false
  const positionReading = reads ? reads.positionReading : r?.positionReading
  // #3408: the drilled map colours the drilled state from its own read and never waits for the national read.
  const shapeStance = reads ? reads.shapeStance : stance
  const shapeStanceLoading = reads ? reads.shapeLoading : stanceLoading
  const siteLayer = i.slug === 'data-centers'
  const cameraLayer = i.slug === 'license-plate-readers'
  const healthLayer = i.slug === HEALTH_SLUG
  const crashLayer = i.slug === TRAFFIC_SLUG
  const venueLayer = i.slug === ENTERTAINMENT_SLUG
  const stationKind = stationKindOf(i.slug)
  const shelterLayer = i.slug === SHELTERS_SLUG
  const jobLayer = i.slug === JOBS_SLUG
  const kpis: ReactNode = i.mapState ? (
    <HomeKpiRows
      topic={i.slug}
      subject={i.subject}
      stateCode={i.mapState}
      city={i.rows?.city ?? null}
      label={STATE_CODE_TO_NAME[i.mapState] ?? i.mapState}
      layout="grid"
      dataCenterStory={Boolean(i.rows?.dataCenterStory)}
    />
  ) : undefined
  const squares: SquaresProps = {
    siteLayer,
    cameraLayer,
    healthLayer,
    crashLayer,
    venueLayer,
    stationKind,
    shelterLayer,
    jobLayer,
    revealFullGrid: true,
    phoneStateRow: true,
    onDrillStart: i.onDrillStart,
    strongVerbNote: i.strongVerbNote,
    insightExtras: i.insightExtras,
    byState: i.byState,
    // #3307: under the people-who-spoke filter the hover cards step through only that side's public quotes, from the reads.
    quotes: reads?.spokeQuotes ?? sidesFirstQuotes(reads?.sidesData, i.quotes),
    highlight: i.highlight,
    href: i.href,
    // The data center card has always spoken in the squares' own default subject ("a data center"); keep its wording.
    subject: siteLayer ? undefined : i.subject,
    stance,
    stanceLoading: stanceLoading || (r?.surveyPending ?? false),
    officialsTotal: reads ? null : i.officialsTotal ?? null,
    stanceUnit: 'meetings',
    positions: i.positions,
    positionReading,
    // #3112: while Survey is chosen, the survey map and its Compare menu take the map, reads mode included (#3158, #3195).
    compareControl: reads?.survey ? reads.surveyControl : r?.survey ? r.compareControl : reads ? reads.control : r?.compareControl,
    readsMode: Boolean(reads) && !reads?.survey && !r?.survey,
    survey: reads?.survey ?? r?.survey ?? null,
    // #3195: Official votes or Officials vs. public colour the states from the reads; Public comments keeps `stance`.
    layerPaint: reads?.paint ?? null,
    readingNotes: r?.readingNotes,
    cardSlot: i.cardSlot,
    kpiSlot: i.kpiSlot ?? null,
    // #3179: the left column's sides row, from the same reads the map colours with.
    sides: reads?.sides ?? null,
  }
  const shape: ShapeProps = {
    topicSlug: i.slug,
    kpis,
    scopeCity: i.scopeCity,
    calloutInSlot: Boolean(i.mapState),
    siteLayer,
    cameraLayer,
    healthLayer,
    crashLayer,
    venueLayer,
    stationKind,
    shelterLayer,
    jobLayer,
    byState: i.byState,
    quotes: reads?.spokeQuotes ?? sidesFirstQuotes(reads?.sidesData, i.quotes),
    stance: shapeStance,
    stanceLoading: shapeStanceLoading || (r?.surveyPending ?? false),
    subject: i.subject,
    positions: i.positions,
    positionReading,
    side: r?.side ?? 'public',
    compare: reads ? 'public' : r?.compare ?? 'all',
    neutral: r?.choice.neutral ?? 'exclude',
    officialsValidated: r?.officialsValidated ?? false,
    divergence: r?.divergence,
    proposition: r?.propositionParam,
    compareControl: reads?.survey ? reads.surveyControl : r?.survey ? r.compareControl : reads ? reads.shape.menu : r?.compareControl,
    survey: reads?.survey ?? r?.survey ?? null,
    readingNotes: r?.readingNotes,
    reads: reads?.shape,
    strongVerbNote: i.strongVerbNote,
    highlight: i.highlight,
    cardSlot: i.cardSlot,
    kpiSlot: i.kpiSlot ?? null,
    href: i.href,
  }
  return { squares, shape }
}
