import { usePublishHoverPlace } from './homePlaceHover'
import { calloutPlacement, calloutKpis } from './calloutPlacement'
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useMapCounty } from '../../hooks/useMapDrill'
import { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, albersPoint, featAt, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { fetchDataCenterPositions } from '../../api/dataCenters'
import { countyFillWithLocations } from './locationsLayer'
import { fetchDataCenterSites } from '../../api/dataCenters'
import { activeSiteCount } from '../../utils/homeSignals'
import { HOME_CARD_QUERY } from '../../utils/homeWindow'
import { dataCenterSitePointsQuery, stateSitePointsQuery } from '../stance/sitePointsQuery'
import { fetchTopicPlaces, type TopicCompare, type TopicDivergence, type TopicSurveyMap, type TopicNeutral, type TopicSide } from '../../api/topics'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { restrictsTopic } from '../../utils/propositionColor'
import MapMeetingKpis, { MapKpisInColumn, countyKpiCount, drilledKpis, nationalKpis } from './MapMeetingKpis'
import { calloutQuestion } from './calloutQuestion'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { sumStances, speakersOf } from '../../utils/boxSplit'
import { MAP_MIN_LABEL_PX, labelUnits } from '../../utils/mapFit'
import { excerptAroundMark } from '../../lib/highlight'
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion'
import { useMapKeyboard } from '../../hooks/useMapKeyboard'
import { isTouchOnly, prefersStillMedia } from '../../utils/touchOnly'
import { COUNTRY_FRAME, type ViewBox } from '../../utils/heroZoom'
import { quoteStanceNote, type TopicPositions } from '../../utils/topicPositions'
import { countyPlaceNames, loadCountyPassages, stayPutCounty } from './countyPassage'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import MapSkeleton, { NATIONAL_MAP_ASPECT } from '../stance/MapSkeleton'
import LayerSwitch from '../stance/LayerSwitch'
import RulesLayerFrame from '../stance/RulesLayerFrame'
import { PointCredit, PointLine, PointMarks, PointStatus, PointStreet } from '../stance/PointLayer'
import { POINT_LAYERS, pointLayerOf, pointMarks, pointStateBubbles, pointStateKey, streetFocus, usePointGroups, usePointStates, type StreetFocus } from '../stance/pointLayers'
import { useRuleAreas } from '../../api/rentalRules'
import type { StationKind } from '../../api/publicSafetyStations'
import SurveyMap from '../stance/SurveyMap'
import SiteMarks, { StateSiteBubbles } from '../stance/SiteMarks'
import SiteCard, { useSiteCard, useTopicPlaceSites } from '../stance/SiteCard'
import { isHelpSite } from '../../lib/helpSitePopup'
import QuoteCard from '../stance/QuoteCard'
import { MAP_CARD_EXCERPT_CHARS, resolveVideoId, safeArchiveMediaUrl, startFromUrl } from '../stance/quoteCardUtils'
import { useMapCardSlot } from '../stance/MapCardSlot'
import { splitCountyKey, withNoSideMeetings } from '../stance/countyMapKey'
import { RENTALS_SLUG, layerNote, locationTopicSlug, ownLayer, parseLayer, resolveLayer, type PickableLayer } from '../stance/mapLayer'
import { mergePositionPlaces, stateHasRecord } from '../stance/positionPlaces'
import { JOB_STATE_BUBBLE_KEY, SHELTER_STATE_BUBBLE_KEY, STATE_BUBBLE_KEY, drawableSites, featCentre, layerClusterKey, noMapLocationLine, siteCredit, siteLayerKey, spreadBubbles, stateSiteBubbles, toJobSite, toShelterSite, type MapSite } from '../stance/siteMarkers'
import { fetchShelterPoints } from '../../api/shelters'
import { fetchJobResourcePoints } from '../../api/jobResources'
import { STREET_OUTLINES_CREDIT } from '../stance/siteDetails'
import { OUTLINE_KEY_LABEL, OUTLINE_STROKE } from '../stance/siteStreet'

// #2563: the street drill loads Leaflet only when a reader opens it, so the home page's first load stays light.
const SiteStreetMap = lazy(() => import('../stance/SiteStreetMap'))
import { rollUpCounties } from '../stance/countyRollup'
import { scopeMark } from './scopeMark'
import { useSearchParams } from 'react-router-dom'
import { featPath, stateMapTopologyQuery, type StateMarker, type StateQuote, type StateStance } from './StoryStatesMap'
import { DIVERGENCE_COLORS, NOT_CHECKED, areaReading, divergentAreas, readingColor, readingDivided, readingLine, countyReadingKey, type PlaceReadingFields, type SideWords } from './readingKey'
import SideReasons from './SideReasons'
import { sideReasonsView } from './sideReasons'
import { cardCountsLine, stateCountsLine } from './stateCountsLine'
import NotCheckedPattern from './NotCheckedPattern'
import { useFlyingFrame } from './useFlyingFrame'
import {
  COUNTY_LIGHT,
  acrossStateNote,
  areaSlotColours,
  calloutFor,
  countsSlotColours,
  countyFills,
  solidColour,
  threeColour,
  drilledMode,
  countySourceNote,
  countyMeasures,
  fitFrame,
  rankOf,
  sideRowWords,
  stateSided,
  stateSlotColours,
  stateLean,
  leanColour,
  type AreaMeasure,
  COUNTY_LOADING,
  drilledCountyFill,
  meetingsKey,
  meetingsNoSideKey,
  meetingsShade,
  MEETINGS_RAMP,
  MEETINGS_NONE,
  shareBasis,
  noSideCountyFill,
  areaShare,
  shareFill,
  shareKey,
  shareLine,
  shareScale,
  sharesServed,
  recordedCountyShares,
  type AreaShare,
  isSideless,
} from './shapeMeasure'
import type { PlaceCount } from '../stance/StoryCountyMap'
import type { ShapeReads } from '../../hooks/useQuestionReads'
import ReadsSummary from './ReadsSummary'
import HowCalculated from '../stance/HowCalculated'
import { readsAreaLine, readsAreaReading, readsBasis, readsCountyReadings, readsMeasure, readsDrawnKey, readsHeadline, readsPassages, sidesKpi, spokePassages, spokeWithin, spokeQuotes, withQuestion, withSpokeControl } from './questionReads'
import { LAYER_BASE, layerPaint, spokePaint, voteEvidence, type VoteEvidence } from './compareLayers'
import VoteCard from './VoteCard'
import { meetingPopupLinks } from './meetingPopupLinks'
import MapQuoteControls, { cardSide, pointerCardReading, pointInWrap, useCardSound, type Point } from './MapQuoteControls'

const AR = COUNTRY_FRAME[2] / COUNTRY_FRAME[3]
/** #2605: the numbers card over the map (`md:w-56`, 224 px), its `right-2` offset (8 px) and an 8 px gap. */
const CALLOUT_OVER_MAP_PX = 224 + 8 + 8
/** #2594: half the width (map units) of the frame a clicked site is zoomed to. */
const SITE_ZOOM_HALF = 12
const fmt = (n: number) => n.toLocaleString('en-US')
const plural = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`
const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const countiesTopoQuery = { queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60 }

/** A state's places query (the one the drilled map reads), shared so the squares can warm it on hover. */
export const statePlacesQuery = (topicId: number, code: string, side: TopicSide, proposition?: string) => ({
  queryKey: ['topic-story', topicId, 'places', code, side, proposition ?? ''],
  queryFn: () => fetchTopicPlaces(topicId, code, { side, ...(proposition ? { proposition } : {}) }),
  staleTime: 5 * 60_000,
})
/** Fetches what the drilled map needs (the county shapes and the state's places) before it is asked for, so a click shows no skeleton. */
export function warmStateMap(qc: QueryClient, o: { topicId: number; side: TopicSide; proposition?: string }, code: string): void {
  void qc.prefetchQuery(countiesTopoQuery)
  void qc.prefetchQuery(statePlacesQuery(o.topicId, code, o.side, o.proposition))
}
/** #2593: how long the pointer rests on a county before its passage is asked for. */
// #2975: long enough that passing over counties on the way to the card in the left column doesn't change it.
const COUNTY_PASSAGE_DEBOUNCE_MS = 250
/** #2665: the county numbers beside the state's total: they add up, or the gap is said (meetings with no county on record). */
export function countySumNote(state: string, total: number, sum: number): string {
  if (sum === total) return `The county numbers add up to ${state}'s ${total.toLocaleString('en-US')} meetings.`
  if (sum < total) return `${(total - sum).toLocaleString('en-US')} of ${state}'s ${total.toLocaleString('en-US')} meetings have no county on record (a state body, or a place we could not place), so the counties add up to ${sum.toLocaleString('en-US')}.`
  return `The counties add up to ${sum.toLocaleString('en-US')}, more than ${state}'s ${total.toLocaleString('en-US')}.`
}
const countyName = (n: string) => (/county|parish|borough|city/i.test(n) ? n : `${n} County`)

interface Props {
  topicId: number
  /** The state the map is drilled into (the URL's `map_state`, else the story's state), or null for the whole country. */
  mapState: string | null
  /** A click on a state drills into it; null goes back to the country. */
  onMapState: (stateCode: string | null) => void
  byState: StateMarker[] | null | undefined
  stance?: StateStance[] | null
  stanceLoading?: boolean
  quotes?: Map<string, StateQuote[]>
  subject: string
  positions?: TopicPositions
  positionReading?: { notChecked: boolean; divergence?: TopicNeutral | null; neutral?: TopicNeutral; question?: string | null; proposition?: string | null; colourWords?: ColourWords | null; sideWords?: SideWords | null } | null
  side: TopicSide
  compare: TopicCompare
  neutral: TopicNeutral
  officialsValidated: boolean
  divergence?: TopicDivergence | null
  proposition?: string
  compareControl?: ReactNode
  /** #3112: the survey the drilled map draws while Compare is on Survey; it replaces the meeting map. */
  survey?: TopicSurveyMap | null
  readingNotes?: ReactNode
  cardSlot?: HTMLElement | null
  /** #3107: the home page's left panel top: the meeting counts show there on a wide screen, and the map keeps them for screen readers. */
  kpiSlot?: HTMLElement | null
  siteLayer?: boolean
  /** #3077: the checked Claude meeting reads for the drilled state: the counties are coloured, described and quoted from
   *  them, never from Jev (#3044). */
  reads?: ShapeReads | null
  /** #2431: the topic's slug; only data centers read the speaker positions and show sites. */
  topicSlug?: string
  /** #2431: a license plate reader topic offers its camera locations layer. */
  cameraLayer?: boolean
  /** #2960: the Access to health care story: the switch offers Health center locations, drawn as clustered pins. */
  healthLayer?: boolean
  /** #4022: the Traffic safety story's locations layer, clustered deadly road crashes. */
  crashLayer?: boolean
  /** #3978: the Entertainment story's locations layer, clustered music venues and parks. */
  venueLayer?: boolean
  /** #4220: the Fire and EMS or Police staffing story: the switch offers Stations of this kind, drawn as clustered pins. */
  stationKind?: StationKind | null
  /** #3478: Homelessness and shelters shows shelter points from /api/homeless-resources/shelter-points. */
  shelterLayer?: boolean
  /** #3478: Jobs and workforce shows American Job Center points from /api/job-resources/points. */
  jobLayer?: boolean
  /** #2431: the camera starts on the whole country and flies in (the squares just gave way to this map). */
  flyIn?: boolean
  /** #2431: the camera has landed (also called when it needs no flight). */
  onSettled?: () => void
  /** #2433: the city the page is scoped to; with it, its county is outlined and its town marked on the drilled state. */
  scopeCity?: string | null
  /** #2544: the drilled state is the page's own place, so the numbers card may sit in the text column under Start. */
  calloutInSlot?: boolean
  /** The what-happens-next rows (#2484), drawn in the drilled state's right-hand place card. */
  kpis?: ReactNode
  highlight?: string | null
  onDrillStart?: (stateCode: string) => void
  href: (stateCode: string) => string
}

