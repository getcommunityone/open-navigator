import { usePublishHoverPlace } from './homePlaceHover'
import { sumStances } from '../../utils/boxSplit'
import { memo, startTransition, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
// The state's story plays its drill-down transition on arrival, from the national layout (#1195).
import { DRILL_FROM_NATIONAL } from '../stance/drillState'
import { drillThen, isDrilling } from '../../utils/heroZoom'
import { preloadStoryRoutes } from '../../utils/storyRoutePreload'
import { useFlightProgressiveCount } from '../stance/useProgressiveCount'
import { useMapCardSlot } from '../stance/MapCardSlot'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import MapSkeleton, { NATIONAL_MAP_ASPECT } from '../stance/MapSkeleton'
import { COUNTIES_ALBERS_TOPO, NATIONAL_BBOX, STATES_ALBERS_TOPO, albersPoint, dotsFor, fetchTopo, meetingColor, toFeats, type Feat } from '../../lib/dotMatrix'
import { excerptAroundMark } from '../../lib/highlight'
import QuoteCard, { type RelatedBillView } from '../stance/QuoteCard'
import { MAP_CARD_EXCERPT_CHARS, resolveVideoId, safeArchiveMediaUrl, startFromUrl } from '../stance/quoteCardUtils'
import {
  BOX_COLORS,
  DISAGREEMENT_LABEL,
  DISAGREEMENT_STROKE,
  PUBLIC_AGAINST_COLOR,
  PUBLIC_AGAINST_LABEL,
  STANCE_LABEL,
  hasDisagreement,
  leanFill,
  leanLine,
  type LeanCounts,
  MEETING_GREYS,
  OFFICIAL_ACTION_NOTE_LABEL,
  OFFICIAL_COLORS,
  byStateHasOfficialActionFields,
  hasOfficialAction,
  officialBands,
  resolveStateOfficialAction,
  type OfficialSide,
} from './storyColors'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { HOUSE_THEME, SERIES_COLOR } from '../../utils/houseTheme'
import { dataCenterSitePointsQuery, type SitePointsData } from '../stance/sitePointsQuery'
import { fetchShelterPoints } from '../../api/shelters'
import { fetchJobResourcePoints } from '../../api/jobResources'
import { CLUSTER_KEY, JOB_CLUSTER_KEY, JOB_STATE_BUBBLE_KEY, SHELTER_CLUSTER_KEY, SHELTER_STATE_BUBBLE_KEY, STATE_BUBBLE_KEY, drawableSites, featCentre, siteCredit, siteKey, spreadBubbles, stateSiteBubbles, toJobSite, toShelterSite } from '../stance/siteMarkers'
import SiteCreditLine from '../stance/SiteCreditLine'
import { SHELTER_PRIVACY_NOTE, layerNote, locationTopicSlug, ownLayer, parseLayer, resolveLayer, type LayerChoice, type PickableLayer } from '../stance/mapLayer'
import type { TopicSurveyMap } from '../../api/topics'
import SurveyMap from '../stance/SurveyMap'
import LayerSwitch from '../stance/LayerSwitch'
import SiteMarks, { StateSiteBubbles } from '../stance/SiteMarks'
import { PointCredit, PointLine, PointMarks, PointStatus, PointStreet } from '../stance/PointLayer'
import type { StationKind } from '../../api/publicSafetyStations'
import { POINT_LAYERS, pointLayerOf, pointMarks, pointStateBubbles, pointStateKey, streetFocus, usePointGroups, usePointStates, type StreetFocus } from '../stance/pointLayers'
import SiteCard, { useSiteCard, useTopicPlaceSites } from '../stance/SiteCard'
import { isTouchOnly, prefersStillMedia } from '../../utils/touchOnly'
import { useFingerPress } from '../../hooks/useFingerPress'
import { isCurrentPage } from '../../utils/currentPage'
import { pointerLeaveKeepsPlace, useMapKeyboard, westToEast } from '../../hooks/useMapKeyboard'
import { STANCE_ORDER, bandSides, speakersOf, stanceCount, type Stance, type StanceCounts } from '../../utils/boxSplit'
import { preferSpoken, quoteForTile, quoteRun, sameQuoteRun } from './quoteForTile'
import { meetingPopupLinks } from './meetingPopupLinks'
import { youtubeThumbnail } from '../../lib/youtubeThumbnail'
import MapQuoteControls, { quoteCardSide, pointInWrap, useCardSound, useRestedPlace, type Point } from './MapQuoteControls'
import { layoutHoverBadge } from '../../utils/mapHoverBadge'
import { missingLegend, SPLIT_NOTE, type TopicPositions } from '../../utils/topicPositions'
import { mapMeetingTotals, pickInsight, type InsightInput } from '../../utils/chartInsight'
import { officialsMeetingsFor } from './officialsCount'
import type { LayerPaint } from './compareLayers'
import ChartFrame, { Swatch, type LegendItem } from '../chart/ChartFrame'
import { splitCountyKey, withNoSideMeetings } from '../stance/countyMapKey'
import { MEETINGS_NONE, areaShare, type AreaShare, meetingsNoSideKey, noSideCountyFill, shareFill, shareKey, shareLine, shareScale, sharesServed } from './shapeMeasure'
import { readsDrawnKey, type SidesKpi } from './questionReads'
import { cardCountsLine, stateCountsLine } from './stateCountsLine'
import { coverageCase, coverageCaseLine } from '../../utils/coverageCase'
import { useStateCoverage } from '../../hooks/useStateCoverage'
import { restrictsTopic } from '../../utils/propositionColor'
import MapMeetingKpis, { MapKpisInColumn, nationalKpis } from './MapMeetingKpis'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { DIVERGENCE_COLORS, NOT_CHECKED, readingColor, topicReadingKey, type SideWords } from './readingKey'
import NotCheckedPattern from './NotCheckedPattern'
import { stateHasRecord } from '../stance/positionPlaces'
import TerritoryPills, { MAP_PILL_CODES, pillAction, type TerritoryPill } from './TerritoryPills'
import { TERRITORY_NAMES } from '../../lib/usStates'

export interface StateMarker {
  state_code: string
  state?: string | null
  meetings: number
  /** #3202: the state's recorded meetings, all years (the share's denominator); null or absent when not served. */
  recorded_meetings?: number | null
  /** #1603: filtered per-state official-action counts from meeting-mentions `by_state` (same site/strength filter as `meetings`). */
  official_action_for_meetings?: number | null
  official_action_against_meetings?: number | null
}

/** One state's real speaker counts (positions `by_state`, #1087), plus Jev's public-against / disagreement meeting
 *  counts (#1117; 0 or missing when none). */
export interface StateStance extends StanceCounts, LeanCounts {
  state_code: string
  /** Meetings for the state in the speaker mart (0 for a state that is here only for its AI reading). */
  meetings?: number
  /** Topic stories (#1200): meetings the AI read where the public didn't speak on the topic (missing, never split). */
  silent_meetings?: number
  /** v4 readings (#2016): the state's whole fill (teal or red only where publishable, else plum), its hover sentence, and
   *  whether its side is "not checked yet". Absent on a v1 topic and on speaker maps. */
  readingFill?: Stance | null
  /** #2070: the side rests on 2–4 meetings with a position, so it is drawn light. */
  readingThin?: boolean
  /** #2134: a publishable state with enough meetings splits its squares by these counts (for / against / split), not one colour. */
  readingSquares?: StanceCounts | null
  readingNote?: string | null
  readingNotChecked?: boolean
  /** Divergence (#2038): the state's public and voting officials took opposite sides (its note is in `readingNote`). */
  readingDivergent?: boolean
}

/** One real meeting passage for a state's card: verbatim, with where and when it was said. */
export interface StateQuote {
  place: string
  /** A speaker's recorded side, when the quote is a speaker's own words (#995); absent for a meeting passage. */
  side?: 'for' | 'against' | 'question' | null
  /** Optional map-band stance for meeting passages (e.g. topic stories' public_stance, #1357) without setting a speaker side badge. */
  band?: Stance | null
  /** The speaker's name as served ("Rob D."), when one was heard. */
  speakerName?: string | null
  /** The speaker's role on record ("Resident"), when given. */
  role?: string | null
  /** The item the comment is on (decision headline), when given. */
  item?: string | null
  /** Verbatim transcript excerpt; matched words in <mark>. */
  text: string
  date: string | null
  /** The meeting's title, for a meeting passage. */
  meeting: string | null
  /** Where the public stood at this meeting, as a short line (#1230); none → no line. */
  stanceNote?: string | null
  /** The recording at the passage's moment, or the recording. */
  url: string | null
  /** The recording's YouTube id, when known (else derived from `url`). */
  videoId?: string | null
  /** Direct playable https://archive.org/ media URL fallback when there is no YouTube recording (#3064). */
  audioUrl?: string | null
  /** A still of a recording that isn't on YouTube (#3500); null: no image box. */
  thumbnailUrl?: string | null
  /** Seconds into the recording where the passage starts. */
  startSeconds?: number | null
  /** The meeting's AI summary from the record (#1124), for a meeting passage. */
  summary?: string | null
  /** The meeting page in the app with the scope in its query (#1124); none → no link. */
  analysisUrl?: string | null
  /** State bills matched to the meeting (#1136); shown on the card only when present. */
  relatedBills?: RelatedBillView[] | null
}

interface Props {
  /** Called as a state drill starts (#2125), so the host can warm the story's data while the map zooms. */
  onDrillStart?: (stateCode: string) => void
  /** Real meetings per state (meeting-mentions `counts.by_state`); null while loading. */
  byState: StateMarker[] | null | undefined
  /** The scope's full meeting count (e.g. caption facts `meetings`), which includes meetings not yet placed in a state (#4780). */
  totalMeetings?: number | null
  /** Each state's real passages, by state code (speakers' own words first, then meeting passages). Its boxes cycle through
   *  them; a state without one has no card. */
  quotes?: Map<string, StateQuote[]>
  /** Real speaker counts per state, national (#1087). Absent (the rentals story): boxes show meetings only. */
  stance?: StateStance[] | null
  /** The count of meetings where officials were for it and most public speakers against for the page's scope (the nation, or the state the map
   *  is drawn for), from the caption facts the page's own paragraph prints (#1760). The title states this one, so the page
   *  says one number. `null` while those facts load: nothing is stated. Left out: the page has no such facts, and the title
   *  uses the map's own rows. */
  officialsTotal?: number | null
  /** The data-centers maps (#2233): a "Show: Comments · Data center locations" switch and every mapped site. */
  siteLayer?: boolean
  /** #2675: the homelessness story's locations layer, mapped shelters (never a domestic violence shelter). */
  shelterLayer?: boolean
  /** #2709: the Jobs and workforce story's locations layer, placed American Job Centers. */
  jobLayer?: boolean
  /**
   * The map drills in place (#2304): a click on a state zooms in and calls this (the page shows that state's counties on
   * the same page) instead of opening the state's story. The story stays a separate link.
   */
  onMapState?: (stateCode: string) => void
  /** #2431: a click hands the state to `onMapState` at once; the caller's map does the move (no scaled-up squares). */
  plainDrill?: boolean
  /** #2431: a state is pointed at (hover or keyboard): warm what its drilled map needs. */
  onStateHover?: (stateCode: string) => void
  /** #2712 (owner): the home page hides the count title on a phone; its count is in the page's context sentence. */
  phoneTitleHidden?: boolean
  /** #1137: a row of pills under the national map for DC and the territories (PR, GU, VI, AS, MP). On by default. */
  territories?: boolean
  /** A license plate reader topic (#2229): the switch offers Camera locations, drawn as clustered pins. */
  cameraLayer?: boolean
  /** #2960: the Access to health care story's locations layer, clustered HRSA health centers. */
  healthLayer?: boolean
  /** #4022: the Traffic safety story's locations layer, clustered deadly road crashes. */
  crashLayer?: boolean
  /** #3978: the Entertainment story's locations layer, clustered music venues and parks. */
  venueLayer?: boolean
  /** #4220: the Fire and EMS or Police staffing story: the switch offers Stations of this kind, drawn as clustered pins. */
  stationKind?: StationKind | null
  /** True while the request for `stance` is on its way (#1801). The map then keeps its loading box: `stance` left out
   *  means "this story has no such counts", and a map drawn on that reading would change color when they arrive. */
  stanceLoading?: boolean
  /** #1458: the home map stays mounted while a state is drilled, hidden, so Back does not remount 2,240 boxes. */
  parked?: boolean
  /** The state the page is scoped to: its boxes at full strength, the rest muted. */
  highlight?: string | null
  /** Where a state's boxes go: the story for that state. */
  href: (stateCode: string) => string
  /** What came up, for the captions ("a data center", "short-term rentals"); the data center story by default (#1013). */
  subject?: string
  /** What `stance` counts (#1127): speakers on record (data centers, the default) or meetings as the AI read them
   *  (`topic_meeting_lean`, the other topic stories). Only the words change; the colours and bands are the same. */
  stanceUnit?: StanceUnit
  /** The topic's own position words (#1200, utils/topicPositions) for an AI-read meeting split: legend, hover line and
   *  table headers say "Want limits on short-term rentals" instead of "Public mostly opposed". */
  positions?: TopicPositions
  /** The topic's map reads the v4 position readings (#2016): the key is the shared `topicReadingKey` (the same entries and
   *  words as the state and county maps), and `notChecked` adds its "not checked yet" entry. Absent: the v1 or speaker map. */
  positionReading?: { notChecked: boolean; divergence?: 'exclude' | 'include' | null; neutral?: 'exclude' | 'include'; question?: string | null; proposition?: string | null; colourWords?: ColourWords | null; sideWords?: SideWords | null } | null
  /** The Compare menu (#2038), drawn in the frame's top-right control slot. */
  compareControl?: ReactNode
  /** #3112: the survey the map draws while Compare is on Survey; it replaces the meeting map. */
  survey?: TopicSurveyMap | null
  /** #3077: the colours come from the checked Claude meeting reads: a state with no side shades by its meetings (the
   *  no-side ramp), and the key names only the colours drawn. */
  readsMode?: boolean
  /** #3195: a Compare layer other than Public comments (Official votes, Officials vs. public): each state's colour and the key
   *  come from it, never a side. */
  layerPaint?: LayerPaint | null
  /** What the map is filtered to and why (#2038), shown in "How to read this map". */
  readingNotes?: ReactNode
  /** Where the desktop hover card goes (#1277): an element outside the map (the home page's text column, under Start).
   *  None → under the legend. The card never covers the map. */
  cardSlot?: HTMLElement | null
  /** #3107: the home page's left panel top: the count title shows there on a wide screen, and the map keeps it for screen readers. */
  kpiSlot?: HTMLElement | null
  /** #3179: the sides row under the counts in `kpiSlot`: the national totals, or the hovered state's (null: none drawn). */
  sides?: ((code: string | null, name: string | null) => SidesKpi | null) | null
  /**
   * Zoom to one state (#1285): the place the story speaks for is a state or a city in it. Only that state is drawn, on a
   * finer grid; `pin` marks the asked city at its real coordinates, and `note` says why there is no pin.
   */
  /** Extra real findings for the title (#1409): timeline years, heat by year, the top concern. */
  insightExtras?: Pick<InsightInput, 'years' | 'heatByYear' | 'concern'>
  revealFullGrid?: boolean
  /** Retired by #2518 (the small-states control is gone); kept so callers need not change. */
  phoneStateRow?: boolean
  zoom?: { stateCode: string; pin?: { name: string; lat: number; lon: number } | null; note?: string | null } | null
}

export const stateMapTopologyQuery = {
  queryKey: ['us-atlas-states-albers'],
  queryFn: () => fetchTopo(STATES_ALBERS_TOPO),
  staleTime: 1000 * 60 * 60,
  retry: 1,
  retryDelay: 1500,
}

export type StanceUnit = 'speakers' | 'meetings'

const fmtCache = new Map<number, string>()
const fmt = (n: number) => {
  const hit = fmtCache.get(n)
  if (hit) return hit
  const s = n.toLocaleString('en-US')
  fmtCache.set(n, s)
  return s
}
const plural = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`
const W = NATIONAL_BBOX[2]
const H = NATIONAL_BBOX[3]
const COLS = 80
/** Columns across a zoomed state (#1285): finer than the national grid, so the state reads as a map of its own. */
const ZOOM_COLS = 44

export { BOX_COLORS, STANCE_LABEL, PUBLIC_AGAINST_COLOR, PUBLIC_AGAINST_LABEL, DISAGREEMENT_LABEL, DISAGREEMENT_STROKE }
/** States with meetings but no stance on record, light to dark by their real meeting count (#1103). */
export { MEETING_GREYS }
/** #3202, #3216: a state's hover line on a share map, the counts from `shareLine`. Null with nothing to say. */
export const stateShareLine = (name: string, sh: AreaShare, subject: string): string | null => {
  const line = shareLine(sh, subject)
  return line ? `${name}: ${line}` : null
}

/** A state's fill on a map with no reading of sides (#1818): grey by its real meeting count, never a stance colour. */
export const noSidesFill = (n: number, max: number): string => meetingColor(n, max, MEETING_GREYS, BOX_COLORS.meetings)

/** An SVG path for a state's outline (albers coordinates, as drawn by us-atlas). */
export function featPath(f: Feat): string {
  return f.polys
    .map((rings) => rings.map((ring) => 'M' + ring.map(([x, y]) => `${x!.toFixed(1)},${y!.toFixed(1)}`).join('L') + 'Z').join(''))
    .join('')
}

/** Without stance data (the rentals story) a state with meetings is one teal. */

/** The legend's four entries (#1110): three stance colours plus grey. A question is drawn as No side. */
export const LEGEND_STANCES = ['against', 'for', 'neutral'] as const
export const LEGEND_LABEL: Record<(typeof LEGEND_STANCES)[number], string> = {
  against: 'Spoke against',
  for: 'Spoke for',
  neutral: 'Spoke, no side',
}
/** The ramp entry's words where it means "meetings with no stance on record", the same on every map (#1674). */
export const MEETINGS_NO_STANCE_LABEL = 'Came up at meetings, no side known (darker = more meetings)'
// Says what the empty colour means and what it does not (owner, 2026-12-04, "This is not helpful"): no meeting on the
// topic in the recordings we hold, which is not the same as none held.
export const NO_MEETINGS_LABEL = 'Not in the meetings we have recorded'
/** #1693: the two things NO_MEETINGS_LABEL stood for. Maps with coverage counts draw them apart. */
export const QUIET_LABEL = 'We record meetings here; this didn’t come up'
export const NO_RECORDINGS_LABEL = 'No recordings from here yet (empty outline)'
export const NO_RECORDINGS_STROKE = '#78716c'

/**
 * The key entries every stance map shares (#1674), so the same data gets the same entries and words on the home map, the
 * story's Overview map and the county map. Each map adds only what is its own (a focus county, captions, a ring).
 */
export const stanceMapKey = {
  /** Spoke against, Spoke for, Spoke/no side (or the topic's own words in `labels`). */
  stances: (labels: Record<(typeof LEGEND_STANCES)[number], string> = LEGEND_LABEL): LegendItem[] =>
    LEGEND_STANCES.map((k) => ({ key: k, label: labels[k], color: BOX_COLORS[k] })),
  /** The pink tint: public mostly opposed, where no speakers were counted. */
  publicAgainst: (): LegendItem => ({ key: 'lean', label: PUBLIC_AGAINST_LABEL, color: PUBLIC_AGAINST_COLOR }),
  /** The grey ramp of meetings, darker = more. */
  meetingsRamp: (label: string = MEETINGS_NO_STANCE_LABEL): LegendItem => ({ key: 'meetings', label, color: MEETING_GREYS[2], shape: 'ramp', ramp: MEETING_GREYS }),
  empty: (): LegendItem => ({ key: 'empty', label: NO_MEETINGS_LABEL, color: HOUSE_THEME.neutral }),
  /** We record meetings here and the topic didn't come up (#1693): the quiet neutral fill. */
  quiet: (): LegendItem => ({ key: 'quiet', label: QUIET_LABEL, color: HOUSE_THEME.neutral }),
  /** We have no recordings from here (#1693): an empty outline, never a fill that reads as a low value. */
  noRecordings: (): LegendItem => ({ key: 'no-recordings', label: NO_RECORDINGS_LABEL, color: NO_RECORDINGS_STROKE, shape: 'box' }),
}

/** The same four entries when the split counts meetings by the AI reading (#1127). */
export const AI_LEGEND_LABEL: Record<(typeof LEGEND_STANCES)[number], string> = {
  against: 'Public mostly opposed',
  for: 'Public mostly supported',
  neutral: 'Both sides spoke',
}
/** Column and line words for an AI-read meeting split; a meeting reading has no "asked a question". */
const AI_STANCE_LABEL: Record<Stance, string> = {
  against: 'Public mostly opposed',
  for: 'Public mostly supported',
  question: 'Asked a question',
  neutral: 'Both sides spoke',
}
const AI_LINE_WORD: Record<Stance, string> = {
  against: 'mostly opposed',
  for: 'mostly supported',
  question: 'asked a question',
  neutral: 'both sides spoke',
}

/** The real speaker counts as one line ("3 spoke against · 1 asked a question"), or null with none on record. With
 *  `unit` 'meetings' the counts are meetings as they were read: "4 meetings: 3 mostly opposed · 1 mostly supported". */
export function stanceLine(s: StanceCounts | undefined, unit: StanceUnit = 'speakers'): string | null {
  if (!s || speakersOf(s) === 0) return null
  const keys = STANCE_ORDER.filter((k) => stanceCount(s, k) > 0)
  if (unit === 'meetings') {
    const total = speakersOf(s)
    const parts = keys.map((k) => `${fmt(stanceCount(s, k))} ${AI_LINE_WORD[k]}`)
    return `${plural(total, 'meeting', 'meetings')} read: ${parts.join(' · ')}`
  }
  return keys.map((k) => `${fmt(stanceCount(s, k))} ${k === 'neutral' ? 'no side' : STANCE_LABEL[k].toLowerCase()}`).join(' · ')
}

/**
 * A state's reading in the topic's words (#1200): "45 meetings where the public spoke: 30 against the
 * cameras · 6 for the cameras · both sides spoke at 9; in 180 more it didn't speak on it". Zero clauses are left out; null with no reading.
 */
export function positionLine(s: StateStance | undefined, words: TopicPositions): string | null {
  const spoke = s ? speakersOf(s) : 0
  const silent = Math.max(0, s?.silent_meetings ?? 0)
  if (spoke === 0 && silent === 0) return null
  const label: Record<Stance, string> = { against: words.against, for: words.for, question: words.split, neutral: words.split }
  const parts = STANCE_ORDER.filter((k) => k !== 'question' && stanceCount(s!, k) > 0).map((k) => (k === 'neutral' ? `${label[k].toLowerCase()} at ${fmt(stanceCount(s!, k))}` : `${fmt(stanceCount(s!, k))} ${label[k].toLowerCase()}`))
  const head = spoke > 0 ? `${plural(spoke, 'meeting', 'meetings')} where the public spoke: ${parts.join(' · ')}` : ''
  const silentMeetings = silent === 1 ? 'meeting' : 'meetings'
  const tail =
    silent > 0
      ? spoke > 0
        ? `in ${fmt(silent)} more ${silentMeetings} the public didn't speak on it`
        : `In ${fmt(silent)} ${silentMeetings} the public didn't speak on it`
      : ''
  return [head, tail].filter(Boolean).join('; ')
}

