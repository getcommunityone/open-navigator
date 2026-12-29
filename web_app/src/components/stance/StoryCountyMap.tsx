import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import MapSkeleton, { useStateAspect } from './MapSkeleton'
import { useQuery } from '@tanstack/react-query'
import { useMapCardSlot } from './MapCardSlot'
import { CARD_HOLD_MS } from './mapCardHold'
import { tabBetweenMapAndCard } from './mapCardKeys'
import { COUNTIES_ALBERS_TOPO, albersPoint, bboxOf, dotsFor, featAt, fetchTopo, toFeats } from '../../lib/dotMatrix'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { dotSides, speakersOf, sumStances, type StanceCounts } from '../../utils/boxSplit'
import {
  areaReading,
  placeReading,
  readingSquareCounts,
  shownFill,
  readingLine,
  compareReading,
  divergenceNote,
  divergentAreas,
  DIVERGENCE_COLORS,
  sumReadings,
  countyReadingKey,
  sideNoun,
  type AreaReading,
  type ReadingFill,
} from '../home/readingKey'
import type { PublishReason, TopicAreaReading, TopicCompare, TopicDivergence, TopicNeutral, TopicSide } from '../../api/topics'
import NotCheckedPattern from '../home/NotCheckedPattern'
import { restrictsTopic } from '../../utils/propositionColor'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { BOX_COLORS, LEGEND_LABEL, featPath, positionLine, stanceLine } from '../home/StoryStatesMap'
import { COUNTY_NO_RECORDINGS_FILL, COUNTY_NO_RECORDINGS_LABEL, COUNTY_NO_RECORDINGS_STROKE, countyRecorded, coverageCase, coverageCaseLine, recordedAllPlaceable } from '../../utils/coverageCase'
import type { TopicPositions } from '../../utils/topicPositions'
import {
  hasDisagreement,
  leanLine,
  type LeanCounts,
} from '../home/storyColors'
import { excerptAroundMark } from '../../lib/highlight'
import QuoteCard from './QuoteCard'
import { COMMENT_NOTE, COVERAGE_NOTE, READING_NOTE, placeWords } from './countyMapWords'
import { countyPlaceIds, isSchoolDistrict, placesInCounty, townName, type CountySides } from './countyPlaces'
import CountyMeetingPager from './CountyMeetingPager'
import { dataCenterQuoteNote } from '../../utils/topicPositions'
import { MAP_CARD_EXCERPT_CHARS, resolveVideoId, startFromUrl } from './quoteCardUtils'
import type { MapPassage } from './StoryDotMap'
import { isNarrowScreen, isTouchOnly, prefersStillMedia } from '../../utils/touchOnly'
import { useFingerPress } from '../../hooks/useFingerPress'
import { pointerLeaveKeepsPlace, useMapKeyboard, westToEast } from '../../hooks/useMapKeyboard'
import { useChartWidth } from './useChartWidth'
import { pickInsight, type InsightInput } from '../../utils/chartInsight'
import { drillThen, frameOfBounds } from '../../utils/heroZoom'
import ChartFrame, { Swatch, type LegendItem } from '../chart/ChartFrame'
import { splitCountyKey, withNoSideMeetings } from './countyMapKey'
import { MEETINGS_RAMP, countyShade, keepsCountyShading, meetingsKey, meetingsNoSideKey, meetingsShade, noSideCountyFill, COUNTY_NO_SIDE_RAMP, recordedCountyShares, shareBasis, shareFill, MEETINGS_NONE, shareKey, shareLine, shareScale, sharesServed, sideRowWords } from '../home/shapeMeasure'
import type { TopicRecordedPlace } from '../../api/topics'
import { rollUpCounties } from './countyRollup'
import { drawableSites, featCentre, scaledUnit, siteKey, zoomFactor, zoomHelps, zoomSplits, zoomToBox, type MapSite, type SiteBox } from './siteMarkers'
import { SHELTER_PRIVACY_NOTE, layerNote, locationTopicSlug, ownLayer, resolveLayer, type MapLayer, type PickableLayer, type UnplacedSplit } from './mapLayer'
import LayerSwitch from './LayerSwitch'
import RulesLayerFrame from './RulesLayerFrame'
import { PointCredit, PointMarks, PointStatus, PointStreet } from './PointLayer'
import type { StationKind } from '../../api/publicSafetyStations'
import { POINT_LAYERS, pointLayerOf, pointMarks, pointStateKey, streetFocus, usePointGroups, usePointStates, type StreetFocus } from './pointLayers'
import { useRuleAreas } from '../../api/rentalRules'
import SiteMarks from './SiteMarks'
import SiteCard, { useSiteCard, useTopicPlaceSites } from './SiteCard'
import SiteCreditLine from './SiteCreditLine'
import { MAP_MIN_LABEL_PX, TALL_ASPECT, labelUnits, mapAspect } from '../../utils/mapFit'

/** Meetings for one government in the scoped state (meeting-mentions `counts.by_place`, #1039). */
export interface PlaceCount extends LeanCounts {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  geoid?: string | null
  latitude?: number | null
  longitude?: number | null
  meetings: number
  /** Real speaker sums for this government's meetings (#1106); 0 or missing when none are on record. */
  speakers_for?: number
  speakers_against?: number
  speakers_question?: number
  speakers_neutral?: number
  caption_comments?: number
  caption_for_cues?: number
  caption_against_cues?: number
  official_for_meetings?: number
  official_against_meetings?: number
  official_divided_meetings?: number
  /** Topic stories (#1349): meetings the AI read where the public didn't speak on the topic (missing, never split). */
  silent_meetings?: number
  /** v4 readings (#2016): meetings read for the side's position, and whether this government may be coloured with a side. */
  lean_meetings?: number
  publishable?: boolean | null
  publish_reason?: PublishReason | null
}


function commentBands(places: PlaceCount[]): StanceCounts {
  const total = places.reduce((n, p) => n + (p.caption_comments ?? 0), 0)
  const forCues = places.reduce((n, p) => n + (p.caption_for_cues ?? 0), 0)
  const againstCues = places.reduce((n, p) => n + (p.caption_against_cues ?? 0), 0)
  return {
    speakers_for: forCues,
    speakers_against: againstCues,
    speakers_question: 0,
    speakers_neutral: Math.max(0, total - forCues - againstCues),
  }
}

