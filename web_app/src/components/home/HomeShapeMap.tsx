import { calloutPlacement, calloutKpis } from './calloutPlacement'
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, albersPoint, featAt, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { fetchDataCenterPositions } from '../../api/dataCenters'
import { dataCenterSitePointsQuery } from '../stance/sitePointsQuery'
import { fetchTopicPlaces, type TopicCompare, type TopicDivergence, type TopicNeutral, type TopicSide } from '../../api/topics'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { restrictsTopic } from '../../utils/propositionColor'
import MapMeetingKpis, { countyKpiCount, drilledKpis, kpiPlaceName, nationalKpis } from './MapMeetingKpis'
import { calloutQuestion } from './calloutQuestion'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { sumStances, speakersOf } from '../../utils/boxSplit'
import { TOWN_DOT_PX } from '../../utils/censusMapTransforms'
import { placeTownLabels } from '../stance/townLabels'
import { MAP_MIN_LABEL_PX, labelUnits } from '../../utils/mapFit'
import { nudgeBubbles } from '../../utils/bubbleNudge'
import { excerptAroundMark } from '../../lib/highlight'
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion'
import { useMapKeyboard } from '../../hooks/useMapKeyboard'
import { isTouchOnly, prefersStillMedia } from '../../utils/touchOnly'
import { COUNTRY_FRAME, type ViewBox } from '../../utils/heroZoom'
import { quoteStanceNote, type TopicPositions } from '../../utils/topicPositions'
import { countyPlaceNames, loadCountyPassage } from './countyPassage'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import MapSkeleton, { NATIONAL_MAP_ASPECT } from '../stance/MapSkeleton'
import LayerSwitch from '../stance/LayerSwitch'
import CameraLayerFrame from '../stance/CameraLayerFrame'
import SiteMarks, { StateSiteBubbles } from '../stance/SiteMarks'
import SiteCard, { useSiteCard } from '../stance/SiteCard'
import QuoteCard from '../stance/QuoteCard'
import { MAP_CARD_EXCERPT_CHARS, resolveVideoId, startFromUrl } from '../stance/quoteCardUtils'
import RankStrip from './RankStrip'
import { useMapCardSlot } from '../stance/MapCardSlot'
import { splitCountyKey } from '../stance/countyMapKey'
import { layerNote, ownLayer, parseLayer, resolveLayer, type PickableLayer } from '../stance/mapLayer'
import { mergePositionPlaces, stateHasRecord } from '../stance/positionPlaces'
import { STATE_BUBBLE_KEY, drawableSites, featCentre, siteCredit, siteKey, stateSiteBubbles, type MapSite } from '../stance/siteMarkers'
import { OUTLINE_CREDIT } from '../stance/siteDetails'
import { OUTLINE_KEY_LABEL, OUTLINE_STROKE } from '../stance/siteStreet'

// #2563: the street drill loads Leaflet only when a reader opens it, so the home page's first load stays light.
const SiteStreetMap = lazy(() => import('../stance/SiteStreetMap'))
import { townName } from '../stance/countyPlaces'
import { scopeMark } from './scopeMark'
import { useSearchParams } from 'react-router-dom'
import { featPath, stateMapTopologyQuery, type StateMarker, type StateQuote, type StateStance } from './StoryStatesMap'
import { DIVERGENCE_COLORS, NOT_CHECKED, areaReading, divergentAreas, readingLine, countyReadingKey, type PlaceReadingFields } from './readingKey'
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
  rankStrip,
  SIDE_ROW_COLORS,
  sideRows,
  sidedKpiFor,
  stateSided,
  stateSlotColours,
  stateLean,
  leanColour,
  type AreaMeasure,
  COUNTY_LOADING,
  drilledCountyFill,
} from './shapeMeasure'
import type { PlaceCount } from '../stance/StoryCountyMap'