interface Box {
  x: number
  y: number
  code: string | null
  /** Index among its state's boxes, sorted left to right. */
  rank: number
  /** Total boxes belonging to this state. */
  stateCount: number
  side: Stance | null
  /** Index among its state's boxes in the same side's band. */
  bandRank: number
  /** Total boxes in the same side's band within this state. */
  bandCount: number
  /** #1136: what officials did, for a state with no speakers and no public-against reading; null → grey. */
  official: OfficialSide | null
  /** #2038: the state's reading is "not checked yet": drawn hatched, never plum. */
  notChecked?: boolean
  /** #2070: a v4 side from few meetings, drawn light. */
  thin?: boolean
}

/**
 * The home page's story map (#985, #995, #1087): the country as a grid of small square boxes in each state's shape (the
 * Explore map's geometry). Where speakers are on record, a state's boxes are split in bands by the real counts of those who
 * spoke against, for, asked a question or took no side; a state with meetings but no speaker on record is one grey; a state
 * with none is the empty tint. On a desktop, hovering a state outlines it and shows one of its real passages in a card beside
 * the map (never over it), with the recording playing muted at the quoted moment (#1277); clicking opens that state's story. On a
 * phone there is no card: a tap opens the state's story at once. Nothing is drawn from a guess: no counts, no split.
 */
interface StateBoxProps {
  i: number
  code: string | undefined
  x: number
  y: number
  size: number
  fill: string
  opacity: number
  hoverable: boolean
  onEnter: (i: number) => void
  onPick: (i: number) => void
}

/**
 * One box of the national map. Geometry and handlers stay stable across a topic switch (#1458); colour, opacity and
 * hover chrome are painted onto the same `<rect>` afterwards, so React does not reconcile 2,240 fills.
 */