interface Props {
  stateCode: string
  /** The city the story is scoped to, if any: the county holding it stands out. */
  scopeCity?: string | null
  /** The scope label, for the figure's accessible name. */
  scopeLabel: string
  byPlace: PlaceCount[]
  /** #3202: every government with recorded meetings in the state (the places API's `recorded_places`): the share's
   *  denominator. Absent or null: no share, and the meetings shading stays a count. */
  recordedPlaces?: TopicRecordedPlace[] | null
  /** Narrow the story to another state, or broaden it to the whole country (null). */
  onPickState: (stateCode: string | null) => void
  labelledBy?: string
  /** The scope's meeting passages, newest first. One is quoted while a county is hovered; nothing at rest (#1002). */
  passages?: MapPassage[] | null
  /** Where the desktop hover card goes (#1307, the home page's text column under Start). None → under the legend. */
  cardSlot?: HTMLElement | null
  /**
   * A click (or a tap on a phone) on a county or a town ring drills into the story (#1307, the home hero): `city` is the
   * ring's town, or the county's town with the most meetings on record, or null for the state. None → a click selects.
   */
  onDrill?: (city: string | null) => void
  /** Called at the click, before the drill's zoom (#1564): the page can warm what the next view needs meanwhile. */
  onDrillStart?: (city: string | null) => void
  /**
   * Story screens (#1707): a click on a county, or on a town's ring (#2332: no map click narrows the story by itself), lists the
   * places in the county that have meetings (from the rows already loaded), each a button that calls this, or says there are none.
   */
  onTown?: (city: string) => void
  /** #4254: the county the address opens (5-digit FIPS), and its setter. The page owns it, so a link reopens the same county. */
  county?: string | null
  onCounty?: (geoid: string | null) => void
  /**
   * The story's topic in the meetings endpoint's words (`data-centers`, or a topic id; #1894). With `onTown`, a click on a county
   * also lists the county's meetings on it under the town buttons, fetched only then. None: no meetings list.
   */
  meetingsTopic?: string | number
  /** What came up, for the title and captions ("water fluoridation", #1349); the data center story by default. */
  subject?: string
  /**
   * A topic story's own position words (#1349, utils/topicPositions): the `speakers_*` counts are then MEETINGS as the AI
   * read them, and the legend, hover line and note say so in the topic's words. None: speakers on record (data centers).
   */
  positions?: TopicPositions
  /** Meetings in the state the server couldn't place on any government (#1349): added to the "couldn't be placed" note. */
  unplacedMeetings?: number
  /**
   * Title, legend, notes and data table beside/under the map (#1374). Home passes false: the hero already names the place
   * and the panel crowded the map. Story Overview keeps the default (true).
   */
  chrome?: boolean
  /**
   * The topic's v4 position readings (#2016). With it, a county is filled teal or red ONLY where publishable (the API's
   * `by_county` row, else its governments' `by_place` rows), plum where meetings were read but it is not, and grey where
   * none was read; towns are filled by their own `by_place` reading; the key is the shared `topicReadingKey`. Without it,
   * the v1 and speaker colouring is unchanged. `byCounty` may be empty (`proposition_area_summary` not built yet).
   */
  positionReading?: {
    side: TopicSide
    byCounty: TopicAreaReading[]
    stateArea?: TopicAreaReading | null
    /** The Compare menu's choice (#2038). In divergence, counties are the public's reading, "not checked yet" until the
     *  officials axis is validated, and `divergence` marks the counties where the two took opposite sides. */
    compare?: TopicCompare
    neutral?: TopicNeutral
    divergence?: TopicDivergence | null
    /** The question the map is coloured by (#2080): the key names it. */
    question?: string | null
    /** The proposition's slug (#2134): a restrict proposition draws for = red, against = teal. */
    proposition?: string | null
    /** #2592: under All questions, what teal and red mean across the topic's questions (the key's words). */
    colourWords?: ColourWords | null
  } | null
  /** The Compare menu (#2038), in the frame's top-right control slot. */
  compareControl?: ReactNode
  /** What the map is filtered to and why (#2038): shown with the map's notes. */
  readingNotes?: ReactNode
  /** Extra real findings for the title (#1409): the topic's timeline years, heat by year, the top concern in opposing turns. */
  insightExtras?: Pick<InsightInput, 'years' | 'heatByYear' | 'concern'>
  /** Data center sites to mark (#2212): diamonds by status, keyed and credited. Absent on other topics. */
  sites?: readonly MapSite[] | null
  /** #2393: the state's locations are still loading (the drilled map waits for them when the locations layer is chosen). */
  sitesPending?: boolean
  /** The layer the reader asked for (`?layer=`, #2233); null: comments where a comment took a side, else sites, else cities. */
  layer?: MapLayer | null
  /** Switches between comments and data center locations; the switch shows only where there are sites. */
  onLayer?: (layer: PickableLayer) => void
  /** A license plate reader topic (#2229): the switch offers Camera locations, drawn as clustered pins. */
  cameraLayer?: boolean
  /** #2960: the Access to health care story: the switch offers Health center locations, drawn as clustered pins. */
  healthLayer?: boolean
  /** #4022: the Traffic safety story: the switch offers Deadly crashes, drawn as clustered pins. */
  crashLayer?: boolean
  /** #3978: the Entertainment story: the switch offers Venues and parks, drawn as clustered pins. */
  venueLayer?: boolean
  /** #4220: the Fire and EMS or Police staffing story: the switch offers Stations of this kind, drawn as clustered pins. */
  stationKind?: StationKind | null
  /** #3102: the Short-term rentals story: the switch offers where a place's own law allows them, once one has been read. */
  rulesLayer?: boolean
  /**
   * #2400: the state's for/against split on the national map when none of it could be placed on a town here. With it and no
   * coloured area, the map shows the towns with meetings and a note with the split, never an empty comments map.
   */
  unplacedSplit?: UnplacedSplit | null
  /** #2405: the topic's own locations layer (data center sites, or cameras); any other requested locations layer is ignored. */
  locationsLayer?: 'sites' | 'cameras' | 'shelters' | 'jobs' | 'health' | null
}