const AR = COUNTRY_FRAME[2] / COUNTRY_FRAME[3]
/** #2605: the numbers card over the map (`md:w-56`, 224 px), its `right-2` offset (8 px) and an 8 px gap. */
const CALLOUT_OVER_MAP_PX = 224 + 8 + 8
/** #2594: half the width (map units) of the frame a clicked site is zoomed to. */
const SITE_ZOOM_HALF = 12
const BUBBLE_FILL = 'rgba(15, 118, 110, 0.62)'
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
const COUNTY_PASSAGE_DEBOUNCE_MS = 150
/** #2712: the strip's took-a-side label, "where the public took a side · Alabama", from the card's own words. */
export function sidedKpiLabel(plainLabel: string, place: string): string {
  return `${plainLabel.replace(/^meetings? /, '')} · ${place}`
}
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
  positionReading?: { notChecked: boolean; divergence?: TopicNeutral | null; neutral?: TopicNeutral; question?: string | null; proposition?: string | null; colourWords?: ColourWords | null } | null
  side: TopicSide
  compare: TopicCompare
  neutral: TopicNeutral
  officialsValidated: boolean
  divergence?: TopicDivergence | null
  proposition?: string
  compareControl?: ReactNode
  readingNotes?: ReactNode
  strongVerbNote?: string | null
  cardSlot?: HTMLElement | null
  siteLayer?: boolean
  /** #2431: the topic's slug; only data centers read the speaker positions and show sites. */
  topicSlug?: string
  /** #2431: a license plate reader topic offers its camera locations layer. */
  cameraLayer?: boolean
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
export default function HomeShapeMap(p: Props) {
  const { topicId, mapState, onMapState, subject, stance, byState, quotes } = p
  const slot = useMapCardSlot(p.cardSlot ?? null)
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  const reduced = usePrefersReducedMotion()
  const touch = isTouchOnly()
  const qc = useQueryClient()
  const [layerParams, setLayerParams] = useSearchParams()
  const requestedLayer = ownLayer(parseLayer(layerParams), p.cameraLayer ? 'cameras' : p.siteLayer ? 'sites' : null)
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
  const [ringHover, setRingHover] = useState<string | null>(null)
  const [hover, setHover] = useState<Hover | null>(null)
  const siteCard = useSiteCard()
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const keepCard = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }
  const hideSoon = () => {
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
  // #2515: both sides for the callout, whichever one the map is coloured by (one of them shares the query above).
  const publicPlaces = useQuery({ ...statePlacesQuery(topicId, shownState ?? '', 'public', p.proposition), enabled: Boolean(shownState), retry: 1 })
  const officialsPlaces = useQuery({ ...statePlacesQuery(topicId, shownState ?? '', 'council', p.proposition), enabled: Boolean(shownState), retry: 1 })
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
  const sitePoints = useQuery({
    ...dataCenterSitePointsQuery(),
    enabled: Boolean(p.siteLayer),
    select: (d) => drawableSites(d.items),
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
    const ids = new Set(countyFeats.map((f) => f.id))
    const byCounty = new Map<string, PlaceCount[]>()
    const rings: { x: number; y: number; place: PlaceCount; county: string }[] = []
    for (const pl of placeRows) {
      let county: string | null = null
      let pt: [number, number] | null = null
      if (pl.jurisdiction_type === 'county' && pl.geoid && ids.has(pl.geoid)) county = pl.geoid
      else if (pl.latitude != null && pl.longitude != null) {
        pt = albersPoint(pl.longitude, pl.latitude)
        county = pt ? featAt(pt[0], pt[1], countyFeats)?.id ?? null : null
      }
      if (!county) continue
      byCounty.set(county, [...(byCounty.get(county) ?? []), pl])
      if (pt) rings.push({ x: pt[0], y: pt[1], place: pl, county })
    }
    return { byCounty, rings }
  }, [placeRows, countyFeats])
  const mine = useMemo(() => (mapState ? scopeMark(p.scopeCity, placed.byCounty, placed.rings) : null), [mapState, p.scopeCity, placed])
  // #2468: the chosen town's own label gives way to its county's name, so the two never print on top of each other.
  const scopeTownId = mine?.town ? placed.rings.find((g) => g.x === mine.town!.x && g.y === mine.town!.y)?.place.jurisdiction_id : undefined
  const measures = useMemo<Map<string, AreaMeasure>>(
    () =>
      v4
        ? countyMeasures({
            byCounty: places.data?.by_county,
            placesByCounty: new Map([...placed.byCounty].map(([id, ps]) => [id, ps as unknown as PlaceReadingFields[]])),
            compare: p.compare,
            officialsValidated: p.officialsValidated,
            neutral: p.neutral,
          })
        : new Map(),
    [v4, places.data, placed, p.compare, p.officialsValidated, p.neutral],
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
  // Every county of the drilled state is drawn (own reading or its state's colour) once the places have answered.
  const countyLevel = Boolean(mapState) && mode !== 'loading'
  const siteList = useMemo(() => (p.siteLayer ? (sitePoints.data ?? []).filter((s) => !mapState || s.stateCode === mapState) : []), [p.siteLayer, sitePoints.data, mapState])
  const choice = resolveLayer({ requested: requestedLayer, hasSides: mapState ? hasSides || mode === 'loading' : (stance ?? []).some((s) => stateSided(s) > 0 || (s.public_against_meetings ?? 0) > 0), hasSites: (sitePoints.data?.length ?? 0) > 0, hasCameras: Boolean(p.cameraLayer) })
  const showSites = choice.layer === 'sites'
  const showTowns = Boolean(mapState) && mode === 'cities' && !showSites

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
  // #2831: counts pin clicks on the street map. Above 0, the site card opens straight into the building popup; each click
  // is a new count, so clicking the same pin again after closing the popup opens it again.
  const [streetPick, setStreetPick] = useState(0)
  useEffect(() => {
    setStreet(null)
    setOutlineCount(0)
    setStreetPick(0)
  }, [mapState, showSites])
  const target: ViewBox = useMemo(() => {
    if (mapState && focusSite) return fitFrame([focusSite[0] - SITE_ZOOM_HALF, focusSite[1] - SITE_ZOOM_HALF, focusSite[0] + SITE_ZOOM_HALF, focusSite[1] + SITE_ZOOM_HALF], AR, 0, SITE_ZOOM_HALF * 2, rightInset)
    const f = mapState ? featByCode.get(mapState) : null
    return f ? fitFrame(f.bbox, AR, 0.14, 60, rightInset) : COUNTRY_FRAME
  }, [mapState, featByCode, rightInset, focusSite])
  const svgReady = Boolean(statesTopo && byState != null)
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
    } else setHover({ kind, id })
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
    active: hover?.id ?? null,
    setActive: (id) => setHover(id ? { kind: countyLevel ? 'county' : 'state', id } : null),
    initial: p.highlight,
    noun: countyLevel ? 'county' : 'state',
    describe: (id) => (countyLevel ? describeCounty(id) : `${stateName(id)}: ${stateLine(id)}`),
    onActivate: (id) => {
      if (!mapState) drill(id)
    },
  })

  // --- Words and numbers (all from the rows above).
  const stateLine = (code: string) => {
    const st = stanceBy.get(code)
    return stateCountsLine({ name: stateName(code), subject, meetings: meetings.get(code) ?? 0, sides: st?.readingNote ?? null, missing: hasStance ? 'no side known' : null, lean: null }).replace(/^[^:]+: /, '')
  }
  const featOfCounty = (id: string) => countyFeats.find((f) => f.id === id)
  const countyLabel = (id: string) => countyName(featOfCounty(id)?.name ?? id)
  const countyLine = (id: string): string | null => {
    const m = measures.get(id)
    if (m) return readingLine(m.reading, p.side)
    const ps = placed.byCounty.get(id) ?? []
    const s = sumStances(ps)
    return speakersOf(s) > 0 ? `${fmt(s.speakers_against)} against · ${fmt(s.speakers_for)} for` : null
  }
  const describeCounty = (id: string) => `${countyLabel(id)}: ${plural(countyMeetings.get(id) ?? 0, 'meeting', 'meetings')}${countyLine(id) ? `; ${countyLine(id)}` : ''}`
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
        line: countyLine(h.id) ?? ((countyMeetings.get(h.id) ?? 0) > 0 ? `${plural(countyMeetings.get(h.id) ?? 0, 'meeting', 'meetings')} where ${subject} came up.` : null),
      })
      // #2468: the card says a grey county has no reading of its own.
      return own === false && !blank ? { ...c, line: [c.line, 'No reading of its own here: grey, Unknown.'].filter(Boolean).join(' ') } : own ? { ...c, line: c.line ?? 'Coloured by its own reading.' } : c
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
      line: st?.readingNote ?? ((meetings.get(code) ?? 0) > 0 ? `${plural(meetings.get(code) ?? 0, 'meeting', 'meetings')} where ${subject} came up.` : 'No meetings found.'),
    })
  }
  const shown = hover ?? (mapState ? { kind: 'state' as const, id: mapState } : null)
  const callout = infoFor(shown)
  // #2515: the public's and the officials' for and against, for the drilled state or a county in it.
  const areaOf = (d: typeof publicPlaces.data, id: string, kind: 'county' | 'state') =>
    kind === 'county' ? (d?.by_county ?? []).find((a) => a.area_id === id) : d?.state_area
  const sides =
    mapState && shown && (shown.kind === 'county' || shown.id === mapState) && publicPlaces.data && officialsPlaces.data
      ? sideRows(areaOf(publicPlaces.data, shown.id, shown.kind), areaOf(officialsPlaces.data, shown.id, shown.kind))
      : null
  // #2906: the third KPI follows Compare and reads the same state or county rows as the card's Public and Officials lines, so
  // it never says "no side on record" beside a card that shows the officials' 5 against and 3 for.
  const sidedKpi =
    mapState && shown && (shown.kind === 'county' || shown.id === mapState) && publicPlaces.data && officialsPlaces.data
      ? sidedKpiFor({
          side: p.side,
          publicArea: areaOf(publicPlaces.data, shown.id, shown.kind),
          officialsArea: areaOf(officialsPlaces.data, shown.id, shown.kind),
          place: kpiPlaceName(shown.kind, shown.kind === 'county' ? countyLabel(shown.id) : null, stateName(shown.kind === 'county' ? mapState : shown.id)),
        })
      : callout
        ? { value: callout.value, label: sidedKpiLabel(callout.plainLabel, callout.title) }
        : null
  // #2611: the strip's highlighted bar is labelled with the area's name and rank.
  const strip = shown
    ? shown.kind === 'county'
      ? rankStrip(countySided, shown.id, { name: countyLabel(shown.id), among: 'counties' })
      : rankStrip(stateSidedBy, shown.id, { name: stateName(shown.id), among: 'states' })
    : null

  // The hover card in the page's slot: a real passage for the state (national) or for the county (drilled).
  // #2606: on a drilled map a neighbouring state shows no quote card; the column keeps its default until a county is hovered.
  const hoverCode = hover?.kind === 'state' && !mapState ? hover.id : null
  const stateQuote = !touch && hoverCode ? quotes?.get(hoverCode)?.[0] : undefined
  // #2593: the hovered county's own best passage, fetched for that county (its places' top meetings on this reading), after
  // a short pause so a sweep across the map asks only for the county the pointer rests on; cached per county and reading.
  const hoverCounty = !touch && hover?.kind === 'county' ? hover.id : null
  const [passageCounty, setPassageCounty] = useState<string | null>(null)
  useEffect(() => {
    if (!hoverCounty) {
      setPassageCounty(null)
      return
    }
    const t = setTimeout(() => setPassageCounty(hoverCounty), COUNTY_PASSAGE_DEBOUNCE_MS)
    return () => clearTimeout(t)
  }, [hoverCounty])
  const passageNames = passageCounty ? countyPlaceNames(placed.byCounty.get(passageCounty) ?? []) : []
  const countyPassageQ = useQuery({
    queryKey: ['topic-story', topicId, 'county-passage', shownState ?? '', passageCounty ?? '', p.side, p.proposition ?? '', passageNames.join('|')],
    queryFn: () => loadCountyPassage(topicId, shownState ?? '', passageNames, { side: p.side, proposition: p.proposition }),
    enabled: Boolean(shownState && passageCounty && passageNames.length),
    staleTime: 5 * 60_000,
  })
  const countyPassage = hoverCounty && passageCounty === hoverCounty ? countyPassageQ.data ?? null : null
  const inlineVideo = keyNav.keyed || prefersStillMedia() ? 'click' : 'autoplay'
  const cardCounts = hoverCode ? cardCountsLine({ name: stateName(hoverCode), subject, meetings: meetings.get(hoverCode) ?? 0, sides: stanceBy.get(hoverCode)?.readingNote ?? null, missing: null, lean: null }) : null
  const card = stateQuote ? (
    <QuoteCard className="map-hover-card" compact speakerFirst layout={slot ? 'media-meta-quote' : undefined} counts={cardCounts} inlineVideo={inlineVideo} place={stateQuote.place} date={stateQuote.date} quote={slot ? stateQuote.text : excerptAroundMark(stateQuote.text, MAP_CARD_EXCERPT_CHARS)} side={stateQuote.side} speakerName={stateQuote.speakerName} role={stateQuote.role} item={stateQuote.item} meeting={stateQuote.meeting} stanceNote={stateQuote.stanceNote ?? null} videoId={resolveVideoId(stateQuote.videoId, stateQuote.url)} startSeconds={stateQuote.startSeconds ?? startFromUrl(stateQuote.url)} url={stateQuote.url}>
      {hoverCode && !mapState ? (
        <button type="button" className="map-hover-open folio-link-btn" onClick={() => drill(hoverCode)}>
          {keyNav.keyed ? `Press Enter to see ${stateName(hoverCode)}'s counties` : `Click ${stateName(hoverCode)} to see its counties`} <span aria-hidden="true">→</span>
        </button>
      ) : null}
    </QuoteCard>
  ) : countyPassage ? (
    <QuoteCard className="map-hover-card" compact speakerFirst layout={slot ? 'media-meta-quote' : undefined} inlineVideo={inlineVideo} place={[countyPassage.jurisdiction_name ?? countyPassage.city, countyPassage.state_code].filter(Boolean).join(', ')} date={countyPassage.date} quote={slot ? countyPassage.excerpt ?? '' : excerptAroundMark(countyPassage.excerpt ?? '', MAP_CARD_EXCERPT_CHARS)} meeting={countyPassage.title} stanceNote={quoteStanceNote(p.topicSlug, subject, countyPassage.public_stance)} videoId={resolveVideoId(countyPassage.youtube_id ?? countyPassage.video_id, countyPassage.video_url)} startSeconds={countyPassage.start_seconds ?? startFromUrl(countyPassage.video_url)} url={countyPassage.video_url} speakerName={countyPassage.speaker_display_name ?? null} role={countyPassage.speaker_display_name ? countyPassage.speaker_role ?? null : null} />
  ) : null
  const quoteCardShown = card && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      {card}
    </div>
  )
  const siteCardNode = siteCard.sites && (
    <div className="map-hover-wrap" onMouseEnter={keepCard} onMouseLeave={hideSoon}>
      <SiteCard sites={siteCard.sites} onClose={siteCard.close} aboveOpen={streetPick > 0} openSeq={streetPick} />
    </div>
  )
  const cardShown = siteCardNode || quoteCardShown

  // --- Loading and failure (only before the first national shapes: a drill never shows a skeleton).
  if (statesFailed) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} error onRetry={() => void refetch()} />
  if (!svgReady || p.stanceLoading) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} />

  // A license plate reader topic's drilled state with its camera layer: the clustered camera map (#2229).
  if (mapState && p.cameraLayer && choice.layer === 'cameras')
    return <CameraLayerFrame stateCode={mapState} scopeLabel={stateName(mapState)} note={layerNote(choice, stateName(mapState))} controls={<LayerSwitch layer={choice.layer} onLayer={onLayer} locations="cameras" />} />
  // #2454 (owner: "This should be simple county shapes like others not road background"): the drilled state's locations
  // layer stays on the county shapes, with the site marks drawn on them (no street map).

  // --- Colours and key.
  // #2533: while the drilled state's readings load, its counties are drawn in the light base, never the state's colour.
  const countyFill = (id: string): string => drilledCountyFill(mode, fills.get(id)?.colour)
  const nationalPlain = showSites && !mapState
  const siteMarks = showSites ? siteList.flatMap((site) => { const pt = albersPoint(site.longitude, site.latitude); return pt ? [{ site, x: pt[0], y: pt[1] }] : [] }) : []
  const siteBubbles = nationalPlain ? stateSiteBubbles(siteMarks.map((m) => m.site), (c) => { const f = featByCode.get(c); return f ? featCentre(f) : null }, 12) : []
  const fullKey: LegendItem[] = p.positionReading
    ? countyReadingKey({ divergence: p.positionReading.divergence, question: p.positionReading.question, restrict, colourWords: p.positionReading.colourWords })
    : countyReadingKey({ restrict })
  const anySide = Boolean(p.positionReading) || (stance ?? []).some((s) => speakersOf(s) > 0)
  const focusKey: LegendItem[] = mine && !showSites ? [{ key: 'focus', label: `${p.scopeCity}’s county`, color: '#0f172a', shape: 'box' }] : []
  const { key: baseLegend, reading: readingKey } = nationalPlain ? { key: siteBubbles.length ? [STATE_BUBBLE_KEY] : [], reading: [] as LegendItem[] } : showSites ? { key: siteKey(siteMarks.map((m) => m.site)), reading: [] as LegendItem[] } : splitCountyKey([...focusKey, ...fullKey], anySide)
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
  const title = mapState ? (
    <MapMeetingKpis
      subject={subject}
      kpis={drilledKpis({ stateName: stateName(mapState), stateCount: meetings.get(mapState) ?? null, countyName: kpiCounty ? countyLabel(kpiCounty) : null, countyCount: countyKpiCount(placesReady, kpiCounty, countyMeetings), sided: sidedKpi })}
    />
  ) : (
    <MapMeetingKpis subject={subject} kpis={nationalKpis(byState ? byState.reduce((a, s) => a + Math.max(0, s.meetings), 0) : null, titleState ? stateName(titleState) : null, titleState ? meetings.get(titleState) ?? 0 : null)} />
  )

  // The notes under the map. Never "no public comments took a side" for a state the national map coloured.
  const stateNote =
    mapState && mode === 'state'
      ? acrossStateNote(stateName(mapState), { line: places.data?.state_area ? readingLine(areaReading(places.data.state_area), p.side) : drilledSt?.readingNote ?? null, against: Math.max(0, drilledSt?.speakers_against ?? 0), for: Math.max(0, drilledSt?.speakers_for ?? 0) })
      : null
  const sourceNote = mapState && mode !== 'loading' && !showSites ? countySourceNote(stateName(mapState), fills) : null
  const citiesNote = showTowns ? layerNote({ layer: 'cities', fellBack: true }) : null
  const missingSites = choice.missing === 'sites' ? layerNote(choice, mapState ? stateName(mapState) : null) : null

  const frameW = target[2]
  const bunit = frameW / Math.max(240, drawnW || 640)
  // #2411: the town bubbles, pulled apart a few pixels where a cluster (Birmingham and Hoover, Seattle) would hide the smaller
  // ones. Sizes are the real counts'; only places move, and a bubble that moved far keeps a leader line to its true place.
  const bubbles = (() => {
    if (!showTowns) return []
    const moved = nudgeBubbles(
      placed.rings.map((g) => ({ id: g.place.jurisdiction_id, x: g.x, y: g.y, r: TOWN_DOT_PX })),
      { scale: bunit },
    )
    const byId = new Map(moved.map((m) => [m.id, m]))
    return [...placed.rings]
      .sort((a, b) => (b.place.meetings || 0) - (a.place.meetings || 0) || (a.place.jurisdiction_id < b.place.jurisdiction_id ? -1 : 1))
      .map((g) => ({ ...g, at: byId.get(g.place.jurisdiction_id)! }))
  })()
  // Town names (#2436), placed clear of one another and of the bubbles, from the nudged places.
  const labelSize = labelUnits(bunit * 12, frameW, drawnW, Math.max(12, MAP_MIN_LABEL_PX))
  const townLabels = showTowns
    ? placeTownLabels(
        bubbles.map((g) => ({ id: g.place.jurisdiction_id, x: g.at.x, y: g.at.y, r: g.at.r * bunit + bunit * 1.2, text: townName(g.place), meetings: g.place.meetings || 0 })),
        { size: labelSize, frame: [target[0], target[1], target[0] + target[2], target[1] + target[3]] },
      )
    : []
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
              {!mapState && <p className="mt-1 text-sm text-stone-700 [text-wrap:balance]">{sides ? callout.plainLabel : callout.label}</p>}
              {callout.split && <p className="mt-0.5 text-sm font-semibold text-stone-700">{callout.split}</p>}
              {callout.rank && <p className="mt-1 text-sm font-bold text-stone-800" data-callout-rank="">{callout.rank}</p>}
              {callout.line && <p className="mt-1 text-sm text-stone-700">{callout.line}</p>}
              {/* #2592: with one question chosen, the card says which question its counts are for. */}
              {calloutQuestion(p.positionReading) && (
                <p className="mt-1 text-xs text-stone-700" data-callout-question="">
                  {calloutQuestion(p.positionReading)}
                </p>
              )}
              {sides && (
                <dl className="mt-2 space-y-0.5 text-sm" data-callout-sides="">
                  {sides.map((r) => (
                    <div key={r.who} className="flex items-center gap-1.5">
                      <dt className="w-[4.5rem] font-semibold text-stone-700">{r.who}</dt>
                      {r.read ? (
                        <dd className="flex items-center gap-2 text-stone-800">
                          <span className="inline-flex items-center gap-1">
                            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: SIDE_ROW_COLORS.against }} aria-hidden="true" />
                            {r.against.toLocaleString('en-US')} against
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: SIDE_ROW_COLORS.for }} aria-hidden="true" />
                            {r.for.toLocaleString('en-US')} for
                          </span>
                        </dd>
                      ) : (
                        <dd className="text-stone-500">not read yet</dd>
                      )}
                    </div>
                  ))}
                </dl>
              )}
            </>
  )
  const stripNode = strip && callout?.rank ? <RankStrip strip={strip} /> : null
  const calloutNode = callout && (
            <aside
              className={calloutClass}
              data-callout=""
              aria-live="off"
            >
              {calloutInColumn && kpisShown ? (
                <div className="grid grid-cols-2 gap-4" data-callout-columns="">
                  <div className="min-w-0">
                    {readingNode}
                    {stripNode}
                  </div>
                  <div className="min-w-0">{kpisShown}</div>
                </div>
              ) : (
                <>
                  {readingNode}
                  {/* #2631: the rows stay under a hovered county's reading; their heading says whose they are. */}
                  {kpisShown}
                  {stripNode}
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
        titleClassName="max-md:sr-only basis-full min-w-0"
        legend={legend}
        controls={
          <>
            {(p.siteLayer && (sitePoints.data?.length ?? 0) > 0) && <LayerSwitch layer={choice.layer} onLayer={onLayer} />}
            {p.cameraLayer && <LayerSwitch layer={choice.layer} onLayer={onLayer} locations="cameras" />}
            {!showSites && p.compareControl}
          </>
        }
      >
        <div className="relative" onMouseLeave={() => (touch ? undefined : hideSoon())}>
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
            aria-label={mapState ? `Map of ${stateName(mapState)}, drilled in from the United States map. Counties are coloured by the same reading as the states.` : `Map of the United States by state. Each state is coloured by the reading of meetings where ${subject} came up. Click a state to fly into its counties.`}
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
                const fill = nationalPlain ? '#f8fafc' : showSites ? HOUSE_THEME.neutral : mapState && code !== mapState ? threeColour(national, restrict) : mapState && !countiesOn ? COUNTY_LOADING : national
                return (
                  <path
                    key={f.id}
                    d={featPath(f)}
                    data-state={code}
                    data-box=""
                    data-active={hover?.kind === 'state' && hover.id === code ? '' : undefined}
                    fill={fill === NOT_CHECKED.fill ? NOT_CHECKED.fill : fill}
                    stroke="#57534e"
                    strokeOpacity={0.55}
                    strokeWidth={0.8}
                    vectorEffect="non-scaling-stroke"
                    opacity={stateOpacity(code)}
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
                    opacity={hover?.kind === 'county' && hover.id !== f.id ? 0.55 : 1}
                    style={{ cursor: 'pointer' }}
                    onMouseEnter={() => enter({ kind: 'county', id: f.id })}
                    onClick={() => pick('county', f.id)}
                  />
                ))}
              </g>
            )}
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
                  siteCard.pick(sites)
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
            {/* The towns with meetings, only where nothing at all could be coloured (#2402). */}
            {showTowns && (
              <g data-towns="">
                {/* A thin line from a bubble that moved far back to the town's true place (#2411). */}
                <g pointerEvents="none" data-leaders="">
                  {bubbles.filter((g) => g.at.leader).map((g) => (
                    <g key={g.place.jurisdiction_id} data-leader={g.place.jurisdiction_id}>
                      <line x1={g.at.ox} y1={g.at.oy} x2={g.at.x} y2={g.at.y} stroke="#0f172a" strokeOpacity={0.55} strokeWidth={bunit} />
                      <circle cx={g.at.ox} cy={g.at.oy} r={1.6 * bunit} fill="#0f172a" fillOpacity={0.7} stroke="#ffffff" strokeWidth={0.6 * bunit} />
                    </g>
                  ))}
                </g>
                {/* Larger first, so the smaller bubbles are drawn on top and stay hoverable. */}
                {bubbles.map((g) => (
                  <circle
                    key={g.place.jurisdiction_id}
                    className="stance-map-place"
                    cx={g.at.x}
                    cy={g.at.y}
                    r={g.at.r * bunit}
                    tabIndex={0}
                    role="img"
                    aria-label={`${townName(g.place) || g.place.jurisdiction_name}: ${plural(g.place.meetings || 0, 'meeting', 'meetings')}`}
                    onFocus={() => setRingHover(g.place.jurisdiction_id)}
                    onBlur={() => setRingHover(null)}
                    onMouseLeave={() => setRingHover(null)}
                    fill={BUBBLE_FILL}
                    stroke="#ffffff"
                    strokeWidth={bunit}
                    data-meetings={g.place.meetings || 0}
                    onMouseEnter={() => {
                      enter({ kind: 'county', id: g.county })
                      setRingHover(g.place.jurisdiction_id)
                    }}
                  >
                    <title>{`${townName(g.place) || g.place.jurisdiction_name}: ${plural(g.place.meetings || 0, 'meeting', 'meetings')}`}</title>
                  </circle>
                ))}
                <g pointerEvents="none" aria-hidden="true" data-town-labels="">
                  {townLabels.filter((l) => l.id !== ringHover && l.id !== scopeTownId).map((l) => (
                    <text key={l.id} x={l.x} y={l.y} textAnchor={l.anchor} dominantBaseline="central" style={{ fontSize: labelSize, fontWeight: 600, fill: '#0f172a', stroke: '#ffffff', strokeWidth: labelSize * 0.32, strokeLinejoin: 'round', paintOrder: 'stroke', fontFamily: 'inherit' }}>
                      {l.text}
                    </text>
                  ))}
                </g>
                {ringHover && (() => {
                  const g = bubbles.find((x) => x.place.jurisdiction_id === ringHover)
                  return g ? (
                    <text x={g.at.x} y={g.at.y - g.at.r * bunit - labelSize * 0.9} textAnchor="middle" dominantBaseline="central" pointerEvents="none" aria-hidden="true" data-bubble-hint="" style={{ fontSize: labelSize, fontWeight: 700, fill: '#0f172a', stroke: '#ffffff', strokeWidth: labelSize * 0.32, strokeLinejoin: 'round', paintOrder: 'stroke', fontFamily: 'inherit' }}>
                      {townName(g.place) || g.place.jurisdiction_name} · {plural(g.place.meetings || 0, 'meeting', 'meetings')}
                    </text>
                  ) : null
                })()}
              </g>
            )}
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
      {/* #2518: the hover hint is not drawn (the card and the key say it); a touch screen keeps its one tap line. */}
      {touch && (
        <p className="mt-1 text-sm leading-snug text-stone-700" aria-live="off">
          {mapState ? 'Tap a county to see its numbers.' : 'Tap a state to fly into its counties.'}
        </p>
      )}
      {!slot && cardShown}
      {/* #2499: the county-reading sentence below already says how the state's meetings are placed; the state sentence repeated the card. */}
      {stateNote && !sourceNote && <p className="stance-note" data-state-note="">{stateNote}</p>}
      {/* #2518: the "N of M counties have a reading" line is not drawn: the key's Unknown swatch says what grey means. */}
      {citiesNote && <p className="stance-note" data-layer-note="cities">{citiesNote}</p>}
      {placesFailed && (
        <p className="stance-note" data-places-failed="">
          County readings didn&rsquo;t load.{' '}
          <button type="button" className="text-teal-800 underline" onClick={() => void places.refetch()}>Retry</button>
        </p>
      )}
      {missingSites && <p className="stance-note" data-layer-note="sites">{missingSites}</p>}
      {siteMarks.length > 0 && <p className="stance-note" data-site-credit="">{siteCredit(siteMarks.map((m) => m.site))}</p>}
      {street && outlineCount > 0 && <p className="stance-note" data-outline-credit="">{OUTLINE_CREDIT}</p>}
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
        {p.strongVerbNote ? <p className="mt-1 text-xs text-stone-500" data-testid="strong-verb-note">{p.strongVerbNote}</p> : null}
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