const StateBox = memo(function StateBox(p: StateBoxProps) {
  // First paint keeps the fill tests read; later topics recolour the canvas, not 2,240 SVG fills (#1458).
  const first = useRef({ fill: p.fill, opacity: p.opacity })
  return (
    <rect
      data-box=""
      data-i={p.i}
      data-state={p.code}
      x={p.x}
      y={p.y}
      width={p.size}
      height={p.size}
      rx={p.size * 0.12}
      fill={first.current.fill}
      opacity={first.current.opacity}
      style={{ cursor: p.code ? 'pointer' : 'default' }}
      onMouseEnter={p.hoverable ? () => p.onEnter(p.i) : undefined}
      onClick={() => p.onPick(p.i)}
    />
  )
})

interface NationalBoxGridProps {
  boxes: Box[]
  drawn: number
  size: number
  step: number
  meetings: Map<string, number>
  shownCode: string | null
  highlight?: string | null
  hover: number | null
  touch: boolean
  colorOf: (b: Box) => string
  caseOf: (code: string | null | undefined) => string
  onEnter: (i: number) => void
  onPick: (i: number) => void
}

function drawNationalBoxes(
  canvas: HTMLCanvasElement,
  svg: SVGSVGElement,
  boxes: Box[],
  drawn: number,
  size: number,
  meetings: Map<string, number>,
  shownCode: string | null,
  highlight: string | null | undefined,
  colorOf: (b: Box) => string,
  caseOf: (code: string | null | undefined) => string,
) {
  const rect = svg.getBoundingClientRect()
  const dpr = window.devicePixelRatio || 1
  const w = Math.max(1, Math.round(rect.width * dpr))
  const h = Math.max(1, Math.round(rect.height * dpr))
  if (canvas.width !== w) canvas.width = w
  if (canvas.height !== h) canvas.height = h
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const vb = svg.viewBox.baseVal
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.clearRect(0, 0, w, h)
  if (!vb.width || !vb.height) return
  const sx = w / vb.width
  const sy = h / vb.height
  ctx.setTransform(sx, 0, 0, sy, -vb.x * sx, -vb.y * sy)
  for (let i = 0; i < drawn; i++) {
    const b = boxes[i]
    if (!b) continue
    const active = !!shownCode && b.code === shownCode
    const muted = shownCode ? !active : !!highlight && b.code !== highlight
    const on = (meetings.get(b.code ?? '') ?? 0) > 0 || !!b.side
    const hollow = !on && caseOf(b.code) === 'none'
    const s = on ? size : size * 0.6
    const x = b.x - s / 2
    const y = b.y - s / 2
    ctx.globalAlpha = muted ? (shownCode ? 0.45 : 0.7) : 1
    if (hollow) {
      ctx.strokeStyle = NO_RECORDINGS_STROKE
      ctx.lineWidth = 0.6
      ctx.strokeRect(x, y, s, s)
    } else {
      ctx.fillStyle = colorOf(b)
      ctx.fillRect(x, y, s, s)
    }
  }
  ctx.globalAlpha = 1
}

/** The national box grid: mount geometry once, then recolour on canvas (#1458). */
function NationalBoxGrid({ boxes, drawn, size, step, meetings, shownCode, highlight, hover, touch, colorOf, caseOf, onEnter, onPick }: NationalBoxGridProps) {
  const groupRef = useRef<SVGGElement>(null)
  useLayoutEffect(() => {
    const group = groupRef.current
    if (!group) return
    const svg = group.ownerSVGElement
    const wrap = svg?.parentElement
    if (!svg || !wrap) return
    wrap.style.position = wrap.style.position || 'relative'
    let canvas = wrap.querySelector<HTMLCanvasElement>('canvas[data-national-boxes]')
    if (!canvas) {
      canvas = document.createElement('canvas')
      canvas.dataset.nationalBoxes = ''
      canvas.setAttribute('aria-hidden', 'true')
      canvas.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none'
      wrap.insertBefore(canvas, svg)
    }
    const paint = () => {
      const sr = svg.getBoundingClientRect()
      const wr = wrap.getBoundingClientRect()
      canvas!.style.left = `${sr.left - wr.left}px`
      canvas!.style.top = `${sr.top - wr.top}px`
      canvas!.style.width = `${sr.width}px`
      canvas!.style.height = `${sr.height}px`
      canvas!.style.visibility = getComputedStyle(svg).visibility === 'hidden' ? 'hidden' : 'visible'
      drawNationalBoxes(canvas!, svg, boxes, drawn, size, meetings, shownCode, highlight, colorOf, caseOf)
    }
    paint()
    svg.setAttribute('data-boxes-canvas', '')
  }, [boxes, drawn, size, meetings, shownCode, highlight, colorOf, caseOf])

  useLayoutEffect(() => {
    const group = groupRef.current
    const svg = group?.ownerSVGElement
    const wrap = svg?.parentElement
    if (!svg || !wrap || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => {
      const canvas = wrap.querySelector<HTMLCanvasElement>('canvas[data-national-boxes]')
      if (!canvas) return
      const sr = svg.getBoundingClientRect()
      const wr = wrap.getBoundingClientRect()
      canvas.style.left = `${sr.left - wr.left}px`
      canvas.style.top = `${sr.top - wr.top}px`
      canvas.style.width = `${sr.width}px`
      canvas.style.height = `${sr.height}px`
    })
    ro.observe(svg)
    return () => ro.disconnect()
  }, [])

  useLayoutEffect(() => {
    const group = groupRef.current
    if (!group) return
    const nodes = group.querySelectorAll<SVGRectElement>('rect[data-box]')
    const set = (el: SVGRectElement, name: string, value: string | null) => {
      if (value == null) {
        if (el.hasAttribute(name)) el.removeAttribute(name)
      } else if (el.getAttribute(name) !== value) el.setAttribute(name, value)
    }
    nodes.forEach((el) => {
      const i = Number(el.dataset.i)
      const b = boxes[i]
      if (!b) return
      const active = !!shownCode && b.code === shownCode
      const on = (meetings.get(b.code ?? '') ?? 0) > 0 || !!b.side
      const hollow = !on && caseOf(b.code) === 'none'
      set(el, 'data-active', active ? '' : null)
      set(el, 'pointer-events', hollow ? 'all' : null)
      set(el, 'stroke', i === hover || active ? '#1c1917' : hollow ? NO_RECORDINGS_STROKE : null)
      const strokeWidth = i === hover ? step * 0.16 : active ? step * 0.06 : hollow && !active ? 0.6 : null
      set(el, 'stroke-width', strokeWidth != null ? String(strokeWidth) : null)
    })
  }, [boxes, drawn, size, step, meetings, shownCode, hover, caseOf])

  return (
    <g ref={groupRef}>
      {boxes.slice(0, drawn).map((b, i) => {
        const active = !!shownCode && b.code === shownCode
        const muted = shownCode ? !active : !!highlight && b.code !== highlight
        const on = (meetings.get(b.code ?? '') ?? 0) > 0 || !!b.side
        const hollow = !on && caseOf(b.code) === 'none'
        return (
          <StateBox
            key={i}
            i={i}
            code={b.code ?? undefined}
            x={b.x - size / 2}
            y={b.y - size / 2}
            size={size}
            fill={hollow ? 'none' : colorOf(b)}
            opacity={muted ? (shownCode ? 0.45 : 0.7) : 1}
            hoverable={!(touch || !b.code)}
            onEnter={onEnter}
            onPick={onPick}
          />
        )
      })}
    </g>
  )
}