interface Hover {
  kind: 'state' | 'county'
  id: string
}

/**
 * #2420: the home page's data-centers map, national to state, as ONE shape map in one SVG, like the Data Explorer. State
 * shapes nationally, filled by the topic's reading; a click flies the camera (one eased van Wijk flight, `useFlyingFrame`) into
 * the state's counties, filled by the same reading (`shapeMeasure`), and back out the same way. A callout card gives the place,
 * the real headline number and its rank. Where a state's readings can't be placed on any county the state keeps its national
 * colour as one shape and the note says so; the towns view shows only when nothing at all can be coloured.
 */
/**
 * #3491 (owner: "The state outline grey is very hard to see"): on a drilled map only a neighbour's fill fades (#2658,
 * `fade` is its usual opacity); its border is drawn at a strength you can see. The drilled state itself hides under its
 * counties (its dark border is drawn above them, `data-state-outline`). The national map keeps its hover dimming.
 */
export function stateStrokeStyle(code: string, mapState: string | null, countyLevel: boolean, fade: number) {
  if (!mapState) return { strokeOpacity: 0.55, strokeWidth: 0.8, opacity: fade, fillOpacity: undefined }
  if (code === mapState) return { strokeOpacity: 0.55, strokeWidth: 0.8, opacity: countyLevel ? 0 : 1, fillOpacity: undefined }
  return { strokeOpacity: 0.8, strokeWidth: 1, opacity: 1, fillOpacity: fade }
}