const fmt = (n: number) => n.toLocaleString('en-US')
const plural = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`
const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
/** The Census bubble map's county fill (#2402): plain shapes on a light ground. */
const COUNTY_LIGHT = '#f8fafc'
// Site marks group when closer than this many mark units (#2641).
const SITE_NEAR = 3
const norm = (s?: string | null) => (s ?? '').trim().toLowerCase()

/**
 * The Where? map at state scope (#1039), drawn like the Census explorer's county bubble map (#2402): the state's counties as plain
 * shapes on a light fill, its neighbours as thin outlines, no dot grid. On the comments layer a county takes the colour of the
 * side its meetings took (the home box map's colours, #1106) and a county with meetings but no side is grey, light to dark by its
 * real meeting count; with no side anywhere every county shades by its meetings (#2916), never town dots. A government counts
 * toward the county the API names (`county_geoid`); one with none is placed in the county its coordinates fall in. The page's national -> state zoom
 * is one eased flight (utils/heroZoom). United States broadens back to the national map.
 */
export default function StoryCountyMap({ stateCode, scopeCity = null, scopeLabel, byPlace, recordedPlaces = null, onPickState, labelledBy, passages, cardSlot = null, onDrill, onDrillStart, onTown, county = null, onCounty, meetingsTopic, subject, positions, unplacedMeetings = 0, chrome = true, insightExtras, positionReading = null, compareControl = null, readingNotes = null, sites = null, sitesPending = false, layer: askedLayer = null, onLayer, cameraLayer = false, healthLayer = false, crashLayer = false, venueLayer = false, stationKind = null, rulesLayer = false, unplacedSplit = null, locationsLayer = null }: Props) {
  const rules = useRuleAreas(stateCode, rulesLayer)
  const hasRules = rules.places.length > 0
  const requestedLayer = ownLayer(askedLayer, cameraLayer ? 'cameras' : healthLayer ? 'health' : crashLayer ? 'crashes' : venueLayer ? 'venues' : stationKind ? 'stations' : rulesLayer ? 'rules' : locationsLayer)
  // #2675: the homelessness story's locations are shelters, drawn with the same site marks and clusters.
  const shelterLayer = locationsLayer === 'shelters'
  // #2709: the Jobs and workforce story's locations are American Job Centers, drawn the same way.
  const jobLayer = locationsLayer === 'jobs'
  // The card goes in the page's place for it: the home page's, else the story screen's text column (#1768).
  const slot = useMapCardSlot(cardSlot)
  const what = subject ?? 'a data center'
  const [hover, setHover] = useState<string | null>(county)
  const siteCard = useSiteCard()
  // #3979: above the loading returns. A shelter card opened on Homelessness does not stay on another topic.
  const placeSites = useTopicPlaceSites(locationTopicSlug({ shelterLayer, jobLayer, siteLayer: locationsLayer === 'sites' }), siteCard)
  // #2641: clicking a numbered site cluster zooms the map to its sites; each step is kept so Back steps out one level.
  const [siteZoom, setSiteZoom] = useState<SiteBox[]>([])
  useEffect(() => setSiteZoom([]), [stateCode])
  // The map's drawn width (#1309): it is capped by the screen's height, so its labels are sized from what is really drawn.
  const { ref: fitRef, width: drawnWidth } = useChartWidth<HTMLDivElement>(0)
  // A county or town drill (#1552): the map zooms straight into the county, then the page opens it.
  const svgRef = useRef<SVGSVGElement>(null)
  // #2402: the drill zooms to the county's own shape (no grid of boxes to frame any more).
  const countyBounds = useRef<Map<string, [number, number, number, number]>>(new Map())
  const drillTo = (county: string, city: string | null) => {
    onDrillStart?.(city)
    const b = countyBounds.current.get(county)
    drillThen(svgRef.current, b ? { to: frameOfBounds(b) } : { selector: `[data-group="${county}"]` }, () => onDrill?.(city))
  }
  // With the card outside the map (#1307), leaving the map hides it after a moment, so the mouse can reach its link.
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  // Latest `keyed` for the leave timer (#1177). The timer fires after this render, so it reads the ref, not a closure.
  const keyboardKeyed = useRef(false)
  const keepCard = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }
  // A click or Enter on a county pins its card (#1706) where the page has no drill of its own: leaving the map or Escape then
  // returns to the pinned county, and only another pick or Escape changes it.
  // Only a story screen that doesn't drill keeps a card open on a click (#1706); a page that drills, or that gives the card its
  // own slot (the home page), keeps its own behaviour.
  const keepOpen = chrome && !cardSlot && !onDrill
  const pinned = useRef<string | null>(null)
  // The county a click or Enter chose (#1707), whose places are listed under the map; a ring hovered or focused names itself.
  // #4254: it is the county in the address, so a link or a refresh opens it again and Back closes it.
  const picked = county
  const setPicked = (id: string | null) => onCounty?.(id)
  // #2450: the town (jurisdiction_id) whose bubble was clicked, when narrower than the county; and how many times the same
  // place was clicked again, each of which moves its meeting card on one video.
  const [pickedPlace, setPickedPlace] = useState<string | null>(null)
  const [advance, setAdvance] = useState(0)
  const pickPlace = (county: string, placeId: string | null) => {
    if (county === picked && placeId === pickedPlace) return setAdvance((n) => n + 1)
    setPicked(county)
    setPickedPlace(placeId)
    setAdvance(0)
  }
  // Whether the pointer is on the map or its card (#2068). The rest of the map dims around the county shown only while it is:
  // a county kept open by a click keeps its card and outline once the pointer leaves, but never leaves the map faded.
  const [over, setOver] = useState(false)
  // The pinned county again as state, so the card's wrapper can say it is pinned (a ref alone doesn't re-render).
  const [pinnedId, setPinnedId] = useState<string | null>(null)
  const pin = (id: string | null) => {
    pinned.current = id
    setPinnedId(id)
  }
  const leaveMap = () => {
    setOver(false)
    keepCard()
    const apply = () => {
      if (pointerLeaveKeepsPlace(keyboardKeyed.current)) return
      setHover(pinned.current ?? picked)
    }
    if (!slot) apply()
    else hideTimer.current = setTimeout(apply, CARD_HOLD_MS)
  }
  // Close a card kept open (its Close button, or Escape with focus inside it, #1768): not kept, not shown, and focus back on the
  // map. The map takes focus first, while a county is still shown, so its focus handler does not start on another county.
  const closeCard = () => {
    pin(null)
    svgRef.current?.focus({ preventScroll: true })
    setHover(null)
  }
  const setShown = (id: string | null) => setHover(id ?? pinned.current ?? picked)
  // The address changed (a link, Back, or the bar's way out): the map follows it.
  useEffect(() => setHover(county), [county])
  useEffect(() => keepCard, [])
  const stateFips = FIPS_OF_CODE[stateCode] ?? null
  const stateName = STATE_CODE_TO_NAME[stateCode] ?? stateCode
  const aspect = useStateAspect(stateCode)
  const { data: topo, isError, refetch } = useQuery({
    queryKey: ['us-atlas-counties-albers'],
    queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO),
    staleTime: 1000 * 60 * 60,
  })

  const grid = useMemo(() => {
    if (!topo || !stateFips) return null
    const feats = toFeats(topo, 'counties').filter((f) => f.id.startsWith(stateFips))
    if (!feats.length) return null
    const bbox = bboxOf(feats)
    return { feats, bbox, ...dotsFor(feats, bbox, 60) }
  }, [topo, stateFips])
  // #2212: the sites inside this state's counties, projected like the town rings.
  const siteMarks = useMemo(() => {
    if (!grid || !sites?.length) return []
    return drawableSites(sites).flatMap((site) => {
      const pt = albersPoint(site.longitude, site.latitude)
      return pt && featAt(pt[0], pt[1], grid.feats) ? [{ site, x: pt[0], y: pt[1] }] : []
    })
  }, [grid, sites])
  // The sites drawn (#2454), for the key.
  const siteList = useMemo(() => siteMarks.map((m) => m.site), [siteMarks])
  // #2402: the neighbouring states, drawn as thin outlines around the state's own counties (no dot grid, no pattern).
  const neighbours = useMemo(() => {
    if (!topo || !stateFips || !grid) return []
    // Only the states that reach into this map's frame (Alaska and Hawaii sit inset elsewhere on the Albers canvas).
    const [x0, y0, x1, y1] = grid.bbox
    const mx = (x1 - x0) * 0.06
    const my = (y1 - y0) * 0.06
    try {
      return toFeats(topo, 'states').filter((f) => f.id !== stateFips && f.bbox[0] < x1 + mx && f.bbox[2] > x0 - mx && f.bbox[1] < y1 + my && f.bbox[3] > y0 - my)
    } catch {
      return []
    }
  }, [topo, stateFips, grid])

  // Each government's county, and its ring position when it isn't a county itself.
  const placed = useMemo(() => {
    if (!grid) return null
    // #2916: each government counts toward its county (the API's county_geoid; coordinates only where it gave none).
    const { byCounty, unplaced } = rollUpCounties(byPlace, new Set(grid.feats.map((f) => f.id)), albersPoint, (x, y) => featAt(x, y, grid.feats)?.id ?? null)
    const counts = new Map([...byCounty].map(([id, ps]) => [id, ps.reduce((a, p) => a + p.meetings, 0)]))
    const stances = new Map<string, StanceCounts>()
    const captions = new Map<string, StanceCounts>()
    // v4 (#2016): each county's reading, from the API's area row when it has one, else summed over its governments.
    const mode = positionReading?.compare ?? 'all'
    const officialsValidated = positionReading?.divergence?.officials_validated === true
    const apiCounty = new Map((positionReading?.byCounty ?? []).map((a) => [a.area_id, a]))
    const readings = new Map<string, AreaReading>()
    const fills = new Map<string, ReadingFill>()
    if (positionReading) {
      for (const [id, ps] of byCounty) {
        const a = apiCounty.get(id)
        const r = compareReading(a ? areaReading(a) : sumReadings(ps.map(placeReading)), mode, officialsValidated)
        readings.set(id, r)
        const f = shownFill(r, positionReading.neutral)
        if (f) fills.set(id, f)
      }
    }
    for (const [id, ps] of byCounty) {
      if (positionReading) break
      const st = sumStances(ps)
      if (speakersOf(st) > 0) stances.set(id, st)
      const comments = commentBands(ps)
      if (comments.speakers_for + comments.speakers_against > 0) captions.set(id, comments)
    }
    // #1117: Jev's public-against / disagreement meetings summed over the county's governments.
    const leans = new Map<string, { public_against_meetings: number; disagreement_meetings: number }>()
    for (const [id, ps] of byCounty) {
      if (positionReading) break
      const l = ps.reduce(
        (a, p) => ({
          public_against_meetings: a.public_against_meetings + Math.max(0, p.public_against_meetings || 0),
          disagreement_meetings: a.disagreement_meetings + Math.max(0, p.disagreement_meetings || 0),
        }),
        { public_against_meetings: 0, disagreement_meetings: 0 },
      )
      if (l.public_against_meetings > 0 || l.disagreement_meetings > 0) leans.set(id, l)
    }
    return { byCounty, counts, stances, captions, leans, unplaced, readings, fills }
  }, [grid, byPlace, positionReading])

  // Each dot's side (grid order): a county with speakers on record is banded left to right by its real counts, as on the home map.
  const sides = useMemo(() => {
    if (!grid || !placed) return null
    const idx = new Map<string, number[]>()
    grid.dots.forEach((d, i) => idx.set(d.id, [...(idx.get(d.id) ?? []), i]))
    const out = new Array<ReturnType<typeof dotSides>[number]>(grid.dots.length).fill(null)
    // v4 (#2016): a county is one colour, never banded by counts.
    if (positionReading) {
      grid.dots.forEach((d, i) => {
        out[i] = placed.fills.get(d.id) ?? null
      })
      // #2134: a publishable county with enough meetings splits its squares by share, banded left to right.
      for (const [id, is] of idx) {
        const counts = readingSquareCounts(placed.readings.get(id), positionReading.neutral ?? 'exclude')
        if (!counts) continue
        dotSides(is.map((i) => grid.dots[i]!), counts).forEach((side, k) => {
          out[is[k]!] = side
        })
      }
      return out
    }
    for (const [id, st] of new Map([...placed.stances, ...placed.captions])) {
      const is = idx.get(id) ?? []
      dotSides(is.map((i) => grid.dots[i]!), st).forEach((side, k) => {
        out[is[k]!] = side
      })
    }
    return out
  }, [grid, placed, positionReading])
  // Keyboard (#1146): one tab stop, the arrows move west to east between the counties with meetings (all, when none).
  const order = useMemo(() => {
    if (!grid || !placed) return []
    const withMeetings = westToEast(grid.dots, (i) => ((placed.counts.get(grid.dots[i]!.id) ?? 0) > 0 ? grid.dots[i]!.id : null))
    return withMeetings.length ? withMeetings : westToEast(grid.dots, (i) => grid.dots[i]!.id)
  }, [grid, placed])
  // A pin belongs to the state and the data it was made in (review of #1712): another state, or data without the pinned
  // county, clears it, so no card and no dimmed map is left behind.
  useEffect(() => {
    pinned.current = null
    setPinnedId(null)
    setHover(picked)
    // Only on another state: `picked` is already null when its county is elsewhere.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateCode])
  useEffect(() => {
    if (pinned.current && placed && !placed.byCounty.has(pinned.current)) {
      pinned.current = null
      setPinnedId(null)
      setHover(null)
    }
  }, [placed])
  const touch = isTouchOnly()
  // #4566: a narrow screen with a hover pointer still gets words true for a finger and a mouse.
  const narrow = !touch && isNarrowScreen()
  // #1252: a finger tap on a hover-capable device is a touch too (no card, no pinned card); read from the press, not (hover).
  const finger = useFingerPress()
  const touchNow = () => touch || finger.fingerNow()
  // A click keeps a county's card open (and the rest of the map dimmed) only when it has a card to keep (#2068). A county with
  // no passage to show is just hovered: it clears as the pointer leaves, and the map is never left faded around it.
  const hasCard = (id: string) =>
    (passages ?? []).some((m) => m.evidence && (placed?.byCounty.get(id) ?? []).some((p) => norm(p.jurisdiction_name) === norm(m.jurisdiction_name)))
  const pinCounty = (id: string) => pin(!touchNow() && keepOpen && hasCard(id) ? id : null)
  const keyNav = useMapKeyboard<string>({
    keys: order,
    active: hover,
    setActive: setShown,
    noun: 'county',
    // Enter drills like a click (#1307), when the page drills.
    onActivate: !onDrill
      ? (id) => {
          if (!touchNow() && keepOpen) pinCounty(id)
          pickPlace(id, null)
          setHover(id)
        }
      : (id) => {
          const t = [...(placed?.byCounty.get(id) ?? [])].filter((p) => p.jurisdiction_type !== 'county').sort((a, b) => b.meetings - a.meetings)[0]
          drillTo(id, t ? (t.jurisdiction_name ?? '').trim().replace(/\s+(city|town|village|borough|CDP)$/, '') : null)
        },
    describe: (id) => {
      const name = grid?.feats.find((f) => f.id === id)?.name ?? id
      const n = placed?.counts.get(id) ?? 0
      return `${/county|parish|borough|city/i.test(name) ? name : `${name} County`}: ${n ? plural(n) : 'no meetings found'}.`
    },
  })
  keyboardKeyed.current = keyNav.keyed

  // #3978: venues, crashes, health centers and cameras are grouped by the server and drawn on these same county shapes.
  const pointLayer = requestedLayer ? pointLayerOf(requestedLayer, stationKind) : null
  const pointBox = grid ? bboxOf(grid.feats) : null
  const pointUnit = pointBox ? (pointBox[2] - pointBox[0]) / Math.max(240, drawnWidth || 640) : 1
  const pointStates = usePointStates(pointLayer)
  const pointGroups = usePointGroups(pointLayer, stateCode, pointUnit)
  const [pointStreet, setPointStreet] = useState<StreetFocus | null>(null)
  useEffect(() => setPointStreet(null), [pointLayer, stateCode])

  // Loading (#1328): the map's box and a quiet shimmer; a failure says so with Try again.
  if (isError) return <MapSkeleton fit aspect={aspect} stateCode={stateCode} error onRetry={() => void refetch()} />
  if (topo && !grid) {
    return (
      <p className="stance-note" role="status">
        No county shapes for {stateName}.
      </p>
    )
  }
  if (!grid || !placed || !sides) return <MapSkeleton fit aspect={aspect} stateCode={stateCode} />

  const { byCounty, counts, stances, captions, leans, unplaced, readings } = placed
  countyBounds.current = new Map(grid.feats.map((f) => [f.id, f.bbox]))
  // One colour per county (#2402): where its dots were banded by side, the side with the most dots; else its first dot.
  const repDot = new Map<string, number>()
  {
    const tally = new Map<string, Map<string, { n: number; i: number }>>()
    grid.dots.forEach((d, i) => {
      if (!repDot.has(d.id)) repDot.set(d.id, i)
      const sd = sides[i]
      if (!sd) return
      const t = tally.get(d.id) ?? new Map<string, { n: number; i: number }>()
      const e = t.get(String(sd)) ?? { n: 0, i }
      e.n += 1
      t.set(String(sd), e)
      tally.set(d.id, t)
    })
    for (const [id, t] of tally) repDot.set(id, [...t.values()].sort((a, b) => b.n - a.n)[0]!.i)
  }
  const max = Math.max(0, ...counts.values())
  // #3202: each county's share of its recorded meetings on the topic (same governments, same years); the raw count only where
  // the denominator isn't served.
  const shares = recordedCountyShares(recordedPlaces, new Set(grid.feats.map((f) => f.id)), albersPoint, (x, y) => featAt(x, y, grid.feats)?.id ?? null)
  const shareOn = shares != null && sharesServed(shares.values())
  // #1918: counties with no recorded meeting at all, told apart from quiet ones, once recorded coverage is served.
  const noRecordings = new Set(shares == null || !recordedAllPlaceable(recordedPlaces) ? [] : grid.feats.filter((f) => !(counts.get(f.id) ?? 0) && countyRecorded(shares, f.id) === 0).map((f) => f.id))
  // #2233: one layer at a time. Comments only where some area is coloured for or against.
  // #2449: Voting officials keep the shaded counties (grey where no side), never town bubbles.
  const hasSides = positionReading
    ? (keepsCountyShading(positionReading.compare) && placed.byCounty.size > 0) ||
      [...placed.fills.values()].some((f) => f === 'for' || f === 'against') ||
      [...placed.leans.values()].some((l) => l.public_against_meetings > 0)
    : stances.size > 0 || captions.size > 0 || [...leans.values()].some((l) => l.public_against_meetings > 0)
  const sidedIds = new Set(grid.dots.flatMap((d, i) => (sides[i] === 'for' || sides[i] === 'against' ? [d.id] : [])))
  const shareList = (keep: (id: string) => boolean) => [...(shares ?? [])].filter(([id]) => keep(id)).map(([, sh]) => sh)
  const allScale = shareOn ? shareScale(shareList(() => true)) : null
  const noSideScale = shareOn ? shareScale(shareList((id) => !sidedIds.has(id))) : null
  // #3202: the key's plain row whenever a county is drawn plain (below the floor, or nothing recorded or found).
  const sharePlain = (keep: (id: string) => boolean) => grid.dots.some((d, i) => keep(d.id) && !noRecordings.has(d.id) && colorFor(i, counts.get(d.id)) === MEETINGS_NONE)
  const choice = resolveLayer({ requested: requestedLayer, hasSides, hasSites: siteMarks.length > 0, hasCameras: cameraLayer, hasHealth: healthLayer, hasCrashes: crashLayer, hasVenues: venueLayer, hasStations: Boolean(stationKind), hasRules: rules.pending || hasRules, sitesPending, unplacedSides: unplacedSplit != null })
  const shown = choice.layer
  // Home map colours (#1106): a side's colour, else grey by real meetings, else the empty colour.
  // #2134: a question whose action is itself a restriction draws for = red, against = teal.
  const restrict = restrictsTopic(positionReading?.proposition)
  const colorFor = (i: number, n: number | undefined): string => {
    // #2233: the sites layer draws plain counties; only the comments layer is coloured.
    if (shown !== 'comments') return COUNTY_LIGHT
    // #2916: no side anywhere: every county with meetings shades by them, one sequential scale; none stays plain.
    const id = grid.dots[i]!.id
    if (!hasSides) return shareOn ? shareFill(shares!.get(id), allScale, MEETINGS_RAMP) : meetingsShade(n, max)
    const side = sides[i]
    // #2449 (owner, 8 Dec 2026: "green if for and red if against"): a county is for or against; #2952: any other county
    // shades by its meetings on the blue no-side ramp, or the light base with none. No plum or graded greys.
    if (side === 'for' || side === 'against') return countyShade(side, n ?? 0, restrict)
    if (!positionReading && n && n > 0 && (leans.get(id)?.public_against_meetings ?? 0) > 0) return BOX_COLORS.against
    // #2952: no side of its own: shade by its meetings, so a few sided counties never hide the rest.
    return shareOn ? shareFill(shares!.get(id), noSideScale, COUNTY_NO_SIDE_RAMP) : noSideCountyFill(n, max, COUNTY_NO_SIDE_RAMP)
  }
  const compareMode = positionReading?.compare ?? 'all'
  const officialsOk = positionReading?.divergence?.officials_validated === true
  const divergentCounties = compareMode === 'divergence' ? divergentAreas(positionReading?.divergence, 'county') : new Map<string, never>()
  const leanCounties = [...leans].filter(([id, l]) => l.public_against_meetings > 0 && !stances.has(id) && !captions.has(id)).length
  const disagreeCounties = new Set([...leans].filter(([, l]) => hasDisagreement(l)).map(([id]) => id))
  const speakersTotal = [...stances.values()].reduce((a, st) => a + speakersOf(st), 0)
  const nameOf = (id: string) => grid.feats.find((f) => f.id === id)?.name ?? id
  const countyLabel = (id: string) => {
    const n = nameOf(id)
    return /county|parish|borough|city/i.test(n) ? n : `${n} County`
  }
  const cityCounties = scopeCity
    ? new Set([...byCounty].filter(([, ps]) => ps.some((p) => norm(p.jurisdiction_name).includes(norm(scopeCity)))).map(([id]) => id))
    : null
  const readout = (id: string) => {
    const n = counts.get(id) ?? 0
    // #1918: with recorded coverage served, an empty county says whether we record it (quiet) or have nothing from it.
    if (!n) return coverageCaseLine(countyLabel(id), coverageCase(0, countyRecorded(shares, id)), countyRecorded(shares, id), subjectWords) ?? `${countyLabel(id)}: no meetings found`
    const parts = (byCounty.get(id) ?? []).map((p) => `${p.jurisdiction_name ?? p.jurisdiction_id} ${fmt(p.meetings)}`)
    const ps = byCounty.get(id) ?? []
    const st = positionReading
      ? [readingLine(readings.get(id), positionReading.side, sideRowWords(positionReading.colourWords)), divergenceNote(divergentCounties.get(id))].filter(Boolean).join(' ')
      : positions
      ? positionLine({ state_code: id, ...sumStances(ps), silent_meetings: ps.reduce((a, p) => a + Math.max(0, p.silent_meetings ?? 0), 0) }, positions)
      : stanceLine(stances.get(id))
    const lean = leanLine(leans.get(id))
    const evidence = ps.map((p) => {
      const text = placeWords(p)
      return text ? `${p.jurisdiction_name ?? p.jurisdiction_id}: ${text}` : ''
    }).filter(Boolean).join(' ')
    // #3202: a county shaded by its share says its counts (or why it is plain).
    const sh = shareOn && shown === 'comments' && !sidedIds.has(id) ? shares!.get(id) : undefined
    const shareSays = sh ? shareLine(sh, subjectWords) : null
    return `${countyLabel(id)}: ${plural(n)} (${parts.join(', ')})${st ? `; ${st}` : ''}.${shareSays ? ` ${shareSays}` : ''}${lean ? ` ${lean}` : ''}${evidence ? ` ${evidence}` : ''}`
  }

  // Only while a county is hovered, on a desktop: the newest passage from one of its governments, if the scope has one. A
  // phone has no card (#1277): a tap only selects the county (its outline and the line under the map).
  const hoverNames = new Set((hover ? byCounty.get(hover) ?? [] : []).map((p) => norm(p.jurisdiction_name)))
  const passage = hover && !touch ? (passages ?? []).find((m) => m.evidence && hoverNames.has(norm(m.jurisdiction_name))) : undefined
  const [bx0, by0, bx1, by1] = grid.bbox
  const dims = (id: string) => Boolean(hover) && hover !== id && (over || touch || keyNav.keyed)
  const hoverFeat = hover ? grid.feats.find((f) => f.id === hover) : undefined
  const inlineVideo = keyNav.keyed || prefersStillMedia() ? 'click' : 'autoplay'
  // The pointer entered a county. #3057: the card moves with it at once. The 800 ms hold of #1715 kept the last county's card up
  // while the numbers above had already moved to the new county, so a county's card could sit under another county's figures.
  const enterCounty = (id: string) => {
    if (finger.fingerNow()) return
    keepCard()
    keyNav.pointed()
    if (id !== hover) setHover(id)
  }
  // The town a county drills to: its town with the most meetings on record (a county government is not a town).
  const countyTown = (id: string) =>
    [...(byCounty.get(id) ?? [])].filter((p) => p.jurisdiction_type !== 'county').sort((a, b) => b.meetings - a.meetings)[0]
  const clickCounty = (id: string, placeId: string | null = null) => {
    if (!onDrill) {
      if (!touchNow() && keepOpen) pinCounty(id)
      pickPlace(id, placeId)
      return setHover(id)
    }
    const t = countyTown(id)
    drillTo(id, t ? townName(t) : null)
  }
  const passagePlace = hover && passage
    ? (byCounty.get(hover) ?? []).find((p) => p.jurisdiction_id === passage.jurisdiction_id)
    : undefined
  const passageEvidence = passagePlace ? placeWords(passagePlace) : ''

  const card = passage ? (
        // Desktop only (#1277): under the legend, never over the map; one recording at a time.
        <QuoteCard
          className="map-hover-card"
          compact
          speakerFirst
          inlineVideo={inlineVideo}
          place={[passage.jurisdiction_name, passage.state_code].filter(Boolean).join(', ')}
          date={passage.meeting_date}
          quote={excerptAroundMark(passage.evidence ?? '', MAP_CARD_EXCERPT_CHARS)}
          meeting={passage.meeting_title}
          stanceNote={dataCenterQuoteNote(passage.ai_public_lean, passage.ai_official_action)}
          videoId={resolveVideoId(passage.video_id, passage.jump_url, passage.video_url)}
          audioUrl={passage.audio_url ?? null}
          startSeconds={passage.start_seconds ?? startFromUrl(passage.jump_url)}
          url={passage.jump_url ?? passage.video_url}
          speakerName={passage.speaker_display_name ?? null}
          role={passage.speaker_role ?? null}
          side={passage.speaker_stance ?? null}
          stanceEvidence={passage.stance_evidence ?? null}
        >
          {passageEvidence && <p className="stance-note">{passageEvidence}</p>}
          {onDrill && hover && (
            // The same action as a click on the county (#1307).
            <button type="button" className="map-hover-open" onClick={() => clickCounty(hover)}>
              Open the story for {countyTown(hover) ? townName(countyTown(hover)!) : stateName} <span aria-hidden="true">→</span>
            </button>
          )}
        </QuoteCard>
  ) : null
  const cardShown = card && (
    <div
      className="map-hover-wrap"
      // A county kept open by a click (the card stays once the pointer leaves).
      data-pinned={keepOpen && pinnedId != null && pinnedId === hover ? '' : undefined}
      // StoryClose leaves Escape alone while focus is inside an active map; the card is part of it.
      data-map-keys={keepOpen ? '' : undefined}
      data-map-active={keepOpen ? '' : undefined}
      onMouseEnter={() => {
        keepCard()
        setOver(true)
      }}
      onMouseLeave={leaveMap}
    >
      {card}
      {keepOpen && pinnedId != null && pinnedId === hover && (
        <button type="button" className="map-hover-close" aria-label="Close this card" onClick={closeCard}>
          <span aria-hidden="true">×</span>
        </button>
      )}
    </div>
  )
  // #2450: the picked county's meetings, one video card per page, in the card slot (else beside the map). The summary's sides
  // come only from the county's published v4 reading (the counts the map colours by); otherwise it gives the meeting count.
  const pickedReading = picked && positionReading && !pickedPlace ? readings.get(picked) : undefined
  const pickedSides: CountySides | null =
    pickedReading && pickedReading.publishable && pickedReading.publishReason !== 'not_validated'
      ? { against: pickedReading.against, for: pickedReading.for }
      : null
  const closePager = () => {
    setPicked(null)
    setPickedPlace(null)
    closeCard()
  }
  // A town's bubble narrows the pager to that town's meetings; a county click shows the whole county's.
  const pickedTown = picked && pickedPlace ? (byCounty.get(picked) ?? []).find((p) => p.jurisdiction_id === pickedPlace) : undefined
  const pager = onTown && picked && meetingsTopic != null && byCounty.has(picked) ? (
    <div
      className="map-hover-wrap county-pager-wrap"
      data-county-pager=""
      // StoryClose leaves Escape to the pager while focus is inside it: Escape closes the pager, not the story.
      data-map-keys=""
      data-map-active=""
      onMouseEnter={() => {
        keepCard()
        setOver(true)
      }}
      onMouseLeave={leaveMap}
    >
      <CountyMeetingPager
        key={`${picked}|${pickedTown?.jurisdiction_id ?? ''}`}
        topic={meetingsTopic}
        stateCode={stateCode}
        countyName={countyLabel(picked)}
        placeName={pickedTown ? pickedTown.jurisdiction_name ?? townName(pickedTown) : null}
        placeIds={pickedTown ? [pickedTown.jurisdiction_id] : countyPlaceIds(byCounty.get(picked))}
        subject={(subject ?? 'data centers').toLowerCase()}
        sides={pickedSides}
        onClose={closePager}
        advance={advance}
        againVerb={touch ? 'tap' : 'click'}
      />
    </div>
  ) : null
  // One card in the slot at a time: the pager while a county is picked; hovering another county that has a passage shows that
  // county's hover card instead, and the pager comes back when the pointer leaves (the hover returns to the pick).
  const siteCardNode = placeSites && (
    <div className="map-hover-wrap" onMouseEnter={() => { keepCard(); setOver(true) }} onMouseLeave={leaveMap}>
      <SiteCard sites={placeSites} onClose={siteCard.close} />
    </div>
  )
  const slotCard = siteCardNode ? siteCardNode : pager && !(cardShown && hover !== picked) ? pager : cardShown
  const slotted = slot ? (slotCard ? createPortal(slotCard, slot) : null) : slotCard

  // Room around the state for its neighbours' outlines (#2402).
  const pad = Math.max(4, Math.max(bx1 - bx0, by1 - by0) * 0.04)
  const vbW = bx1 - bx0 + pad * 2
  const vbH = by1 - by0 + pad * 2
  const fullBox: SiteBox = [bx0 - pad, by0 - pad, bx0 - pad + vbW, by0 - pad + vbH]
  const zoomedBox = shown === 'sites' ? siteZoom[siteZoom.length - 1] : undefined
  const viewBox = zoomedBox ?? fullBox
  const vb = `${viewBox[0]} ${viewBox[1]} ${viewBox[2] - viewBox[0]} ${viewBox[3] - viewBox[1]}`
  const siteZoomBy = zoomFactor(vbW, viewBox)
  // #2641: sizes set in map units (strokes, rings, labels) shrink with the zoom so they stay the same size on screen.
  const step = grid.step / siteZoomBy
  const zoomIntoCluster = (members: MapSite[], box: SiteBox) => {
    const target = zoomToBox(box, vbW / vbH, { minSpan: vbW / 40 })
    if (zoomHelps(viewBox, target) && zoomSplits(box, viewBox, target, siteUnit * SITE_NEAR)) {
      siteCard.close() // the hovered cluster's list no longer matches what the zoomed map shows
      setSiteZoom((z) => [...z, target])
    } else siteCard.pick(members) // sites at one spot: the list card, as before
  }
  // Map units per screen pixel: marks are sized in pixels (#2402), as on the Census map.
  const unit = scaledUnit(vbW / Math.max(240, drawnWidth || 640), siteZoomBy)
  const siteUnit = unit * 7
  const labelSize = labelUnits(step * 1.5, vbW / siteZoomBy, drawnWidth, Math.max(13, MAP_MIN_LABEL_PX))

  const listed = [...counts]
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1] || countyLabel(a[0]).localeCompare(countyLabel(b[0])))
  const states = Object.entries(STATE_CODE_TO_NAME)
    .filter(([c]) => FIPS_OF_CODE[c] && FIPS_OF_CODE[c] !== '72')
    .sort((a, b) => a[1].localeCompare(b[1]))
  const stateReadMeetings = positionReading ? [...readings.values()].reduce((n, r) => n + r.read, 0) : 0
  const stateAreaLine = positionReading?.stateArea ? readingLine(areaReading(positionReading.stateArea), positionReading.side, sideRowWords(positionReading.colourWords)) : null
  const unplacedHere = unplaced.reduce((a, p) => a + p.meetings, 0)
  const unplacedAll = unplacedHere + Math.max(0, unplacedMeetings)

  // Title (#1409): the most impactful finding the real counts support (utils/chartInsight), the description as its caption.
  const subjectWords = subject ?? 'data centers'
  const subjectCap = subjectWords.charAt(0).toUpperCase() + subjectWords.slice(1)
  const stateMeetings = byPlace.reduce((a, p) => a + Math.max(0, p.meetings || 0), 0)
  const topCounties = listed.slice(0, 2).map(([id]) => nameOf(id).replace(/\s+(County|Parish)$/i, ''))
  const officialsMeetings = byPlace.reduce((a, p) => a + Math.max(0, p.disagreement_meetings || 0), 0)
  const leanSum = sumStances(byPlace)
  const insight = pickInsight({
    subject: subjectWords,
    // With a chosen question the lean finding names it ("mostly supported plans to adopt camping rules"), not the topic (#2123).
    leanSubject: positionReading?.question ? `plans to ${positionReading.question.trim()}` : undefined,
    place: stateName,
    totalMeetings: stateMeetings,
    topPlaces: topCounties.length > 1 ? topCounties.map((c) => `${c} County`) : [],
    years: insightExtras?.years,
    heatByYear: insightExtras?.heatByYear,
    concern: insightExtras?.concern,
    officials: officialsMeetings > 0 ? { meetings: officialsMeetings } : undefined,
    // A Jev reading (v4 positionReading or v1 positions) counts meetings, never speakers (#2123).
    lean: speakersOf(leanSum) > 0 ? { unit: positions || positionReading ? 'meetings' : 'speakers', against: leanSum.speakers_against, for: leanSum.speakers_for, other: leanSum.speakers_neutral + leanSum.speakers_question } : undefined,
  }, { map: true })
  const points = pointLayer && pointGroups.data ? pointMarks(pointLayer, pointGroups.data.groups, albersPoint, siteUnit) : []
  const pointLine = pointLayer ? pointStates.data?.line(stateCode) ?? null : null
  const title = pointLayer ? pointLine?.text.replace(/\.$/, '') ?? `${POINT_LAYERS[pointLayer].things} · ${stateName}` : insight.kind === 'none' ? `${subjectCap} meetings by county · ${stateName}` : insight.title
  const caption =
    shown === 'sites'
      ? shelterLayer
        ? `Shelters from open directories · ${stateName}`
        : jobLayer
          ? `American Job Centers, U.S. Department of Labor · ${stateName}`
          : `Data center sites from open inventories, by status · ${stateName}`
      : `${subjectCap} meetings by county · ${stateName}`
  // The key (#1409): every colour and shape drawn, from the same constants the dots use. #3014: `colorFor` fills a side with
  // `countyShade`, which never draws the lighter small-sample colour, so neither key lists the "Lighter" row.
  const anySide = stances.size > 0 || captions.size > 0 || leanCounties > 0
  const sideWords = positions
    ? { ...LEGEND_LABEL, against: positions.against, for: positions.for, neutral: positions.split }
    : { ...LEGEND_LABEL, against: 'Against', for: 'For', neutral: 'Neutral' }
  // v4 (#2016): the shared key, the same entries and words as the national and state maps; only the geometry's own entries
  // (the focus county) are this map's.
  const showDivergenceKey = compareMode === 'divergence' && officialsOk
  const fullKey: LegendItem[] = positionReading
    ? [
        ...(scopeCity ? [{ key: 'focus', label: `${scopeCity}’s county`, color: '#0f172a', shape: 'hatch' as const }] : []),
        ...countyReadingKey({ divergence: showDivergenceKey ? positionReading?.neutral ?? 'exclude' : null, question: positionReading?.question, restrict, colourWords: positionReading?.colourWords, lighter: false }),
      ]
    : [
    ...(scopeCity ? [{ key: 'focus', label: `${scopeCity}’s county`, color: '#0f172a', shape: 'hatch' as const }] : []),
    // #2449: For, Against, Neither (grey); no graded meeting greys, plum or empty row.
    ...countyReadingKey({ lighter: false }).filter((i) => anySide || i.key === 'unknown').map((i) => ({ ...i, label: i.key === 'unknown' && !anySide ? `Meetings on ${subjectWords}` : i.key === 'for' ? sideWords.for : i.key === 'against' ? sideWords.against : i.label })),
  ]
  // The grey rows wait in "How to read this map" when sides are drawn (#1840, #2207): the v4 question maps always draw sides.
  // #2233: the key lists only the layer shown.
  const placeRows = fullKey.filter((i) => i.key === 'focus')
  const { key: legend, reading: readingKey } =
    shown === 'comments' && !hasSides
      ? { key: [...placeRows, ...(shareOn ? shareKey(subjectWords, { ramp: MEETINGS_RAMP, plain: sharePlain(() => true) }) : meetingsKey(subjectWords, max))], reading: [] as LegendItem[] }
      : shown === 'comments'
      ? withNoSideMeetings(splitCountyKey(fullKey, Boolean(positionReading) || anySide), shareOn ? shareKey(subjectWords, { ramp: COUNTY_NO_SIDE_RAMP, plain: sharePlain((id) => !sidedIds.has(id)) }) : meetingsNoSideKey(subjectWords, max, COUNTY_NO_SIDE_RAMP))
      : shown === 'sites'
        ? { key: siteKey(siteList), reading: [] as LegendItem[] }
        : { key: pointLayer ? [...placeRows, ...pointStateKey(pointLayer, points)] : placeRows, reading: [] as LegendItem[] }
  // #1918: the outlined "no recordings" row, only when a county is drawn that way.
  const noRecRow: LegendItem[] = shown === 'comments' && noRecordings.size > 0 ? [{ key: 'no-recordings', label: COUNTY_NO_RECORDINGS_LABEL, color: COUNTY_NO_RECORDINGS_FILL, shape: 'box' }] : []
  // #5408: a side's row only where a county is drawn in that colour, and an edge on the near-white swatches so they show.
  const drawnSides = new Set<string>(sides.filter((s) => s === 'for' || s === 'against') as string[])
  if (!positionReading && leanCounties > 0) drawnSides.add('against')
  const legendShown: LegendItem[] = [...legend, ...noRecRow]
    .filter((i) => shown !== 'comments' || (i.key !== 'for' && i.key !== 'against') || drawnSides.has(i.key))
    .map((i) => (['share-plain', 'meetings-none', 'no-recordings'].includes(i.key) ? { ...i, outline: COUNTY_NO_RECORDINGS_STROKE } : i))
  // #3202: the ⓘ beside the title says how the meetings ramp is shaded (the share, or the count where no totals are served).
  const shareSupport = shown === 'comments' ? shareBasis(subjectWords, { counted: !shareOn }) : null
  const layerLine = layerNote(choice, stateName, unplacedSplit, shelterLayer ? 'shelters' : jobLayer ? 'jobs' : 'datacenters')
  // #2675: domestic violence shelters are never mapped or counted, and the layer says so.
  const note = shelterLayer && shown === 'sites' ? [layerLine, SHELTER_PRIVACY_NOTE].filter(Boolean).join(' ') : layerLine

  // #2393: the reader chose the locations layer; wait for the state's locations rather than flash comment squares.
  if (choice.pending) return <MapSkeleton fit aspect={aspect} stateCode={stateCode} label={`Loading ${shelterLayer ? 'shelter' : jobLayer ? 'job center' : 'data center'} locations in ${stateName}`} />

  if (shown === 'rules')
    return rules.pending ? <MapSkeleton fit aspect={aspect} label={`Loading short-term rental rules in ${stateName}`} /> : <RulesLayerFrame places={rules.places} scopeLabel={stateName} controls={onLayer ? <LayerSwitch layer={shown} onLayer={onLayer} locations="rules" /> : null} />
  // #2454 (owner: "simple county shapes like others not road background"): data center sites are drawn on the county
  // shapes (SiteMarks below), not a street map.

  return (
    // Leaving the figure (map, lines and card), not moving between them, hides the card (#1277).
    // The layout follows the state's shape (#1309, owner 27 Nov 2026): a tall state in a wide column puts the title, key and
    // notes beside the map so the map can use the screen's height; a wide state keeps them above and below.
    <figure
      className="stance-map stance-map--county map-fade-in"
      aria-labelledby={labelledBy}
      onPointerDownCapture={finger.onPointerDownCapture}
      onMouseLeave={leaveMap}
      onMouseEnter={() => {
        keepCard()
        setOver(true)
      }}
      onKeyDownCapture={(e) => {
        if (slot && tabBetweenMapAndCard(e, svgRef.current)) return
        // Escape unpins here; the map's own key handler (useMapKeyboard) then hides the card, clears what it announced and
        // stops the key. The story's Escape (StoryClose) has already stood aside: it runs first and sees the map is active.
        if (e.key === 'Escape' && (e.target as Element).closest?.('[data-county-pager]')) {
          // Focus is in the county's meeting pager (#2450): Escape closes it and lets the county go.
          e.preventDefault()
          e.stopPropagation()
          closePager()
        } else if (e.key === 'Escape' && (e.target as Element).closest?.('.map-hover-wrap')) {
          // Focus is inside the card itself (#1768): Escape closes it like its Close button, and the story stays open.
          e.preventDefault()
          e.stopPropagation()
          closeCard()
        } else if (e.key === 'Escape' && pinned.current) pin(null)
      }}
      {...keyNav.stageProps}
    >
      {/* The figure is the size container; this inner grid is what the container query lays out (a container can't
          query itself). */}
      <ChartFrame
        title={title}
        titleSupport={pointLayer ? pointLine?.basis : shareSupport ? [insight.support, shareSupport].filter(Boolean).join(' ') : insight.support}
        caption={pointLayer || (shown === 'comments' && insight.kind === 'none' && !positionReading?.question) ? undefined : caption}
        legend={legendShown}
        source={pointLayer ? <PointCredit layer={pointLayer} /> : jobLayer && shown === 'sites' && siteMarks.length > 0 ? <SiteCreditLine sites={siteList} /> : undefined}
        className="stance-map-layout"
        headClassName="stance-map-head"
        titleClassName="stance-map-title"
        legendClassName="stance-map-key"
        rootProps={{ 'data-shape': mapAspect(vbW, vbH) < TALL_ASPECT ? 'tall' : 'wide', 'data-chrome': chrome ? undefined : 'off' }}
        controls={
          chrome || compareControl || ((siteMarks.length > 0 || cameraLayer || healthLayer || crashLayer || venueLayer || Boolean(stationKind) || hasRules || choice.missing) && onLayer) || (!chrome && note) ? (
            <>
              {/* Outside .stance-map-controls: a phone's overview hides those, and the Compare menu has to stay (#2038). */}
              {(siteMarks.length > 0 || cameraLayer || healthLayer || crashLayer || venueLayer || Boolean(stationKind) || hasRules || choice.missing) && onLayer && <LayerSwitch layer={shown} onLayer={onLayer} locations={cameraLayer ? 'cameras' : healthLayer ? 'health' : crashLayer ? 'crashes' : venueLayer ? 'venues' : stationKind ? 'stations' : hasRules ? 'rules' : shelterLayer ? 'shelters' : jobLayer ? 'jobs' : 'sites'} />}
              {shown === 'comments' && compareControl}
              {/* Off-chrome (home page) the side panel is hidden, so the layer note rides with the switch (#2393). */}
              {!chrome && note && (
                <p className="stance-note" data-layer-note={shown}>
                  {note}
                </p>
              )}
              {chrome && (<span className="stance-map-controls">
              <button type="button" className="folio-link-btn" onClick={() => onPickState(null)}>
                United States
              </button>
              <select aria-label="Show one state" className="folio-select" value={stateCode} onChange={(e) => onPickState(e.target.value || null)}>
                <option value="">All states</option>
                {states.map(([c, n]) => (
                  <option key={c} value={c}>
                    {n}
                  </option>
                ))}
              </select>
              </span>)}
            </>
          ) : undefined
        }
      >
      <div className="stance-map-stage">
        {keyNav.sr}
        {/* Fits the screen (#1309): the height is capped by the visible screen and the width follows the state's shape. */}
        <div className="stance-map-fit" ref={fitRef} style={{ ['--map-ar' as string]: mapAspect(vbW, vbH).toFixed(4), position: 'relative' }}>
        <svg
          ref={svgRef}
          viewBox={vb}
          className="stance-map-svg"
          data-map="county"
          data-grid-complete=""
          aria-label={`Map of ${stateName}'s counties, colored by ${positions ? 'a reading of its meetings' : 'the side speakers took'} where that is known and otherwise shaded by meetings where ${what} came up (the story is scoped to ${scopeLabel}). ${listed.length} ${listed.length === 1 ? 'county has' : 'counties have'} at least one.${leanCounties ? ` ${leanCounties} ${leanCounties === 1 ? 'county is' : 'counties are'} tinted light red where a reading of the meetings found the public mostly opposed.` : ''}${disagreeCounties.size ? ` ${disagreeCounties.size} ${disagreeCounties.size === 1 ? 'county is' : 'counties are'} where a reading of the meetings found officials were for it and most public speakers against (see the data table).` : ''}`}
          {...keyNav.svgProps}
        >
          <NotCheckedPattern period={Math.max(0.6 / siteZoomBy, step * 0.55)} />
          {/* Neighbouring states: thin outlines only, no fill (#2402). */}
          <g fill="none" stroke="#94a3b8" strokeOpacity={0.8} strokeWidth={step * 0.05} strokeLinejoin="round" pointerEvents="none" data-neighbours="">
            {neighbours.map((f) => (
              <path key={f.id} d={featPath(f)} />
            ))}
          </g>
          {/* The state's counties as plain shapes on a light fill, like the Census county map (#2402). On the comments layer a
              county takes its side's colour; otherwise it stays light. */}
          <g data-counties="" strokeLinejoin="round">
            {grid.feats.map((f) => {
              const n = counts.get(f.id)
              return (
                <path
                  key={f.id}
                  d={featPath(f)}
                  data-box=""
                  data-state={stateCode}
                  data-group={f.id}
                  data-active={hover === f.id ? '' : undefined}
                  fill={shown === 'comments' && noRecordings.has(f.id) ? COUNTY_NO_RECORDINGS_FILL : colorFor(repDot.get(f.id) ?? 0, n)}
                  stroke={shown === 'comments' && noRecordings.has(f.id) ? COUNTY_NO_RECORDINGS_STROKE : '#ffffff'}
                  data-no-recordings={shown === 'comments' && noRecordings.has(f.id) ? '' : undefined}
                  strokeWidth={shown === 'comments' && noRecordings.has(f.id) ? 1 : 1.25}
                  vectorEffect="non-scaling-stroke"
                  opacity={dims(f.id) ? 0.3 : 1}
                  style={{ cursor: 'pointer' }}
                  onMouseEnter={touch ? undefined : () => enterCounty(f.id)}
                  onClick={() => clickCounty(f.id)}
                />
              )
            })}
          </g>
          {/* #2468: the chosen city's county, outlined dark and named, over the grey and coloured counties. */}
          {cityCounties && grid.feats.filter((f) => cityCounties.has(f.id)).map((f) => {
            const [cx, cy] = featCentre(f)
            return (
              <g key={f.id} pointerEvents="none" data-scope-mark={f.id}>
                <path d={featPath(f)} fill="none" stroke="#ffffff" strokeWidth={5} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
                <path d={featPath(f)} fill="none" stroke="#0f172a" strokeWidth={2.5} vectorEffect="non-scaling-stroke" strokeLinejoin="round" data-scope-county="" />
                <text x={cx} y={cy} textAnchor="middle" dominantBaseline="central" data-scope-county-label="" style={{ fontSize: labelSize, fontWeight: 700, fill: '#0f172a', stroke: '#ffffff', strokeWidth: labelSize * 0.32, strokeLinejoin: 'round', paintOrder: 'stroke', fontFamily: 'inherit' }}>
                  {countyLabel(f.id)}
                </text>
              </g>
            )
          })}
          {/* #2454: the state's data center sites on its county shapes, about 7 screen pixels a mark. */}
          {shown === 'sites' && siteMarks.length > 0 && <SiteMarks onPick={siteCard.pick} onCluster={zoomIntoCluster} onHover={touch ? undefined : siteCard.hover} marks={siteMarks} unit={siteUnit} near={SITE_NEAR} />}
          {pointLayer && <PointMarks layer={pointLayer} marks={points} unit={siteUnit} onPick={(m) => setPointStreet(streetFocus(m, pointGroups.zoom))} />}
          {/* Divergence (#2038): an orange outline on a white halo and a soft tint over each county where the public and the
              voting officials took opposite sides. */}
          {divergentCounties.size > 0 && (
            <g fill="none" strokeLinejoin="round" pointerEvents="none" data-divergence-overlay="">
              {grid.feats.filter((f) => divergentCounties.has(f.id)).map((f) => (
                <g key={f.id} data-divergent={f.id}>
                  <path d={featPath(f)} fill={DIVERGENCE_COLORS.tint} fillOpacity={DIVERGENCE_COLORS.tintOpacity} stroke="#ffffff" strokeWidth={step * 0.36} />
                  <path d={featPath(f)} stroke={DIVERGENCE_COLORS.stroke} strokeWidth={step * 0.2} />
                </g>
              ))}
            </g>
          )}
          {/* The hovered (tapped) county's outline, raised (#1277). */}
          {hoverFeat && (
            <path
              d={featPath(hoverFeat)}
              fill="none"
              stroke="#1c1917"
              strokeWidth={step * 0.32}
              strokeLinejoin="round"
              pointerEvents="none"
              data-active-outline=""
            />
          )}
        </svg>
        {pointLayer && <PointStatus layer={pointLayer} query={pointGroups} scopeLabel={stateName} drawn={points.length} />}
        {pointLayer && pointStreet && <PointStreet layer={pointLayer} stateCode={stateCode} scopeLabel={stateName} focus={pointStreet} onBack={() => setPointStreet(null)} />}
        {shown === 'sites' && siteZoom.length > 0 && (
          <button type="button" className="folio-link-btn" data-site-zoom-back="" style={{ position: 'absolute', top: 4, left: 4, background: '#fff', padding: '2px 8px', borderRadius: 4 }} onClick={() => { siteCard.close(); setSiteZoom((z) => z.slice(0, -1)) }}>
            {siteZoom.length > 1 ? 'Zoom out' : `Back to ${stateName}`}
          </button>
        )}
        </div>
      </div>
      {chrome ? (
      <div className="stance-map-side">
      <p className="stance-map-readout">
        {hover
          ? readout(hover)
          : onDrill
            ? `${touch ? 'Tap a county or a town to open its story.' : narrow ? 'Tap or click a county to open its story.' : 'Hover a county to hear what was said; click it, or a town, to open its story.'}`
            : narrow
              ? 'Tap or click a county to see its count.'
              : `${touch ? 'Tap' : 'Hover'} a county to see its count${touch ? '' : ' and hear what was said'}.`}
      </p>
      {onTown && picked && byCounty.has(picked) === false && (
        <p className="stance-note" data-testid="county-places" role="status">No meetings on record in {countyLabel(picked)}.</p>
      )}
      {onTown && picked && byCounty.has(picked) && (() => {
        const { towns, governments } = placesInCounty(byCounty.get(picked))
        if (!towns.length && !governments.length) return <p className="stance-note" data-testid="county-places" role="status">No meetings on record in {countyLabel(picked)}.</p>
        // Only the county government on record: one line, no list of one (the hover line already gives the count).
        if (!towns.length) {
          return (
            <p className="stance-note" data-testid="county-places" role="status">
              All of {countyLabel(picked)}&rsquo;s meetings on record are the county government&rsquo;s; no town in it has any yet.
            </p>
          )
        }
        return (
          <div className="stance-county-places" data-testid="county-places">
            <p className="stance-note">
              {countyLabel(picked)}: choose a place to narrow the story to it.
            </p>
            <ul>
              {towns.map((t) => (
                <li key={t.jurisdiction_id}>
                  <button type="button" className="folio-link-btn" onClick={() => onTown(townName(t))}>
                    {t.jurisdiction_name ?? t.jurisdiction_id}
                  </button>{' '}
                  ({isSchoolDistrict(t) ? 'school district, ' : ''}{plural(t.meetings)})
                </li>
              ))}
              {governments.map((g) => (
                <li key={g.jurisdiction_id}>
                  {g.jurisdiction_name ?? g.jurisdiction_id} (county government, {plural(g.meetings)})
                </li>
              ))}
            </ul>
          </div>
        )
      })()}
      {stateAreaLine && (
        <p className="stance-note" data-testid="state-reading">
          Across {stateName}: {stateAreaLine}
        </p>
      )}
      {note && (
        <p className="stance-note" data-layer-note={shown}>
          {note}
        </p>
      )}
      {unplacedAll > 0 && (
        <p className="stance-note" data-unplaced={unplacedAll}>
          {unplacedHere > 0 && unplacedAll === unplacedHere
            ? `${plural(unplacedHere)} from ${unplaced.map((p) => p.jurisdiction_name ?? p.jurisdiction_id).join(', ')} could not be placed in a county and ${unplacedHere === 1 ? 'is' : 'are'} not shaded.`
            : `${plural(unplacedAll)} couldn't be placed on the map${unplacedHere > 0 ? ` (including ${unplaced.map((p) => p.jurisdiction_name ?? p.jurisdiction_id).join(', ')})` : ''} and ${unplacedAll === 1 ? 'is' : 'are'} not shaded.`}
        </p>
      )}
      {slotted}
      <details className="stance-map-table">
        {/* The notes and the table wait here (#1835), so the map itself stays clean. */}
        <summary>How to read this map · data table</summary>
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
      {/* #1918: the note stays only while recorded coverage isn't served, so an empty county may be either case. */}
      {shares == null && <p className="stance-note" data-testid="coverage-note">{COVERAGE_NOTE}</p>}
      {max > 0 && (
        <>
          <p className="stance-note">
            {positionReading
              ? `The colors come from readings of the ${sideNoun(positionReading.side)}’s position at ${plural(stateReadMeetings)} read. A county or town is colored for or against only where enough meetings were read and checked; a light shade means only 2–4 meetings took a side, all the same way; ${positionReading.neutral === 'include' ? 'plum means it came up but no clear public position is known; grey means the meetings have not been read yet.' : 'grey means it came up but no clear side is shown (not read yet, or no clear public position); untick “Leave no-side places grey” to colour them plum.'}`
              : positions
              ? stances.size > 0
                ? `The colors come from software reading the transcripts of ${plural(speakersTotal)} where the public spoke, in ${fmt(stances.size)} ${stances.size === 1 ? 'county' : 'counties'}; other counties show only how many meetings there were. They are not a count of speakers.${positions.forMeans ? ` ${positions.forMeans}.` : ''}`
                : `No meeting in ${stateName} shows the public taking a side yet; counties show only how many meetings there were.`
              : captions.size > 0
                ? COMMENT_NOTE
                : stances.size > 0
                ? `The colors count ${fmt(speakersTotal)} ${speakersTotal === 1 ? 'speaker' : 'speakers'} in ${fmt(stances.size)} ${stances.size === 1 ? 'county' : 'counties'}; other counties show only how many meetings there were.`
                : `No speaker’s side is known in ${stateName} yet.`}
            {leans.size > 0
              ? ` ${READING_NOTE}`
              : ''}
          </p>
        </>
      )}

        {listed.length === 0 ? (
          <p className="stance-note">No meetings found.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">County</th>
                <th scope="col">Meetings</th>
                <th scope="col">Governments</th>
                {leans.size > 0 && (
                  <>
                    <th scope="col">Meetings where the public was mostly against</th>
                    <th scope="col">Meetings where officials were for it and most public speakers against</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {listed.map(([id, n]) => (
                <tr key={id}>
                  <td>{countyLabel(id)}</td>
                  <td>{fmt(n)}</td>
                  <td>
                    {(byCounty.get(id) ?? []).map((p) => (
                      <div key={p.jurisdiction_id}>
                        <strong>{p.jurisdiction_name ?? p.jurisdiction_id}</strong> ({fmt(p.meetings)})
                        {placeWords(p) && <div>{placeWords(p)}</div>}
                      </div>
                    ))}
                  </td>
                  {leans.size > 0 && (
                    <>
                      <td>{fmt(leans.get(id)?.public_against_meetings ?? 0)}</td>
                      <td>{fmt(leans.get(id)?.disagreement_meetings ?? 0)}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </details>
      </div>
      ) : (
        // Home hero (#1374): no side panel; the hover card still goes in the text column under Start.
        slotted
      )}
      </ChartFrame>
    </figure>
  )
}
