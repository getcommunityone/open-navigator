// @ts-nocheck — Census utility functions and react-router types are loose.
import ChartFrame from '../components/chart/ChartFrame'
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchStaticJson, servedDataFileStatus } from '../utils/fetchStaticJson'
import { feature as topoFeature } from 'topojson-client'
import { geoCentroid, geoContains } from 'd3-geo'
import {
  MagnifyingGlassIcon,
  MapPinIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline'
import {
  formatMetricValueCompact,
  formatMetricValueDisplay,
  minMaxExtent,
  quantileExtent,
  type CensusScaleId,
  BUBBLE_RADII,
} from '../utils/censusMapTransforms'
import {
  type CensusValueMode,
  displayValueForMode,
  nationalBaselineWithFallback,
  pctChangeBetween,
  prevVintageCalendarYearsBack,
  prevVintageInList,
  trendCell,
} from '../utils/censusMapValueMode'
import {
  censusMetricFullHelp,
  censusMetricRankDirection,
  CENSUS_MAP_UI_HELP,
  CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS,
  censusChoroLegendSemantics,
} from '../utils/censusDataDictionary'
import { ringsOfGeom, ringsOverlap } from '../utils/ringOverlap'
import { ChoroplethLegend, BubbleLegend } from '../components/CensusMapLegends'
import { InfoHelpTrigger } from '../components/InfoHelpTrigger'
import MapPlaceSearch, { type MapPlaceResult } from '../components/MapPlaceSearch'
import CensusMetricBrowserPanel from '../components/CensusMetricBrowserPanel'
import KpiSparkline from '../components/KpiSparkline'
import SmallScreenTopics from '../components/explorer/SmallScreenTopics'
import MeetingTopicsGroup from '../components/explorer/MeetingTopicsGroup'
import MeetingTopicView from '../components/explorer/MeetingTopicView'
import PlacesMapView from '../components/explorer/PlacesMapView'
import { OLD_CAMERAS_PARAM, PLACES_PARAM, placesMapFor, placesMapOf, type PlacesLayer } from '../components/explorer/placesMaps'
import MapTopRow from '../components/explorer/MapTopRow'
import MapKindSwitch, { mapKindOf, type MapKind } from '../components/explorer/MapKindSwitch'
import MapPickers, { MapPicker } from '../components/explorer/MapPickers'
import MapStatusBar from '../components/explorer/MapStatusBar'
import RankedPlaces from '../components/explorer/RankedPlaces'
import { censusMapTitle, exactFigure, lowestFirst, measureWords, rankedPlaces, ranksOf } from '../utils/rankedPlaces'
import { isFigure, nearestYear, otherYearNote, yearsToTry, yearsWithFigures } from '../utils/censusFigureYear'
import { MEETING_PARAM, MEETING_TOPICS, meetingTopic } from '../utils/meetingTopics'
import { communityToGovernment, governmentToCommunity } from '../utils/mapDrill'
import { countiesNoun } from '../utils/countyNames'
import CensusDrilldownStage, {
  featureLngLat,
  type DrilldownView,
  type StageTapPreview,
} from '../components/CensusDrilldownStage'
import { useMapDrill } from '../hooks/useMapDrill'
import { useMediaQuery } from '../hooks/useMediaQuery'
import type { Spot } from '../components/stance/spot'
import PinnedPlaceCard from '../components/PinnedPlaceCard'
import PinnedMeetingsButton, { normalizeMeetingsGeoid } from '../components/PinnedMeetingsButton'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { townNameOf } from '../components/actions/recordActionPlan'
import { deflate, isDollarMetric, peakYearOf } from '../utils/inflation'
import { useInflationToggle } from '../hooks/useInflationToggle'
import { useCpiAnnual } from '../hooks/useCpiAnnual'
import InflationToggle from '../components/InflationToggle'
import {
  FIPS2_TO_USPS,
  USPS_TO_FIPS2,
  parseDrillParams,
  applyDrillParams,
  type DrillLevel,
} from '../lib/censusDrillUrl'

const STATES_ALBERS_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-albers-10m.json'
const COUNTIES_ALBERS_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-albers-10m.json'
// Unprojected (lng/lat) counties, to tell which towns and ZIP codes are in one.
const COUNTIES_LL_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'

function fips2(raw) {
  if (raw == null) return ''
  const s = String(raw).replace(/\D/g, '')
  return s.length <= 2 ? s.padStart(2, '0') : s.slice(-2).padStart(2, '0')
}

// The street map loads only when a reader pins an address or a town (#2563, #5639).
const PinnedStreets = lazy(() => import('../components/explorer/PinnedStreets'))
const PinnedView = lazy(() => import('../components/explorer/PinnedView'))
const STREETS_LOADING = <p role="status" className="p-4 text-sm text-slate-800">Loading the streets…</p>
/** `pin=1`: an address or a town is pinned on a topic's map. Where it is stays in the page's memory. */
const PIN_PARAM = 'pin'

/** Puerto Rico has figures and a rank, but the national map has no shape for it, so it can't be opened. */
const PUERTO_RICO = '72'

/** The figures of the places on the map: a county's towns or ZIP codes, not the whole state's. All of them when no county is open. */
const onlyIn = (values: Record<string, number | null>, ids: Set<string> | null) => (ids ? Object.fromEntries(Object.entries(values).filter(([id]) => ids.has(id))) : values)

/** Touch / narrow screens get tap-first map behaviour and the collapsed bottom sheet (#1238). */
const TOUCH_MAP_QUERY = '(max-width: 760px), (hover: none)'

interface CensusMetric {
  slug: string
  label: string
  format: string
  table?: string
}

interface CensusManifest {
  vintage: string
  vintages?: string[]
  county_topo_cdn: string
  state_topo_cdn?: string
  metrics: CensusMetric[]
  place_states: string[]
  national_ref?: Record<string, Record<string, { us?: number | null; pop_weighted_states?: number | null }>>
  paths: { county_metrics: string; place_geojson: string; state_metrics?: string; state_trends?: string; county_trends?: string; place_trends?: string }
}

interface StateMetricsPayload {
  geography: string
  vintage: string
  values: Record<string, Record<string, number | null | undefined>>
}
interface StateTrendsPayload {
  geography: string
  vintages: string[]
  by_state: Record<string, Record<string, unknown>>
}
interface CountyTrendsPayload {
  geography: string
  state: string
  vintages: string[]
  byGeoid: Record<string, Record<string, unknown>>
}
interface PlaceTrendsPayload {
  geography: string
  state: string
  vintages: string[]
  byGeoid: Record<string, Record<string, unknown>>
}

function pickMetric(metrics: CensusMetric[], slug: string): CensusMetric | undefined {
  return metrics.find((m) => m.slug === slug)
}

export default function CensusDrilldownMapPage() {
  const navigate = useNavigate()
  const { vintage: vintageParam, metric: metricParam } = useParams<{ vintage?: string; metric?: string }>()
  const [searchParams, setSearchParams] = useSearchParams()

  // ── view state ────────────────────────────────────────────────────────────
  // Drill state is carried in the URL (?state=&county=&level=, #1295) so reload / deep link / back restore the view.
  const initialDrill = useMemo(() => parseDrillParams(searchParams), []) // eslint-disable-line react-hooks/exhaustive-deps
  const linkedCounty = useRef(initialDrill.countyGeoid)
  const [view, setView] = useState<DrilldownView | 'local'>(initialDrill.view)
  const [selectedStateFips, setSelectedStateFips] = useState<string | null>(initialDrill.stateFips)
  const [selectedCountyGeoid, setSelectedCountyGeoid] = useState<string | null>(initialDrill.countyGeoid)
  // An address the reader searched for (#5639) stays in this page's memory: never in the web address, storage or analytics.
  const [localPin, setLocalPin] = useState<(Spot & { satellite: boolean }) | null>(null)
  const [searchedPlace, setSearchedPlace] = useState<Spot | null>(null)
  const [pinnedCounty, setPinnedCounty] = useState<{
    geoid: string
    name: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
  const [zctaPin, setPinnedZcta] = useState<{
    zcta: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
  const [placePin, setPinnedPlace] = useState<{
    geoid: string
    name: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
  // A picked ZIP code or town belongs to the view it was picked in: every way out of that view leaves it behind (#5538).
  const pinnedZcta = view === 'zip' ? zctaPin : null
  const pinnedPlace = view === 'place' ? placePin : null
  const [hoverInfo, setHoverInfo] = useState<{
    kind: 'state' | 'county' | 'zip' | 'place'
    id: string
    name: string
    value: number | null
    rank: { rank: number; total: number } | null
  } | null>(null)
  // ── touch / narrow screens (#1238) ───────────────────────────────────────
  // Phones and other no-hover devices: a first tap previews a shape in a
  // compact strip (a second tap or the strip's button drills), and the pinned
  // card is a bottom sheet collapsed to one line so the map stays visible.
  const touchUi = useMediaQuery(TOUCH_MAP_QUERY)
  const [tapPreview, setTapPreview] = useState<StageTapPreview | null>(null)
  const [sheetOpen, setSheetOpen] = useState(false)
  // Phones (<=640px): map-first layout; controls collapse (#1291).
  const phone = useMediaQuery('(max-width: 640px)')
  const [searchOpen, setSearchOpen] = useState(false)

  // ── display options (mirror existing page) ────────────────────────────────
  const viz: 'filled' | 'bubble' = searchParams.get('viz') === 'bubble' ? 'bubble' : 'filled'
  const scaleRaw = searchParams.get('scale') || 'linear'
  const scale: CensusScaleId = (['linear', 'sqrt', 'log', 'exp'].includes(scaleRaw) ? scaleRaw : 'linear') as CensusScaleId
  const valueModeRaw = searchParams.get('valueMode') || 'raw'
  const askedMode: CensusValueMode = (['raw', 'yoy', 'vs_natl'].includes(valueModeRaw) ? valueModeRaw : 'raw') as CensusValueMode

  const setQP = useCallback(
    (key: string, value: string, defaultValue: string) => {
      const next = new URLSearchParams(searchParams)
      if (value === defaultValue) next.delete(key)
      else next.set(key, value)
      setSearchParams(next, { replace: true })
    },
    [searchParams, setSearchParams],
  )
  const setViz = (v) => setQP('viz', v, 'filled')
  const setScale = (v) => setQP('scale', v, 'linear')
  const setValueMode = (v) => setQP('valueMode', v, 'raw')
  // The drilled-from county boundary. ZIP view: off by default. Places view: on by default (#1001), since the towns alone
  // are scattered shapes; `zipOutline=0` turns it off there.
  const outlineParam = searchParams.get('zipOutline')
  const placeView = view === 'place'
  const showCountyOutline = placeView ? outlineParam !== '0' : outlineParam === '1'
  const setShowCountyOutline = (on: boolean) => setQP('zipOutline', on ? '1' : '0', placeView ? '1' : '0')
  // Opt-in ZIP boundary overlay for the place tier. Lets the user see which
  // ZCTAs each city overlaps — useful for delivery / service-area work.
  const showZipOutlineInPlace = searchParams.get('placeZipOutline') === '1'
  const setShowZipOutlineInPlace = (on: boolean) =>
    setQP('placeZipOutline', on ? '1' : '0', '0')

  // ── inflation toggle (Nominal / Real) — only the pinned/hover KPI card
  //    deflates; leaderboards, choropleth, and narrative copy stay nominal.
  //    Scope is intentionally narrow to match the mockup; widening it would
  //    require plumbing CPI through every dollar surface on the page.
  const { mode: inflationMode, setMode: setInflationMode } = useInflationToggle()
  const cpi = useCpiAnnual()

  // ── data: manifest + state metrics + state trends + albers topology ───────
  // The manifest lists the metrics and years. Without it nothing on this page has data, so say so
  // instead of drawing a gray map with an empty metric list.
  const { data: manifest, isError: bundleMissing } = useQuery({
    queryKey: ['census-map-manifest'],
    queryFn: () => fetchStaticJson<CensusManifest>('/data/census-map/manifest.json'),
    retry: false,
  })

  const { data: statePayload } = useQuery({
    queryKey: ['census-state-metrics', vintageParam],
    queryFn: async (): Promise<StateMetricsPayload | null> => {
      const v = vintageParam || manifest?.vintage || '2024'
      const r = await fetch(`/data/census-map/${v}/state_metrics.json`)
      if (r.status === 404) return null
      if (!r.ok) throw new Error('state metrics')
      return r.json()
    },
    enabled: !!manifest,
    retry: false,
  })

  const { data: stateTrends } = useQuery({
    queryKey: ['census-state-trends'],
    queryFn: async (): Promise<StateTrendsPayload | null> => {
      const r = await fetch('/data/census-map/state_trends.json')
      if (r.status === 404) return null
      if (!r.ok) throw new Error('state trends')
      return r.json()
    },
    enabled: !!manifest,
    retry: false,
  })

  const { data: countyTrends } = useQuery({
    queryKey: ['census-county-trends', selectedStateFips],
    queryFn: async (): Promise<CountyTrendsPayload | null> => {
      const r = await fetch(`/data/census-map/county_trends_${selectedStateFips}.json`)
      if (r.status === 404) return null
      if (!r.ok) throw new Error('county trends')
      return r.json()
    },
    enabled: !!manifest && !!selectedStateFips,
    retry: false,
  })

  const { data: statesTopo } = useQuery({
    queryKey: ['us-atlas-states-albers'],
    queryFn: async () => {
      const r = await fetch(STATES_ALBERS_TOPO)
      if (!r.ok) throw new Error('states topo')
      return r.json()
    },
    staleTime: 1000 * 60 * 60,
  })
  const { data: countiesTopo } = useQuery({
    queryKey: ['us-atlas-counties-albers'],
    queryFn: async () => {
      const r = await fetch(COUNTIES_ALBERS_TOPO)
      if (!r.ok) throw new Error('counties topo')
      return r.json()
    },
    staleTime: 1000 * 60 * 60,
  })

  // ── resolve metric + vintage from URL ─────────────────────────────────────
  const metrics = manifest?.metrics ?? []
  const metricSlug = metricParam ?? 'median_household_income'
  const currentMetric = pickMetric(metrics, metricSlug)
  const metricLabel = currentMetric?.label ?? metricSlug
  const metricFullHelp = censusMetricFullHelp(metricSlug, metricLabel)
  const vintages = useMemo(() => {
    const v = manifest?.vintages
    const list = Array.isArray(v) && v.length ? v.slice() : manifest?.vintage ? [manifest.vintage] : []
    // The year in the address is a year the page shows, even when an older manifest misses it (#1842).
    if (vintageParam && /^\d{4}$/.test(vintageParam) && !list.includes(vintageParam)) list.push(vintageParam)
    return list.sort()
  }, [manifest, vintageParam])
  const displayVintage = vintageParam || manifest?.vintage || vintages[vintages.length - 1] || '2024'
  const yearHelp = `${CENSUS_MAP_UI_HELP.year}\n\n${metricFullHelp}`

  /**
   * Per-state ZCTA topology — lazy-loaded only after the user clicks
   * "Drill down to ZIP". Output of scripts/frontend/prep_zcta_tiles.sh.
   * Returns null on 404 so the layer renders nothing if a state hasn't been
   * prepped yet (rather than blocking the page).
   */
  const { data: zctaTopo, isError: zctaTopoFailed } = useQuery({
    queryKey: ['zcta-topo', selectedStateFips],
    queryFn: async () => {
      if (!selectedStateFips) return null
      const r = await fetch(`/data/zctas/state-${selectedStateFips}.json`)
      if (r.status === 404) return null
      if (!r.ok) throw new Error('zcta topo')
      return r.json()
    },
    // Also for the 'place' view when the user opts into the ZIP-outline overlay there.
    enabled:
      !!selectedStateFips &&
      (view === 'zip' || (view === 'place' && showZipOutlineInPlace)),
    staleTime: 1000 * 60 * 60,
    retry: false,
  })

  /**
   * Lng/lat counties topology — only the Leaflet local view needs it (the SVG
   * tiers use the Albers-projected us-atlas counties). Lazy-loaded when the
   * county-outline overlay can be shown, cached for the session.
   */
  const { data: countiesLLTopo } = useQuery({
    queryKey: ['us-atlas-counties-lnglat'],
    queryFn: async () => {
      const r = await fetch(COUNTIES_LL_TOPO)
      if (!r.ok) throw new Error('counties lng/lat topo')
      return r.json()
    },
    enabled:
      ((view === 'place' || view === 'zip') && !!selectedCountyGeoid),
    staleTime: 1000 * 60 * 60,
    retry: false,
  })

  /** Files we have already found missing, so playing the years doesn't ask for them again. */
  const missingFiles = useRef(new Set<string>())
  /** The file for the year on screen, or for the nearest year that has one (`yearsToTry`), with the year it is from. */
  const fetchNearestFile = async (path: (year: string) => string) => {
    for (const year of yearsToTry(vintages, displayVintage)) {
      const url = path(year)
      if (missingFiles.current.has(url)) continue
      const r = await fetch(url)
      // Treat "not really there" the same as 404: the SPA shell (200 + text/html) stands in for a missing file. Don't demand
      // a json content type: prod serves .geojson as octet-stream (#1266).
      const state = servedDataFileStatus(r.status, r.headers.get('content-type'))
      if (state === 'error') throw new Error(`${url}: HTTP ${r.status}`)
      if (state !== 'missing') {
        try {
          return { ...(await r.json()), figureYear: year }
        } catch {
          // Not readable as JSON: the same as missing.
        }
      }
      missingFiles.current.add(url)
    }
    return null
  }

  /** Per-state outlines of cities and towns (raw lng/lat), read when the reader opens a county. Null when we hold none. */
  const { data: placesGeoJson, isError: placesFailed } = useQuery({
    queryKey: ['places-geojson', selectedStateFips, displayVintage, vintages.join(',')],
    queryFn: () => (selectedStateFips ? fetchNearestFile((year) => `/data/census-map/${year}/place_${selectedStateFips}.geojson`) : null),
    enabled: !!manifest && !!selectedStateFips && (view === 'place' || view === 'local'),
    staleTime: 1000 * 60 * 60,
    retry: false,
  })

  /** Per-state places trends sidecar — same shape as county_trends. */
  const { data: placeTrends } = useQuery({
    queryKey: ['census-place-trends', selectedStateFips],
    queryFn: async (): Promise<PlaceTrendsPayload | null> => {
      if (!selectedStateFips) return null
      const r = await fetch(`/data/census-map/place_trends_${selectedStateFips}.json`)
      if (r.status === 404) return null
      if (!r.ok) throw new Error('place trends')
      return r.json()
    },
    enabled: !!manifest && !!selectedStateFips && view === 'place',
    retry: false,
  })

  /** Per-state ZIP code figures, for the year on screen or the nearest one that has a file. */
  const { data: zctaMetricsPayload } = useQuery({
    queryKey: ['zcta-metrics', selectedStateFips, displayVintage, vintages.join(',')],
    queryFn: () => (selectedStateFips ? fetchNearestFile((year) => `/data/census-map/${year}/zcta_metrics_${selectedStateFips}.json`) : null),
    enabled: !!selectedStateFips && view === 'zip',
    retry: false,
  })

  const selectableMetrics = useMemo(
    () => metrics.filter((m) => !CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS.has(m.slug)),
    [metrics],
  )

  const onMetricChange = useCallback(
    (slug: string) => {
      // #5286: picking a census measure leaves the local issues map. The state and county it shows go along (#5597).
      const leaving = mapKindOf(searchParams) === 'government'
      const next = leaving ? governmentToCommunity(searchParams) : new URLSearchParams(searchParams)
      if (leaving) for (const k of [MEETING_PARAM, PLACES_PARAM, OLD_CAMERAS_PARAM, PIN_PARAM, 'proposition', 'map_county', 'show']) next.delete(k)
      navigate(`/data-explorer/map/us/${displayVintage}/${slug}?${next.toString()}`)
    },
    [navigate, displayVintage, searchParams],
  )
  const meeting = meetingTopic(searchParams.get(MEETING_PARAM))
  const onPickMeeting = useCallback(
    (topic: string, question: string | null) => {
      // The state and county on screen carry over, from the community map (#5597) and to the next topic; a question belongs
      // to one topic.
      const next = mapKindOf(searchParams) === 'community' ? communityToGovernment(searchParams) : new URLSearchParams(searchParams)
      if (next.get(MEETING_PARAM) !== topic) next.delete('proposition')
      for (const k of [PLACES_PARAM, OLD_CAMERAS_PARAM]) next.delete(k)
      next.set(MEETING_PARAM, topic)
      if (question) next.set('proposition', question)
      setSearchParams(next)
    },
    [searchParams, setSearchParams],
  )
  // #5631: the places a topic is about, as pins. The open state carries over, from the community map too (#5597).
  const places = placesMapOf(searchParams)
  const onPickPlaces = useCallback(
    (layer: PlacesLayer) => {
      const next = mapKindOf(searchParams) === 'community' ? communityToGovernment(searchParams) : new URLSearchParams(searchParams)
      for (const k of [MEETING_PARAM, OLD_CAMERAS_PARAM, 'proposition', 'show']) next.delete(k)
      next.set(PLACES_PARAM, layer)
      setSearchParams(next)
    },
    [searchParams, setSearchParams],
  )
  // #5508: one switch names the two kinds of map. It uses the same two moves as the topic list and the measure list.
  const onPickKind = useCallback(
    (kind: MapKind) => {
      if (kind === 'government') onPickMeeting(MEETING_TOPICS[0].slug, null)
      else onMetricChange(metricSlug)
    },
    [onPickMeeting, onMetricChange, metricSlug],
  )
  const kindSwitch = <MapKindSwitch kind={mapKindOf(searchParams)} onPick={onPickKind} />
  const meetingGroup = () => (
    <MeetingTopicsGroup
      topic={meeting?.slug ?? null}
      question={searchParams.get('proposition')}
      onPick={onPickMeeting}
      places={meeting ? null : places?.layer ?? null}
      onPickPlaces={onPickPlaces}
    />
  )
  const onVintageChange = useCallback(
    (year: string) => navigate(`/data-explorer/map/us/${year}/${metricSlug}?${searchParams.toString()}`),
    [navigate, metricSlug, searchParams],
  )

  // ── the year each level's figures are from (#5538) ────────────────────────
  // States and counties have every year. Towns and ZIP codes don't, so all of them show one held year and the page says it.
  const placeYears = useMemo(() => {
    const held = yearsWithFigures(placeTrends?.byGeoid, metricSlug)
    const inFile = placesGeoJson?.features?.some((f) => isFigure(f.properties?.[metricSlug]))
    return inFile && !held.includes(placesGeoJson.figureYear) ? [...held, placesGeoJson.figureYear].sort() : held
  }, [placeTrends, placesGeoJson, metricSlug])
  const placeYear = nearestYear(placeYears, displayVintage)
  const zctaYear = zctaMetricsPayload?.figureYear ?? null
  const yearOf = (kind: string | undefined) => (kind === 'place' ? placeYear : kind === 'zip' ? zctaYear : null) ?? displayVintage
  const figureYear = yearOf(view)
  // A change needs the year before, which ZIP codes don't have here and towns have for some years only.
  const hasYearBefore = view === 'zip' ? false : view === 'place' ? !placeYear || placeYears.includes(String(Number(placeYear) - 1)) : vintages.indexOf(displayVintage) > 0
  // A count can't be compared with an average of the states: every town would be "below" and every big state "above".
  const isCount = currentMetric?.format === 'count'
  const valueMode: CensusValueMode = (askedMode === 'yoy' && !hasYearBefore) || (askedMode === 'vs_natl' && isCount) ? 'raw' : askedMode

  // ── display values per state (current vintage, current valueMode) ─────────
  const stateDisplayById = useMemo(() => {
    const out: Record<string, number | null> = {}
    if (!metricSlug) return out
    const prevV = prevVintageInList(vintages, displayVintage)
    const nat = nationalBaselineWithFallback(manifest?.national_ref, displayVintage, metricSlug, {
      stateRows: statePayload?.values,
      stateTrends,
    })
    if (statePayload?.values) {
      for (const [sid, row] of Object.entries(statePayload.values)) {
        const raw = typeof row[metricSlug] === 'number' && Number.isFinite(row[metricSlug]) ? row[metricSlug] : null
        let prev: number | null = null
        if (valueMode === 'yoy' && prevV && stateTrends?.by_state?.[sid]) {
          prev = trendCell((stateTrends.by_state[sid] as Record<string, unknown>)[metricSlug], prevV)
        }
        out[sid] = displayValueForMode(valueMode, raw, prev, nat)
      }
      return out
    }
    // Fallback: derive from stateTrends when the per-vintage state_metrics file
    // isn't available — keeps the choropleth shaded.
    if (stateTrends?.by_state) {
      for (const [sid, row] of Object.entries(stateTrends.by_state)) {
        const series = (row as Record<string, unknown>)[metricSlug]
        const raw = trendCell(series, displayVintage)
        let prev: number | null = null
        if (valueMode === 'yoy' && prevV) prev = trendCell(series, prevV)
        out[sid] = displayValueForMode(valueMode, raw, prev, nat)
      }
    }
    return out
  }, [statePayload, metricSlug, valueMode, displayVintage, vintages, stateTrends, manifest?.national_ref])

  const stateChoroExtent = useMemo(() => {
    const vals = Object.values(stateDisplayById).filter(
      (x): x is number => typeof x === 'number' && Number.isFinite(x),
    )
    if (!vals.length) return { min: 0, max: 1 }
    return quantileExtent(vals)
  }, [stateDisplayById])

  const stateBubbleExtent = useMemo(() => {
    const vals = Object.values(stateDisplayById).filter(
      (x): x is number => typeof x === 'number' && Number.isFinite(x),
    )
    if (vals.length >= 2) return minMaxExtent(vals)
    return { min: 0, max: 1 }
  }, [stateDisplayById])

  // ── county display values for the selected state (current vintage) ────────
  const countyDisplayByGeoid = useMemo(() => {
    const out: Record<string, number | null> = {}
    if (!countyTrends?.byGeoid || !metricSlug) return out
    const prevV = prevVintageInList(countyTrends.vintages ?? [], displayVintage)
    const nat = nationalBaselineWithFallback(manifest?.national_ref, displayVintage, metricSlug, { stateTrends })
    for (const [gid, row] of Object.entries(countyTrends.byGeoid)) {
      const series = (row as Record<string, unknown>)[metricSlug]
      const raw = trendCell(series, displayVintage)
      let prev: number | null = null
      if (valueMode === 'yoy' && prevV) prev = trendCell(series, prevV)
      const g5 = gid.replace(/\D/g, '').slice(-5).padStart(5, '0')
      out[g5] = displayValueForMode(valueMode, raw, prev, nat)
    }
    return out
  }, [countyTrends, metricSlug, displayVintage, valueMode, manifest?.national_ref, stateTrends])

  const countyChoroExtent = useMemo(() => {
    const vals = Object.values(countyDisplayByGeoid).filter(
      (x): x is number => typeof x === 'number' && Number.isFinite(x),
    )
    if (!vals.length) return { min: 0, max: 1 }
    return quantileExtent(vals)
  }, [countyDisplayByGeoid])

  // ── rank maps for hover tooltip / pin card ───────────────────────────────
  const stateRankById = useMemo(() => ranksOf(stateDisplayById, censusMetricRankDirection(metricSlug)), [stateDisplayById, metricSlug])

  const countyRankByGeoid = useMemo(() => ranksOf(countyDisplayByGeoid, censusMetricRankDirection(metricSlug)), [countyDisplayByGeoid, metricSlug])

  const countyBubbleExtent = useMemo(() => {
    const vals = Object.values(countyDisplayByGeoid).filter(
      (x): x is number => typeof x === 'number' && Number.isFinite(x),
    )
    if (vals.length >= 2) return minMaxExtent(vals)
    return { min: 0, max: 1 }
  }, [countyDisplayByGeoid])

  // ── City and town figures, all from `placeYear` ──────────────────────────
  // From the file of every year, and from the outlines' own file for a town or measure the first one misses.
  const placeDisplayByGeoid = useMemo(() => {
    const out: Record<string, number | null> = {}
    if (!metricSlug || !placeYear) return out
    const nat = nationalBaselineWithFallback(manifest?.national_ref, placeYear, metricSlug, { stateTrends })
    const yearBefore = String(Number(placeYear) - 1)
    for (const [gid, row] of Object.entries(placeTrends?.byGeoid ?? {})) {
      const series = (row as Record<string, unknown>)[metricSlug]
      const raw = trendCell(series, placeYear)
      const prev = valueMode === 'yoy' ? trendCell(series, yearBefore) : null
      out[String(gid).padStart(7, '0')] = displayValueForMode(valueMode, isFigure(raw) ? raw : null, isFigure(prev) ? prev : null, nat)
    }
    // One year alone gives no change from the year before.
    if (placesGeoJson?.figureYear === placeYear && valueMode !== 'yoy') {
      for (const f of placesGeoJson.features ?? []) {
        const gid = String(f.id ?? (f.properties as { GEOID?: string })?.GEOID ?? '').padStart(7, '0')
        const raw = (f.properties as Record<string, unknown> | null)?.[metricSlug]
        if (gid && out[gid] == null && isFigure(raw)) out[gid] = displayValueForMode(valueMode, raw, null, nat)
      }
    }
    return out
  }, [placeTrends, placesGeoJson, metricSlug, placeYear, valueMode, manifest?.national_ref, stateTrends])

  /** Place GEOIDs whose polygon overlaps the drilled-from county. A pure
   *  centroid test misses multi-county cities — Atlanta straddles Fulton +
   *  DeKalb + Clayton + Cobb, so pinning DeKalb used to hide the city
   *  entirely. We include any place whose polygon intersects the county, and
   *  pass this set down to the stage as the rendering filter so the choro
   *  extent and the rendered set stay in sync. */
  const placeIdsInCounty = useMemo<Set<string> | null>(() => {
    if (!placesGeoJson || !selectedCountyGeoid || !countiesLLTopo) return null
    try {
      const want = String(selectedCountyGeoid).padStart(5, '0')
      const obj = (countiesLLTopo.objects as Record<string, unknown>).counties
      const feats = (topoFeature(countiesLLTopo as never, obj as never) as never).features as GeoJSON.Feature[]
      const countyFeat = feats.find((f) => String(f.id).padStart(5, '0') === want)
      if (!countyFeat) return null
      const countyRings = ringsOfGeom(countyFeat.geometry)
      if (!countyRings.length) return null
      const ids = new Set<string>()
      for (const f of placesGeoJson.features ?? []) {
        const gid = String(f.id ?? (f.properties as { GEOID?: string })?.GEOID ?? '').padStart(7, '0')
        if (!gid) continue
        // Centroid fast path — most places resolve here.
        const c = geoCentroid(f as never)
        if (Number.isFinite(c[0]) && geoContains(countyFeat as never, c)) {
          ids.add(gid)
          continue
        }
        // Multi-county fallback: include the place if its polygon actually
        // overlaps the county. The bbox prefilter inside ringsOverlap keeps
        // this cheap for the ~600 statewide places (most fail bbox quickly).
        const placeRings = ringsOfGeom(f.geometry)
        if (placeRings.length && ringsOverlap(placeRings, countyRings)) ids.add(gid)
      }
      return ids.size ? ids : null
    } catch {
      return null
    }
  }, [placesGeoJson, selectedCountyGeoid, countiesLLTopo])

  const placeChoroExtent = useMemo(() => {
    const entries = Object.entries(placeDisplayByGeoid)
    const scoped = placeIdsInCounty ? entries.filter(([g]) => placeIdsInCounty.has(g)) : entries
    const vals = scoped
      .map(([, v]) => v)
      .filter((x): x is number => typeof x === 'number' && Number.isFinite(x))
    if (!vals.length) return { min: 0, max: 1 }
    return quantileExtent(vals)
  }, [placeDisplayByGeoid, placeIdsInCounty])

  const placeBubbleExtent = useMemo(() => {
    const entries = Object.entries(placeDisplayByGeoid)
    const scoped = placeIdsInCounty ? entries.filter(([g]) => placeIdsInCounty.has(g)) : entries
    const vals = scoped
      .map(([, v]) => v)
      .filter((x): x is number => typeof x === 'number' && Number.isFinite(x))
    if (vals.length >= 2) return minMaxExtent(vals)
    return { min: 0, max: 1 }
  }, [placeDisplayByGeoid, placeIdsInCounty])

  const placeRankByGeoid = useMemo(() => ranksOf(onlyIn(placeDisplayByGeoid, placeIdsInCounty), censusMetricRankDirection(metricSlug)), [placeDisplayByGeoid, placeIdsInCounty, metricSlug])

  // ── ZCTA display values, extents, ranks (mirrors county pattern) ──────────
  const zctaDisplayByZcta = useMemo(() => {
    const out: Record<string, number | null> = {}
    const rows = zctaMetricsPayload?.values
    if (!rows || !metricSlug) return out
    const nat = nationalBaselineWithFallback(manifest?.national_ref, zctaYear, metricSlug, { stateTrends })
    for (const [zcta, row] of Object.entries(rows)) {
      const cell = row[metricSlug]
      out[zcta] = displayValueForMode(valueMode, isFigure(cell) ? cell : null, null, nat)
    }
    return out
  }, [zctaMetricsPayload, metricSlug, zctaYear, valueMode, manifest?.national_ref, stateTrends])


  // ── lng/lat geometry for the Leaflet local-view outline overlays ──────────
  /** Selected county as an unprojected GeoJSON feature (for the Leaflet overlay). */
  const localCountyFeature = useMemo<GeoJSON.Feature | null>(() => {
    if (!countiesLLTopo || !selectedCountyGeoid) return null
    try {
      const obj = (countiesLLTopo.objects as Record<string, unknown>).counties
      const feats = (topoFeature(countiesLLTopo as never, obj as never) as never).features as GeoJSON.Feature[]
      const want = String(selectedCountyGeoid).padStart(5, '0')
      return feats.find((f) => String(f.id).padStart(5, '0') === want) ?? null
    } catch {
      return null
    }
  }, [countiesLLTopo, selectedCountyGeoid])

  /**
   * ZCTAs (lng/lat) for the local-view overlay: those whose centroid falls in
   * the selected county, or — when no county is selected (place-search entry)
   * — those within ~0.4° of the pin, so the overlay never dumps the whole
   * state's ~600 polygons onto Leaflet.
   */
  const localZctaFeatures = useMemo<GeoJSON.Feature[] | null>(() => {
    if (!zctaTopo) return null
    try {
      const obj = (zctaTopo.objects as Record<string, unknown>).zctas
      if (!obj) return null
      const feats = (topoFeature(zctaTopo as never, obj as never) as never).features as GeoJSON.Feature[]
      if (localCountyFeature) {
        return feats.filter((f) => {
          const c = geoCentroid(f as never)
          return Number.isFinite(c[0]) && geoContains(localCountyFeature as never, c)
        })
      }
      return null
    } catch {
      return null
    }
  }, [zctaTopo, localCountyFeature])

  /**
   * ZCTA5 ids whose centroid is inside the currently drilled county. Used to
   * scope the ZIP-tier bubble/choro extents to the visible polygons so the
   * dozen ZIPs of one county actually span the size/color scale — without
   * this the extent runs across all ~650 ZCTAs in the state and every
   * in-county ZIP collapses to ~the same bubble radius. Null when no county
   * is drilled in: callers should fall back to the statewide extent.
   */
  const zctaIdsInCounty = useMemo<Set<string> | null>(() => {
    if (!localCountyFeature || !localZctaFeatures) return null
    const ids = new Set<string>()
    for (const f of localZctaFeatures) {
      const z = String(f.id ?? (f.properties as { GEOID20?: string })?.GEOID20 ?? '').trim()
      if (z) ids.add(z)
    }
    return ids.size ? ids : null
  }, [localCountyFeature, localZctaFeatures])

  const zctaRankByZcta = useMemo(() => ranksOf(onlyIn(zctaDisplayByZcta, zctaIdsInCounty), censusMetricRankDirection(metricSlug)), [zctaDisplayByZcta, zctaIdsInCounty, metricSlug])

  const zctaChoroExtent = useMemo(() => {
    const entries = Object.entries(zctaDisplayByZcta)
    const scoped = zctaIdsInCounty ? entries.filter(([z]) => zctaIdsInCounty.has(z)) : entries
    const vals = scoped
      .map(([, v]) => v)
      .filter((x): x is number => typeof x === 'number' && Number.isFinite(x))
    if (!vals.length) return { min: 0, max: 1 }
    return quantileExtent(vals)
  }, [zctaDisplayByZcta, zctaIdsInCounty])

  const zctaBubbleExtent = useMemo(() => {
    const entries = Object.entries(zctaDisplayByZcta)
    const scoped = zctaIdsInCounty ? entries.filter(([z]) => zctaIdsInCounty.has(z)) : entries
    const vals = scoped
      .map(([, v]) => v)
      .filter((x): x is number => typeof x === 'number' && Number.isFinite(x))
    if (vals.length >= 2) return minMaxExtent(vals)
    return { min: 0, max: 1 }
  }, [zctaDisplayByZcta, zctaIdsInCounty])

  // ── display options ───────────────────────────────────────────────────────
  // The list of measures beside the map, on a wide screen. Narrower screens pick the measure from a labelled picker.
  const [metricPanelOpen, setMetricPanelOpen] = useState(true)
  const [playing, setPlaying] = useState(false)

  // Auto-advance the vintage when "Play years" is on; stop at the newest year.
  useEffect(() => {
    if (!playing) return
    if (vintages.length < 2) {
      setPlaying(false)
      return
    }
    const PLAY_INTERVAL_MS = 1950
    const t = window.setInterval(() => {
      const idx = vintages.indexOf(displayVintage)
      const nextIdx = idx < 0 ? 0 : idx + 1
      if (nextIdx >= vintages.length) {
        setPlaying(false)
        return
      }
      onVintageChange(vintages[nextIdx])
    }, PLAY_INTERVAL_MS)
    return () => window.clearInterval(t)
  }, [playing, vintages, displayVintage, onVintageChange])

  // Mirror drill state into the URL (replace, so it doesn't spam history). 'local' (place pin) has no level.
  // The local issues map keeps its own state and county in the address, so this leaves them alone (#5597).
  const onCommunity = mapKindOf(searchParams) === 'community'
  const mirrored = useRef('')
  useEffect(() => {
    const level: DrillLevel | null = view === 'place' || view === 'zip' || view === 'county' ? view : null
    if (!onCommunity) return
    mirrored.current = applyDrillParams(new URLSearchParams(), { stateFips: selectedStateFips, countyGeoid: selectedCountyGeoid, level }).toString()
    setSearchParams(
      (prev) => {
        const next = applyDrillParams(prev, { stateFips: selectedStateFips, countyGeoid: selectedCountyGeoid, level })
        return next.toString() === prev.toString() ? prev : next
      },
      { replace: true },
    )
    // Not on a change of `onCommunity`: the address then brings the state the other map was on, and the effect below reads it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, selectedStateFips, selectedCountyGeoid, setSearchParams])
  // An address this page didn't write (the Maps link while on this page, or the other kind of map) moves the map to it (#5597).
  useEffect(() => {
    if (!onCommunity) return
    const asked = new URLSearchParams()
    for (const k of ['state', 'county', 'level']) if (searchParams.get(k)) asked.set(k, searchParams.get(k)!)
    if (asked.toString() === mirrored.current) return
    const d = parseDrillParams(searchParams)
    setHoverInfo(null)
    setLocalPin(null)
    setPinnedCounty(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    linkedCounty.current = d.countyGeoid
    setSelectedStateFips(d.stateFips)
    setSelectedCountyGeoid(d.countyGeoid)
    setView(d.view)
  }, [onCommunity, searchParams])

  // ── navigation handlers ───────────────────────────────────────────────────
  const onPickState = useCallback((fips: string) => {
    setSelectedStateFips(fips)
    setSelectedCountyGeoid(null)
    setView('state')
  }, [])
  const onPickCounty = useCallback(
    (info: {
      geoid: string
      name: string
      value: number | null
      rank: { rank: number; total: number } | null
      lngLat: { lng: number; lat: number } | null
      feature: GeoJSON.Feature
    }) => {
      // A county click drills straight into the CITIES & TOWNS (place) tier:
      // pin the info card, promote the geoid so the Stage's zoom effect has a
      // target feature, and switch to 'place' — the Stage flies a van Wijk zoom
      // to the county bbox and reveals the place boundaries as the per-state
      // tile loads. (ZIP / street-view / school-zone CTAs still live in the
      // pinned card for users who want to go deeper.)
      setPinnedCounty({
        geoid: info.geoid,
        name: info.name,
        value: info.value,
        rank: info.rank,
        lngLat: info.lngLat,
      })
      setPinnedZcta(null)
      setPinnedPlace(null)
      setSelectedCountyGeoid(info.geoid)
      setLocalPin(null)
      setView('place')
    },
    [],
  )

  const onPickZcta = useCallback(
    (info: {
      zcta: string
      value: number | null
      rank: { rank: number; total: number } | null
      lngLat: { lng: number; lat: number } | null
      feature: GeoJSON.Feature
    }) => {
      setPinnedZcta({
        zcta: info.zcta,
        value: info.value,
        rank: info.rank,
        lngLat: info.lngLat,
      })
    },
    [],
  )

  const onPickPlace = useCallback(
    (info: {
      geoid: string
      name: string
      value: number | null
      rank: { rank: number; total: number } | null
      lngLat: { lng: number; lat: number } | null
      feature: GeoJSON.Feature
    }) => {
      setPinnedPlace({
        geoid: info.geoid,
        name: info.name,
        value: info.value,
        rank: info.rank,
        lngLat: info.lngLat,
      })
    },
    [],
  )

  const drillPinnedCountyToStreet = useCallback(() => {
    if (!pinnedCounty?.lngLat) return
    // CTA label says "street view" — match it: open with the streets basemap selected.
    setLocalPin({
      lat: pinnedCounty.lngLat.lat,
      lon: pinnedCounty.lngLat.lng,
      label: pinnedCounty.name,
      zoom: 13,
      kind: 'place',
      stateCode: FIPS2_TO_USPS[pinnedCounty.geoid.slice(0, 2)] ?? null,
      countyGeoid: pinnedCounty.geoid,
      satellite: false,
    })
    setSelectedCountyGeoid(pinnedCounty.geoid)
    setView('local')
  }, [pinnedCounty])
  const goNation = useCallback(() => {
    setHoverInfo(null)
    setSelectedStateFips(null)
    setSelectedCountyGeoid(null)
    setLocalPin(null)
    setPinnedCounty(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    setView('nation')
  }, [])
  const goState = useCallback(() => {
    setSelectedCountyGeoid(null)
    setLocalPin(null)
    setPinnedCounty(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    setView('state')
  }, [])
  const goCounty = useCallback(() => {
    setLocalPin(null)
    setPinnedPlace(null)
    setView('county')
  }, [])
  const goZip = useCallback(() => {
    // Drill from a pinned county into ZIP view. Keep the pinned county as the
    // initial camera anchor (the Stage frames the county bbox until a ZCTA is
    // clicked). Promote the pin to selectedCountyGeoid so the Stage's zoom
    // effect has a target feature — without this it falls back to a full
    // nation reset and the ZCTA layer renders too small to see.
    if (pinnedCounty) setSelectedCountyGeoid(pinnedCounty.geoid)
    setLocalPin(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    setView('zip')
  }, [pinnedCounty])

  /** Drill from a pinned county into the cities/towns tier. Same pattern as goZip. */
  const goPlace = useCallback(() => {
    if (pinnedCounty) setSelectedCountyGeoid(pinnedCounty.geoid)
    setLocalPin(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    setView('place')
  }, [pinnedCounty])

  const onPickSearch = useCallback(
    (r: MapPlaceResult) => {
      const fips = r.stateCode ? USPS_TO_FIPS2[r.stateCode] ?? null : null
      if (r.granularity === 'state' && fips) {
        setLocalPin(null)
        setSearchedPlace(null)
        onPickState(fips)
        return
      }
      const zoom = { state: 6, county: 10, place: 13, address: 17 }[r.granularity]
      const spot: Spot = { lat: r.lat, lon: r.lon, zoom, label: r.shortLabel || r.displayName, kind: r.granularity === 'address' ? 'address' : 'place', stateCode: r.stateCode, countyGeoid: r.countyGeoid ?? null }
      setSearchedPlace(spot)
      setPinnedPlace(null)
      if (fips) {
        setSelectedStateFips(fips)
        setSelectedCountyGeoid(null)
      }
      // A search drops the user straight into LOCAL view with the streets
      // basemap so road context is legible; user can toggle to Satellite.
      setLocalPin({ ...spot, satellite: false })
      setView('local')
    },
    [onPickState],
  )

  // #5639: the same search on a topic's map. The pin is a step of its own, so the browser's Back takes it off; the web address
  // says only that there is one (`pin=1`), never where, and opens the plain map for anyone it is sent to.
  const mapDrill = useMapDrill()
  const topicPin = localPin && searchParams.get(PIN_PARAM) === '1' ? localPin : null
  const onPickTopicSearch = (r: MapPlaceResult) => {
    if (r.granularity === 'state') {
      setLocalPin(null)
      if (r.stateCode) mapDrill.open(r.stateCode)
      return
    }
    setLocalPin({ lat: r.lat, lon: r.lon, zoom: { county: 10, place: 13, address: 17 }[r.granularity], label: r.shortLabel || r.displayName, kind: r.granularity === 'address' ? 'address' : 'place', stateCode: r.stateCode, countyGeoid: r.countyGeoid ?? null, satellite: false })
    const next = new URLSearchParams(searchParams)
    next.set(PIN_PARAM, '1')
    setSearchParams(next, { preventScrollReset: true, replace: topicPin != null })
  }
  const closeTopicPin = () => {
    setLocalPin(null)
    if (!searchParams.has(PIN_PARAM)) return
    const next = new URLSearchParams(searchParams)
    next.delete(PIN_PARAM)
    setSearchParams(next, { preventScrollReset: true, replace: true })
  }

  // When dropping into local view from a county click, use the county centroid.
  const enterLocalAtCountyCentroid = useCallback(() => {
    // The drilldown stage uses Albers-projected SVG coords. To go to lng/lat
    // for Leaflet, we'd need the inverse — instead, just open the county at
    // its bbox center via the county feature's geo centroid (raw topology).
    // Implementation deferred — for now, user must use the place search.
  }, [])

  // ── derived UI ────────────────────────────────────────────────────────────
  const stateName = selectedStateFips
    ? STATE_CODE_TO_NAME[FIPS2_TO_USPS[selectedStateFips] ?? ''] ?? selectedStateFips
    : null
  const countyName = useMemo(() => {
    if (!selectedCountyGeoid || !countyTrends?.byGeoid) return null
    const row = countyTrends.byGeoid[selectedCountyGeoid]
    const n = (row as { NAME?: string } | undefined)?.NAME
    return typeof n === 'string' ? n : null
  }, [selectedCountyGeoid, countyTrends])

  // ── the list beside the map (#5538): the same figures as the map, in the order the rank uses ──
  const countyFeatureById = useMemo(() => {
    const out: Record<string, GeoJSON.Feature> = {}
    if (!countiesTopo || !selectedStateFips) return out
    const drawn = topoFeature(countiesTopo as never, (countiesTopo as { objects: { counties: unknown } }).objects.counties as never) as unknown as GeoJSON.FeatureCollection
    for (const f of drawn.features) {
      const geoid = String(f.id ?? '').padStart(5, '0')
      if (geoid.startsWith(selectedStateFips)) out[geoid] = f
    }
    return out
  }, [countiesTopo, selectedStateFips])
  const placeNameById = useMemo(() => {
    const out: Record<string, string> = {}
    for (const f of placesGeoJson?.features ?? []) {
      const props = f.properties as { GEOID?: string; NAME?: string } | null
      const geoid = String(f.id ?? props?.GEOID ?? '').padStart(7, '0')
      // The Census writes "Laurel city, Maryland"; beside a Maryland map "Laurel" says it.
      if (geoid && props?.NAME) out[geoid] = townNameOf(props.NAME.replace(/,[^,]*$/, ''))
    }
    return out
  }, [placesGeoJson])
  /** A county's short name. Where two in a state share it ("Baltimore"), the Census's full name tells them apart
   *  ("Baltimore city", "Baltimore County"). An area with figures and no outline goes by its full name. */
  const countyNameById = useMemo(() => {
    const drawn = Object.fromEntries(Object.entries(countyFeatureById).map(([id, f]) => [id, (f.properties as { name?: string } | null)?.name]))
    const times: Record<string, number> = {}
    for (const name of Object.values(drawn)) if (name) times[name] = (times[name] ?? 0) + 1
    const out: Record<string, string> = {}
    for (const id of new Set([...Object.keys(drawn), ...Object.keys(countyTrends?.byGeoid ?? {})])) {
      const full = (countyTrends?.byGeoid?.[id] as { NAME?: string } | undefined)?.NAME?.replace(/,[^,]*$/, '').replace(/ Planning Region$/, '')
      const short = drawn[id]
      const name = short && times[short] === 1 ? short : (full ?? short)
      if (name) out[id] = name
    }
    return out
  }, [countyFeatureById, countyTrends])
  const mapList = useMemo(() => {
    const direction = censusMetricRankDirection(metricSlug)
    const order = lowestFirst(direction) ? 'lowest first' : 'highest first'
    // With a county open, nothing is listed until we know which places are in it. With none open, the map draws the whole state.
    const inCounty = (values: Record<string, number | null>, ids: Set<string> | null) => (ids || !selectedCountyGeoid ? onlyIn(values, ids) : {})
    if (view === 'nation') {
      const places = rankedPlaces(stateDisplayById, (fips) => (fips === PUERTO_RICO ? 'Puerto Rico' : STATE_CODE_TO_NAME[FIPS2_TO_USPS[fips] ?? '']), direction)
      return { level: 'state', places, title: `States, ${order}`, noun: '' }
    }
    if (view === 'place') {
      return { level: 'place', places: rankedPlaces(inCounty(placeDisplayByGeoid, placeIdsInCounty), (id) => placeNameById[id], direction), title: `Cities and towns here, ${order}`, noun: 'cities and towns' }
    }
    if (view === 'zip') {
      return { level: 'zip', places: rankedPlaces(inCounty(zctaDisplayByZcta, zctaIdsInCounty), (id) => id, direction), title: `ZIP codes here, ${order}`, noun: 'ZIP codes' }
    }
    const places = rankedPlaces(countyDisplayByGeoid, (id) => countyNameById[id], direction)
    const regions = selectedStateFips === '09' && places.some((p) => !countyFeatureById[p.id])
    const noun = regions ? 'planning regions' : countiesNoun(selectedStateFips)
    return { level: 'county', places, title: `${stateName} ${noun}, ${order}`, noun }
  }, [view, metricSlug, stateDisplayById, countyDisplayByGeoid, countyFeatureById, countyNameById, placeDisplayByGeoid, placeIdsInCounty, placeNameById, zctaDisplayByZcta, zctaIdsInCounty, selectedStateFips, selectedCountyGeoid, stateName])
  const stateOptions = useMemo(
    () => Object.entries(FIPS2_TO_USPS)
      .flatMap(([value, usps]) => (STATE_CODE_TO_NAME[usps] && (value !== PUERTO_RICO || selectedStateFips === PUERTO_RICO) ? [{ value, label: STATE_CODE_TO_NAME[usps] }] : []))
      .sort((a, b) => a.label.localeCompare(b.label)),
    [selectedStateFips],
  )
  const countyOptions = useMemo(
    () => Object.keys(countyFeatureById).flatMap((value) => (countyNameById[value] ? [{ value, label: countyNameById[value] }] : [])).sort((a, b) => a.label.localeCompare(b.label)),
    [countyFeatureById, countyNameById],
  )
  /** Open a state from the picker or the list: the same place a press on the map opens, with nothing left pinned. */
  const openState = (fips: string) => {
    if (!fips) return goNation()
    setLocalPin(null)
    setPinnedCounty(null)
    setPinnedZcta(null)
    setPinnedPlace(null)
    setHoverInfo(null)
    onPickState(fips)
  }
  const openCounty = (geoid: string) => {
    if (!geoid) return goState()
    const drawn = countyFeatureById[geoid]
    if (!drawn) return
    onPickCounty({ geoid, name: countyNameById[geoid] ?? geoid, value: countyDisplayByGeoid[geoid] ?? null, rank: countyRankByGeoid[geoid] ?? null, lngLat: featureLngLat(drawn), feature: drawn })
  }
  const openFromList = (id: string) => {
    if (mapList.level === 'state') openState(id)
    else if (mapList.level === 'county') openCounty(id)
    else if (mapList.level === 'zip') setPinnedZcta({ zcta: id, value: zctaDisplayByZcta[id] ?? null, rank: zctaRankByZcta[id] ?? null, lngLat: null })
    else setPinnedPlace({ geoid: id, name: placeNameById[id] ?? id, value: placeDisplayByGeoid[id] ?? null, rank: placeRankByGeoid[id] ?? null, lngLat: null })
    // The list changes under the reader, so the keyboard goes to the map that shows what was opened.
    mapCardRef.current?.focus({ preventScroll: true })
    mapCardRef.current?.scrollIntoView({ block: 'nearest' })
  }
  const mapCardRef = useRef<HTMLDivElement | null>(null)
  // A link into a county (`?state=&county=`) opens its card too, once its outline is here. Only once: closing the card stays closed.
  useEffect(() => {
    const geoid = linkedCounty.current
    if (!geoid) return
    if (geoid !== selectedCountyGeoid || pinnedCounty) linkedCounty.current = null
    else if (countyFeatureById[geoid]) {
      linkedCounty.current = null
      setPinnedCounty({ geoid, name: countyNameById[geoid] ?? geoid, value: null, rank: null, lngLat: featureLngLat(countyFeatureById[geoid]) })
    }
  }, [countyFeatureById, countyNameById, selectedCountyGeoid, pinnedCounty])

  const fmt = useCallback(
    (v: number) => formatMetricValueDisplay(metricSlug, v, metrics, valueMode),
    [metricSlug, metrics, valueMode],
  )
  const choroSemantics = useMemo(
    () => censusChoroLegendSemantics(metricSlug, valueMode, metricLabel),
    [metricSlug, valueMode, metricLabel],
  )

  // Local view keeps the aside slot so the parcel card has somewhere to render.
  const showRightAside = true
  const press = touchUi ? 'Tap' : 'Pick'
  const again = touchUi ? ', then tap it again to open it' : ' to open it'
  const statusLevel = { nation: 'Nation', state: 'State', county: 'County', zip: 'ZIP codes', place: 'Cities and towns', local: 'Street view' }[view]
  // Connecticut only, and only once its county outlines are here: before that, no county of any state has one.
  const regionsOnly = selectedStateFips === '09' && (view === 'state' || view === 'county') && Object.keys(countyFeatureById).length > 0 && mapList.places.length > 0 && mapList.places.every((p) => !countyFeatureById[p.id])
  // Null is an answer (we hold none); undefined is no answer yet.
  const outlinesMissing = (of: string, answer: unknown, failed: boolean) =>
    failed
      ? `${stateName}: the ${of} outlines could not be loaded right now.`
      : answer === undefined
        ? `${stateName}: loading the ${of} outlines…`
        : `${stateName}: we don't have ${of} outlines for this state yet.`
  const statusText =
    regionsOnly
      ? `${stateName}: since 2022 the Census has given figures by planning region, not by county. They are in the list. Pick a year up to 2021 to see the counties.`
      : view === 'local'
      ? (localPin?.label ?? `${press} any state${again}.`)
      : view === 'zip'
        ? zctaTopo
          ? `${countyName ?? stateName}: ${press.toLowerCase()} a ZIP code to see its figure.`
          : outlinesMissing('ZIP code', zctaTopo, zctaTopoFailed)
        : view === 'place'
          ? placesGeoJson
            ? `${countyName ?? pinnedCounty?.name ?? stateName}: ${press.toLowerCase()} a city or town to see its figure.`
            : outlinesMissing('city and town', placesGeoJson, placesFailed)
          : view === 'county'
            ? `${countyName ?? stateName}: ${press.toLowerCase()} any county to go deeper.`
            : view === 'state'
              ? `${stateName}: ${touchUi ? 'tap a county, then tap it again,' : 'pick a county'} to see its cities and towns.`
              : `${press} any state${again}.`
  // Phone bottom sheet: only on touch/narrow screens, only while a county is
  // pinned and outside the street view. Desktop keeps the in-page card (#1095).
  const sheetMode = touchUi && !!pinnedCounty && view !== 'local'
  const pinKey = `${pinnedCounty?.geoid ?? ''}|${pinnedPlace?.geoid ?? ''}|${pinnedZcta?.zcta ?? ''}`
  // A new pin opens the sheet collapsed, so the map it was tapped on stays in view.
  useEffect(() => {
    setSheetOpen(false)
  }, [pinKey])
  // Touch: after a drill, or when the sheet expands, bring the map card to the
  // top of the window so the area stays visible above the sheet (#1238).
  useEffect(() => {
    if (!touchUi || view === 'nation' || view === 'local') return
    const el = mapCardRef.current
    if (!el) return
    const r = el.getBoundingClientRect()
    const sheetTop = !sheetMode
      ? window.innerHeight
      : sheetOpen
        ? window.innerHeight * 0.55
        : window.innerHeight - 64
    if (r.top < 0 || r.bottom > sheetTop) el.scrollIntoView({ block: 'start', behavior: 'smooth' })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [touchUi, view, selectedStateFips, sheetOpen])
  // A preview captured under one metric/year/mode must not be shown under
  // another; and a hover readout left over from mouse use must not outrank it.
  useEffect(() => {
    setTapPreview(null)
  }, [metricSlug, displayVintage, valueMode])
  useEffect(() => {
    if (touchUi) setHoverInfo(null)
  }, [touchUi])
  // The preview strip states the value the same way the card does: in Real
  // mode a dollar figure is deflated to the latest CPI year (map stays nominal).
  const previewValue = (() => {
    const v = tapPreview?.info.value ?? null
    if (v == null) return null
    const cpiByYear = cpi.data?.by_year
    const cpiLatestYear = cpi.data?.latest_year
    if (isDollarMetric(metricSlug) && valueMode === 'raw' && inflationMode === 'real' && cpiByYear && cpiLatestYear != null) {
      return deflate(v, yearOf(tapPreview?.info.kind), cpiLatestYear, cpiByYear) ?? v
    }
    return v
  })()
  type Crumb = { label: string; current: boolean; onClick?: () => void }
  const crumbs: Crumb[] = [
    { label: 'United States', current: view === 'nation', onClick: goNation },
  ]
  if (selectedStateFips) {
    crumbs.push({
      label: stateName ?? selectedStateFips,
      current: view === 'state',
      onClick: goState,
    })
  }
  if (selectedCountyGeoid) {
    crumbs.push({
      label: countyName ?? `County ${selectedCountyGeoid}`,
      current: view === 'county',
      onClick: goCounty,
    })
  }
  if (view === 'zip') {
    // "ZIP codes" = the whole county's ZCTAs; clickable to re-frame when a
    // single ZCTA is pinned (goZip clears the pin and zooms back to county).
    crumbs.push({
      label: 'ZIP codes',
      current: !pinnedZcta,
      onClick: goZip,
    })
    if (pinnedZcta) {
      crumbs.push({ label: `ZIP ${pinnedZcta.zcta}`, current: true })
    }
  }
  if (view === 'place') {
    crumbs.push({
      label: 'Cities & towns',
      current: !pinnedPlace,
      onClick: goPlace,
    })
    if (pinnedPlace) {
      crumbs.push({ label: pinnedPlace.name, current: true })
    }
  }
  if (view === 'local') {
    crumbs.push({ label: localPin?.label ?? 'Pinned place', current: true })
  }

  const breadcrumb = (
    <nav
      aria-label="Drill-down breadcrumb"
      className="flex min-w-0 flex-wrap items-center gap-x-1 gap-y-0.5 text-[15px] leading-tight text-slate-700"
    >
      {crumbs.map((c, i) => {
        const isLast = i === crumbs.length - 1
        return (
          <span key={`${i}-${c.label}`} className="inline-flex min-w-0 items-center gap-1">
            {c.onClick && !c.current ? (
              <button
                type="button"
                onClick={c.onClick}
                title={`Zoom to ${c.label}`}
                className="truncate rounded min-h-11 px-1.5 font-semibold text-teal-800 underline-offset-2 transition-colors underline hover:text-teal-900"
              >
                {c.label}
              </button>
            ) : (
              <span
                aria-current={c.current ? 'page' : undefined}
                className={`truncate rounded px-1.5 py-0.5 font-semibold ${
                  c.current ? 'text-slate-900' : 'text-slate-700'
                }`}
              >
                {c.label}
              </span>
            )}
            {!isLast ? (
              <span aria-hidden className="select-none text-slate-300">
                /
              </span>
            ) : null}
          </span>
        )
      })}
    </nav>
  )

  // Phone: one line - a back-up link to the parent plus the current place.
  const parentCrumb = crumbs.length > 1 ? crumbs[crumbs.length - 2] : null
  const currentCrumb = crumbs[crumbs.length - 1]
  const phoneBreadcrumb = (
    <nav
      aria-label="Drill-down breadcrumb"
      title={crumbs.map((c) => c.label).join(' / ')}
      className="flex min-w-0 items-center gap-1 whitespace-nowrap text-[13px] leading-tight text-slate-700"
    >
      {parentCrumb ? (
        <button
          type="button"
          onClick={parentCrumb.onClick}
          disabled={!parentCrumb.onClick}
          title={`Back up to ${parentCrumb.label}`}
          className="inline-flex min-h-11 min-w-0 max-w-[60%] shrink items-center gap-0.5 rounded px-1 font-semibold text-teal-800"
        >
          <span aria-hidden>&lsaquo;</span>
          <span className="truncate">{parentCrumb.label}</span>
        </button>
      ) : null}
      {parentCrumb ? (
        <span aria-hidden className="text-slate-300">
          ·
        </span>
      ) : null}
      <span aria-current="page" className="min-w-0 truncate rounded px-1.5 py-0.5 font-semibold text-slate-900">
        {currentCrumb?.label}
      </span>
    </nav>
  )

  const metricPicker = <MapPicker label="Metric" help={metricFullHelp} value={metricSlug} options={selectableMetrics.map((m) => ({ value: m.slug, label: m.label }))} onPick={onMetricChange} />
  const pickers = (
    <MapPickers
      states={stateOptions}
      state={selectedStateFips ?? ''}
      onState={openState}
      counties={countyOptions}
      county={selectedCountyGeoid ?? ''}
      onCounty={openCounty}
      years={vintages}
      year={displayVintage}
      onYear={(y) => {
        setPlaying(false)
        onVintageChange(y)
      }}
      yearHelp={yearHelp}
      playing={playing}
      onPlay={() => {
        // Begin from the oldest year so the reader sees the full sweep.
        if (!playing && vintages[0] && vintages[0] !== displayVintage) onVintageChange(vintages[0])
        setPlaying(!playing)
      }}
      numbers={valueMode}
      noChange={hasYearBefore ? null : view === 'zip' ? 'not available for ZIP codes.' : `we have no figures for ${Number(figureYear) - 1}.`}
      noCompare={isCount ? 'not available for counts, such as population.' : null}
      onNumbers={setValueMode}
      view={viz}
      onView={setViz}
      scale={scale}
      onScale={setScale}
    >
      {metricPanelOpen ? null : (
        <button type="button" onClick={() => setMetricPanelOpen(true)} className="hidden min-h-11 text-[15px] font-semibold text-teal-800 hover:underline xl:inline-flex xl:items-center">
          Show the metrics
        </button>
      )}
      {phone ? null : (
        <div className="min-w-0 flex-1 sm:min-w-[16rem]">
          <MapPlaceSearch onPick={onPickSearch} onClear={() => setSearchedPlace(null)} />
        </div>
      )}
    </MapPickers>
  )
  const undrawn = mapList.level === 'county' ? mapList.places.filter((p) => !countyFeatureById[p.id]).length : 0
  const listSource = `Source: U.S. Census Bureau, American Community Survey 5-year estimates ending in ${figureYear}.${currentMetric?.format === 'currency' && valueMode === 'raw' ? ` In ${figureYear} dollars.` : ''}${view === 'nation' ? ' The list includes the District of Columbia and Puerto Rico; the map doesn’t draw Puerto Rico.' : undrawn && !regionsOnly ? ` The map has no outline for ${undrawn} of them.` : ''}`
  const statusBar = <MapStatusBar level={statusLevel} status={statusText} onReset={view !== 'nation' ? goNation : undefined} />
  const mapTitle = censusMapTitle({
    label: metricLabel,
    area: view === 'nation' ? null : view === 'state' || view === 'county' ? stateName : (countyName ?? stateName),
    mode: valueMode,
    year: figureYear,
    places: mapList.places,
    where: view === 'nation' ? 'by state' : view === 'zip' ? 'by ZIP code' : view === 'place' ? 'by city and town' : 'by county',
  })
  const [shade, bubble] = { nation: [stateChoroExtent, stateBubbleExtent], place: [placeChoroExtent, placeBubbleExtent], zip: [zctaChoroExtent, zctaBubbleExtent] }[view] ?? [countyChoroExtent, countyBubbleExtent]
  // What the key and the scale are about: the figures of the areas that are drawn. While a county's outline loads, the map
  // draws the whole state's towns or ZIP codes, so this doesn't wait for the list.
  const drawnFigures =
    view === 'place' || view === 'zip'
      ? Object.values(view === 'zip' ? onlyIn(zctaDisplayByZcta, zctaIdsInCounty) : onlyIn(placeDisplayByGeoid, placeIdsInCounty)).filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
      : mapList.places.filter((p) => (mapList.level === 'state' ? p.id !== PUERTO_RICO : countyFeatureById[p.id])).map((p) => p.value)
  const mapNote = [
    view === 'place' || view === 'zip' ? otherYearNote(view === 'zip' ? 'ZIP code' : 'City and town', figureYear, displayVintage) : null,
    askedMode === valueMode ? null : askedMode === 'yoy' ? 'There are no figures for the year before, so this shows the figure itself and not its change.' : 'This measure is a count, so it shows the figure itself and not a comparison.',
  ].filter(Boolean).join(' ')
  const mapKey =
    viz === 'filled' ? (
      <ChoroplethLegend
        min={shade.min}
        max={shade.max}
        scale={scale}
        format={fmt}
        valueMode={valueMode}
        metricHelp={metricFullHelp}
        semantics={choroSemantics}
        among={view === 'nation' ? 'states' : view === 'zip' ? 'ZIP codes' : view === 'place' ? 'cities and towns' : `${mapList.noun} in ${stateName}`}
        figures={drawnFigures}
        values={phone ? 3 : 5}
      />
    ) : (
      <BubbleLegend min={bubble.min} max={bubble.max} scale={scale} format={fmt} radii={BUBBLE_RADII[view] ?? BUBBLE_RADII.county} figures={drawnFigures} metricHelp={metricFullHelp} />
    )
  const tapStrip = (
    <>
          {/* Touch: the tapped shape's name/value in a compact strip, with an
              explicit button to drill (a second tap on the shape also drills). */}
          {touchUi && tapPreview && view !== 'local' ? (
            <div
              role="status"
              data-testid="census-map-preview"
              className="flex items-center gap-2 rounded-md border border-amber-300 bg-white px-3 py-2 text-[13px] shadow-sm"
            >
              <span className="min-w-0 flex-1 truncate">
                <span className="font-semibold text-slate-900">{tapPreview.info.name}</span>
                <span className="text-slate-400"> · </span>
                <span className="font-semibold tabular-nums text-slate-900">
                  {previewValue != null
                    ? formatMetricValueCompact(metricSlug, previewValue, metrics, valueMode)
                    : '—'}
                </span>
                {tapPreview.info.rank ? (
                  <span className="text-slate-500">
                    {' '}
                    · #{tapPreview.info.rank.rank} of {tapPreview.info.rank.total}
                  </span>
                ) : null}
              </span>
              <button
                type="button"
                data-testid="census-map-preview-drill"
                onClick={() => {
                  const p = tapPreview
                  setTapPreview(null)
                  p.drill()
                }}
                className="shrink-0 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800"
              >
                {tapPreview.info.kind === 'state' ? 'Open state ▸' : 'Show towns ▸'}
              </button>
            </div>
          ) : null}

    </>
  )

  const searchButton = (
    <button
      type="button"
      aria-label="Search an address, city, county or ZIP code"
      aria-expanded={searchOpen}
      onClick={() => setSearchOpen((v) => !v)}
      className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border ${
        searchOpen ? 'border-teal-800 bg-teal-800 text-white' : 'border-slate-500 bg-white text-slate-800'
      }`}
    >
      <MagnifyingGlassIcon className="h-5 w-5" aria-hidden />
    </button>
  )

  if (meeting || places) {
    return (
      <div className="mx-auto w-full min-w-0 space-y-1.5 sm:space-y-2.5">
        <MapTopRow kind={kindSwitch} search={phone ? null : <MapPlaceSearch onPick={onPickTopicSearch} onClear={closeTopicPin} className="sm:max-w-md" />} />
        <div className="grid w-full min-w-0 grid-cols-1 items-start gap-3 xl:grid-cols-[17.5rem_minmax(0,1fr)]">
          <nav aria-label="Topics" className="hidden rounded-xl border border-slate-200 bg-white xl:block">
            <p className="m-0 border-b border-slate-200 px-3 py-3 text-[15px] font-semibold text-slate-900">Topics</p>
            {meetingGroup()}
          </nav>
          <div className="flex min-w-0 flex-col gap-2">
            {/* Below xl the list is hidden, so the topics, their places and their questions open from here (#5300). */}
            <div className="flex items-start gap-2 xl:hidden">
              <SmallScreenTopics current={meeting?.label ?? places?.label}>{meetingGroup()}</SmallScreenTopics>
              {/* On a phone the search opens from here, as on the Census map, so the map stays on the first screen (#5774). */}
              {phone ? searchButton : null}
            </div>
            {/* Hidden, never taken away: an address pinned on the map stays pinned. */}
            {phone ? (
              <div hidden={!searchOpen && topicPin == null}>
                <MapPlaceSearch onPick={onPickTopicSearch} onClear={closeTopicPin} />
              </div>
            ) : null}
            {topicPin ? (
              <Suspense fallback={STREETS_LOADING}>
                <PinnedView spot={topicPin} places={places ?? placesMapFor(meeting!.slug)} onBack={closeTopicPin} />
              </Suspense>
            ) : null}
            {/* Kept as the reader left it, so taking the pin off goes back to the same map. */}
            <div hidden={topicPin != null}>{meeting ? <MeetingTopicView topic={meeting} /> : <PlacesMapView places={places!} />}</div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto w-full min-w-0 space-y-1.5 sm:space-y-2.5">
      <MapTopRow kind={kindSwitch} />
      {bundleMissing && (
        <div role="alert" className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <p className="font-semibold">The figures for this map could not be loaded.</p>
          <p className="mt-1">The local issues maps still work. Try this page again later.</p>
        </div>
      )}
      {phone ? (
        <div className="space-y-1" data-testid="census-phone-header">
          <div className="flex items-center justify-between gap-2">
            {phoneBreadcrumb}
            {searchButton}
          </div>
          {searchOpen ? (
            <MapPlaceSearch
              onPick={(r) => {
                setSearchOpen(false)
                onPickSearch(r)
              }}
              onClear={() => setSearchedPlace(null)}
            />
          ) : null}
          {metricPicker}
        </div>
      ) : null}

      {/* The measures, the map, the places in order: three columns on a wide screen, two from 1024px, one below (#1238). */}
      <div
        className={`grid grid-cols-1 items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,19rem)] ${
          metricPanelOpen ? 'xl:grid-cols-[17.5rem_minmax(0,1fr)_19rem]' : 'xl:grid-cols-[minmax(0,1fr)_19rem]'
        }`}
      >
        {metricPanelOpen ? (
          <div className="hidden xl:block">
            <CensusMetricBrowserPanel
              metrics={selectableMetrics}
              metricSlug={metricSlug}
              metricFullHelp={metricFullHelp}
              onPick={onMetricChange}
              onCollapse={() => setMetricPanelOpen(false)}
            />
          </div>
        ) : null}

        <div className="flex min-w-0 flex-col gap-3 sm:rounded-xl sm:border sm:border-slate-200 sm:bg-white sm:p-4">
          {phone ? null : (
            <>
              <div className="xl:hidden">{metricPicker}</div>
              {pickers}
              {crumbs.length > 1 ? breadcrumb : null}
            </>
          )}
          <div ref={mapCardRef} tabIndex={-1} className="relative scroll-mt-20 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-700 focus-visible:ring-offset-4" data-testid="census-map-card">
            {/* ZIP / places views: opt-in boundary overlays. Both off by default. */}
            {view === 'zip' || view === 'place' ? (
              // A small control row above the map and its title, never over them (#1238, #2252).
              <div className="mb-2 flex flex-wrap items-center gap-1.5">
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-300 bg-white/95 px-2 py-1 min-h-11 text-[14px] font-medium text-slate-700 hover:bg-white">
                  <input
                    type="checkbox"
                    checked={showCountyOutline}
                    onChange={(e) => setShowCountyOutline(e.target.checked)}
                    className="h-3.5 w-3.5 rounded border-slate-300 text-teal-700 focus:ring-teal-700"
                  />
                  County outline
                </label>
                {view === 'place' ? (
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-300 bg-white/95 px-2 py-1 min-h-11 text-[14px] font-medium text-slate-700 hover:bg-white">
                    <input
                      type="checkbox"
                      checked={showZipOutlineInPlace}
                      onChange={(e) => setShowZipOutlineInPlace(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-teal-700 focus:ring-teal-700"
                    />
                    ZIP outlines
                  </label>
                ) : null}
              </div>
            ) : null}
            {view === 'local' && localPin ? (
              <Suspense fallback={STREETS_LOADING}>
                <PinnedStreets
                  key={String(localPin.satellite)}
                  spot={localPin}
                  places={null}
                  satelliteFirst={localPin.satellite}
                  onBack={() => {
                    setLocalPin(null)
                    setSelectedCountyGeoid(null)
                    setPinnedCounty(null)
                    setView(selectedStateFips ? 'state' : 'nation')
                  }}
                />
              </Suspense>
            ) : (
              <ChartFrame
                titleAs="h2"
                titleClassName="!font-sans !text-[17px]"
                title={mapTitle}
                caption={mapNote || undefined}
                legendClassName="!mt-2"
                legend={mapKey}
              >
                <div className={phone ? (view === 'nation' ? 'h-64' : 'h-[max(20rem,calc(100dvh-19rem))]') : ''}>
                <CensusDrilldownStage
                  view={view as DrilldownView}
                  statesTopo={statesTopo as never}
                  countiesTopo={countiesTopo as never}
                  zctaTopo={zctaTopo as never}
                  placesGeoJson={placesGeoJson ?? null}
                  selectedStateFips={selectedStateFips}
                  selectedCountyGeoid={selectedCountyGeoid}
                  selectedZcta={pinnedZcta?.zcta ?? null}
                  selectedPlaceGeoid={pinnedPlace?.geoid ?? null}
                  stateDisplayById={stateDisplayById}
                  countyDisplayByGeoid={countyDisplayByGeoid}
                  countyNameById={countyNameById}
                  zctaDisplayByZcta={zctaDisplayByZcta}
                  placeDisplayByGeoid={placeDisplayByGeoid}
                  placeIdsInCounty={placeIdsInCounty}
                  stateChoroExtent={stateChoroExtent}
                  countyChoroExtent={countyChoroExtent}
                  zctaChoroExtent={zctaChoroExtent}
                  placeChoroExtent={placeChoroExtent}
                  stateBubbleExtent={stateBubbleExtent}
                  countyBubbleExtent={countyBubbleExtent}
                  zctaBubbleExtent={zctaBubbleExtent}
                  placeBubbleExtent={placeBubbleExtent}
                  scale={scale}
                  viz={viz}
                  onPickState={onPickState}
                  onPickCounty={onPickCounty}
                  onPickZcta={onPickZcta}
                  onPickPlace={onPickPlace}
                  onResetToNation={goNation}
                  pinnedLngLat={searchedPlace ? { lng: searchedPlace.lon, lat: searchedPlace.lat } : null}
                  pinnedCountyGeoid={pinnedCounty?.geoid ?? null}
                  pinnedZcta={pinnedZcta?.zcta ?? null}
                  pinnedPlaceGeoid={pinnedPlace?.geoid ?? null}
                  showCountyOutline={showCountyOutline}
                  showZipOutlineInPlace={showZipOutlineInPlace}
                  stateRankById={stateRankById}
                  countyRankByGeoid={countyRankByGeoid}
                  zctaRankByZcta={zctaRankByZcta}
                  placeRankByGeoid={placeRankByGeoid}
                  // On the national map the last state pointed at stays on the card, so the list under it doesn't move while the
                // pointer is on its way there.
                onHoverInfo={(info) => (info || view !== 'nation') && setHoverInfo(info)}
                  onTapPreview={touchUi ? setTapPreview : undefined}
                  tapPreviewId={tapPreview?.info.id ?? null}
                  compact={phone}
                />
                </div>
                <div className="mt-2 space-y-2">
                  {tapStrip}
                  {statusBar}
                </div>
              </ChartFrame>
            )}
          </div>
          {view === 'local' ? statusBar : null}
          {phone ? pickers : null}
        </div>

        {/* right column — unified hover/pin readout (replaces dark floating tooltip) */}
        <div className="min-w-0 space-y-3">
        {showRightAside ? (
          <aside
            className={`flex flex-col gap-3 ${sheetMode ? '' : ''} ${
              // Phones (<md) have no hover affordance and the aside otherwise
              // stacks below a tall map — a tapped county's drill CTAs end up
              // off-screen. When a county is pinned, dock the aside as a bottom
              // sheet (capped at 45vh) so "Drill down to ZIP" is reachable.
              // From md up the aside stays in normal flow: below the map until
              // xl, the sticky sidebar at xl. Desktop windows narrower than
              // 1280px must not get the sheet: it buried the map and flickered
              // under the cursor (#1095). All sheet styles reset at md:.
              // #1238: the sheet is driven by ``sheetMode`` (touch or ≤ 760px)
              // and is collapsed to one line by default; "Details" expands it
              // to at most 45% of the window. No backdrop-blur: it would make
              // the sheet the containing block of the docked info popover.
              sheetMode
                ? `fixed inset-x-0 bottom-[var(--phone-nav-height,0px)] z-40 rounded-t-2xl border-t border-slate-200 bg-white px-3 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-1 shadow-2xl ${
                    sheetOpen ? 'max-h-[45vh] overflow-y-auto' : ''
                  }`
                : ''
            }`}
            data-testid={sheetMode ? 'census-map-sheet' : undefined}
            aria-label={sheetMode ? 'Selected place details' : undefined}
          >
            {view === 'local' && localPin ? (
              <PinnedPlaceCard
                label={localPin.label}
                kind={localPin.kind}
                onBack={() => {
                  setLocalPin(null)
                  setSearchedPlace(null)
                  setSelectedCountyGeoid(null)
                  setPinnedCounty(null)
                  setView(selectedStateFips ? 'state' : 'nation')
                }}
              />
            ) : (
              <>
            {(() => {
              // Card precedence: a pinned place or ZIP code > pinned county > transient hover > idle.
              // A place pin is a deeper drill than the surrounding county, so we
              // surface it on top — but keep the county pin's drill CTAs reachable
              // via the breadcrumb (cliking the county crumb re-frames).
              const isPinned = !!pinnedPlace || !!pinnedZcta || !!pinnedCounty
              // State-tier fallback: once a state is drilled into, keep its
              // KPI in the card so it doesn't vanish whenever the cursor
              // leaves the county layer. Mirrors how the county tier always
              // shows the pinned-county KPI.
              const stateFallback =
                view === 'state' && selectedStateFips
                  ? {
                      kind: 'state' as const,
                      id: selectedStateFips,
                      name: stateName ?? selectedStateFips,
                      value: stateDisplayById[selectedStateFips] ?? null,
                      rank: stateRankById[selectedStateFips] ?? null,
                    }
                  : null
              const showingBase = pinnedPlace
                ? {
                    kind: 'place' as const,
                    id: pinnedPlace.geoid,
                    name: pinnedPlace.name,
                    value: pinnedPlace.value,
                    rank: pinnedPlace.rank,
                  }
                : pinnedZcta
                  ? { kind: 'zip' as const, id: pinnedZcta.zcta, name: `ZIP code ${pinnedZcta.zcta}`, value: pinnedZcta.value, rank: pinnedZcta.rank }
                : pinnedCounty
                  ? {
                      kind: 'county' as const,
                      id: pinnedCounty.geoid,
                      name: countyNameById[pinnedCounty.geoid] ?? pinnedCounty.name,
                      value: pinnedCounty.value,
                      rank: pinnedCounty.rank,
                    }
                  : (hoverInfo ?? (touchUi ? (tapPreview?.info ?? null) : null) ?? stateFallback)
              // Pinned cards capture ``value``/``rank`` at click time, but the
              // active metric can change afterward via the dropdown. The label
              // and sparkline read ``metricSlug`` live, so without re-resolving
              // here the headline number/rank would keep showing the PREVIOUS
              // metric (e.g. a $111K home value under a "Median gross rent"
              // label). Re-look-up both from the live per-metric maps by id. A
              // place that isn't in the map for this year has no figure ("—"):
              // the captured one is another year's (#5538).
              const liveValue = !showingBase
                ? undefined
                : showingBase.kind === 'state'
                  ? stateDisplayById[fips2(showingBase.id)]
                  : showingBase.kind === 'county'
                    ? countyDisplayByGeoid[String(showingBase.id).padStart(5, '0')]
                    : showingBase.kind === 'place'
                      ? placeDisplayByGeoid[String(showingBase.id).padStart(7, '0')]
                      : showingBase.kind === 'zip'
                        ? zctaDisplayByZcta[String(showingBase.id)]
                        : undefined
              const liveRank = !showingBase
                ? undefined
                : showingBase.kind === 'state'
                  ? stateRankById[fips2(showingBase.id)]
                  : showingBase.kind === 'county'
                    ? countyRankByGeoid[String(showingBase.id).padStart(5, '0')]
                    : showingBase.kind === 'place'
                      ? placeRankByGeoid[String(showingBase.id).padStart(7, '0')]
                      : showingBase.kind === 'zip'
                        ? zctaRankByZcta[String(showingBase.id)]
                        : undefined
              const showing = showingBase
                ? {
                    ...showingBase,
                    value: liveValue ?? null,
                    rank: liveRank ?? null,
                  }
                : null
              const idle = !showing
              // Towns and ZIP codes can be from another year than the one picked, and the card says which.
              const cardYear = yearOf(showing?.kind)
              const accent = isPinned
                ? 'border-teal-700'
                : 'border-slate-200'
              // Trend series for the active region — drives the sparkline and
              // the YoY / 5yr deltas. ZIP-tier and unknown regions have no
              // multi-vintage data and fall through to a value-only readout.
              let trendSeries: Record<string, unknown> | undefined
              let trendVintages: string[] = []
              if (showing?.kind === 'state' && stateTrends?.by_state) {
                trendSeries = (stateTrends.by_state[fips2(showing.id)] as Record<string, unknown> | undefined)?.[
                  metricSlug
                ] as Record<string, unknown> | undefined
                trendVintages = vintages
              } else if (showing?.kind === 'county' && countyTrends?.byGeoid) {
                trendSeries = (countyTrends.byGeoid[String(showing.id).padStart(5, '0')] as
                  | Record<string, unknown>
                  | undefined)?.[metricSlug] as Record<string, unknown> | undefined
                trendVintages = countyTrends.vintages ?? []
              } else if (showing?.kind === 'place' && placeTrends?.byGeoid) {
                trendSeries = (placeTrends.byGeoid[String(showing.id).padStart(7, '0')] as
                  | Record<string, unknown>
                  | undefined)?.[metricSlug] as Record<string, unknown> | undefined
                trendVintages = placeTrends.vintages ?? []
              }
              const rawCurrent = trendSeries ? trendCell(trendSeries, cardYear) : null
              const prev1y = trendVintages.length ? prevVintageInList(trendVintages, cardYear) : null
              const yoyPct =
                trendSeries && prev1y ? pctChangeBetween(rawCurrent, trendCell(trendSeries, prev1y)) : null
              const prev5y = trendVintages.length
                ? prevVintageCalendarYearsBack(trendVintages, cardYear, 5)
                : null
              const fiveYrPct =
                trendSeries && prev5y ? pctChangeBetween(rawCurrent, trendCell(trendSeries, prev5y)) : null
              const sparkPoints: { x: number; y: number }[] = trendSeries
                ? trendVintages
                    .map((v) => {
                      const y = trendCell(trendSeries!, v)
                      return { x: Number(v), y: typeof y === 'number' && Number.isFinite(y) ? y : NaN }
                    })
                    .filter(
                      (p): p is { x: number; y: number } =>
                        Number.isFinite(p.x) && Number.isFinite(p.y),
                    )
                : []
              // ── Inflation toggle overrides (Real mode) ─────────────────
              // Only deflate when the metric is dollars AND we're showing
              // the raw value (yoy/vs_natl modes are already percentages,
              // so the toggle is hidden in those modes). When CPI hasn't
              // loaded yet we silently fall back to nominal — better a
              // correct nominal number than a confusing dash.
              const dollarMetric = isDollarMetric(metricSlug)
              const toggleActive = dollarMetric && valueMode === 'raw'
              const cpiByYear = cpi.data?.by_year
              const cpiLatestYear = cpi.data?.latest_year
              // The index must cover the year on screen too: without it the figure stays as published, and calling it "in
              // 2015 dollars" would be wrong.
              const cpiCoversYear = !!cpiByYear && cpiLatestYear != null && cpiByYear[cardYear] != null
              const realMode = toggleActive && inflationMode === 'real' && cpiCoversYear
              // CPI fetch resolved without a usable deflator (e.g. /api/cpi/annual
              // 500'd): real dollars can't be computed, so the card shows nominal.
              // Surface that on the toggle rather than leaving "Real" highlighted.
              const cpiUnavailable =
                toggleActive && !cpi.isLoading && (!!cpi.isError || !cpiCoversYear)
              const displayValue = realMode
                ? deflate(showing?.value ?? null, cardYear, cpiLatestYear, cpiByYear) ??
                  (showing?.value ?? null)
                : (showing?.value ?? null)
              const yoyPctEff =
                realMode && prev1y && trendSeries
                  ? pctChangeBetween(
                      deflate(rawCurrent, cardYear, cpiLatestYear, cpiByYear),
                      deflate(trendCell(trendSeries, prev1y), prev1y, cpiLatestYear, cpiByYear),
                    )
                  : yoyPct
              const fiveYrPctEff =
                realMode && prev5y && trendSeries
                  ? pctChangeBetween(
                      deflate(rawCurrent, cardYear, cpiLatestYear, cpiByYear),
                      deflate(trendCell(trendSeries, prev5y), prev5y, cpiLatestYear, cpiByYear),
                    )
                  : fiveYrPct
              const sparkPointsEff = realMode
                ? sparkPoints.flatMap((p) => {
                    const y = deflate(p.y, p.x, cpiLatestYear, cpiByYear)
                    return y == null ? [] : [{ x: p.x, y }]
                  })
                : sparkPoints
              const hasDeltasEff = yoyPctEff != null || fiveYrPctEff != null
              const peakYear = toggleActive ? peakYearOf(sparkPointsEff, cardYear) : null
              const footnoteBits: string[] = []
              if (toggleActive) {
                footnoteBits.push(
                  realMode ? `Adjusted for inflation, in ${cpiLatestYear} dollars` : 'As published for that year',
                )
                if (peakYear != null) footnoteBits.push(`peaked in ${peakYear}`)
              }
              const inflationFootnote = footnoteBits.join(' · ')

              // ACS place/county NAMEs already include the state (e.g. "Marbury CDP,
              // Alabama"), so only append the state suffix when the name doesn't
              // already end with it — otherwise we render "…, Alabama, Alabama".
              const showingName = typeof showing?.name === 'string' ? showing.name.trim() : ''
              const nameAlreadyHasState =
                !!stateName && showingName.toLowerCase().endsWith(`, ${stateName.trim().toLowerCase()}`)
              const showNameSuffix =
                !!showing &&
                (showing.kind === 'county' || showing.kind === 'zip' || showing.kind === 'place') &&
                !!stateName &&
                !nameAlreadyHasState
              const clearPin = () => {
                if (pinnedPlace) setPinnedPlace(null)
                else if (pinnedZcta) setPinnedZcta(null)
                else setPinnedCounty(null)
              }
              return (
                <>
                {sheetMode ? (
                  // One-line sheet header: name · value · rank · Details. Tap the
                  // toggle, or swipe the handle up/down, to expand or collapse.
                  <div
                    className="sticky top-0 z-10 -mx-3 bg-white px-3 pt-1"
                    onTouchStart={(e) => {
                      const el = e.currentTarget as HTMLDivElement
                      el.dataset.y = String(e.touches[0]?.clientY ?? 0)
                    }}
                    onTouchEnd={(e) => {
                      const y0 = Number((e.currentTarget as HTMLDivElement).dataset.y ?? NaN)
                      const y1 = e.changedTouches[0]?.clientY ?? NaN
                      if (!Number.isFinite(y0) || !Number.isFinite(y1)) return
                      if (y1 - y0 > 30) setSheetOpen(false)
                      else if (y0 - y1 > 30) setSheetOpen(true)
                    }}
                  >
                    <div aria-hidden className="mx-auto mb-1 h-1 w-10 rounded-full bg-slate-300" />
                    <div className="flex items-center gap-2 pb-1 text-[13px]">
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-semibold text-slate-900">{showing?.name ?? ''}</span>
                        <span className="text-slate-400"> · </span>
                        <span className="font-semibold tabular-nums text-slate-900">
                          {displayValue != null
                            ? formatMetricValueCompact(metricSlug, displayValue, metrics, valueMode)
                            : '—'}
                        </span>
                        {showing?.rank ? (
                          <span className="text-slate-500">
                            {' '}
                            · #{showing.rank.rank} of {showing.rank.total}
                          </span>
                        ) : null}
                      </span>
                      <button
                        type="button"
                        data-testid="census-map-sheet-toggle"
                        aria-expanded={sheetOpen}
                        onClick={() => setSheetOpen((v) => !v)}
                        className="shrink-0 rounded-md border border-slate-300 bg-white min-h-11 px-3 text-[14px] font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-500"
                      >
                        {sheetOpen ? 'Hide ▾' : 'Details ▴'}
                      </button>
                      <button
                        type="button"
                        onClick={clearPin}
                        className="-mr-2 inline-flex h-11 w-11 shrink-0 items-center justify-center rounded text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        aria-label="Clear pin"
                      >
                        <XMarkIcon className="h-5 w-5" aria-hidden />
                      </button>
                    </div>
                  </div>
                ) : null}
                {sheetMode && !sheetOpen ? null : (
                <div className={`rounded-xl border bg-white p-4 transition-colors ${accent}`}>
                  {sheetMode && phone ? (
                    <p className="mb-2 border-b border-slate-100 pb-2 text-[14px] leading-snug text-slate-600">
                      {statusText}
                    </p>
                  ) : null}
                  {idle ? (
                    <div className="flex items-start gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="m-0 text-[15px] leading-snug text-slate-800">
                          {view === 'nation'
                            ? 'Pick a state on the map or from the list to see its figure, its rank and how it has changed.'
                            : view === 'place' || view === 'zip'
                              ? `Pick a ${view === 'zip' ? 'ZIP code' : 'city or town'} on the map or from the list to see its figure and its rank.`
                              : `Pick a county in ${stateName ?? 'this state'} on the map or from the list to see its figure and its rank.`}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div data-testid="map-place-card">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0 text-[15px] font-semibold leading-snug text-slate-700">
                          {showing!.name}
                          {showNameSuffix ? <span className="font-normal">, {stateName}</span> : null}
                        </div>
                        <div className="flex shrink-0 items-center gap-1">
                          {showing!.rank ? (
                            <span className="whitespace-nowrap rounded-full bg-teal-50 px-2 py-0.5 text-[13px] font-semibold tabular-nums text-teal-900">
                              #{showing!.rank.rank} of {showing!.rank.total}
                            </span>
                          ) : null}
                          {isPinned && !sheetMode ? (
                            <button
                              type="button"
                              onClick={clearPin}
                              className="-mr-2 -mt-2 inline-flex h-11 w-11 items-center justify-center rounded text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                              aria-label="Clear pin"
                            >
                              <XMarkIcon className="h-5 w-5" aria-hidden />
                            </button>
                          ) : null}
                        </div>
                      </div>
                      <div className="mt-1 flex items-end justify-between gap-3">
                        <div className="text-[36px] font-bold leading-none tabular-nums text-slate-900">
                          {displayValue != null
                            ? formatMetricValueCompact(metricSlug, displayValue, metrics, valueMode)
                            : '—'}
                        </div>
                        {sparkPointsEff.length >= 2 ? <KpiSparkline points={sparkPointsEff} width={104} height={36} /> : null}
                      </div>
                      <div className="mt-2 text-[14px] leading-snug text-slate-700">
                        {measureWords(metricLabel, valueMode)}, {cardYear}
                      </div>
                      {hasDeltasEff ? (
                        <div className="mt-0.5 flex flex-wrap items-center gap-x-1.5 text-[14px] font-semibold tabular-nums text-slate-900">
                          {yoyPctEff != null && prev1y != null ? (
                            <span>
                              {yoyPctEff >= 0 ? '+' : ''}
                              {yoyPctEff.toFixed(1)}% vs {prev1y}
                            </span>
                          ) : null}
                          {yoyPctEff != null && fiveYrPctEff != null ? <span aria-hidden>·</span> : null}
                          {fiveYrPctEff != null ? (
                            <span>
                              {fiveYrPctEff >= 0 ? '+' : ''}
                              {fiveYrPctEff.toFixed(0)}% over 5 years
                            </span>
                          ) : null}
                        </div>
                      ) : null}
                      {inflationFootnote ? <div className="mt-0.5 text-[13px] text-slate-600">{inflationFootnote}</div> : null}
                      {toggleActive ? (
                        <div className="mt-1 flex items-center gap-1">
                          <InflationToggle
                            mode={inflationMode}
                            onChange={setInflationMode}
                            ariaLabel={metricLabel}
                            realUnavailable={cpiUnavailable}
                          />
                          <InfoHelpTrigger
                            topic="Real vs nominal dollars"
                            align="left"
                            mobilePlacement={sheetMode ? 'top' : 'anchored'}
                            help={
                              `Nominal: dollar figures exactly as reported for each year — not adjusted for inflation.\n\n` +
                              (cpiUnavailable
                                ? `Real, which takes inflation out, needs a price index for ${cardYear}, and we don't have it yet.`
                                : `Real: every year's value is restated in ${cpiLatestYear ?? 'the latest'} dollars so amounts are comparable over time. ` +
                                  `We deflate using the BLS Consumer Price Index (CPI-U, U.S. city average, all items).\n\n` +
                                  `Formula: real = nominal × (CPI in ${cpiLatestYear ?? 'latest year'} ÷ CPI in that year). ` +
                                  `Only this card changes. The map and the list keep the published figures.`)
                            }
                          />
                        </div>
                      ) : null}
                    </div>
                  )}
                  {isPinned ? (
                    <div className="mt-3 flex flex-col gap-1.5 border-t border-slate-100 pt-2.5">
                      <PinnedMeetingsButton
                        geoid={
                          pinnedPlace
                            ? normalizeMeetingsGeoid(pinnedPlace.geoid, 7)
                            : pinnedCounty
                              ? normalizeMeetingsGeoid(pinnedCounty.geoid, 5)
                              : null
                        }
                      />
                      <button
                        type="button"
                        onClick={drillPinnedCountyToStreet}
                        disabled={!pinnedCounty?.lngLat}
                        className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        Drill down to street view
                      </button>
                      {view === 'zip' && pinnedZcta ? (
                        <button
                          type="button"
                          onClick={goZip}
                          title="Show every ZIP code in this county."
                          className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800"
                        >
                          Re-frame all county ZIPs
                        </button>
                      ) : view !== 'zip' ? (
                        <button
                          type="button"
                          onClick={goZip}
                          title="Show the ZIP codes in this county."
                          className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800"
                        >
                          Drill down to ZIP
                        </button>
                      ) : null}
                      {view === 'place' && pinnedPlace ? (
                        <button
                          type="button"
                          onClick={goPlace}
                          title="Zoom back out to show every city/town in this county."
                          className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800"
                        >
                          Re-frame all county cities
                        </button>
                      ) : view !== 'place' ? (
                        (() => {
                          const stateHasPlaceData =
                            !!selectedStateFips && (manifest?.place_states ?? []).includes(selectedStateFips)
                          return stateHasPlaceData ? (
                            <button
                              type="button"
                              onClick={goPlace}
                              title="Show Census places (cities, towns, CDPs) within this county."
                              className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white shadow-sm hover:bg-teal-800"
                            >
                              Drill down to cities &amp; towns
                            </button>
                          ) : (
                            <button
                              type="button"
                              disabled
                              title="We don't have city and town outlines for this state yet."
                              className="inline-flex cursor-not-allowed items-center justify-between rounded-md border border-slate-200 bg-slate-50 min-h-11 px-3 text-[14px] font-semibold text-slate-500"
                            >
                              Drill down to cities &amp; towns
                              <span className="ml-2 rounded bg-slate-200 px-1 py-px text-[12px] font-medium text-slate-700">
                                Soon
                              </span>
                            </button>
                          )
                        })()
                      ) : null}
                      <button
                        type="button"
                        disabled
                        title="We don't have school zone outlines yet."
                        className="inline-flex cursor-not-allowed items-center justify-between rounded-md border border-slate-200 bg-slate-50 min-h-11 px-3 text-[14px] font-semibold text-slate-500"
                      >
                        Drill down to school zones
                        <span className="ml-2 rounded bg-slate-200 px-1 py-px text-[12px] font-medium text-slate-700">
                          Soon
                        </span>
                      </button>
                    </div>
                  ) : null}
                </div>
                )}
                </>
              )
            })()}
            {/* Pin stays primary; when the cursor visits another region, the
                comparison chip slides in just below so the user can preview
                without dismissing. Hidden below xl and in the phone sheet, where the aside is a
                docked bottom sheet: a card appearing with the pointer would
                change the sheet's height under the cursor (#1095). */}
            {pinnedCounty && hoverInfo && hoverInfo.id !== pinnedCounty.geoid ? (
              <div className="hidden rounded-md border border-slate-200 border-l-4 xl:block border-l-[#52796F] bg-white px-3 py-3 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1 text-[13px] font-semibold text-slate-600">
                      <MapPinIcon className="h-3 w-3 text-[#52796F]" />
                      Hovering{' '}
                      {hoverInfo.kind === 'state'
                        ? 'state'
                        : hoverInfo.kind === 'zip'
                          ? 'ZIP'
                          : hoverInfo.kind === 'place'
                            ? 'city/town'
                            : 'county'}
                    </div>
                    <div className="mt-1 truncate text-[15px] font-semibold leading-snug text-slate-900">
                      {hoverInfo.name}
                    </div>
                    <div className="mt-1.5 flex items-baseline gap-2">
                      <span className="text-2xl font-bold leading-none tabular-nums text-slate-900">
                        {formatMetricValueCompact(metricSlug, hoverInfo.value, metrics, valueMode)}
                      </span>
                      <span className="text-[13px] leading-tight text-slate-600">{metricLabel}</span>
                    </div>
                    {hoverInfo.rank ? (
                      <span className="mt-2 inline-block rounded-full bg-teal-50 px-2 py-0.5 text-[13px] font-medium tabular-nums text-teal-900">
                        Rank #{hoverInfo.rank.rank} of {hoverInfo.rank.total}
                      </span>
                    ) : null}
                  </div>
                  {hoverInfo.kind === 'county' ? (
                    <button
                      type="button"
                      onClick={() => {
                        setPinnedCounty({
                          geoid: hoverInfo.id,
                          name: hoverInfo.name,
                          value: hoverInfo.value,
                          rank: hoverInfo.rank,
                          lngLat: null,
                        })
                      }}
                      className="shrink-0 rounded-md border border-slate-300 bg-white min-h-11 px-3 text-[14px] font-semibold text-slate-700 hover:bg-slate-50"
                      title="Replace pin with this county"
                    >
                      Pin
                    </button>
                  ) : null}
                </div>
              </div>
            ) : null}
            {searchedPlace && !(sheetMode && !sheetOpen) ? (
              <div className="rounded-lg border border-rose-200 bg-white p-3 shadow-sm">
                <div className="text-[13px] font-semibold text-rose-700">
                  {searchedPlace.kind === 'address' ? 'Pinned address' : 'Pinned place'}
                </div>
                <div className="mt-0.5 text-sm font-semibold text-slate-900">{searchedPlace.label}</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setLocalPin({ ...searchedPlace, satellite: true })
                      || setView('local')
                    }
                    className="rounded-md bg-teal-700 min-h-11 px-3 text-[14px] font-semibold text-white hover:bg-teal-800"
                  >
                    Open satellite view
                  </button>
                  <button
                    type="button"
                    onClick={() => setSearchedPlace(null)}
                    className="rounded-md border border-slate-300 bg-white min-h-11 px-3 text-[14px] font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Clear pin
                  </button>
                </div>
              </div>
            ) : null}
              </>
            )}
          </aside>
        ) : null}
        {view !== 'local' ? (
          <RankedPlaces
            key={`${mapList.level}-${selectedStateFips ?? ''}-${selectedCountyGeoid ?? ''}`}
            title={mapList.title}
            barLabel={`${measureWords(metricLabel, valueMode)}, ${figureYear}`}
            places={mapList.places}
            noun={mapList.noun}
            current={view === 'zip' ? pinnedZcta?.zcta : view === 'place' ? pinnedPlace?.geoid : null}
            format={(v) => exactFigure(v, metricSlug, currentMetric?.format, valueMode) ?? fmt(v)}
            onPick={openFromList}
            canOpen={(id) => (mapList.level === 'state' ? id !== PUERTO_RICO : mapList.level === 'county' ? !!countyFeatureById[id] : true)}
            source={listSource}
          />
        ) : null}
        </div>
      </div>
      {/* Room for the collapsed phone sheet so it never hides the page's last row. */}
      {sheetMode ? <div aria-hidden className="h-16" /> : null}
    </div>
  )
}