export default function HomeShapeMap(pIn: Props) {
  // #1458: keep the drawn shapes while the next topic's stance is on its way, instead of dropping to a skeleton.
  const heldShape = useRef(pIn)
  const drawnShape = useRef(false)
  if (!pIn.stanceLoading) {
    heldShape.current = pIn
    drawnShape.current = true
  }
  const p = pIn.stanceLoading && drawnShape.current ? { ...heldShape.current, ...pIn, stance: heldShape.current.stance, stanceLoading: false, byState: pIn.byState ?? heldShape.current.byState } : pIn
  const { topicId, mapState, onMapState, subject, stance, byState, quotes } = p
  const slot = useMapCardSlot(p.cardSlot ?? null)
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  const reduced = usePrefersReducedMotion()
  const touch = isTouchOnly()
  const qc = useQueryClient()
  const [layerParams, setLayerParams] = useSearchParams()
  // #3102: short-term rentals offers where a place's own law allows them, in a state where one has been read.
  const rulesTopic = p.topicSlug === RENTALS_SLUG
  const rules = useRuleAreas(mapState, rulesTopic)
  const requestedLayer = ownLayer(parseLayer(layerParams), p.shelterLayer ? 'shelters' : p.jobLayer ? 'jobs' : p.cameraLayer ? 'cameras' : p.healthLayer ? 'health' : p.crashLayer ? 'crashes' : p.venueLayer ? 'venues' : p.stationKind ? 'stations' : rulesTopic ? 'rules' : p.siteLayer ? 'sites' : null)
  const onLayer = (l: PickableLayer) =>
    setLayerParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.set('layer', l)
        return next
      },
      { replace: true },
    )
  const svgRef = useRef<SVGSVGElement>(null)
  const mapBoxRef = useRef<HTMLDivElement>(null)
  // #2436: the map's drawn width in pixels, so bubble sizes, counts and names are set in real pixels (as on the story map).
  const [drawnW, setDrawnW] = useState(0)
  // The svg appears only once the shapes are ready, so the width is read after every render (a state change only when it moved).
  // eslint-disable-next-line react-hooks/exhaustive-deps -- guarded: sets state only when the width moved
  useEffect(() => {
    const w = svgRef.current?.getBoundingClientRect().width ?? 0
    if (Math.abs(w - drawnW) > 1) setDrawnW(w)
  })
  useEffect(() => {
    const onResize = () => setDrawnW(svgRef.current?.getBoundingClientRect().width ?? 0)
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])
  // #4254: the county the address opens. While nothing is pointed at, the map, its figures and the numbers card speak for it.
  const openCounty = useMapCounty(mapState)
  const [pointed, setHover] = useState<Hover | null>(null)
  const hover = useMemo<Hover | null>(() => pointed ?? (openCounty.county ? { kind: 'county', id: openCounty.county } : null), [pointed, openCounty.county])
  const siteCard = useSiteCard()
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const keepCard = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }
  const hideSoon = () => {
    // #3077: a tap has no "leave": on a touch screen the tapped county stays chosen until another is tapped.
    if (touch) return
    keepCard()
    hideTimer.current = setTimeout(() => setHover(null), 400)
  }
  useEffect(() => keepCard, [])
  // The state the county layer shows: the drilled one, kept while the camera flies back out so the counties fade, not vanish.
  const [lastState, setLastState] = useState<string | null>(mapState)
  useEffect(() => {
    if (mapState) setLastState(mapState)
  }, [mapState])
  const shownState = mapState ?? lastState
  useEffect(() => setHover(null), [mapState])

  const { data: statesTopo, isError: statesFailed, refetch } = useQuery(stateMapTopologyQuery)
  const { data: countiesTopo } = useQuery({ ...countiesTopoQuery, enabled: Boolean(shownState) })
  const stateFeats = useMemo(() => (statesTopo ? toFeats(statesTopo, 'states').filter((f) => f.id !== '72') : []), [statesTopo])
  const featByCode = useMemo(() => new Map(stateFeats.map((f) => [STATE_FIPS_TO_CODE[f.id], f] as const)), [stateFeats])
  const countyFeats = useMemo<Feat[]>(() => {
    const fips = shownState ? FIPS_OF_CODE[shownState] : null
    return countiesTopo && fips ? toFeats(countiesTopo, 'counties').filter((f) => f.id.startsWith(fips)) : []
  }, [countiesTopo, shownState])

  // The state's places (the same query the old state map made, so the cache is shared); warmed on hover and click.
  const places = useQuery({ ...statePlacesQuery(topicId, shownState ?? '', p.side, p.proposition), enabled: Boolean(shownState), retry: 1 })
  const v4 = Boolean(p.positionReading)
  const isDc = p.topicSlug === 'data-centers'
  const dcPositions = useQuery({
    queryKey: ['data-centers', 'positions', 'by-place', shownState],
    queryFn: () => fetchDataCenterPositions({ state: shownState ?? undefined, limit: 1 }),
    enabled: Boolean(shownState) && !v4 && isDc,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #2784: the same query, and cached shape, as the national squares map, so a drill from the squares finds its sites.
  // #3408: a drilled state asks for its own sites only; the national cache, when present, fills it with no fetch.
  const sitePoints = useQuery({
    ...(mapState ? stateSitePointsQuery(qc, mapState) : dataCenterSitePointsQuery()),
    enabled: Boolean(p.siteLayer),
    select: (d) => drawableSites(d.items),
  })
  // #3478: shelter and job center points, loaded only on the matching topic's map.
  // Use drawableSites to narrow status to SiteStatus so siteMarks satisfies SiteMarks' marks prop.
  const shelterPoints = useQuery({
    queryKey: ['homeless-resources', 'shelter-points', 'all'],
    queryFn: () => fetchShelterPoints().then((d) => ({ items: (d.items ?? []).map(toShelterSite) })),
    staleTime: 30 * 60_000,
    retry: 1,
    enabled: Boolean(p.shelterLayer),
    select: (d) => drawableSites(d.items),
  })
  const jobPoints = useQuery({
    queryKey: ['job-resources', 'points', 'all'],
    queryFn: () => fetchJobResourcePoints().then((d) => ({ items: (d.points ?? []).map(toJobSite) })),
    staleTime: 30 * 60_000,
    retry: 1,
    enabled: Boolean(p.jobLayer),
    select: (d) => drawableSites(d.items),
  })
  // #2792: the card's own count (same query key as the home card), to say how many sites aren't shown on the map.
  const cardSites = useQuery({
    queryKey: ['data-center-sites-count', mapState ?? ''],
    queryFn: () => fetchDataCenterSites({ state: mapState ?? undefined, limit: 1 }),
    staleTime: 10 * 60_000,
    enabled: Boolean(p.siteLayer),
    ...HOME_CARD_QUERY,
  })
  const warm = useCallback(
    (code: string) => warmStateMap(qc, { topicId, side: p.side, proposition: p.proposition }, code),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [qc, topicId, p.side, p.proposition],
  )

  const restrict = restrictsTopic(p.positionReading?.proposition)
  const stateName = (code: string) => byState?.find((s) => s.state_code === code)?.state ?? STATE_CODE_TO_NAME[code] ?? code
  const stanceBy = useMemo(() => new Map((stance ?? []).map((s) => [s.state_code, s])), [stance])
  const meetings = useMemo(() => new Map((byState ?? []).map((s) => [s.state_code, s.meetings])), [byState])
  const maxMeetings = Math.max(0, ...(byState ?? []).map((s) => s.meetings))
  // #3202: each state's share of its recorded meetings on the topic (the national meetings shading).
  const stateShares = useMemo(() => new Map((byState ?? []).map((s) => [s.state_code, areaShare(s.meetings, s.recorded_meetings)] as const)), [byState])
  const hasStance = stance != null
  const canDrill = (code: string) => stateHasRecord(meetings.get(code), stanceBy.get(code), byState != null)

  // --- The national measure: one fill per state (the waffle's colours, as one shape).
  const stateColours = useMemo(() => {
    const m = new Map<string, string[]>()
    for (const code of featByCode.keys()) {
      if (!code) continue
      m.set(code, stateSlotColours({ st: stanceBy.get(code), meetings: meetings.get(code) ?? 0, maxMeetings, hasStance, byMeetings: true, restrict }))
    }
    return m
  }, [featByCode, stanceBy, meetings, maxMeetings, hasStance, restrict])
  // One solid fill per state (#2431, owner: no left-to-right split): the state's leaning colour on the national scale.
  // #2458: on a drilled map every state (the drilled one, what its counties inherit, the neighbours) takes the colour of its
  // lean, from the counts the national squares are drawn from, never a mode of 40 re-banded slots.
  const stateFill = useMemo(
    () =>
      new Map(
        [...stateColours].map(([code, c]) => [code, mapState ? leanColour(stateLean(stanceBy.get(code), { neutral: p.neutral, restrict, meetings: meetings.get(code) ?? 0 }), restrict) : solidColour(c, restrict)] as const),
      ),
    [stateColours, restrict, mapState, stanceBy, p.neutral, meetings],
  )
  const stateSidedBy = useMemo(() => new Map([...stanceBy].map(([c, st]) => [c, stateSided(st)])), [stanceBy])

  // --- The same measure at county level, for the drilled state.
  const placeRows = useMemo<PlaceCount[]>(() => {
    const rows = (places.data?.by_place ?? []) as unknown as PlaceCount[]
    return v4 || !isDc ? rows : mergePositionPlaces(rows, dcPositions.data?.by_place)
  }, [places.data, dcPositions.data, v4, isDc])
  const placed = useMemo(() => {
    const { byCounty, rings } = rollUpCounties(placeRows, new Set(countyFeats.map((f) => f.id)), albersPoint, (x, y) => featAt(x, y, countyFeats)?.id ?? null)
    return { byCounty, rings }
  }, [placeRows, countyFeats])
  const mine = useMemo(() => (mapState ? scopeMark(p.scopeCity, placed.byCounty, placed.rings) : null), [mapState, p.scopeCity, placed])
  // #3077: the drilled state's reads, for the state the map shows (null while another state's answer is still in).
  const readsData = p.reads?.data && p.reads.data.state_code === shownState ? p.reads.data : null
  const readsArea = useMemo(() => new Map((readsData?.areas ?? []).map((a) => [a.area_id, a] as const)), [readsData])
  const readsComparable = readsData?.sides_comparable === true
  // #3195: Official votes or Officials vs. public paint the drilled state's counties from the same reads (one layer at a time).
  const readsLayer = p.reads?.layer ?? 'public'
  // #3307: the people-who-spoke filter paints the counties the same way, one flat colour.
  // #3530: the side as asked, unless nobody in this state spoke on it (then the counties draw everyone and the line says so).
  const askedSpoke = p.reads?.spoke ?? null
  const spoke = spokeWithin(askedSpoke, readsData)
  const unmatchedSpoke = askedSpoke && readsData && !spoke ? askedSpoke : null
  const paint = useMemo(
    () =>
      mapState && readsData
        ? spoke
          ? spokePaint(readsData, spoke, { subject, restrict, baseIds: countyFeats.map((f) => f.id) })
          : layerPaint(readsData, readsLayer, { subject, baseIds: countyFeats.map((f) => f.id) })
        : null,
    [mapState, readsData, readsLayer, subject, countyFeats, spoke, restrict],
  )
  const measures = useMemo<Map<string, AreaMeasure>>(
    () =>
      p.reads
        ? new Map([...readsCountyReadings(readsData)].map(([id, r]) => [id, readsMeasure(r)] as const))
        : v4
        ? countyMeasures({
            byCounty: places.data?.by_county,
            placesByCounty: new Map([...placed.byCounty].map(([id, ps]) => [id, ps as unknown as PlaceReadingFields[]])),
            compare: p.compare,
            officialsValidated: p.officialsValidated,
            neutral: p.neutral,
          })
        : new Map(),
    [p.reads, readsData, v4, places.data, placed, p.compare, p.officialsValidated, p.neutral],
  )
  const countyColours = useMemo(() => {
    const out = new Map<string, string[]>()
    for (const [id, m] of measures) {
      const c = areaSlotColours(m, restrict)
      if (c) out.set(id, c)
    }
    if (!v4) {
      for (const [id, ps] of placed.byCounty) {
        const c = countsSlotColours(sumStances(ps))
        if (c) out.set(id, c)
      }
    }
    return out
  }, [measures, placed, restrict, v4])
  const countySided = useMemo(() => {
    const m = new Map<string, number>()
    for (const [id, a] of measures) m.set(id, a.sided)
    if (!v4) for (const [id, ps] of placed.byCounty) {
      const s = sumStances(ps)
      m.set(id, s.speakers_for + s.speakers_against)
    }
    return m
  }, [measures, placed, v4])
  const countyMeetings = useMemo(() => new Map([...placed.byCounty].map(([id, ps]) => [id, ps.reduce((a, x) => a + x.meetings, 0)])), [placed])
  // #3202: each county's share of its recorded meetings on the topic, both counts from the same governments (the API's
  // recorded_places, placed on counties the same way as the places); null when the denominator isn't served.
  const countyShares = useMemo<Map<string, AreaShare> | null>(
    () => recordedCountyShares(places.data?.recorded_places, new Set(countyFeats.map((f) => f.id)), albersPoint, (x, y) => featAt(x, y, countyFeats)?.id ?? null),
    [places.data, countyFeats],
  )
  const countiesHaveSides = [...countySided.values()].some((n) => n > 0)
  // #2468: a county is teal or red only where it has its own reading; every other county is the grey of "Unknown".
  const fills = useMemo(() => countyFills(countyFeats.map((f) => f.id), countyColours, restrict, countyMeetings), [countyFeats, countyColours, restrict, countyMeetings])

  const drilledSt = mapState ? stanceBy.get(mapState) : undefined
  const nationalSide = Boolean(drilledSt && (drilledSt.readingFill === 'for' || drilledSt.readingFill === 'against' || stateSided(drilledSt) > 0 || (drilledSt.public_against_meetings ?? 0) > 0))
  const placesReady = Boolean(mapState) && places.isSuccess && countyFeats.length > 0
  // What the drilled state shows: counties coloured by the shared measure; or, where none can carry a side but the national
  // map coloured the state, the state as one shape; or the towns when nothing is coloured at all.
  // #2449: Voting officials stay on shaded counties; they never fall to town bubbles.
  const mode = drilledMode({ ready: placesReady, countiesHaveSides, nationalSide, compare: p.compare })
  const hasSides = mode === 'counties' || mode === 'state'
  const nationalSides = (stance ?? []).some((s) => stateSided(s) > 0 || (s.public_against_meetings ?? 0) > 0)
  // Every county of the drilled state is drawn (own reading or its state's colour) once the places have answered.
  const countyLevel = Boolean(mapState) && mode !== 'loading'
  // #3478: siteList covers data-center sites, shelter points and job center points.
  const activeSitePoints = p.siteLayer ? (sitePoints.data ?? []) : p.shelterLayer ? (shelterPoints.data ?? []) : p.jobLayer ? (jobPoints.data ?? []) : []
  const siteList = useMemo(
    () => (p.siteLayer || p.shelterLayer || p.jobLayer ? activeSitePoints.filter((s) => !mapState || s.stateCode === mapState) : []),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [p.siteLayer, p.shelterLayer, p.jobLayer, activeSitePoints, mapState],
  )
  const hasLocations = Boolean(p.siteLayer || p.shelterLayer || p.jobLayer)
  const choice = resolveLayer({ requested: requestedLayer, hasSides: mapState ? hasSides || mode === 'loading' : nationalSides, hasSites: hasLocations && activeSitePoints.length > 0, hasCameras: Boolean(p.cameraLayer), hasHealth: Boolean(p.healthLayer), hasCrashes: Boolean(p.crashLayer), hasVenues: Boolean(p.venueLayer), hasStations: Boolean(p.stationKind), hasRules: rules.pending || rules.places.length > 0 })
  // #3978: venues, crashes, health centers and cameras are grouped by the server and drawn on these same shapes.
  const pointLayer = pointLayerOf(choice.layer, p.stationKind ?? null)
  const showSites = choice.layer === 'sites' || pointLayer != null
  // #2916: no sides anywhere: the regions (states, or a state's counties) shade by their meetings.
  const meetingsView = !showSites && (mapState ? mode === 'meetings' : !nationalSides && hasStance)

  // #2518/#2544: on a wide screen the numbers card sits in the text column under Start on the page's own place; else over the
  // map's right edge (on a phone it follows the key under the map).
  const placement = calloutPlacement({ phone, hasSlot: Boolean(slot), inSlot: Boolean(p.calloutInSlot) })
  const calloutInColumn = placement.inColumn
  // --- The camera.
  // #2605: with the numbers card over the map's right edge, the drilled state is fitted into the area left of it (the card's
  // width, its offset and a gap), so no county hides behind the card. In the column or on a phone the fit is unchanged.
  const calloutOverMap = Boolean(mapState) && placement.overMap
  const rightInset = calloutOverMap && drawnW > 0 ? CALLOUT_OVER_MAP_PX / drawnW : 0
  // #2594: a site clicked on the drilled state's locations layer brings the camera in on it; another state or layer lets go.
  const [focusSite, setFocusSite] = useState<[number, number] | null>(null)
  useEffect(() => setFocusSite(null), [mapState, showSites])
  // #2563: a cluster or a site clicked on the drilled state's locations layer opens the street drill over the county map:
  // framed on the clicked sites (a single site on its building), names beside the pins, matched building outlines at
  // street zoom. "Back to <state>" returns to the county shapes; another state or layer closes it.
  const [street, setStreet] = useState<{ fit: MapSite[]; centre: string | null } | null>(null)
  const [outlineCount, setOutlineCount] = useState(0)
  // #3978: the same street drill for a locations layer the server groups: the spot its clicked mark stands on.
  const [pointStreet, setPointStreet] = useState<StreetFocus | null>(null)
  // #2831: counts pin clicks on the street map. Above 0, the site card opens straight into the building popup; each click
  // is a new count, so clicking the same pin again after closing the popup opens it again.
  const [streetPick, setStreetPick] = useState(0)
  useEffect(() => {
    setStreet(null)
    setOutlineCount(0)
    setStreetPick(0)
    setPointStreet(null)
  }, [mapState, choice.layer])
  const target: ViewBox = useMemo(() => {
    if (mapState && focusSite) return fitFrame([focusSite[0] - SITE_ZOOM_HALF, focusSite[1] - SITE_ZOOM_HALF, focusSite[0] + SITE_ZOOM_HALF, focusSite[1] + SITE_ZOOM_HALF], AR, 0, SITE_ZOOM_HALF * 2, rightInset)
    const f = mapState ? featByCode.get(mapState) : null
    return f ? fitFrame(f.bbox, AR, 0.14, 60, rightInset) : COUNTRY_FRAME
  }, [mapState, featByCode, rightInset, focusSite])
  const svgReady = Boolean(statesTopo && byState != null)
  // Map units to a screen pixel in the camera's target frame.
  const bunit = target[2] / Math.max(240, drawnW || 640)
  const pointStates = usePointStates(pointLayer)
  const pointGroups = usePointGroups(pointLayer, mapState, bunit)
  const points = useMemo(
    () => (pointLayer && mapState && pointGroups.data ? pointMarks(pointLayer, pointGroups.data.groups, albersPoint, bunit * 7) : []),
    [pointLayer, mapState, pointGroups.data, bunit],
  )
  useFlyingFrame(svgRef, target, reduced, svgReady && !p.stanceLoading, { flyIn: p.flyIn, onSettled: p.onSettled })

  const drill = (code: string) => {
    if (!canDrill(code)) return
    warm(code)
    p.onDrillStart?.(code)
    onMapState(code)
  }
  const pick = (kind: Hover['kind'], id: string) => {
    if (kind === 'state') {
      if (mapState === id) return
      drill(id)
    } else {
      setHover({ kind, id })
      openCounty.open(id)
    }
  }
  const enter = (h: Hover) => {
    if (touch) return
    keepCard()
    keyNav.pointed()
    setHover(h)
    if (h.kind === 'state') warm(h.id)
  }

  const order = useMemo<string[]>(() => {
    if (!mapState) return [...stateFeats].sort((a, b) => a.bbox[0] - b.bbox[0] || a.bbox[1] - b.bbox[1]).map((f) => STATE_FIPS_TO_CODE[f.id]!).filter(Boolean)
    if (countyLevel) return [...countyFeats].sort((a, b) => a.bbox[0] - b.bbox[0] || a.bbox[1] - b.bbox[1]).map((f) => f.id)
    return [mapState]
  }, [mapState, countyLevel, stateFeats, countyFeats])
  const keyNav = useMapKeyboard<string>({
    keys: order,
    active: pointed?.id ?? null,
    setActive: (id) => setHover(id ? { kind: countyLevel ? 'county' : 'state', id } : null),
    initial: p.highlight,
    noun: countyLevel ? 'county' : 'state',
    describe: (id) => (countyLevel ? describeCounty(id) : `${stateName(id)}: ${stateLine(id)}`),
    onActivate: (id) => {
      if (!mapState) drill(id)
      else if (countyLevel) openCounty.open(id)
    },
  })

  // --- Words and numbers (all from the rows above).
  // #2944: the card's row and hover words follow the legend (teal means against on some topics under All questions).
  const rowWords = sideRowWords(p.positionReading?.colourWords)
  const stateLine = (code: string) => {
    const st = stanceBy.get(code)
    return stateCountsLine({ name: stateName(code), subject, meetings: meetings.get(code) ?? 0, sides: st?.readingNote ?? null, missing: hasStance ? 'no side known' : null, lean: null }).replace(/^[^:]+: /, '')
  }
  const featOfCounty = (id: string) => countyFeats.find((f) => f.id === id)
  const countyLabel = (id: string) => countyName(featOfCounty(id)?.name ?? id)
  // #3068: a county under the pointer (or the finger) is the place the numbers card describes; its meetings are its places' own sum.
  usePublishHoverPlace(
    mapState && hover?.kind === 'county'
      ? { kind: 'county', name: `${countyLabel(hover.id)}, ${stateName(mapState)}`, meetings: countyKpiCount(placesReady, hover.id, countyMeetings) }
      : null,
  )
  const countyLine = (id: string): string | null => {
    if (paint) return paint.line(readsArea.get(id))
    if (p.reads) {
      const a = readsArea.get(id)
      return a ? readsAreaLine(a, readsComparable, subject) : null
    }
    const m = measures.get(id)
    if (m) return readingLine(m.reading, p.side, rowWords)
    const ps = placed.byCounty.get(id) ?? []
    const s = sumStances(ps)
    return speakersOf(s) > 0 ? `${fmt(s.speakers_against)} against · ${fmt(s.speakers_for)} for` : null
  }
  // #3202: a county shaded by its share says its own counts (or why it is plain) in the hover line.
  const countyShareLine = (id: string): string | null => {
    const sh = countyShares?.get(id)
    // #3195: a votes or divergence layer paints the county itself; no share line there.
    const shaded = !paint && (mode === 'meetings' || (mode === 'counties' && isSideless(fills.get(id))))
    return sh && shaded && sharesServed([sh]) ? shareLine(sh, subject) : null
  }
  const describeCounty = (id: string) => `${countyLabel(id)}: ${countyShareLine(id) ?? plural(countyMeetings.get(id) ?? 0, 'meeting', 'meetings')}${countyLine(id) ? `; ${countyLine(id)}` : ''}`
  const infoFor = (h: Hover | null) => {
    if (h?.kind === 'county') {
      const m = measures.get(h.id)
      const ps = placed.byCounty.get(h.id) ?? []
      const s = sumStances(ps)
      const own = fills.get(h.id)?.own
      const blank = fills.get(h.id)?.blank
      const sn = stateName(mapState ?? shownState ?? '')
      const c = calloutFor({
        name: `${countyLabel(h.id)}, ${sn}`,
        sided: countySided.get(h.id) ?? 0,
        against: m ? (m.fill === 'for' || m.fill === 'against' ? m.against : 0) : s.speakers_against,
        for: m ? (m.fill === 'for' || m.fill === 'against' ? m.for : 0) : s.speakers_for,
        rank: rankOf(countySided, h.id),
        among: 'counties',
        unit: v4 ? 'meetings' : 'speakers',
        line: countyLine(h.id) ?? ((countyMeetings.get(h.id) ?? 0) > 0 ? (subject === 'data centers' ? `${plural(countyMeetings.get(h.id) ?? 0, 'meeting', 'meetings')} whose records mention data centers.` : `${plural(countyMeetings.get(h.id) ?? 0, 'meeting', 'meetings')} where ${subject} came up.`) : null),
      })
      // #2468: the card says a grey county has no reading of its own.
      const shareSays = countyShareLine(h.id)
      if (shareSays) return { ...c, line: [c.line && c.line !== shareSays ? c.line : null, mode !== 'meetings' && !own ? 'No side taken here.' : null, shareSays].filter(Boolean).join(' ') }
      return own === false && !blank && mode !== 'meetings' ? { ...c, line: [c.line, 'No side taken here: shaded by its meetings.'].filter(Boolean).join(' ') } : own ? { ...c, line: c.line ?? 'Coloured by its own reading.' } : c
    }
    const code = h?.id ?? mapState
    if (!code) return null
    const st = stanceBy.get(code)
    const against = Math.max(0, st?.speakers_against ?? 0)
    const forN = Math.max(0, st?.speakers_for ?? 0)
    return calloutFor({
      name: stateName(code),
      sided: stateSided(st),
      against,
      for: forN,
      rank: rankOf(stateSidedBy, code),
      among: 'states',
      unit: 'meetings',
      line: st?.readingNote ?? ((meetings.get(code) ?? 0) > 0 ? (subject === 'data centers' ? `${plural(meetings.get(code) ?? 0, 'meeting', 'meetings')} whose records mention data centers.` : `${plural(meetings.get(code) ?? 0, 'meeting', 'meetings')} where ${subject} came up.`) : 'No meetings found.'),
    })
  }
  const shown = hover ?? (mapState ? { kind: 'state' as const, id: mapState } : null)
  const callout = infoFor(shown)

  // The hover card in the page's slot: a real passage for the state (national) or for the county (drilled).
  // #2606: on a drilled map a neighbouring state shows no quote card; the column keeps its default until a county is hovered.
  const hoverCode = hover?.kind === 'state' && !mapState ? hover.id : null
  const stateQuote = !touch && hoverCode ? quotes?.get(hoverCode)?.[0] : undefined
  // #2593: the hovered county's own best passage, fetched for that county (its places' top meetings on this reading), after
  // a short pause so a sweep across the map asks only for the county the pointer rests on; cached per county and reading.
  // #3399: on a phone with the page's slot a tapped county opens the bottom sheet, so it asks for the county's passages too.
  // #4254: a county opened by the address is named and outlined with its figures; only the pointer or a tap brings its quotes.
  const hoverCounty = (!touch || slot) && pointed?.kind === 'county' ? pointed.id : null
  const [passageCounty, setPassageCounty] = useState<string | null>(null)
  // #3221: the card sits beside where the pointer rested on the county: the pointer's last position, and the position it
  // had when the county was rested on (kept while that county stays the card's).
  const pointerRef = useRef<Point | null>(null)
  const [cardAnchor, setCardAnchor] = useState<Point | null>(null)
  const restedCounty = useRef<string | null>(null)
  // #2975: in the page's slot the card stays on the last county rested on after the mouse leaves the map, so its buttons
  // can be reached; a new drill or the national map clears it.
  const inSlot = Boolean(slot)
  useEffect(() => {
    if (!hoverCounty) {
      setPassageCounty((c) => stayPutCounty(c, null, inSlot))
      return
    }
    const t = setTimeout(() => {
      if (restedCounty.current !== hoverCounty) {
        restedCounty.current = hoverCounty
        if (pointerRef.current) setCardAnchor(pointerRef.current)
      }
      setPassageCounty((c) => stayPutCounty(c, hoverCounty, inSlot))
    }, COUNTY_PASSAGE_DEBOUNCE_MS)
    return () => clearTimeout(t)
  }, [hoverCounty, inSlot])
  useEffect(() => setPassageCounty(null), [mapState])
  // #4254: a link to a county lands on the map that shows it, not on the top of the page above it. Once, and only for a reader
  // who hasn't scrolled; a county opened by a click never moves the page.
  const linkedCounty = useRef(openCounty.county)
  useEffect(() => {
    const map = placesReady && linkedCounty.current ? svgRef.current?.closest('[data-home-map]') : null
    if (!map) return
    linkedCounty.current = null
    if (window.scrollY < 8) map.scrollIntoView({ block: 'start' })
  }, [placesReady, svgReady, p.stanceLoading])
  const passageNames = passageCounty ? countyPlaceNames(placed.byCounty.get(passageCounty) ?? []) : []
  const countyPassageQ = useQuery({
    queryKey: ['topic-story', topicId, 'county-passages', shownState ?? '', passageCounty ?? '', p.side, p.proposition ?? '', passageNames.join('|')],
    queryFn: () => loadCountyPassages(topicId, shownState ?? '', passageNames, { side: p.side, proposition: p.proposition }),
    enabled: Boolean(!p.reads && shownState && passageCounty && passageNames.length),
    staleTime: 5 * 60_000,
  })
  // #3077: with the reads, the county's card steps through its own quotes from the reads (each opens our meeting page at
  // the quoted second); never a passage tagged with Jev's reading.
  // #3195: under Officials vs. public, the public's and the officials' quotes from the county's divergent meetings; under
  // Official votes, its votes (item, outcome and tally, the meeting at the vote's second).
  const readPassages = useMemo(() => {
    if (!p.reads || !passageCounty || readsLayer === 'votes') return []
    const a = readsArea.get(passageCounty)
    if (spoke) return spokePassages(a, spoke)
    return readsPassages(readsLayer === 'divergence' ? { quotes: a?.divergence_quotes ?? [] } : a)
  }, [p.reads, passageCounty, readsArea, readsLayer, spoke])
  const votePassages = useMemo(() => (p.reads && passageCounty && readsLayer === 'votes' ? voteEvidence(readsArea.get(passageCounty)) : []), [p.reads, passageCounty, readsArea, readsLayer])
  // #2975: Previous and Next step through the county's passages; a new county or reading starts at its best one.
  const passages: unknown[] = p.reads ? (readsLayer === 'votes' ? votePassages : readPassages) : (countyPassageQ.data ?? [])
  const [step, setStep] = useState(0)
  useEffect(() => setStep(0), [countyPassageQ.data, readPassages, votePassages])
  const cardCounty = inSlot ? passageCounty : hoverCounty && passageCounty === hoverCounty ? passageCounty : null
  const pickedPassage = cardCounty ? passages[Math.min(step, Math.max(0, passages.length - 1))] ?? null : null
  const countyPassage = p.reads ? null : (pickedPassage as NonNullable<typeof countyPassageQ.data>[number] | null)
  const readPassage = p.reads && readsLayer !== 'votes' ? (pickedPassage as (typeof readPassages)[number] | null) : null
  const votePassage = p.reads && readsLayer === 'votes' ? (pickedPassage as VoteEvidence | null) : null
  // #3197: one sound choice for both maps (sessionStorage), toggled from the pill on the map.
  const [sound, toggleSound] = useCardSound()
  const inlineVideo = keyNav.keyed || prefersStillMedia() ? 'click' : 'autoplay'
  const cardCounts = hoverCode ? cardCountsLine({ name: stateName(hoverCode), subject, meetings: meetings.get(hoverCode) ?? 0, sides: stanceBy.get(hoverCode)?.readingNote ?? null, missing: null, lean: null }) : null
  // #3399 (owner, 2026-12-12): a county's quote card is an overlay popup beside the pointer (a bottom sheet on a phone), not a
  // card at the foot of the left column. Only in the page's slot; the card under a map elsewhere stays where it is.
  const popupOn = Boolean(slot && cardCounty && (countyPassage || readPassage))
  const card = stateQuote ? (
    <QuoteCard className="map-hover-card" compact speakerFirst layout={slot ? 'media-meta-quote' : undefined} counts={cardCounts} inlineVideo={inlineVideo} place={stateQuote.place} date={stateQuote.date} quote={slot ? stateQuote.text : excerptAroundMark(stateQuote.text, MAP_CARD_EXCERPT_CHARS)} side={stateQuote.side} speakerName={stateQuote.speakerName} role={stateQuote.role} item={stateQuote.item} meeting={stateQuote.meeting} stanceNote={stateQuote.stanceNote ?? null} videoId={resolveVideoId(stateQuote.videoId, stateQuote.url)} audioUrl={stateQuote.audioUrl ?? null} startSeconds={stateQuote.startSeconds ?? startFromUrl(stateQuote.url)} url={stateQuote.url}>
      {hoverCode && !mapState ? (
        <button type="button" className="map-hover-open folio-link-btn" onClick={() => drill(hoverCode)}>
          {keyNav.keyed ? `Press Enter to see ${stateName(hoverCode)}'s counties` : `Click ${stateName(hoverCode)} to see its counties`} <span aria-hidden="true">→</span>
        </button>
      ) : null}
    </QuoteCard>
  ) : countyPassage ? (
    <QuoteCard className="map-hover-card" compact speakerFirst layout={slot && !popupOn ? 'media-meta-quote' : undefined} inlineVideo={inlineVideo} place={[countyPassage.jurisdiction_name ?? countyPassage.city, countyPassage.state_code].filter(Boolean).join(', ')} date={countyPassage.date} quote={slot && !popupOn ? countyPassage.excerpt ?? '' : excerptAroundMark(countyPassage.excerpt ?? '', MAP_CARD_EXCERPT_CHARS)} meeting={countyPassage.title} stanceNote={quoteStanceNote(p.topicSlug, subject, countyPassage.public_stance)} videoId={resolveVideoId(countyPassage.youtube_id ?? countyPassage.video_id, countyPassage.video_url)} audioUrl={countyPassage.audio_url ?? null} startSeconds={countyPassage.start_seconds ?? startFromUrl(countyPassage.video_url)} url={countyPassage.video_url} speakerName={countyPassage.speaker_display_name ?? null} role={countyPassage.speaker_role ?? null} sound={sound}>
    </QuoteCard>
  ) : votePassage ? (
    <VoteCard vote={votePassage} place={[votePassage.jurisdiction_name, shownState].filter(Boolean).join(', ')} />
  ) : readPassage ? (
    <QuoteCard className="map-hover-card" compact speakerFirst layout={slot && !popupOn ? 'media-meta-quote' : undefined} inlineVideo={inlineVideo} place={[readPassage.jurisdiction_name, shownState].filter(Boolean).join(', ')} quote={slot && !popupOn ? readPassage.excerpt : excerptAroundMark(readPassage.excerpt, MAP_CARD_EXCERPT_CHARS)} side={readPassage.side} speakerName={readPassage.speaker_display_name} role={readsLayer === 'divergence' ? (readPassage.speaker_group === 'official' ? 'Official' : 'Member of the public') : undefined} videoId={resolveVideoId(readPassage.youtube_id, readPassage.video_url)} startSeconds={readPassage.start_seconds} url={readPassage.video_url} analysisUrl={readPassage.meeting_href} sound={sound}>
    </QuoteCard>
  ) : null
  // #3197 (owner): Previous, Next and sound sit on the map beside the county the card plays, not in the left column. The
  // pill follows the rested county (passageCounty, already debounced); the pointer on it puts the hover back on that county,
  // so a county crossed on the way never takes the card.
  const cardHasVideo = countyPassage
    ? Boolean(resolveVideoId(countyPassage.youtube_id ?? countyPassage.video_id, countyPassage.video_url) || safeArchiveMediaUrl(countyPassage.audio_url))
    : readPassage
      ? Boolean(resolveVideoId(readPassage.youtube_id, readPassage.video_url))
      : false
  // #3308: any rested county with a meeting on the topic gets the card, with its plain reading (the line above the map);
  // Previous / Next and Sound still need quotes, and a county with no meetings gets none.
  // A county with quotes or votes has its quote card; the reading line is only for counties without (owner, 2026-12-11).
  const pillReading = cardCounty && !countyPassage && !readPassage && !votePassage ? pointerCardReading(countyMeetings.get(cardCounty) ?? 0, infoFor({ kind: 'county', id: cardCounty })?.line) : null
  const pillFeat = inSlot && !touch && cardCounty && (countyPassage || readPassage || votePassage || pillReading) ? countyFeats.find((f) => f.id === cardCounty) : undefined
  const popupLinks = countyPassage
    ? meetingPopupLinks({ url: countyPassage.meeting_url, videoId: countyPassage.video_id, youtubeId: countyPassage.youtube_id, startSeconds: countyPassage.start_seconds ?? startFromUrl(countyPassage.video_url) })
    : readPassage
      ? meetingPopupLinks({ videoId: readPassage.video_id, youtubeId: readPassage.youtube_id, url: readPassage.video_url, startSeconds: readPassage.start_seconds })
      : null
  const popupMeeting = popupOn && card && popupLinks ? { card, links: popupLinks } : null
  // #3399: a phone has no hover: a tapped county's meeting opens as a bottom sheet with the same buttons.
  const sheetOn = Boolean(touch && popupMeeting && cardCounty)
  // #3566: a Divided county's popup (the public took both sides) says why people were against and for.
  const popupArea = popupMeeting && p.reads && readsLayer === 'public' && readsComparable && !spoke && cardCounty ? readsArea.get(cardCounty) : undefined
  const popupReasons =
    popupArea && readingDivided(readsAreaReading(popupArea))
      ? sideReasonsView({ data: popupArea, comparable: true, forColor: readingColor('for', false, restrict), againstColor: readingColor('against', false, restrict), sideWords: p.reads?.sideWords, speakersFor: popupArea.public_speakers_for, speakersAgainst: popupArea.public_speakers_against, problem: readsData?.problem_statement, question: readsData?.question_label, questionKind: readsData?.question_kind ?? null })
      : null
  const quotePill = (pillFeat || sheetOn) && cardCounty ? (
    <MapQuoteControls
      meeting={popupMeeting}
      extra={popupReasons ? <SideReasons view={popupReasons} compact /> : null}
      sheet={sheetOn}
      wrapRef={mapBoxRef}
      anchor={cardAnchor}
      step={step}
      total={passages.length}
      onStep={setStep}
      sound={sound}
      onSound={toggleSound}
      showSound={inlineVideo === 'autoplay' && cardHasVideo}
      placeName={countyLabel(cardCounty)}
      noun={votePassage ? 'vote' : 'quote'}
      side={readPassage ? cardSide(readPassage.side) : countyPassage ? cardSide(countyPassage.public_stance) : null}
      sideSource={readPassage ? 'speaker' : 'meeting'}
      reading={pillReading}
      onHold={() => {
        keepCard()
        if (hover?.kind !== 'county' || hover.id !== cardCounty) setHover({ kind: 'county', id: cardCounty })
      }}
    />
  ) : null
  // #3399: the popup holds the county's quote card, so the column keeps only what is not a county quote (a state's, a vote's).
  const quoteCardShown = card && !popupMeeting && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      {card}
    </div>
  )
  // #3979: the map stays mounted across topics, so a shelter opened on Homelessness must not stay in the column.
  const placeSites = useTopicPlaceSites(
    p.topicSlug ?? locationTopicSlug({ shelterLayer: p.shelterLayer, jobLayer: p.jobLayer, siteLayer: p.siteLayer }),
    siteCard,
  )
  const siteCardNode = placeSites && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      <SiteCard sites={placeSites} onClose={siteCard.close} aboveOpen={streetPick > 0} openSeq={streetPick} />
    </div>
  )
  const cardShown = siteCardNode || quoteCardShown

  // --- Loading and failure (only before the first national shapes: a drill never shows a skeleton).
  // #3687: the finished map's title, controls and key sit above it, so their room is held.
  const reserve = mapState ? 'home-state' : 'home-national'
  if (statesFailed) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} stateCode={mapState} reserve={reserve} error onRetry={() => void refetch()} />
  if (!svgReady || p.stanceLoading) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} stateCode={mapState} reserve={reserve} />

  // #3112: Survey is one layer on its own: no locations switch.
  if (p.survey) {
    // #2630: the numbers card keeps its rows under the Survey layer too (#3195 brings Survey to the home map).
    const surveyKpis = calloutKpis(mapState, p.kpis)
    const surveyCard = surveyKpis ? (
      <aside className={placement.className} data-callout="" data-callout-in-column={placement.inColumn ? '' : undefined} aria-live="off">
        <div className="min-w-0" data-callout-columns="">{surveyKpis}</div>
      </aside>
    ) : null
    return (
      <>
        <SurveyMap data={p.survey} stateCode={mapState} controls={p.compareControl} onPickState={onMapState} />
        {slot ? cardSlotPortal(slot, surveyCard) : surveyCard}
      </>
    )
  }
  if (mapState && choice.layer === 'rules') {
    if (rules.pending) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} stateCode={mapState} />
    // #2630: the numbers card keeps its rows under this layer too.
    const ruleKpis = calloutKpis(mapState, p.kpis)
    const ruleCard = ruleKpis ? (
      <aside className={placement.className} data-callout="" data-callout-in-column={placement.inColumn ? '' : undefined} aria-live="off">
        <div className="min-w-0" data-callout-columns="">{ruleKpis}</div>
      </aside>
    ) : null
    return (
      <>
        <RulesLayerFrame places={rules.places} scopeLabel={stateName(mapState)} controls={<LayerSwitch layer="rules" onLayer={onLayer} locations="rules" />} />
        {slot ? cardSlotPortal(slot, ruleCard) : ruleCard}
      </>
    )
  }
  // #2454 (owner: "This should be simple county shapes like others not road background"): the drilled state's locations
  // layer stays on the county shapes, with the site marks drawn on them (no street map).

  // --- Colours and key.
  // #2533: while the drilled state's readings load, its counties are drawn in the light base, never the state's colour.
  const maxCountyMeetings = Math.max(0, ...countyMeetings.values())
  // #2952: with sides drawn, a county with no reading of its own shades by its meetings instead of one grey for all.
  const noSideMax = Math.max(0, ...[...countyMeetings].filter(([id]) => isSideless(fills.get(id))).map(([, n]) => n))
  // #3202: the meetings shading is the share of each county's recorded meetings on the topic; the raw count only where the
  // denominator isn't served for the state at all (the key then says it is a count).
  const shareOn = countyShares != null && sharesServed(countyShares.values())
  const sharesOf = (keep: (id: string) => boolean) => [...(countyShares ?? new Map<string, AreaShare>())].filter(([id]) => keep(id)).map(([, sh]) => sh)
  const allCountyScale = shareOn ? shareScale(sharesOf(() => true)) : null
  const noSideScale = shareOn ? shareScale(sharesOf((id) => isSideless(fills.get(id)))) : null
  const countyFill = (id: string): string => countyFillWithLocations(showSites, () => commentCountyFill(id))
  const commentCountyFill = (id: string): string =>
    // #3195: a votes or divergence county is the layer's colour, else the plain base (no meetings shading under it). The layer
    // reads only the reads, so it doesn't wait for the places (the meeting counts) to load.
    paint
      ? paint.fills.get(id) ?? LAYER_BASE
      : mode === 'meetings'
      ? shareOn ? shareFill(countyShares!.get(id), allCountyScale, MEETINGS_RAMP) : meetingsShade(countyMeetings.get(id), maxCountyMeetings)
      : mode === 'counties' && isSideless(fills.get(id))
        ? shareOn ? shareFill(countyShares!.get(id), noSideScale) : noSideCountyFill(countyMeetings.get(id), noSideMax)
        : drilledCountyFill(mode, fills.get(id)?.colour)
  const stateShareOn = sharesServed(stateShares.values())
  const stateShareScale = stateShareOn ? shareScale(stateShares.values()) : null
  const nationalMeetingsFill = (code: string): string => (stateShareOn ? shareFill(stateShares.get(code), stateShareScale, MEETINGS_RAMP) : meetingsShade(meetings.get(code), maxMeetings))
  // #3202: the key's plain row whenever a region is drawn plain (below the floor, or nothing recorded or found).
  const countyPlainDrawn = (keep: (id: string) => boolean) => countyFeats.some((f) => keep(f.id) && countyFill(f.id) === MEETINGS_NONE)
  const meetingsViewKey = (): LegendItem[] =>
    mapState
      ? shareOn ? shareKey(subject, { ramp: MEETINGS_RAMP, plain: countyPlainDrawn(() => true) }) : meetingsKey(subject, maxCountyMeetings)
      : stateShareOn ? shareKey(subject, { ramp: MEETINGS_RAMP, plain: [...featByCode.keys()].some((c) => c && nationalMeetingsFill(c) === MEETINGS_NONE) }) : meetingsKey(subject, maxMeetings)
  // #3202: true when a meetings ramp is drawn by the raw count (no recorded-meeting totals served for the scope).
  const rampCounted = mapState ? (mode === 'meetings' || mode === 'counties') && !shareOn : meetingsView && !stateShareOn
  const frameW = target[2]
  const nationalPlain = showSites && !mapState
  const siteMarks = showSites ? siteList.flatMap((site) => { const pt = albersPoint(site.longitude, site.latitude); return pt ? [{ site, x: pt[0], y: pt[1] }] : [] }) : []
  const centreOf = (c: string) => { const f = featByCode.get(c); return f ? featCentre(f) : null }
  const siteBubbles = nationalPlain ? spreadBubbles(pointLayer ? pointStateBubbles(pointStates.data?.states ?? [], centreOf, 12) : stateSiteBubbles(siteMarks.map((m) => m.site), centreOf, 12), 1) : []
  const fullKey0: LegendItem[] = p.positionReading
    ? countyReadingKey({ divergence: p.positionReading.divergence, question: p.positionReading.question, restrict, colourWords: p.positionReading.colourWords, sideWords: p.positionReading.sideWords })
    : countyReadingKey({ restrict })
  // #3077: with the reads, a drilled state's key names only the side colours its counties are drawn in.
  const fullKey: LegendItem[] = p.reads && mapState && mode === 'counties' ? readsDrawnKey(fullKey0, new Set(countyFeats.map((f) => countyFill(f.id))), restrict) : fullKey0
  const anySide = Boolean(p.positionReading) || (stance ?? []).some((s) => speakersOf(s) > 0)
  const focusKey: LegendItem[] = mine && !showSites ? [{ key: 'focus', label: `${p.scopeCity}’s county`, color: '#0f172a', shape: 'box' }] : []
  // #3478: for shelter/job layers, use their own bubble and cluster keys.
  const nationalBubbleKey = pointLayer ? POINT_LAYERS[pointLayer].nationalKey : p.jobLayer ? JOB_STATE_BUBBLE_KEY : p.shelterLayer ? SHELTER_STATE_BUBBLE_KEY : STATE_BUBBLE_KEY
  // #4044: one entry for grouped pins, naming the layer's own places (job centers, shelters or data center sites).
  const showSiteKey: LegendItem[] = pointLayer
    ? pointStateKey(pointLayer, points)
    : siteLayerKey(siteMarks, (mapState ? bunit * 7 : 5) * (mapState ? 3 : 5.2), layerClusterKey(p))
  const { key: baseLegend, reading: readingKey } = paint && !showSites ? { key: [...focusKey, ...paint.legend], reading: [] as LegendItem[] } : meetingsView ? { key: [...focusKey, ...meetingsViewKey()], reading: [] as LegendItem[] } : nationalPlain ? { key: siteBubbles.length ? [nationalBubbleKey] : [], reading: [] as LegendItem[] } : showSites ? { key: showSiteKey, reading: [] as LegendItem[] } : withNoSideMeetings(splitCountyKey([...focusKey, ...fullKey], anySide), mapState && mode === 'counties' ? (shareOn ? shareKey(subject, { plain: countyPlainDrawn((id) => isSideless(fills.get(id))) }) : meetingsNoSideKey(subject, noSideMax)) : [])
  // #2563: on the street drill the key gains the building outline once one is drawn (never before: no colour without data).
  const legend: LegendItem[] = street && outlineCount > 0 ? [...baseLegend, { key: 'site-outline', label: OUTLINE_KEY_LABEL, color: OUTLINE_STROKE, shape: 'box' }] : baseLegend

  const divergentStates = p.compare === 'divergence' ? new Set([...stanceBy].filter(([, s]) => s.readingDivergent).map(([c]) => c)) : new Set<string>()
  const divergentCounties = p.compare === 'divergence' ? divergentAreas(p.divergence, 'county') : new Map<string, never>()
  // #2592: the title leads with the scope's meeting count (the panel's Meetings row): the drilled state's, else the hovered
  // state's on the national shapes, else the nation's (the states' sum). No count: today's words.
  const titleState = mapState ?? (hover?.kind === 'state' ? hover.id : null)
  // #2665: a drilled state's title is two numbers, the state's meetings and the hovered (else the page's own) county's.
  const kpiCounty = hover?.kind === 'county' ? hover.id : mine?.county ?? null
  const countySum = [...countyMeetings.values()].reduce((a, n) => a + n, 0)
  const mapKpis = mapState
    ? drilledKpis({ stateName: stateName(mapState), stateCount: meetings.get(mapState) ?? null, countyName: kpiCounty ? countyLabel(kpiCounty) : null, countyCount: countyKpiCount(placesReady, kpiCounty, countyMeetings) })
    : nationalKpis(byState ? byState.reduce((a, s) => a + Math.max(0, s.meetings), 0) : null, titleState ? stateName(titleState) : null, titleState ? meetings.get(titleState) ?? 0 : null)
  const title = <MapMeetingKpis subject={subject} kpis={mapKpis} />
  // #3077: the plain-words line over the drilled map from the reads: the state's, or the county under the pointer's, with its ⓘ.
  const readCountyId = p.reads && hover?.kind === 'county' ? hover.id : null
  const readCountyArea = readCountyId ? readsArea.get(readCountyId) : undefined
  const readCountyCounts = readCountyId ? (readCountyArea ?? { meetings_read: 0 }) : null
  // #3176: the ⓘ names the map's own count for the place (the KPI above and the county hover line), never the reads' found.
  const readMapMeetings = readCountyId ? countyKpiCount(placesReady, readCountyId, countyMeetings) : mapState ? meetings.get(mapState) ?? null : null
  const readsSummary =
    p.reads && mapState && readsData?.available ? (
      <ReadsSummary
        spoke={spoke}
        unmatched={unmatchedSpoke}
        onSpoke={p.reads?.onSpoke}
        text={readCountyId ? [`${countyLabel(readCountyId)}: ${countyLine(readCountyId) ?? `No meetings on ${subject} read here yet.`}`, paint ? null : countyShareLine(readCountyId)].filter(Boolean).join(' ') : paint ? paint.headline(stateName(mapState), readsData.totals) : readsHeadline({ place: stateName(mapState), subject, counts: readsData.totals, comparable: readsComparable, questionLabel: readsData.question_label, sideWords: p.reads.sideWords })}
        basis={
          paint
            ? paint.basis(readCountyId ? countyLabel(readCountyId) : stateName(mapState), readCountyCounts ?? readsData.totals)
            : readsBasis({ place: readCountyId ? countyLabel(readCountyId) : stateName(mapState), subject, counts: readCountyCounts ?? readsData.totals, mapMeetings: readMapMeetings, comparable: readsComparable, questionLabel: readsData.question_label, sideWords: p.reads.sideWords, share: readCountyId ? (countyShares?.get(readCountyId) ?? null) : mapState ? stateShares.get(mapState) ?? null : null, counted: rampCounted })
        }
      />
    ) : null
  // #3202: a map without the reads still says how its meetings ramp is shaded, behind an ⓘ (the reads' ⓘ says it otherwise).
  const shareInfo =
    !p.reads && !showSites && (meetingsView || (Boolean(mapState) && mode === 'counties')) ? (
      <span className="text-xs text-stone-600" data-share-info="">
        How the shading works <HowCalculated caption={{ basis: shareBasis(subject, { place: mapState ? stateName(mapState) : null, topic: mapState ? stateShares.get(mapState)?.topic ?? null : null, recorded: mapState ? stateShares.get(mapState)?.recorded ?? null : null, counted: rampCounted }) }} />
      </span>
    ) : null
  // #3179: the sides row under the counts, the same counts as the line over the map: the state's, or the hovered county's.
  const sidesScope = readCountyId ? (readCountyArea ? [readCountyArea] : []) : (readsData?.areas ?? [])
  const sidesNow =
    p.reads && mapState && readsData?.available
      ? paint && paint.layer !== 'spoke'
        ? paint.kpi(readCountyId ? countyLabel(readCountyId) : stateName(mapState), readCountyCounts ?? readsData.totals)
        : // #3307: the speaker counts are buttons (Comments layer, one question); the list follows the row's scope.
          // #3497: the row names the question it counts.
          withQuestion(
            withSpokeControl(
              sidesKpi({ place: readCountyId ? countyLabel(readCountyId) : stateName(mapState), counts: readCountyCounts ?? readsData.totals, comparable: readsComparable, restrict, sideWords: p.reads.sideWords, reasons: readCountyId ? (readCountyArea ?? null) : readsData, problem: readsData.problem_statement }),
              readsComparable && readsLayer === 'public' ? { spoke, onSpoke: p.reads.onSpoke, quotes: [...spokeQuotes(sidesScope, 'against'), ...spokeQuotes(sidesScope, 'for')] } : null,
            ),
            readsComparable ? readsData.question_label : null,
          )
      : null
  // #3107 (owner): on a wide screen with the left panel's slot, the counts sit at the top of the panel (as on the national
  // map) and the title row above the map is for screen readers only, so the map moves up.
  const kpisInColumn = !phone && Boolean(p.kpiSlot)

  // The notes under the map. Never "no public comments took a side" for a state the national map coloured.
  const stateNote =
    mapState && mode === 'state' && !paint
      ? acrossStateNote(stateName(mapState), { line: places.data?.state_area ? readingLine(areaReading(places.data.state_area), p.side, rowWords) : drilledSt?.readingNote ?? null, against: Math.max(0, drilledSt?.speakers_against ?? 0), for: Math.max(0, drilledSt?.speakers_for ?? 0) })
      : null
  const sourceNote = mapState && mode !== 'loading' && mode !== 'meetings' && !showSites && !paint ? countySourceNote(stateName(mapState), fills) : null
  const missingSites = choice.missing === 'sites' ? layerNote(choice, mapState ? stateName(mapState) : null) : null

  const labelSize = labelUnits(bunit * 12, frameW, drawnW, Math.max(12, MAP_MIN_LABEL_PX))
  // #2658: a drilled state's neighbours are context, drawn faint enough that their tint can't be read as the key's
  // "Lighter" swatch (0.3 drew Mississippi and Georgia in the same pink). They keep their colours (#2449).
  const NEIGHBOUR_OPACITY = 0.16
  const stateOpacity = (code: string) => (mapState ? (code === mapState ? (countyLevel ? 0 : 1) : NEIGHBOUR_OPACITY) : hover && hover.kind === 'state' && hover.id !== code ? 0.62 : 1)
  const countiesOn = Boolean(mapState) && mode !== 'loading'
  // #2533: the county outlines show as soon as the shapes are in, before (or without) their readings.
  const countiesDrawn = Boolean(mapState) && countyFeats.length > 0
  const placesFailed = Boolean(mapState) && places.isError

  // #2631: on the home page the numbers card is always in the left column (the hover quote card sits below it); over the map's
  // right edge only where no page gives a column (`calloutInColumn`, above).
  const calloutClass = placement.className
  // #2611: in the column the card is wide: the reading (place, number, sides, rank) on the left, the six what-happens-next
  // rows on the right. Over the map and on a phone it stays one narrow stack.
  // #2631: the numbers card keeps its rows whatever is hovered (state, county or a neighbouring state); a hover changes only the
  // reading above them. The rows say whose they are (HomeKpiRows' heading).
  const kpisShown = calloutKpis(mapState, p.kpis)
  const readingNode = callout && (
            <>
              <p className="text-sm font-bold text-stone-700">{callout.title}</p>
              {/* #2712 (owner): on a drilled map the headline number and its label are on the KPI strip above the map. */}
              {!mapState && <p className="mt-0.5 text-3xl font-bold leading-none text-stone-900" data-callout-value="">{callout.value}</p>}
              {/* The Public and Officials rows below give the split, so the label doesn't say "all against" as well. */}
              {!mapState && <p className="mt-1 text-sm text-stone-700 [text-wrap:balance]">{callout.label}</p>}
              {callout.split && <p className="mt-0.5 text-sm font-semibold text-stone-700">{callout.split}</p>}
              {callout.rank && <p className="mt-1 text-sm font-bold text-stone-800" data-callout-rank="">{callout.rank}</p>}
              {callout.line && <p className="mt-1 text-sm text-stone-700">{callout.line}</p>}
              {/* #2592: with one question chosen, the card says which question its counts are for. */}
              {calloutQuestion(p.positionReading) && (
                <p className="mt-1 text-xs text-stone-700" data-callout-question="">
                  {calloutQuestion(p.positionReading)}
                </p>
              )}
            </>
  )
  const calloutNode = callout && (
            <aside
              className={calloutClass}
              data-callout=""
              data-callout-in-column={calloutInColumn ? '' : undefined}
              aria-live="off"
            >
              {kpisShown ? (
                // #3068: one card, one place, in the column, over the map and on a phone. It is the numbers card alone: its heading names the place whose
                // numbers it shows (the state when nothing is hovered, else the county), and the rows follow it.
                <div className="min-w-0" data-callout-columns="">{kpisShown}</div>
              ) : (
                <>
                  {readingNode}
                  {kpisShown}
                </>
              )}
            </aside>
  )
  return (
    <div className="map-fade-in" data-shape-map={mapState ?? 'national'} onMouseLeave={hideSoon} onMouseEnter={keepCard} onBlur={keyNav.stageProps.onBlur}>
      <ChartFrame
        title={title}
        // #2518: on a phone the line repeats the headline; the scope line above it carries the scope label (kept for screen readers).
        // #2706: the title takes the whole first row, so the layer toggle never moves up beside a short hover title (or down
        // under a long one) and the map stays put while the reader points at it.
        titleClassName={`${kpisInColumn ? 'sr-only' : 'max-md:sr-only'} basis-full min-w-0`}
        legend={legend}
        controls={
          <>
            {(p.siteLayer && (sitePoints.data?.length ?? 0) > 0) && <LayerSwitch layer={choice.layer} onLayer={onLayer} />}
            {p.cameraLayer && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="cameras" />}
            {rules.places.length > 0 && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="rules" />}
            {p.crashLayer && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="crashes" />}
            {p.venueLayer && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="venues" />}
            {p.stationKind && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="stations" />}
            {p.healthLayer && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="health" />}
            {p.shelterLayer && (shelterPoints.data?.length ?? 0) > 0 && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="shelters" />}
            {p.jobLayer && (jobPoints.data?.length ?? 0) > 0 && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="jobs" />}
            {pointLayer && <PointLine layer={pointLayer} states={pointStates.data} stateCode={mapState} />}
            {!showSites && p.compareControl}
            {!showSites && (readsSummary ?? shareInfo)}
          </>
        }
      >
        <div
          ref={mapBoxRef}
          className="relative"
          onMouseMove={(e) => {
            if (mapBoxRef.current) pointerRef.current = pointInWrap(mapBoxRef.current, e.clientX, e.clientY)
          }}
          onMouseLeave={() => (touch ? undefined : hideSoon())}
        >
          {keyNav.sr}
          <svg
            ref={svgRef}
            viewBox={COUNTRY_FRAME.join(' ')}
            className="block h-auto w-full"
            style={{ overflow: 'hidden', touchAction: 'manipulation' }}
            data-map={mapState ? 'county' : 'national'}
            data-grid-complete=""
            data-zoom={mapState ?? undefined}
            data-mode={mapState ? mode : undefined}
            aria-label={mapState ? `Map of ${stateName(mapState)}, drilled in from the United States map. Counties are coloured by the same reading as the states.` : `Map of the United States by state. Each state is coloured by the reading of meetings ${subject === 'data centers' ? 'whose records mention data centers' : `where ${subject} came up`}. Click a state to fly into its counties.`}
            {...keyNav.svgProps}
          >
            <NotCheckedPattern />
            {/* The states: shapes, the neighbours of the drilled state and, until its counties are ready, the state itself. */}
            <g data-states="" strokeLinejoin="round">
              {stateFeats.map((f) => {
                const code = STATE_FIPS_TO_CODE[f.id]
                if (!code) return null
                // #2449: around a drilled state the neighbours use the three colours only (no plum, no meeting greys).
                const national = stateFill.get(code) ?? COUNTY_LIGHT
                const fill = paint && mapState && code !== mapState ? COUNTY_LIGHT : meetingsView && !mapState ? nationalMeetingsFill(code) : meetingsView && code !== mapState ? COUNTY_LIGHT : nationalPlain ? '#f8fafc' : showSites ? HOUSE_THEME.neutral : mapState && code !== mapState ? threeColour(national, restrict) : mapState && !countiesOn ? COUNTY_LOADING : national
                return (
                  <path
                    key={f.id}
                    d={featPath(f)}
                    data-state={code}
                    data-box=""
                    data-active={hover?.kind === 'state' && hover.id === code ? '' : undefined}
                    fill={fill === NOT_CHECKED.fill ? NOT_CHECKED.fill : fill}
                    stroke="#57534e"
                    {...stateStrokeStyle(code, mapState, Boolean(countyLevel), stateOpacity(code))}
                    vectorEffect="non-scaling-stroke"
                    style={{ cursor: !mapState && canDrill(code) ? 'pointer' : 'default', transition: 'opacity 450ms ease' }}
                    pointerEvents={mapState && code === mapState && countiesOn ? 'none' : undefined}
                    onMouseEnter={() => enter({ kind: 'state', id: code })}
                    onClick={() => pick('state', code)}
                  />
                )
              })}
            </g>
            {/* The drilled state's counties, faded in over its own shape in the same camera. */}
            {shownState && (
              <g data-counties="" strokeLinejoin="round" style={{ opacity: countiesDrawn ? 1 : 0, transition: 'opacity 450ms ease', pointerEvents: countiesOn ? 'auto' : 'none' }}>
                {/* #2957: no fade on the other counties while one is hovered; its outline marks it, the shades stay readable. */}
                {countyFeats.map((f) => (
                  <path
                    key={f.id}
                    d={featPath(f)}
                    data-box=""
                    data-state={shownState}
                    data-group={f.id}
                    data-active={hover?.kind === 'county' && hover.id === f.id ? '' : undefined}
                    fill={countyFill(f.id)}
                    stroke="#ffffff"
                    strokeWidth={1.25}
                    vectorEffect="non-scaling-stroke"
                    style={{ cursor: 'pointer' }}
                    onMouseEnter={() => enter({ kind: 'county', id: f.id })}
                    onClick={() => pick('county', f.id)}
                  />
                ))}
              </g>
            )}
            {/* #3491: the drilled state's own border, dark, above its counties' white lines. */}
            {mapState && countiesOn && featByCode.get(mapState) ? (
              <path d={featPath(featByCode.get(mapState)!)} fill="none" stroke="#44403c" strokeWidth={1.6} vectorEffect="non-scaling-stroke" strokeLinejoin="round" pointerEvents="none" data-state-outline={mapState} />
            ) : null}
            {/* Divergence (#2038): an orange outline where the public and the voting officials took opposite sides. */}
            <g fill="none" strokeLinejoin="round" pointerEvents="none" data-divergence-overlay="">
              {!mapState && stateFeats.filter((f) => divergentStates.has(STATE_FIPS_TO_CODE[f.id] ?? '')).map((f) => (
                <path key={f.id} d={featPath(f)} fill={DIVERGENCE_COLORS.tint} fillOpacity={DIVERGENCE_COLORS.tintOpacity} stroke={DIVERGENCE_COLORS.stroke} strokeWidth={2} vectorEffect="non-scaling-stroke" />
              ))}
              {countiesOn && countyFeats.filter((f) => divergentCounties.has(f.id)).map((f) => (
                <path key={f.id} d={featPath(f)} fill={DIVERGENCE_COLORS.tint} fillOpacity={DIVERGENCE_COLORS.tintOpacity} stroke={DIVERGENCE_COLORS.stroke} strokeWidth={2} vectorEffect="non-scaling-stroke" />
              ))}
            </g>
            {/* The hovered shape's outline, raised. */}
            {shown?.kind === 'state' && featByCode.get(shown.id) && (!mapState || !countiesOn) && (
              <path d={featPath(featByCode.get(shown.id)!)} fill="none" stroke="#1c1917" strokeWidth={2} vectorEffect="non-scaling-stroke" strokeLinejoin="round" pointerEvents="none" data-active-outline="" />
            )}
            {shown?.kind === 'county' && featOfCounty(shown.id) && (
              <path d={featPath(featOfCounty(shown.id)!)} fill="none" stroke="#1c1917" strokeWidth={2} vectorEffect="non-scaling-stroke" strokeLinejoin="round" pointerEvents="none" data-active-outline="" />
            )}
            {nationalPlain && <StateSiteBubbles bubbles={siteBubbles} unit={12} nameOf={stateName} onEnter={touch ? undefined : (c) => enter({ kind: 'state', id: c })} onPick={(c) => pick('state', c)} />}
            {/* #2454: on a drilled state the marks are sized in screen pixels (about 7 px), as on the story map. */}
            {!nationalPlain && siteMarks.length > 0 && <SiteMarks onPick={(sites) => {
                  // A job center or shelter shows its details at its pin on the street map, not in the column's card.
                  if (mapState && sites.length > 0 && sites.every(isHelpSite)) siteCard.close()
                  else siteCard.pick(sites)
                  setStreetPick(0) // #2831: a state-map click drills to the street; the popup waits for a pin there
                  // #2563: on a drilled state a site opens the street drill on its building; elsewhere the camera comes in.
                  if (mapState && sites.length > 0) {
                    setStreet({ fit: sites, centre: sites.length === 1 ? sites[0]!.id : null })
                    return
                  }
                  const s0 = sites[0]
                  const pt = mapState && s0 && s0.longitude != null && s0.latitude != null ? albersPoint(s0.longitude, s0.latitude) : null
                  if (pt) setFocusSite(pt)
                }} onCluster={mapState ? (members) => setStreet({ fit: members, centre: null }) : undefined} onHover={touch ? undefined : siteCard.hover} marks={siteMarks} unit={mapState ? bunit * 7 : 5} near={mapState ? 3 : 5.2} />}
            {pointLayer && mapState && <PointMarks layer={pointLayer} marks={points} unit={bunit * 7} onPick={(m) => setPointStreet(streetFocus(m, pointGroups.zoom))} />}
            {/* The reader's own town (#2433): its county outlined, its town ringed, over whatever the map shows. */}
            {mine && countiesOn && !showSites && featOfCounty(mine.county) && (
              <g pointerEvents="none" data-scope-mark={mine.county}>
                <path d={featPath(featOfCounty(mine.county)!)} fill="none" stroke="#ffffff" strokeWidth={5} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
                <path d={featPath(featOfCounty(mine.county)!)} fill="none" stroke="#0f172a" strokeWidth={2.5} vectorEffect="non-scaling-stroke" strokeLinejoin="round" data-scope-county="" />
                {(() => {
                  // Below the town's ring when it has one, so the name never prints over the ring; else at the county's centre.
                  const [cx, cy] = mine.town ? [mine.town.x, mine.town.y + 4.2 * bunit + labelSize * 1.1] : featCentre(featOfCounty(mine.county)!)
                  return (
                    <text x={cx} y={cy} textAnchor="middle" dominantBaseline="central" data-scope-county-label="" style={{ fontSize: labelSize, fontWeight: 700, fill: '#0f172a', stroke: '#ffffff', strokeWidth: labelSize * 0.32, strokeLinejoin: 'round', paintOrder: 'stroke', fontFamily: 'inherit' }}>
                      {countyLabel(mine.county)}
                    </text>
                  )
                })()}
                {mine.town && (
                  <g data-scope-town="">
                    <circle cx={mine.town.x} cy={mine.town.y} r={4.2 * bunit} fill="none" stroke="#ffffff" strokeWidth={3.2 * bunit} />
                    <circle cx={mine.town.x} cy={mine.town.y} r={4.2 * bunit} fill="none" stroke="#0f172a" strokeWidth={1.6 * bunit} />
                    <circle cx={mine.town.x} cy={mine.town.y} r={1.3 * bunit} fill="#0f172a" />
                  </g>
                )}
              </g>
            )}
          </svg>
          {quotePill}
          {pointLayer && <PointStatus layer={pointLayer} query={mapState ? pointGroups : pointStates} scopeLabel={mapState ? stateName(mapState) : 'the United States'} drawn={mapState ? points.length : siteBubbles.length} />}
          {pointLayer && mapState && pointStreet && <PointStreet layer={pointLayer} stateCode={mapState} scopeLabel={stateName(mapState)} focus={pointStreet} onBack={() => setPointStreet(null)} />}
          {street && mapState && (
            <div className="absolute inset-0 z-10 bg-white" data-street-drill="">
              <Suspense fallback={<p className="stance-note" role="status">Loading the street map…</p>}>
                <SiteStreetMap sites={siteList} fitSites={street.fit} centreSiteId={street.centre} scopeLabel={stateName(mapState)} height="100%" onOutlineCount={setOutlineCount} onPickSite={(s) => {
                  siteCard.pick([s])
                  setStreetPick((n) => n + 1)
                }} />
              </Suspense>
              <button
                type="button"
                className="folio-link-btn absolute right-2 top-2 z-[1000] rounded bg-white px-2 py-0.5 text-sm shadow"
                data-street-back=""
                onClick={() => {
                  setStreet(null)
                  setOutlineCount(0)
                  setStreetPick(0)
                  siteCard.close()
                }}
              >
                ← Back to {stateName(mapState)}
              </button>
            </div>
          )}
          {!phone && !calloutInColumn && calloutNode}
        </div>
      </ChartFrame>
      {/* #2646: on a phone the numbers card goes to the text column's slot, after Start (the slot is ordered after it), so the
          first screen ends on the key and Start instead of a card cut by the bottom edge. No slot: it stays under the map. */}
      {phone && (slot ? cardSlotPortal(slot, calloutNode) : calloutNode)}
      {calloutInColumn && cardSlotPortal(slot, calloutNode)}
      {cardSlotPortal(slot, cardShown)}
      {kpisInColumn && <MapKpisInColumn slot={p.kpiSlot} kpis={mapKpis} subject={subject} sides={sidesNow} />}
      {/* #2885: no phone "Tap a county" / "Tap a state" line. It sat between the colour key and "How to read this map". */}
      {!slot && cardShown}
      {/* #2499: the county-reading sentence below already says how the state's meetings are placed; the state sentence repeated the card. */}
      {stateNote && !sourceNote && <p className="stance-note" data-state-note="">{stateNote}</p>}
      {/* #2518: the "N of M counties have a reading" line is not drawn: the key's Unknown swatch says what grey means. */}
      {placesFailed && (
        <p className="stance-note" data-places-failed="">
          County readings didn&rsquo;t load.{' '}
          <button type="button" className="text-teal-800 underline" onClick={() => void places.refetch()}>Retry</button>
        </p>
      )}
      {missingSites && <p className="stance-note" data-layer-note="sites">{missingSites}</p>}
      {p.siteLayer && showSites && sitePoints.data && cardSites.data && (() => {
        const line = noMapLocationLine(mapState ? stateName(mapState) : 'the country', activeSiteCount(cardSites.data), siteList.length)
        return line ? <p className="stance-note" data-site-no-location="">{line}</p> : null
      })()}
      {pointLayer && (points.length > 0 || siteBubbles.length > 0) && <PointCredit layer={pointLayer} />}
      {siteMarks.length > 0 && <p className="stance-note" data-site-credit="">{siteCredit(siteMarks.map((m) => m.site))}</p>}
      {street && outlineCount > 0 && <p className="stance-note" data-outline-credit="">{STREET_OUTLINES_CREDIT}</p>}
      <details className="mt-1 text-xs text-stone-700">
        <summary className="cursor-pointer text-stone-600">How to read this map · data table</summary>
        {readingKey.length > 0 && (
          <ul aria-label="More of the key" className="stance-map-reading-key">
            {readingKey.map((it) => (
              <li key={it.key}>{it.label}</li>
            ))}
          </ul>
        )}
        {mapState && placesReady && meetings.get(mapState) != null && (
          <p className="mt-1 text-xs text-stone-700" data-county-sum-note="">
            {countySumNote(stateName(mapState), meetings.get(mapState) ?? 0, countySum)}
          </p>
        )}
        {p.readingNotes}
        <div className="mt-1 max-h-64 overflow-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr>
                <th scope="col" className="py-1 pr-2">State</th>
                <th scope="col" className="py-1 pr-2">Meetings</th>
                <th scope="col" className="py-1 pr-2">Against</th>
                <th scope="col" className="py-1 pr-2">For</th>
              </tr>
            </thead>
            <tbody>
              {(byState ?? []).filter((s) => s.meetings > 0).sort((a, b) => b.meetings - a.meetings).map((s) => (
                <tr key={s.state_code} className="border-t border-stone-200">
                  <td className="py-1 pr-2"><Link to={p.href(s.state_code)} className="text-teal-800 underline">{stateName(s.state_code)}</Link></td>
                  <td className="py-1 pr-2">{fmt(s.meetings)}</td>
                  <td className="py-1 pr-2">{stanceBy.has(s.state_code) ? fmt(stanceBy.get(s.state_code)!.speakers_against) : '—'}</td>
                  <td className="py-1 pr-2">{stanceBy.has(s.state_code) ? fmt(stanceBy.get(s.state_code)!.speakers_for) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}

function cardSlotPortal(slot: HTMLElement | null, node: ReactNode) {
  return slot && node ? createPortal(node, slot) : null
}