function StoryStatesMap({ onDrillStart, byState: byStateIn, totalMeetings, quotes: quotesIn, stance: stanceIn, stanceLoading: stanceLoadingIn = false, highlight, href, subject = 'a data center', stanceUnit = 'speakers', positions, positionReading = null, compareControl = null, readsMode = false, layerPaint = null, survey = null, readingNotes = null, cardSlot: cardSlotProp = null, kpiSlot = null, sides = null, zoom = null, insightExtras, officialsTotal, siteLayer = false, shelterLayer = false, jobLayer = false, cameraLayer = false, healthLayer = false, crashLayer = false, venueLayer = false, stationKind = null, onMapState, plainDrill = false, onStateHover, phoneTitleHidden = false, territories = true, parked = false }: Props) {
  // #1458: a topic switch used to drop the map to its skeleton (`stanceLoading` / empty counts) and remount 2,240 boxes.
  // After the first paint, keep the last colours until the new topic's counts arrive, then recolour in place.
  const heldPaint = useRef<{ byState: NonNullable<typeof byStateIn>; stance: typeof stanceIn; quotes: typeof quotesIn } | null>(null)
  if (byStateIn != null && !stanceLoadingIn) heldPaint.current = { byState: byStateIn, stance: stanceIn, quotes: quotesIn }
  const holding = Boolean((byStateIn == null || stanceLoadingIn) && heldPaint.current)
  const byState = holding ? heldPaint.current!.byState : byStateIn
  const stance = holding ? heldPaint.current!.stance : stanceIn
  const quotes = holding ? heldPaint.current!.quotes : quotesIn
  const stanceLoading = holding ? false : stanceLoadingIn
  // The home page's place for the card, else a story screen's (#1768).
  const cardSlot = useMapCardSlot(cardSlotProp)
  const byMeetings = stanceUnit === 'meetings'
  // #2134: a question whose action is itself a restriction draws for = red, against = teal.
  const restrict = restrictsTopic(positionReading?.proposition)
  // Topic words (#1200) only for an AI-read meeting split; the speaker map keeps its own words.
  const words = byMeetings ? positions : undefined
  const lineOf = (st: StateStance | undefined) => (st?.readingNote ? st.readingNote : words ? positionLine(st, words) : stanceLine(st, stanceUnit))
  const navigate = useNavigate()
  const location = useLocation()
  // #2233: one layer at a time; the data-centers maps can show every mapped site instead of the comment colours.
  const [layerParams, setLayerParams] = useSearchParams()
  const requestedLayer = ownLayer(parseLayer(layerParams), shelterLayer ? 'shelters' : jobLayer ? 'jobs' : cameraLayer ? 'cameras' : healthLayer ? 'health' : crashLayer ? 'crashes' : venueLayer ? 'venues' : stationKind ? 'stations' : siteLayer ? 'sites' : null)
  const locationsOn = siteLayer || shelterLayer || jobLayer
  // #2784: data center sites come from the shared query, the same cache entry and shape the drilled shape map reads.
  const sitePoints = useQuery({
    ...(jobLayer
      ? { queryKey: ['job-resources', 'points', 'all'], queryFn: () => fetchJobResourcePoints().then((d) => ({ items: (d.points ?? []).map(toJobSite) })), staleTime: 30 * 60_000, retry: 1 }
      : shelterLayer
        ? { queryKey: ['homeless-resources', 'shelter-points', 'all'], queryFn: () => fetchShelterPoints().then((d) => ({ items: (d.items ?? []).map(toShelterSite) })), staleTime: 30 * 60_000, retry: 1 }
        : dataCenterSitePointsQuery()),
    enabled: locationsOn,
    select: (d: SitePointsData) => drawableSites(d.items),
  })
  const onLayer = (l: PickableLayer) =>
    setLayerParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.set('layer', l)
        return next
      },
      { replace: true },
    )
  const mapWrapRef = useRef<HTMLDivElement>(null)
  const [hover, setHover] = useState<number | null>(null)
  // #3197: the quote the reader stepped to with the pill, for one state; the last quote each state showed.
  const [picked, setPicked] = useState<{ code: string; i: number } | null>(null)
  const lastShown = useRef(new Map<string, number>())
  const svgRef = useRef<SVGSVGElement>(null)
  const mapBoxRef = useRef<HTMLDivElement>(null)
  const [sound, toggleSound] = useCardSound()
  const siteCard = useSiteCard()
  // #3979: above the loading returns. The national map stays mounted across topics, so a place card from the previous topic is left out.
  const placeSites = useTopicPlaceSites(locationTopicSlug({ shelterLayer, jobLayer, siteLayer }), siteCard)
  // Leaving the map hides the card after a moment, so the mouse can cross to the card (in the home page's text column,
  // #1277) and click its link; entering the map or the card again keeps it.
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  // Latest `keyed` for the leave timer (#1177). The timer fires after this render, so it reads the ref, not a closure.
  const keyboardKeyed = useRef(false)
  const keepCard = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }
  const hideSoon = () => {
    keepCard()
    hideTimer.current = setTimeout(() => {
      if (pointerLeaveKeepsPlace(keyboardKeyed.current)) return
      setHover(null)
    }, 400)
  }
  useEffect(() => keepCard, [])
  const touch = isTouchOnly()
  // #1252: a finger tap on a hover-capable device (touch laptop, iPad with a trackpad) is read from the press, not (hover).
  const finger = useFingerPress()
  // Stable handlers for the boxes (see StateBox): they call whatever this render's closures are.
  const boxActs = useRef<{ enter: (i: number) => void; pick: (i: number) => void }>({ enter: () => {}, pick: () => {} })
  const boxEnter = useCallback((i: number) => boxActs.current.enter(i), [])
  const boxPick = useCallback((i: number) => boxActs.current.pick(i), [])
  const qc = useQueryClient()
  // The state drill's county shapes, fetched on the first hover so the next map is ready when clicked (#1328).
  const prefetchCounties = () =>
    void qc.prefetchQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60 })
  const { data: topo, isError, refetch } = useQuery(stateMapTopologyQuery)
  const zoomFips = zoom ? (Object.entries(STATE_FIPS_TO_CODE).find(([, c]) => c === zoom.stateCode)?.[0] ?? null) : null
  const grid = useMemo(() => {
    if (!topo) return null
    const all = toFeats(topo, 'states').filter((f) => f.id !== '72')
    // Zoomed (#1285): the one state, on its own finer grid, framed by its own bounds.
    const zf = zoomFips ? all.find((f) => f.id === zoomFips) : undefined
    const feats = zf ? [zf] : all
    const frame: [number, number, number, number] = zf ? zf.bbox : NATIONAL_BBOX
    const { dots, step } = dotsFor(feats, zf ? frame : NATIONAL_BBOX, zf ? ZOOM_COLS : COLS)
    // A state too small for a grid point (DC, at this grid) still gets one box, at its centre.
    const seen = new Set(dots.map((d) => d.id))
    for (const f of feats) {
      if (!seen.has(f.id)) dots.push({ x: (f.bbox[0] + f.bbox[2]) / 2, y: (f.bbox[1] + f.bbox[3]) / 2, id: f.id })
    }
    return { feats, dots, step, frame, zoomed: Boolean(zf) }
  }, [topo, zoomFips])

  // #3978: venues, crashes, health centers and cameras are grouped by the server and drawn on these same shapes. Above the
  // loading returns, as hooks must be; `ownLayer` has already dropped a layer the topic doesn't have.
  const pointLayer = requestedLayer ? pointLayerOf(requestedLayer, stationKind) : null
  const pointState = grid?.zoomed ? zoom?.stateCode ?? null : null
  const pointUnit = grid ? (grid.frame[2] - grid.frame[0]) / 640 : 1
  const pointStates = usePointStates(pointLayer)
  const pointGroups = usePointGroups(pointLayer, pointState, pointUnit)
  const [pointStreet, setPointStreet] = useState<StreetFocus | null>(null)
  useEffect(() => setPointStreet(null), [pointLayer, pointState])

  // The boxes mount a slice per frame, not all in one task (#1458).
  const totalDots = grid && !grid.zoomed ? grid.dots.length : 0
  const drawn = useFlightProgressiveCount(totalDots)
  // Never shown half-mounted (#2068): a partial national grid reads as a thin band. The `revealFullGrid` prop now always holds.
  const gridPending = drawn < totalDots
  const byStateBy = useMemo(() => new Map((byState ?? []).map((s) => [s.state_code, s])), [byState])
  const byStateProvidesOfficial = useMemo(() => byStateHasOfficialActionFields(byState), [byState])
  const stanceBy = useMemo(() => {
    const out = new Map<string, StateStance>()
    const raw = new Map((stance ?? []).map((s) => [s.state_code, s]))
    const codes = new Set<string>([...raw.keys(), ...(byStateProvidesOfficial ? byStateBy.keys() : [])])
    for (const code of codes) {
      const merged = resolveStateOfficialAction(byStateBy.get(code), raw.get(code), byStateProvidesOfficial, () => ({
        state_code: code,
        meetings: 0,
        speakers_for: 0,
        speakers_against: 0,
        speakers_question: 0,
        speakers_neutral: 0,
      }))
      if (merged) out.set(code, merged)
    }
    return out
  }, [stance, byStateBy, byStateProvidesOfficial])
  const meetingsBy = useMemo(() => new Map((byState ?? []).map((s) => [s.state_code, s.meetings])), [byState])
  // #2400 (owner, 7 Dec 2026: "we should not drill down if nothing is there"): a state with no meetings and no speakers on
  // record doesn't open its counties on this page. Unknown while the counts load, so a click is never swallowed on a guess.
  const canDrill = (code: string) => stateHasRecord(meetingsBy.get(code), stanceBy.get(code), byState != null)
  // #1693: recorded meetings for the states with no meeting on the topic, to tell "we record it and it didn't come up" from
  // "we have no recordings". Only the national map; a zoomed state is one outline.
  const quietCodes = useMemo(() => {
    if (!grid || grid.zoomed || byState == null) return []
    return [...new Set(grid.feats.map((f) => STATE_FIPS_TO_CODE[f.id]).filter((c): c is string => !!c && (meetingsBy.get(c) ?? 0) <= 0))]
  }, [grid, byState, meetingsBy])
  const recorded = useStateCoverage(quietCodes, quietCodes.length > 0)
  const boxes = useMemo<Box[] | null>(() => {
    if (!grid) return null
    const byFips = new Map<string, typeof grid.dots>()
    for (const d of grid.dots) {
      const list = byFips.get(d.id)
      if (list) list.push(d)
      else byFips.set(d.id, [d])
    }
    const out: Box[] = []
    for (const [fips, ds] of byFips) {
      const code = STATE_FIPS_TO_CODE[fips] ?? null
      // Left to right, then top to bottom, so each side fills one contiguous band of the state.
      const sorted = [...ds].sort((a, b) => a.x - b.x || a.y - b.y)
      const st = code ? stanceBy.get(code) : undefined
      // A v4 reading fills the whole state in one colour (#2016); a v1 or speaker reading is banded by its counts.
      const sides = st?.readingSquares ? bandSides(st.readingSquares, sorted.length) : st?.readingFill ? new Array<Stance | null>(sorted.length).fill(st.readingFill) : bandSides(st, sorted.length)
      // #1136 (data centers only): no speakers and no public-against reading → band by what officials did, in proportion
      // to the state's real meetings; the rest stays grey.
      const officials =
        !byMeetings && speakersOf(st) === 0 && (st?.public_against_meetings ?? 0) <= 0
          ? officialBands(st, code ? meetingsBy.get(code) ?? 0 : 0, sorted.length)
          : []
      const bandTotals: Partial<Record<Stance, number>> = {}
      for (const side of sides) {
        if (side) bandTotals[side] = (bandTotals[side] ?? 0) + 1
      }
      const seen: Partial<Record<Stance, number>> = {}
      sorted.forEach((d, rank) => {
        const side = sides[rank] ?? null
        const bandRank = side ? (seen[side] = (seen[side] ?? -1) + 1) : rank
        const bandCount = side ? (bandTotals[side] ?? sorted.length) : sorted.length
        out.push({ x: d.x, y: d.y, code, rank, stateCount: sorted.length, side, bandRank, bandCount, official: officials[rank] ?? null, notChecked: st?.readingNotChecked === true, thin: st?.readingThin === true })
      })
    }
    return out
  }, [grid, stanceBy, meetingsBy, byMeetings])
  // Keyboard (#1146): one tab stop, the arrows move state to state west to east; each state shows its first box's card.
  const firstBox = useMemo(() => {
    const m = new Map<string, number>()
    boxes?.forEach((b, i) => {
      if (b.code && b.rank === 0) m.set(b.code, i)
    })
    return m
  }, [boxes])
  const order = useMemo(() => (boxes ? westToEast(boxes, (i) => boxes[i]!.code) : []), [boxes])
  const keyNav = useMapKeyboard<string>({
    keys: order,
    active: hover != null ? boxes?.[hover]?.code ?? null : null,
    setActive: (code) => setHover(code ? firstBox.get(code) ?? null : null),
    initial: highlight,
    noun: 'state',
    describe: (code) => countsFor(code),
    onActivate: (code) => {
      if (onMapState) {
        if (canDrill(code)) onMapState(code)
      }
      else if (!isCurrentPage(href(code), location.pathname, location.search)) navigate(href(code), { state: DRILL_FROM_NATIONAL })
    },
  })
  keyboardKeyed.current = keyNav.keyed

  // #3068: on the home page the numbers card describes the state under the pointer (the nation when none).
  const pointedCode = plainDrill && hover != null ? boxes?.[hover]?.code ?? null : null
  usePublishHoverPlace(pointedCode ? { kind: 'state', code: pointedCode, name: STATE_CODE_TO_NAME[pointedCode] ?? pointedCode } : null)

  // #3197: the state the map's quote controls sit under (rested on 250 ms); a hook, so above the loading returns.
  // #3221: and the card sits beside where the pointer rested on it, so the pointer's last position is kept in a ref.
  const pointerRef = useRef<Point | null>(null)
  const { rested: restedCode, anchor: restedAnchor, hold: holdRested } = useRestedPlace(hover != null ? boxes?.[hover]?.code ?? null : null, 250, () => pointerRef.current)

  // #2518: the phone's "States that are small on this map" control is not drawn (the key and the data table are enough).

  // Loading (#1328): the map's own box and a quiet shimmer, no caption or counts; a failure says so with Try again.
  // #3687: on the home page (`plainDrill`) the room above the map (title, controls, key) is held too.
  const reserve = plainDrill ? 'home-national' : 'none'
  if (isError) return <MapSkeleton aspect={zoom ? 1 : NATIONAL_MAP_ASPECT} reserve={reserve} error onRetry={() => void refetch()} />
  // While the counts that color the map are on their way the loading box stays (#1801): drawn now, the map would be all
  // in the "meetings only" color and then redrawn in the speakers' colors.
  if (!grid || !boxes || byState == null || stanceLoading) return <MapSkeleton aspect={zoom ? 1 : NATIONAL_MAP_ASPECT} reserve={reserve} />

  const meetings = new Map(byState.map((s) => [s.state_code, s.meetings]))
  const maxMeetings = Math.max(0, ...byState.map((s) => s.meetings))
  const hasStance = stance != null
  const split = (stance ?? []).filter((s) => speakersOf(s) > 0)
  const speakersTotal = split.reduce((n, s) => n + speakersOf(s), 0)
  const silentTotal = (stance ?? []).reduce((n, s) => n + Math.max(0, s.silent_meetings ?? 0), 0)
  const stateName = (code: string) => byState.find((s) => s.state_code === code)?.state ?? STATE_CODE_TO_NAME[code] ?? code
  /** The zoomed state's whole fill: its v4 side, light where it rests on few meetings (#2070). */
  const zoomFill = (st: StateStance): string => {
    const f = st.readingFill!
    return f === 'for' || f === 'against' ? readingColor(f, st.readingThin === true, restrict) : BOX_COLORS[f]
  }
  // #2233: the layer shown. Only the data-centers maps switch; other topics keep their comment map.
  const siteList = locationsOn ? sitePoints.data ?? [] : []
  const hasSides = (boxes ?? []).some((b) => b.side === 'for' || b.side === 'against') || (stance ?? []).some((s) => (s.public_against_meetings ?? 0) > 0)
  const choice: LayerChoice = locationsOn && siteList.length > 0 ? resolveLayer({ requested: requestedLayer, hasSides, hasSites: true }) : cameraLayer || healthLayer || crashLayer || venueLayer || stationKind ? resolveLayer({ requested: requestedLayer, hasSides, hasSites: false, hasCameras: cameraLayer, hasHealth: healthLayer, hasCrashes: crashLayer, hasVenues: venueLayer, hasStations: Boolean(stationKind) }) : { layer: 'comments', fellBack: false }
  const showSites = choice.layer === 'sites' || pointLayer != null
  const points = pointLayer && pointState && pointGroups.data ? pointMarks(pointLayer, pointGroups.data.groups, albersPoint, pointUnit * 7) : []
  const siteMarks = showSites ? siteList.flatMap((site) => { const pt = albersPoint(site.longitude, site.latitude); return pt ? [{ site, x: pt[0], y: pt[1] }] : [] }) : []
  // #2253: the national sites map is the Data explorer's Bubbles view: plain states, one counted circle per state. The box
  // grid is not drawn there (its grey boxes read as a hatch); the zoomed state keeps each site's mark.
  const siteBubblesOn = showSites && !grid.zoomed
  const featByCode = new Map(grid.feats.map((f) => [STATE_FIPS_TO_CODE[f.id], f] as const))
  const centreOf = (code: string) => {
    const f = featByCode.get(code)
    return f ? featCentre(f) : null
  }
  const siteBubbles = !siteBubblesOn
    ? []
    : pointLayer
      ? spreadBubbles(pointStateBubbles(pointStates.data?.states ?? [], centreOf, grid.step), 1)
      : stateSiteBubbles(
          siteMarks.map((m) => m.site),
          centreOf,
          grid.step,
        )
  const sidedCodes = new Set((boxes ?? []).filter((b) => b.code && (b.side === 'for' || b.side === 'against')).map((b) => b.code!))
  const maxNoSide = Math.max(0, ...byState.filter((s) => !sidedCodes.has(s.state_code)).map((s) => s.meetings))
  // #3202: a state with no side shades by the share of its recorded meetings on the topic, never its raw count.
  const noSideShares = new Map(byState.filter((s) => !sidedCodes.has(s.state_code)).map((s) => [s.state_code, areaShare(s.meetings, s.recorded_meetings)] as const))
  const shareOn = readsMode && sharesServed(noSideShares.values())
  // #3216: outside the reads the same share shades the meetings colour (never the raw count), unless a reading owns the grey.
  const shareDraw = shareOn || (!readsMode && !positionReading && sharesServed(noSideShares.values()))
  const noSideScale = shareDraw ? shareScale(noSideShares.values()) : null
  const colorOf = (b: Box): string => {
    if (!b.code) return BOX_COLORS.none
    if (showSites) return HOUSE_THEME.neutral
    // #3195: under Official votes or Officials vs. public a state is the layer's colour, else the plain grey.
    if (layerPaint) return layerPaint.fills.get(b.code) ?? BOX_COLORS.none
    if (b.notChecked) return NOT_CHECKED.fill
    if (b.side) return b.side === 'for' || b.side === 'against' ? readingColor(b.side, b.thin === true, restrict) : BOX_COLORS[b.side]
    const n = meetings.get(b.code) ?? 0
    // #3077: with the reads, a state whose public took no side shades by its meetings, light to dark (#2952's ramp).
    if (n > 0 && readsMode) return shareOn ? shareFill(noSideShares.get(b.code), noSideScale) : noSideCountyFill(n, maxNoSide)
    if (n > 0 && hasStance && b.official) return OFFICIAL_COLORS[b.official]
    // #2635: under a reading the key names one grey, "Unknown", so a state with no reading of its own is that one grey,
    // never a darker-by-meetings shade the key can't explain. Without a reading the ramp and its "darker = more meetings" key stay.
    if (n > 0 && positionReading) return leanFill(stanceBy.get(b.code), BOX_COLORS.meetings)
    if (n > 0 && shareDraw) {
      const plain = shareFill(noSideShares.get(b.code), noSideScale)
      return hasStance ? leanFill(stanceBy.get(b.code), plain) : plain
    }
    if (n > 0) return hasStance ? leanFill(stanceBy.get(b.code), meetingColor(n, maxMeetings, MEETING_GREYS, BOX_COLORS.meetings)) : noSidesFill(n, maxMeetings)
    return BOX_COLORS.none
  }
  // #1693: the case of a state with no meeting on the topic. Only states whose recorded count is served are told apart.
  const caseOf = (code: string | null | undefined) => (code ? coverageCase(meetings.get(code) ?? 0, recorded.get(code)) : 'unknown')
  const anyQuiet = quietCodes.some((c) => caseOf(c) === 'quiet')
  // #1137: DC and the territories as pills under the national map, each in the colour one box of its own would have.
  const pillBox = (code: string): Box => {
    const st = stanceBy.get(code)
    const side = (st?.readingSquares ? bandSides(st.readingSquares, 1) : st?.readingFill ? [st.readingFill] : bandSides(st, 1))[0] ?? null
    const official = !byMeetings && speakersOf(st) === 0 && (st?.public_against_meetings ?? 0) <= 0 ? (officialBands(st, meetings.get(code) ?? 0, 1)[0] ?? null) : null
    return { x: 0, y: 0, code, rank: 0, stateCount: 1, side, bandRank: 0, bandCount: 1, official, notChecked: st?.readingNotChecked === true, thin: st?.readingThin === true }
  }
  const pills: TerritoryPill[] =
    territories && !grid.zoomed && !showSites
      ? MAP_PILL_CODES.map((code) => ({ code, name: TERRITORY_NAMES[code] ?? stateName(code), meetings: meetings.get(code) ?? 0, fill: colorOf(pillBox(code)) }))
      : []
  // A pill opens the place's story, as a box does. DC has boxes, so it does exactly what a DC box does; a territory has no
  // shape here and no county map on this page, so it always opens its story.
  const onPill = (code: string) => {
    const first = firstBox.get(code)
    const action = pillAction(meetings.get(code) ?? 0, first != null, isCurrentPage(href(code), location.pathname, location.search))
    if (action === 'box' && first != null) onBox(first)
    else if (action === 'story') {
      onDrillStart?.(code)
      void navigate(href(code), { state: DRILL_FROM_NATIONAL })
    }
  }
  // #1137: a territory's story has no shape to zoom to, so the national map is drawn and says so.
  const noTerritoryMap = zoom && !grid.zoomed && TERRITORY_NAMES[zoom.stateCode] ? TERRITORY_NAMES[zoom.stateCode] : null
  const anyNone = quietCodes.some((c) => caseOf(c) === 'none')

  const listed = [...new Set([...byState.filter((s) => s.meetings > 0).map((s) => s.state_code), ...split.map((s) => s.state_code)])]
    .map((code) => ({ code, name: stateName(code), meetings: meetings.get(code) ?? 0, st: stanceBy.get(code) }))
    .sort((a, b) => speakersOf(b.st) - speakersOf(a.st) || b.meetings - a.meetings || a.name.localeCompare(b.name))
  const withMeetings = byState.filter((s) => s.meetings > 0).length
  // #1117: Jev's reading, only where it is served (public against at P >= 0.7; the refined disagreement rule).
  const leanStates = byMeetings ? [] : (stance ?? []).filter((s) => (s.public_against_meetings ?? 0) > 0 && speakersOf(s) === 0)
  const disagreeStates = (stance ?? []).filter((s) => hasDisagreement(s))
  // #1136, #1603: states banded by what officials did (no speakers, no public-against reading, at least one action),
  // using the filtered official-action counts from `stanceBy` (which prefers `byState` when served).
  const resolvedStance = [...stanceBy.values()]
  const officialStates = byMeetings
    ? []
    : resolvedStance.filter(
        (s) => speakersOf(s) === 0 && (s.public_against_meetings ?? 0) <= 0 && hasOfficialAction(s) && (meetings.get(s.state_code) ?? 0) > 0,
      )
  const hasOfficial = hasStance && !byMeetings && resolvedStance.some((s) => hasOfficialAction(s))
  const hasLean = hasStance && (leanStates.length > 0 || disagreeStates.length > 0 || hasOfficial)
  const tableStances = byMeetings ? STANCE_ORDER.filter((k) => k !== 'question') : STANCE_ORDER

  const divergentFeats = grid.feats.filter((f) => stanceBy.get(STATE_FIPS_TO_CODE[f.id] ?? '')?.readingDivergent)
  const shown = hover != null ? boxes[hover] : undefined
  const shownCode = shown?.code ?? null
  // The card (#1277, #2610): a state's tiles, west to east, are divided among its real passages in contiguous runs, so
  // moving across the state moves through its quotes, a small move keeps the recording playing, and the same tile always
  // shows the same quote. Desktop only.
  // #3197: Previous and Next on the map step through the state's quotes; a tile still opens on its own quote first.
  const shownList = !touch && shownCode ? preferSpoken(quotes?.get(shownCode) ?? []) : []
  const shownIdx = shown && shownCode ? (picked?.code === shownCode ? Math.min(picked.i, Math.max(0, shownList.length - 1)) : quoteRun(shownList.length, shown.rank, shown.stateCount)) : 0
  const quote = !touch && shown && shownCode ? (picked?.code === shownCode ? shownList[shownIdx] : quoteForTile(shownList, shown.rank, shown.stateCount)) : undefined
  if (shownCode && quote) lastShown.current.set(shownCode, shownIdx)
  const shownFeat = shownCode ? grid.feats.find((f) => STATE_FIPS_TO_CODE[f.id] === shownCode) : undefined
  // Autoplay only for the mouse, and not for a reader who asked for less motion or data: then the still image and a play button.
  const inlineVideo = keyNav.keyed || prefersStillMedia() ? 'click' : 'autoplay'
  // The card's state is the page the reader is on: no button to it, and the caption says so.
  const shownIsHere = shownCode && !onMapState ? isCurrentPage(href(shownCode), location.pathname, location.search) : false
  // The words for a state with meetings and no reading: the topic's "No AI reading yet" (#1200; guns: "No reading yet", #1237).
  const noReading = words ? words.unread.charAt(0).toLowerCase() + words.unread.slice(1) : 'not read yet'
  // One wording for the line under the map, the keyboard's announcement and the hover card (#1691).
  const countsOf = (code: string) => ({
    name: stateName(code),
    meetings: meetings.get(code) ?? 0,
    subject,
    sides: lineOf(stanceBy.get(code)),
    missing: hasStance ? (byMeetings ? noReading : 'no side known') : null,
    lean: hasStance ? leanLine(stanceBy.get(code)) : null,
  })
  const shareFor = (code: string) => {
    const sh = shareDraw && (meetings.get(code) ?? 0) > 0 ? noSideShares.get(code) : undefined
    return sh ? stateShareLine(stateName(code), sh, subject) : null
  }
  const countsFor = (code: string) => shareFor(code) ?? coverageCaseLine(stateName(code), caseOf(code), recorded.get(code), subject) ?? stateCountsLine(countsOf(code))
  const shownMeetings = shownCode ? meetings.get(shownCode) ?? 0 : 0
  const shownCounts = shownCode ? countsFor(shownCode) : null
  // The card's own line: nothing when the state has no counted meeting, even if it has a quote.
  const cardCounts = shownCode ? cardCountsLine(countsOf(shownCode)) : null
  const size = grid.step * 0.8
  const pad = grid.zoomed ? grid.step * 2 : 4
  const [fx0, fy0, fx1, fy1] = grid.zoomed ? grid.frame : [0, 0, W, H]
  const vbTuple: [number, number, number, number] = [fx0 - pad, fy0 - pad, fx1 - fx0 + pad * 2, fy1 - fy0 + pad * 2]
  const vb = vbTuple.join(' ')
  // #1690: the states whose drawn box is under 24px at a phone's width get a button under the map; the rest are tapped on the map.
  const pinPt = grid.zoomed && zoom?.pin ? albersPoint(zoom.pin.lon, zoom.pin.lat) : null
  // Desktop hover drill-down pill anchored right beside the hovered state (#1360) so clicking to drill down is unmistakable.
  // Not on one state's outline (#1811): the map is that state, and the card and the line under it offer the same click.
  const drillCueLabel = !touch && !grid.zoomed && shownCode && shownFeat && !shownIsHere ? `${stateName(shownCode)} · Click to drill down →` : null
  // #3221: in the page's slot (desktop) the drill-down line lives in the hover card beside the pointer, not as a badge on the map.
  const cueInCard = cardSlot && !touch
  const drillCue = drillCueLabel && shownFeat && !cueInCard ? layoutHoverBadge(shownFeat.bbox, vbTuple, drillCueLabel, grid.step) : null

  const summary =
    `Map of the United States drawn as small boxes in each state's shape. ${plural(withMeetings, 'state has', 'states have')} at least one meeting ${subject === 'a data center' || subject === 'data centers' ? 'whose records mention data centers' : `where ${subject} came up`}.` +
    (hasStance && split.length
      ? ` In ${plural(split.length, 'state', 'states')} the boxes are broken down by ${byMeetings ? `a reading of ${plural(speakersTotal, 'meeting', 'meetings')}` : `${plural(speakersTotal, 'speaker', 'speakers')} on record`}: ` +
        split.map((s) => `${stateName(s.state_code)}, ${lineOf(s)}`).join('; ') +
        '.'
      : '') +
    (leanStates.length
      ? ` In ${plural(leanStates.length, 'other state', 'other states')} a reading of the meetings found the public mostly opposed: ${leanStates.map((s) => stateName(s.state_code)).join(', ')}.`
      : '') +
    (disagreeStates.length
      ? ` In ${plural(disagreeStates.length, 'state', 'states')} a reading of the meetings found officials were for it and most public speakers against (see the data table): ${disagreeStates.map((s) => stateName(s.state_code)).join(', ')}.`
      : '') +
    (officialStates.length
      ? ` In ${plural(officialStates.length, 'state', 'states')} where the public didn't comment, lighter tints show what officials did (approved a project, or denied, paused or tabled it): ${officialStates.map((s) => stateName(s.state_code)).join(', ')}.`
      : '') +
    (divergentFeats.length ? ` Highlighted in orange, where the public and the voting officials took opposite sides: ${divergentFeats.map((f) => stateName(STATE_FIPS_TO_CODE[f.id] ?? '')).join(', ')}.` : '') +
    ' The data table below lists every state; its links open each state’s story.'

  // The desktop hover card (#1277): never over the map. On the home page it fills the slot in the text column under Start
  // (`cardSlot`); elsewhere it sits under the legend. One recording at a time; none on a phone.
  // A state with meetings and no quote still gets a card: its counts and the way in, no empty quote or chips (#1691).
  const showCard = !touch && shown && shownCode && (quote || shownMeetings > 0)
  const opener = shownCode ? (
    shownIsHere ? (
      <p className="map-hover-here">You’re reading the {stateName(shownCode)} story</p>
    ) : (
      onMapState ? (
        // #2304: the same as a click on the state: its counties, on this page.
        <button type="button" className="map-hover-open folio-link-btn" onClick={() => onMapState(shownCode)}>
          {keyNav.keyed ? `Press Enter to see ${stateName(shownCode)}'s counties` : `Click ${stateName(shownCode)} to see its counties`} <span aria-hidden="true">→</span>
        </button>
      ) : (
      // A real link, the same target as a click on the state (#1277).
      <Link to={href(shownCode)} state={DRILL_FROM_NATIONAL} className="map-hover-open">
        {keyNav.keyed ? `Press Enter to open the ${stateName(shownCode)} story` : `Click ${stateName(shownCode)} to open its story`} <span aria-hidden="true">→</span>
      </Link>
      )
    )
  ) : null
  const card =
    showCard && shownCode ? (
      quote ? (
        <QuoteCard
          className="map-hover-card"
          compact
          speakerFirst
          // #3057: a card with a quote leads with that meeting; the state's totals are the KPI row and the line under the map.
          counts={null}
          inlineVideo={inlineVideo}
          place={quote.place}
          date={quote.date}
          // #2609: in the wide column slot the passage is shown whole under the video, with the details beside it.
          layout={cardSlot ? 'media-meta-quote' : undefined}
          quote={cardSlot ? quote.text : excerptAroundMark(quote.text, MAP_CARD_EXCERPT_CHARS)}
          side={quote.side}
          speakerName={quote.speakerName}
          role={quote.role}
          item={quote.item}
          meeting={quote.meeting}
          stanceNote={quote.stanceNote ?? null}
          videoId={resolveVideoId(quote.videoId, quote.url)}
          audioUrl={quote.audioUrl ?? null}
          startSeconds={quote.startSeconds ?? startFromUrl(quote.url)}
          url={quote.url}
          sound={sound}
        >
          {opener}
        </QuoteCard>
      ) : (
        // #3089: in the wide slot the counts card keeps the video box (empty, saying so), so the card holds its shape.
        <QuoteCard className="map-hover-card" compact layout={cardSlot ? 'media-meta-quote' : undefined} counts={cardCounts} place="" quote="">
          {opener}
        </QuoteCard>
      )
    ) : null
  // #3197 (owner): Previous, Next and sound sit on the map under the state the card plays (the drill cue is above it), not
  // in the left column. The pill follows the state rested on for 250 ms; the pointer on it brings the card back to that
  // state, on the quote it was showing, so a state crossed on the way never takes the card. Home page (the slot) only.
  const pillFeat = cardSlot && !touch && card && restedCode ? grid.feats.find((f) => STATE_FIPS_TO_CODE[f.id] === restedCode) : undefined
  const restedList = restedCode ? preferSpoken(quotes?.get(restedCode) ?? []) : []
  const restedIdx = restedCode ? (picked?.code === restedCode ? picked.i : lastShown.current.get(restedCode) ?? 0) : 0
  const restedHasVideo = Boolean(restedList[restedIdx] && (resolveVideoId(restedList[restedIdx]!.videoId, restedList[restedIdx]!.url) || safeArchiveMediaUrl(restedList[restedIdx]!.audioUrl)))
  // #3295: the side of the quote the card shows: a speaker's own side; the meeting's public stance only for a passage with
  // no speaker side at all (a speaker who asked a question gets no chip, never the meeting's stance).
  const restedQuote = restedList[Math.min(restedIdx, Math.max(0, restedList.length - 1))]
  const restedSide = quoteCardSide(restedQuote?.side, restedQuote?.band)
  // #3221: the card's drill line names the rested state (the card follows it), with the same wording the badge had.
  const restedDrill = pillFeat && restedCode && !grid.zoomed && !(!onMapState && isCurrentPage(href(restedCode), location.pathname, location.search))
  const restedDrillLabel = restedDrill ? `${stateName(restedCode!)} · Click to drill down` : null
  // #3399 (owner, 2026-12-12): the rested state's meeting is an overlay popup beside the pointer, with Summary, Transcript and
  // Watch video buttons; the left column keeps the numbers card (and a counts-only card for a state with no quote).
  // #3494: the popup shows a still of the recording, not a player (YouTube's bot check showed in its place for logged-off
  // readers). The play badge, and a click on the image, open Watch video's page at the quote's moment, only when it exists.
  const popupLinks =
    pillFeat && restedQuote && restedCode
      ? meetingPopupLinks({ videoId: restedQuote.videoId, url: restedQuote.url, startSeconds: restedQuote.startSeconds ?? startFromUrl(restedQuote.url) })
      : null
  const popupVideoId = restedQuote ? resolveVideoId(restedQuote.videoId, restedQuote.url) : null
  const popupMeeting =
    popupLinks && restedQuote && restedCode ? (
      {
        card: (
          <QuoteCard
            className="map-hover-card"
            compact
            speakerFirst
            counts={null}
            thumbnailUrl={popupVideoId ? youtubeThumbnail(popupVideoId) : restedQuote.thumbnailUrl ?? null}
            playHref={popupLinks.watch}
            place={restedQuote.place}
            date={restedQuote.date}
            quote={excerptAroundMark(restedQuote.text, MAP_CARD_EXCERPT_CHARS)}
            side={restedQuote.side}
            speakerName={restedQuote.speakerName}
            role={restedQuote.role}
            item={restedQuote.item}
            meeting={restedQuote.meeting}
            stanceNote={restedQuote.stanceNote ?? null}
            videoId={popupVideoId}
            startSeconds={restedQuote.startSeconds ?? startFromUrl(restedQuote.url)}
            url={restedQuote.url}
          />
        ),
        links: popupLinks,
      }
    ) : null
  const quotePill = pillFeat && restedCode && (restedList.length > 0 || restedDrillLabel) ? (
    <MapQuoteControls
      meeting={popupMeeting}
      wrapRef={mapBoxRef}
      anchor={restedAnchor}
      drillLabel={restedDrillLabel}
      onDrill={() => {
        const i = firstBox.get(restedCode)
        if (i != null) onBox(i)
      }}
      step={restedIdx}
      total={restedList.length}
      onStep={(i) => setPicked({ code: restedCode, i })}
      sound={sound}
      onSound={toggleSound}
      showSound={!popupMeeting && inlineVideo === 'autoplay' && restedHasVideo}
      placeName={stateName(restedCode)}
      side={restedSide.side}
      sideSource={restedSide.source}
      onHold={() => {
        keepCard()
        holdRested()
        if (shownCode !== restedCode) {
          setPicked((p) => (p?.code === restedCode ? p : { code: restedCode, i: lastShown.current.get(restedCode) ?? 0 }))
          setHover(firstBox.get(restedCode) ?? null)
        }
      }}
    />
  ) : null
  // #3399: a state with a quote shows it in the popup; the column's card is only the counts-only one.
  const quoteCardShown = card && !(cardSlot && !touch && quote) && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      {card}
    </div>
  )
  const siteCardNode = placeSites && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      <SiteCard sites={placeSites} onClose={siteCard.close} />
    </div>
  )
  const cardShown = siteCardNode || quoteCardShown

  // A click (desktop) or a tap (phone, #1277: no card there) opens the state's story at once.
  const onBox = (i: number) => {
    const b = boxes[i]
    if (!b?.code) return
    if (onMapState) {
      if (!canDrill(b.code)) return
      // #2304: zoom into the state, then show its counties on this page; hold the zoomed frame until the map is swapped.
      const code = b.code
      if (plainDrill) {
        onDrillStart?.(code)
        onMapState(code)
        return
      }
      const svg = mapWrapRef.current?.querySelector<SVGSVGElement>('svg[data-national-grid]')
      drillThen(svg, { selector: `[data-state="${code}"]` }, () => {
        startTransition(() => onMapState(code))
        return new Promise<void>((resolve) => {
          const started = performance.now()
          const tick = () => {
            if (!svg?.isConnected || performance.now() - started > 3000) resolve()
            else window.requestAnimationFrame(tick)
          }
          window.requestAnimationFrame(tick)
        })
      })
      return
    }
    if (isCurrentPage(href(b.code), location.pathname, location.search)) {
      setHover(firstBox.get(b.code) ?? i)
      return
    }
    // The drill (#1552): the map zooms straight into the state, then its story opens. #2125: the zoom starts first, with no
    // hover re-render of the map's thousands of boxes ahead of it (that was a long task before the first frame), and the
    // story's chunk downloads while it runs, so the switch lands on the page and not on the route's loading fallback.
    const code = b.code
    const loaded = preloadStoryRoutes()
    onDrillStart?.(code)
    const svg = mapWrapRef.current?.querySelector<SVGSVGElement>('svg[data-national-grid]')
    drillThen(svg, { selector: `[data-state="${code}"]` }, () =>
      // The chunk is normally in by now. A transition keeps the zoomed map on screen until the route is ready, so the switch
      // never shows the route's "Loading Data story…" fallback (a slow network waits at most 1.5 s, then navigates anyway).
      // The promise holds the map at its zoomed frame until the route has swapped (drillThen restores it after).
      Promise.race([loaded, new Promise((r) => window.setTimeout(r, 1500))]).then(() => {
        startTransition(() => {
          void navigate(href(code), { state: DRILL_FROM_NATIONAL })
        })
        // Hold the zoomed frame until this map has left the page (the story replaced it), not for a fixed time: on a slow
        // device the switch can take longer than any fixed hold, and restoring early flashed the national map (#2125).
        return new Promise<void>((resolve) => {
          const started = performance.now()
          const tick = () => {
            if (!svg?.isConnected || performance.now() - started > 6000) resolve()
            else window.requestAnimationFrame(tick)
          }
          window.requestAnimationFrame(tick)
        })
      }),
    )
  }
  boxActs.current = {
    enter: (i) => {
      if (isDrilling() || finger.fingerNow()) return
      keepCard()
      keyNav.pointed()
      const c = boxes[i]?.code
      if (c) onStateHover?.(c)
      // #3057: a move to another tile of the same state and quote run changes nothing the card shows, so it does not re-render
      // the map (each hover redrew all 2,240 boxes and took 100 to 300 ms).
      const here = hover != null ? boxes[hover] : undefined
      const next = boxes[i]
      if (here && next && here.code && sameQuoteRun(quotes?.get(here.code)?.length ?? 0, here, next)) return
      setHover(i)
    },
    pick: onBox,
  }

  // Title and key (#1409): the most impactful finding the real counts support (utils/chartInsight), the description as caption.
  const stateTotal = byState.reduce((a, r) => a + Math.max(0, r.meetings), 0)
  const { total: mapTotal, unplaced } = mapMeetingTotals(stateTotal, totalMeetings)
  const topStates = [...byState].sort((a, b) => b.meetings - a.meetings).filter((r) => r.meetings > 0).slice(0, 2).map((r) => r.state ?? stateName(r.state_code))
  const subjectBare = subject.replace(/^an? /, '')
  const subjectPlural = subject.startsWith('a ') ? `${subjectBare}s` : subjectBare
  const officialsMeetings = officialsMeetingsFor({ stance, zoomedState: grid.zoomed && zoom ? zoom.stateCode : null, scopeTotal: officialsTotal })
  const leanSum = sumStances(split)
  const insight = pickInsight({
    subject: subjectPlural,
    place: grid.zoomed && zoom ? stateName(zoom.stateCode) : 'the United States',
    totalMeetings: grid.zoomed && zoom ? meetings.get(zoom.stateCode) ?? 0 : mapTotal,
    topPlaces: grid.zoomed ? [] : topStates,
    years: insightExtras?.years,
    heatByYear: insightExtras?.heatByYear,
    concern: insightExtras?.concern,
    officials: officialsMeetings > 0 ? { meetings: officialsMeetings } : undefined,
    lean: split.length > 0 && !grid.zoomed && !positionReading ? { unit: byMeetings ? 'meetings' : 'speakers', against: leanSum.speakers_against, for: leanSum.speakers_for, other: leanSum.speakers_neutral + leanSum.speakers_question } : undefined,
  }, { map: true })
  // #2592 (owner, 2026-12-08): on the home topic cards the title leads with the meeting count in large type, the nation's,
  // or the hovered state's while one is hovered; the same number as the panel's Meetings row. Story pages keep the finding.
  const hoverState = hover != null ? boxes[hover]?.code ?? null : null
  const countKpis = plainDrill ? nationalKpis(stateTotal, hoverState ? stateName(hoverState) : null, hoverState ? meetings.get(hoverState) ?? 0 : null) : null
  const countTitle = countKpis ? <MapMeetingKpis subject={subjectPlural} kpis={countKpis} /> : null
  // #3107: with the left panel's slot, the counts show there and the title row above the map is for screen readers only.
  const kpisInColumn = Boolean(countKpis && kpiSlot)
  const title = countTitle ?? (insight.kind === 'none' ? (subject === 'a data center' || subject === 'data centers' ? 'Meetings whose records mention data centers, by state' : `Meetings where ${subject} came up, by state`) : insight.title)
  // #2080: the question every colour is for or against, first.
  // #2247, #2264: say what the colour bands mean; a square is part of the state's shape, never one meeting.
  // #4780: when the scope's full meeting count exceeds the sum of state rows, say how many are placed vs unplaced.
  const unplacedNote =
    !pointLayer && !showSites && !grid.zoomed && unplaced > 0
      ? `${fmt(stateTotal)} placed in a state; ${fmt(unplaced)} ${unplaced === 1 ? 'meeting is' : 'meetings are'} not placed in a state, so ${unplaced === 1 ? 'it is' : 'they are'} not on the map.`
      : undefined
  const caption = pointLayer ? undefined : showSites ? (jobLayer ? 'American Job Centers, U.S. Department of Labor' : shelterLayer ? 'Shelters from open directories' : 'Data center sites from open inventories, by status') : unplacedNote
  const fullKey: LegendItem[] = positionReading ? topicReadingKey({ notChecked: positionReading.notChecked, divergence: positionReading.divergence, neutral: positionReading.neutral, question: positionReading.question, restrict, colourWords: positionReading.colourWords, sideWords: positionReading.sideWords }) : [
    ...(hasStance && split.length > 0 ? stanceMapKey.stances(words ? { ...LEGEND_LABEL, against: words.against, for: words.for, neutral: words.split } : byMeetings ? AI_LEGEND_LABEL : LEGEND_LABEL) : []),
    // #2275: no separate pink entry; those areas are drawn in the same red as Spoke against, and the note says why.
    ...(shareDraw
      ? shareKey(subject, { plain: boxes.some((b) => b.code && (meetings.get(b.code) ?? 0) > 0 && colorOf(b) === MEETINGS_NONE) })
      : [hasStance
        ? stanceMapKey.meetingsRamp(words ? `${missingLegend(words)} (darker = more meetings)` : byMeetings ? 'Meetings, not read yet (darker = more meetings)' : undefined)
        : stanceMapKey.meetingsRamp(subject === 'a data center' || subject === 'data centers' ? 'Meetings whose records mention data centers (darker = more meetings)' : `Meetings where ${subject} came up (darker = more meetings)`)]),
    ...(anyQuiet || anyNone ? [...(anyQuiet ? [stanceMapKey.quiet()] : []), ...(anyNone ? [stanceMapKey.noRecordings()] : [])] : [stanceMapKey.empty()]),
  ]
  // #2122 (owner, 2026-12-06): when the map draws sides, the grey 'no side known' scale leaves the key for
  // "How to read this map"; it stays in the key when it is the map's only colour scale.
  // #1137: the key names every colour drawn, the pills' included (a territory can be the only place with a colour).
  const drawnFills = new Set([...boxes.map(colorOf), ...pills.filter((p) => p.meetings > 0).map((p) => p.fill)])
  const anySide = Boolean(positionReading) || (hasStance && split.length > 0) || (hasLean && leanStates.length > 0)
  // #3077: the reads' key: the side rows only where drawn, and the no-side meetings ramp in place of "Unknown".
  const readsKey = layerPaint && !showSites ? { key: layerPaint.legend, reading: [] as LegendItem[] } : readsMode && !showSites ? withNoSideMeetings(splitCountyKey(readsDrawnKey(fullKey, drawnFills, restrict), true), shareOn ? shareKey(subject, { plain: drawnFills.has(MEETINGS_NONE) }) : meetingsNoSideKey(subject, maxNoSide)) : null
  const { key: legend, reading: readingKey } = readsKey ?? (siteBubblesOn ? { key: siteBubbles.length > 0 ? [pointLayer ? POINT_LAYERS[pointLayer].nationalKey : jobLayer ? JOB_STATE_BUBBLE_KEY : shelterLayer ? SHELTER_STATE_BUBBLE_KEY : STATE_BUBBLE_KEY] : [], reading: [] as LegendItem[] } : pointLayer ? { key: pointStateKey(pointLayer, points), reading: [] as LegendItem[] } : showSites ? { key: [...siteKey(siteMarks.map((m) => m.site)), ...(siteMarks.length > 1 ? [jobLayer ? JOB_CLUSTER_KEY : shelterLayer ? SHELTER_CLUSTER_KEY : CLUSTER_KEY] : [])], reading: [] as LegendItem[] } : splitCountyKey(fullKey, anySide))
  // #2675: domestic violence shelters are never mapped or counted, and the layer says so.
  const layerLine = shelterLayer && showSites ? [layerNote(choice), SHELTER_PRIVACY_NOTE].filter(Boolean).join(' ') : layerNote(choice)

  // #3112: Survey is one layer on its own: no locations switch.
  if (survey) return <SurveyMap data={survey} stateCode={zoom?.stateCode ?? null} controls={compareControl} onPickState={onMapState ? (c) => onMapState(c) : null} />

  const pointControls = pointLayer ? <PointLine layer={pointLayer} states={pointStates.data} stateCode={pointState} /> : compareControl

  return (
    // The map, its lines and its card: leaving all of them (not moving between them) hides the card and stops its recording.
    <div
      ref={mapWrapRef}
      className="map-fade-in"
      hidden={parked || undefined}
      aria-hidden={parked || undefined}
      onPointerDownCapture={finger.onPointerDownCapture}
      onMouseLeave={hideSoon}
      onMouseEnter={() => {
        keepCard()
        void preloadStoryRoutes()
        if (!grid.zoomed) prefetchCounties()
      }}
      {...keyNav.stageProps}
    >
      {/* #2706: the title takes the whole first row, so the layer toggle never jumps beside or under it as the hover title changes. */}
      <ChartFrame title={title} titleClassName={`basis-full min-w-0${kpisInColumn ? ' sr-only' : phoneTitleHidden ? ' max-md:sr-only' : ''}`} titleSupport={countTitle ? null : insight.support} caption={!showSites && !unplacedNote && insight.kind === 'none' && !positionReading?.question ? undefined : caption} legend={legend} controls={locationsOn && siteList.length > 0 ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations={jobLayer ? 'jobs' : shelterLayer ? 'shelters' : 'sites'} />}{!showSites && compareControl}</>) : cameraLayer ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="cameras" />}{pointControls}</>) : healthLayer ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="health" />}{pointControls}</>) : crashLayer ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="crashes" />}{pointControls}</>) : venueLayer ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="venues" />}{pointControls}</>) : stationKind ? (<>{<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="stations" />}{pointControls}</>) : compareControl}>
      <div
        ref={mapBoxRef}
        style={{ position: 'relative' }}
        onMouseMove={(e) => {
          if (mapBoxRef.current) pointerRef.current = pointInWrap(mapBoxRef.current, e.clientX, e.clientY)
        }}
      >
      {keyNav.sr}
      {!grid.zoomed && gridPending && (
        <div className="pointer-events-none absolute inset-0 z-10" data-testid="national-grid-skeleton">
          <MapSkeleton aspect={NATIONAL_MAP_ASPECT} />
        </div>
      )}
      <svg
        ref={svgRef}
        viewBox={vb}
        className="block h-auto w-full"
        style={grid.zoomed ? { maxHeight: 'min(60vh, 520px)' } : gridPending ? { visibility: 'hidden' } : undefined}
        data-national-grid={grid.zoomed ? undefined : gridPending ? 'building' : 'ready'}
        // The Data Center Story's national map is this one since #2042; the story's checks (drill-zoom, map-taps, hover-counts...) find it by data-map.
        data-map={grid.zoomed ? undefined : 'national'}
        data-grid-complete={grid.zoomed || drawn >= totalDots ? '' : undefined}
        data-zoom={grid.zoomed ? zoom?.stateCode : undefined}
        aria-label={grid.zoomed ? `Map of ${stateName(zoom!.stateCode)} drawn as small boxes${zoom?.pin ? `, with ${zoom.pin.name} marked` : ''}. ${summary}` : summary}
        {...keyNav.svgProps}
      >
        <NotCheckedPattern />
        {/* Zoomed (#1307): no county or town data for this map, so the state is its outline only, never a uniform box grid
            that looks like data. Hover shows its card; a click opens its story. */}
        {grid.zoomed && zoom && grid.feats[0] && (
          <path
            d={featPath(grid.feats[0])}
            data-state={zoom.stateCode}
            data-active={shownCode ? '' : undefined}
            fill={showSites ? HOUSE_THEME.neutral : stanceBy.get(zoom.stateCode)?.readingNotChecked ? NOT_CHECKED.fill : stanceBy.get(zoom.stateCode)?.readingFill ? zoomFill(stanceBy.get(zoom.stateCode)!) : shownCode ? '#e7e5e4' : '#f5f5f4'}
            stroke="#57534e"
            strokeWidth={grid.step * 0.12}
            strokeLinejoin="round"
            style={{ cursor: 'pointer' }}
            onMouseEnter={
              touch
                ? undefined
                : () => {
                    if (finger.fingerNow()) return
                    keepCard()
                    keyNav.pointed()
                    setHover(firstBox.get(zoom.stateCode) ?? null)
                  }
            }
            onClick={() => {
              const i = firstBox.get(zoom.stateCode)
              if (i != null) onBox(i)
            }}
          />
        )}
        {/* #2253: in the national sites view each state is a plain light shape (the Data explorer's bubble base). */}
        {siteBubblesOn &&
          grid.feats.map((f) => {
            const code = STATE_FIPS_TO_CODE[f.id]
            const muted = !!shownCode && code !== shownCode
            return (
              <path
                key={f.id}
                d={featPath(f)}
                data-state={code}
                fill={code && code === shownCode ? '#e2e8f0' : '#f8fafc'}
                opacity={muted ? 0.7 : 1}
                style={{ cursor: touch || !code ? undefined : 'pointer' }}
                onMouseEnter={
                  touch || !code
                    ? undefined
                    : () => {
                        const i = firstBox.get(code)
                        if (i != null) boxEnter(i)
                      }
                }
                onClick={() => {
                  const i = code ? firstBox.get(code) : undefined
                  if (i != null) boxPick(i)
                }}
              />
            )
          })}
        {!grid.zoomed && !siteBubblesOn && (
          <NationalBoxGrid
            boxes={boxes}
            drawn={drawn}
            size={size}
            step={grid.step}
            meetings={meetings}
            shownCode={shownCode}
            highlight={highlight}
            hover={hover}
            touch={touch}
            colorOf={colorOf}
            caseOf={caseOf}
            onEnter={boxEnter}
            onPick={boxPick}
          />
        )}
        {/* State outlines over the boxes (#1103), so neighbouring states read as separate shapes. */}
        <g fill="none" stroke="#57534e" strokeOpacity={0.55} strokeWidth={grid.step * 0.066} strokeLinejoin="round" pointerEvents="none">
          {grid.feats.map((f) => (
            <path key={f.id} d={featPath(f)} />
          ))}
        </g>
        {/* Divergence (#2038): an orange outline on a white halo and a soft tint over each state where the public and the voting
            officials took opposite sides. Never drawn without those real readings. */}
        {divergentFeats.length > 0 && (
          <g fill="none" strokeLinejoin="round" pointerEvents="none" data-divergence-overlay="">
            {divergentFeats.map((f) => (
              <g key={f.id} data-divergent={STATE_FIPS_TO_CODE[f.id]}>
                <path d={featPath(f)} fill={DIVERGENCE_COLORS.tint} fillOpacity={DIVERGENCE_COLORS.tintOpacity} stroke="#ffffff" strokeWidth={grid.step * 0.42} />
                <path d={featPath(f)} stroke={DIVERGENCE_COLORS.stroke} strokeWidth={grid.step * 0.24} />
              </g>
            ))}
          </g>
        )}
        {/* The hovered (or keyboard-chosen) state's outline, raised: dark and thick over everything else (#1277). */}
        {shownFeat && (
          <path d={featPath(shownFeat)} fill="none" stroke="#1c1917" strokeWidth={grid.step * 0.2} strokeLinejoin="round" pointerEvents="none" data-active-outline="" />
        )}
        {/* On-map drill-down cue (#1360): non-blocking pill anchored to the hovered state on desktop; navy, never the stance teal (#1687). */}
        {drillCue && drillCueLabel && (
          <g pointerEvents="none" data-hover-drill-cue="">
            <rect
              x={drillCue.x}
              y={drillCue.y}
              width={drillCue.width}
              height={drillCue.height}
              rx={drillCue.rx}
              fill={SERIES_COLOR}
              stroke="#ffffff"
              strokeWidth={Math.max(1.5, grid.step * 0.16)}
            />
            <text
              x={drillCue.textX}
              y={drillCue.textY}
              textAnchor="middle"
              dominantBaseline="central"
              fill="#ffffff"
              style={{ fontSize: drillCue.fontSize, fontWeight: 700, fontFamily: "'Source Sans 3', system-ui, sans-serif" }}
            >
              {drillCueLabel}
            </text>
          </g>
        )}
        {/* Data center sites (#2233, #2245): every mapped site on plain states; close ones in one numbered bubble. */}
        {siteBubblesOn ? (
          <StateSiteBubbles
            bubbles={siteBubbles}
            unit={grid.step}
            nameOf={stateName}
            onEnter={
              touch
                ? undefined
                : (code) => {
                    const i = firstBox.get(code)
                    if (i != null) boxEnter(i)
                  }
            }
            onPick={(code) => {
              const i = firstBox.get(code)
              if (i != null) boxPick(i)
            }}
          />
        ) : (
          siteMarks.length > 0 && <SiteMarks onPick={siteCard.pick} onHover={touch ? undefined : siteCard.hover} marks={siteMarks} unit={grid.step * 0.7} near={5.2} />
        )}
        {pointLayer && pointState && <PointMarks layer={pointLayer} marks={points} unit={pointUnit * 7} onPick={(m) => setPointStreet(streetFocus(m, pointGroups.zoom))} />}
        {/* The asked city (#1285), at the coordinate its meeting record holds: the map's most prominent mark. */}
        {pinPt && zoom?.pin && (
          <g pointerEvents="none" data-pin={zoom.pin.name}>
            <circle cx={pinPt[0]} cy={pinPt[1]} r={grid.step * 1.4} fill={SERIES_COLOR} stroke="#fff" strokeWidth={grid.step * 0.3} />
            <circle cx={pinPt[0]} cy={pinPt[1]} r={grid.step * 0.35} fill="#fff" />
            <text
              x={pinPt[0] + grid.step * 1.6}
              y={pinPt[1]}
              dominantBaseline="central"
              style={{ fontSize: grid.step * 2.1, fontWeight: 700, fill: '#0f172a', stroke: '#fff', strokeWidth: grid.step * 0.6, paintOrder: 'stroke', strokeLinejoin: 'round' }}
            >
              {zoom.pin.name}
            </text>
          </g>
        )}
      </svg>
      {quotePill}
      {pointLayer && <PointStatus layer={pointLayer} query={pointState ? pointGroups : pointStates} scopeLabel={pointState ? stateName(pointState) : 'the United States'} drawn={pointState ? points.length : siteBubbles.length} />}
      {pointLayer && pointState && pointStreet && <PointStreet layer={pointLayer} stateCode={pointState} scopeLabel={stateName(pointState)} focus={pointStreet} onBack={() => setPointStreet(null)} />}
      {noTerritoryMap && (
        <p className="mt-1 text-xs text-stone-600" data-no-territory-map="">
          {`No map of ${noTerritoryMap} is available yet, so the whole country is shown. ${noTerritoryMap}: ${plural(meetings.get(zoom!.stateCode) ?? 0, 'meeting', 'meetings')} on record.`}
        </p>
      )}
      <TerritoryPills pills={pills} onPick={onPill} current={highlight ?? null} />
      {grid.zoomed && (
        <p className="mt-1 text-xs text-stone-600" data-zoom-note="">
          {`${stateName(zoom!.stateCode)}: ${plural(meetings.get(zoom!.stateCode) ?? 0, 'meeting', 'meetings')} on record. These meetings aren't mapped by county or town yet, so the state is drawn as its outline.`}
          {zoom?.pin ? ` ${zoom.pin.name} is marked.` : zoom?.note ? ` ${zoom.note}` : ''}
        </p>
      )}

      </div>
      </ChartFrame>
      {cardSlot && cardShown ? createPortal(cardShown, cardSlot) : null}
      {kpisInColumn && countKpis && <MapKpisInColumn slot={kpiSlot} kpis={countKpis} subject={subjectPlural} sides={sides ? sides(hoverState, hoverState ? stateName(hoverState) : null) : null} />}

      {/* Not a live region: it changes on every pointer move. Keyboard and screen readers use the data table. */}
      {/* #2518: with nothing hovered the line (a count and a hover hint) is not drawn; the legend and the card say it. */}
      {(shown && shownCode) || (grid.zoomed && zoom) ? (
      <p className="mt-1 text-xs leading-snug text-stone-600" aria-live="off">
        {shown && shownCode ? (
          <>
            {`${shownCounts} `}
            {shownIsHere ? (
              'You’re reading its story.'
            ) : touch ? (
              onMapState ? 'Tap a state to see its counties.' : 'Tap a state to open its story.'
            ) : (
              <strong className="font-semibold text-teal-800">{onMapState ? `Click ${stateName(shownCode)} to see its counties →` : `Click ${stateName(shownCode)} to open its story →`}</strong>
            )}
          </>
        ) : grid.zoomed && zoom ? (
          <>
            {`${stateName(zoom.stateCode)}: ${plural(meetings.get(zoom.stateCode) ?? 0, 'meeting', 'meetings')} ${subject === 'a data center' || subject === 'data centers' ? 'whose records mention data centers' : `where ${subject} came up`}${lineOf(stanceBy.get(zoom.stateCode)) ? `; ${lineOf(stanceBy.get(zoom.stateCode))}` : ''}. `}
            {touch ? 'Tap the map to open its story.' : <strong className="font-semibold text-teal-800">Hover to hear what was said · click to open its story →</strong>}
          </>
        ) : null}
      </p>
      ) : null}

      {!cardSlot && cardShown}
      {/* Compact under the map (#1187) so the first screen keeps room for Browse topics: the method note sits with the
          data table. No "(AI reading)" in visible labels (owner, #1277): the method note below names the classifier. */}
      {layerLine && <p className="stance-note" data-layer-note={choice.layer}>{layerLine}</p>}
      {pointLayer && (points.length > 0 || siteBubbles.length > 0) && <PointCredit layer={pointLayer} />}
      {siteMarks.length > 0 && (jobLayer ? <p className="stance-note"><SiteCreditLine sites={siteMarks.map((m) => m.site)} /></p> : <p className="stance-note" data-site-credit="">{siteCredit(siteMarks.map((m) => m.site))}</p>)}
      <details className="mt-1 text-xs text-stone-700">
        <summary className="cursor-pointer text-stone-600">How to read this map · data table</summary>
        {readingKey.length > 0 && (
          <ul aria-label="More of the key" className="stance-map-reading-key">
            {readingKey.map((it) => (
              <li key={it.key}>
                <Swatch item={it} />
                <span>{it.label}</span>
              </li>
            ))}
          </ul>
        )}
        {readingNotes}
        {hasStance && (
          <p className="mt-1 text-xs text-stone-500">
          {byMeetings
            ? split.length > 0
              ? `Broken down by a reading of ${plural(speakersTotal, 'meeting', 'meetings')} in ${plural(split.length, 'state', 'states')}; other states show meetings only.`
              : silentTotal > 0
                ? `In the ${plural(silentTotal, 'meeting', 'meetings')} read, the public didn't speak on it; states show meetings only.`
                : 'These meetings have not been read yet; states show meetings only.'
            : split.length > 0
              ? `Broken down by ${plural(speakersTotal, 'speaker', 'speakers')} on record in ${plural(split.length, 'state', 'states')}; other states show meetings only.`
              : 'No speaker positions on record yet; states show meetings only.'}
          {hasLean || (byMeetings && split.length > 0) ? ' Each meeting is read by a classifier from its transcript; these are not counted speakers.' : ''}
          {officialStates.length > 0 ? (
            // #1136: not a legend entry (the legend keeps its four colours): the two lighter tints, explained here.
            <span data-testid="official-action-note">
              {' '}
              {OFFICIAL_ACTION_NOTE_LABEL}, a lighter tint shows what officials did:{' '}
              <span aria-hidden="true" style={{ width: 9, height: 9, borderRadius: 2, background: OFFICIAL_COLORS.official_for, display: 'inline-block', verticalAlign: 'middle' }} /> approved
              a project;{' '}
              <span aria-hidden="true" style={{ width: 9, height: 9, borderRadius: 2, background: OFFICIAL_COLORS.official_against, display: 'inline-block', verticalAlign: 'middle' }} /> denied,
              paused or tabled it. Discussed with no action stays grey.
            </span>
          ) : null}
          {words ? `${split.length > 0 ? ` ${SPLIT_NOTE}` : ''} Grey: ${missingLegend(words).charAt(0).toLowerCase()}${missingLegend(words).slice(1)}.${words.forMeans ? ` ${words.forMeans}.` : ''}` : ''}
        </p>
        )}

        {listed.length === 0 ? (
          <p className="mt-1 text-stone-500">No meetings found.</p>
        ) : (
          <div className="mt-1 max-h-64 overflow-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr>
                  <th scope="col" className="py-1 pr-2">State</th>
                  <th scope="col" className="py-1 pr-2">Meetings</th>
                  {hasStance &&
                    tableStances.map((k) => (
                      <th key={k} scope="col" className="py-1 pr-2">
                        {words ? (k === 'neutral' || k === 'question' ? words.split : words[k]) : (byMeetings ? AI_STANCE_LABEL : STANCE_LABEL)[k]}
                      </th>
                    ))}
                  {hasStance && words && <th scope="col" className="py-1 pr-2">{words.silent}</th>}
                  {hasLean && (
                    <>
                      {!byMeetings && <th scope="col" className="py-1 pr-2">Meetings where the public was mostly against</th>}
                      <th scope="col" className="py-1 pr-2">Meetings where officials were for it and most public speakers against</th>
                      {hasOfficial && (
                        <>
                          <th scope="col" className="py-1 pr-2">No public comment: officials approved (meetings)</th>
                          <th scope="col" className="py-1 pr-2">No public comment: officials denied, paused or tabled (meetings)</th>
                        </>
                      )}
                    </>
                  )}
                </tr>
              </thead>
              <tbody>
                {listed.map((r) => (
                  <tr key={r.code} className="border-t border-stone-200">
                    <td className="py-1 pr-2">
                      <Link to={href(r.code)} state={DRILL_FROM_NATIONAL} className="text-teal-800 underline">
                        {r.name}
                      </Link>
                    </td>
                    <td className="py-1 pr-2">{fmt(r.meetings)}</td>
                    {hasStance &&
                      tableStances.map((k) => (
                        <td key={k} className="py-1 pr-2">
                          {r.st && (speakersOf(r.st) > 0 || (r.st.meetings ?? 1) > 0) ? fmt(stanceCount(r.st, k)) : '—'}
                        </td>
                      ))}
                    {hasStance && words && <td className="py-1 pr-2">{r.st ? fmt(Math.max(0, r.st.silent_meetings ?? 0)) : '—'}</td>}
                    {hasLean && (
                      <>
                        {!byMeetings && <td className="py-1 pr-2">{fmt(r.st?.public_against_meetings ?? 0)}</td>}
                        <td className="py-1 pr-2">{fmt(r.st?.disagreement_meetings ?? 0)}</td>
                        {hasOfficial && (
                          <>
                            <td className="py-1 pr-2">{fmt(r.st?.official_action_for_meetings ?? 0)}</td>
                            <td className="py-1 pr-2">{fmt(r.st?.official_action_against_meetings ?? 0)}</td>
                          </>
                        )}
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </details>
    </div>
  )
}

export default memo(StoryStatesMap)
