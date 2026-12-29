// @ts-nocheck — Census utility functions and react-router types are loose.
import ChartFrame from '../components/chart/ChartFrame'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchStaticJson, servedDataFileStatus } from '../utils/fetchStaticJson'
import { feature as topoFeature } from 'topojson-client'
import { geoCentroid, geoContains } from 'd3-geo'
import {
  ArrowLeftIcon,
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
import { CameraMapView } from '../components/explorer/CameraLocations'
import MapKindSwitch, { mapKindOf, type MapKind } from '../components/explorer/MapKindSwitch'
import MapPickers, { MapPicker } from '../components/explorer/MapPickers'
import MapStatusBar from '../components/explorer/MapStatusBar'
import RankedPlaces from '../components/explorer/RankedPlaces'
import { censusMapTitle, exactFigure, lowestFirst, measureWords, rankedPlaces, ranksOf } from '../utils/rankedPlaces'
import { MEETING_PARAM, MEETING_TOPICS, meetingTopic } from '../utils/meetingTopics'
import CensusDrilldownStage, {
  featureLngLat,
  type DrilldownView,
  type StageTapPreview,
} from '../components/CensusDrilldownStage'
import { useMediaQuery } from '../hooks/useMediaQuery'
import CensusDrilldownLocalView from '../components/CensusDrilldownLocalView'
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
// Unprojected (lng/lat) counties — for the Leaflet local-view county outline overlay.
const COUNTIES_LL_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'

function fips2(raw) {
  if (raw == null) return ''
  const s = String(raw).replace(/\D/g, '')
  return s.length <= 2 ? s.padStart(2, '0') : s.slice(-2).padStart(2, '0')
}

/** Puerto Rico has figures and a rank, but the national map has no shape for it, so it can't be opened. */
const PUERTO_RICO = '72'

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
  const [view, setView] = useState<DrilldownView | 'local'>(initialDrill.view)
  const [selectedStateFips, setSelectedStateFips] = useState<string | null>(initialDrill.stateFips)
  const [selectedCountyGeoid, setSelectedCountyGeoid] = useState<string | null>(initialDrill.countyGeoid)
  const [localPin, setLocalPin] = useState<{
    lat: number
    lng: number
    label: string
    zoom: number
    basemap: 'streets' | 'satellite'
  } | null>(null)
  const [searchedPlace, setSearchedPlace] = useState<{
    lat: number
    lng: number
    label: string
    zoom: number
  } | null>(null)
  const [pinnedCounty, setPinnedCounty] = useState<{
    geoid: string
    name: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
  const [pinnedZcta, setPinnedZcta] = useState<{
    zcta: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
  const [pinnedPlace, setPinnedPlace] = useState<{
    geoid: string
    name: string
    value: number | null
    rank: { rank: number; total: number } | null
    lngLat: { lng: number; lat: number } | null
  } | null>(null)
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
  const valueMode: CensusValueMode = (['raw', 'yoy', 'vs_natl'].includes(valueModeRaw) ? valueModeRaw : 'raw') as CensusValueMode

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
  const { data: zctaTopo } = useQuery({
    queryKey: ['zcta-topo', selectedStateFips],
    queryFn: async () => {
      if (!selectedStateFips) return null
      const r = await fetch(`/data/zctas/state-${selectedStateFips}.json`)
      if (r.status === 404) return null
      if (!r.ok) throw new Error('zcta topo')
      return r.json()
    },
    // Also loaded for 'local' (Leaflet) view, where the ZCTA tile (raw lng/lat)
    // backs the optional ZIP-outline overlay — and for the 'place' view when
    // the user opts into the ZIP-outline overlay there.
    enabled:
      !!selectedStateFips &&
      (view === 'zip' || view === 'local' || (view === 'place' && showZipOutlineInPlace)),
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
      ((view === 'local' || view === 'place') && !!selectedCountyGeoid),
    staleTime: 1000 * 60 * 60,
    retry: false,
  })

  /**
   * Per-state places GeoJSON (raw lng/lat). Output of
   * scripts/datasources/census/export_census_map_static.py --place-states.
   * Currently only Alabama vintage 2022 is exported; we walk back through
   * known vintages and surface null on 404 so the page renders an empty-state
   * banner instead of failing. Lazy-loaded when the user enters the place tier.
   */
  const { data: placesGeoJson } = useQuery({
    queryKey: ['places-geojson', selectedStateFips, displayVintage, vintages.join(',')],
    queryFn: async (): Promise<GeoJSON.FeatureCollection | null> => {
      if (!selectedStateFips) return null
      const candidates = [displayVintage, ...vintages.slice().reverse().filter((v) => v !== displayVintage)]
      for (const v of candidates) {
        const r = await fetch(`/data/census-map/${v}/place_${selectedStateFips}.geojson`)
        // Treat "not really there" the same as 404: the SPA shell (200 +
        // text/html) stands in for a missing per-vintage file. Don't demand a
        // json content type: prod serves .geojson as octet-stream (#1266).
        const state = servedDataFileStatus(r.status, r.headers.get('content-type'))
        if (state === 'missing') continue
        if (state === 'error') throw new Error(`place geojson: HTTP ${r.status}`)
        try {
          return await r.json()
        } catch {
          continue // not readable as JSON: try the next vintage
        }
      }
      return null
    },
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

  /**
   * Per-ZCTA metric values for the current vintage. The exporter
   * (scripts/datasources/census/export_zcta_metrics.py) currently only
   * publishes a single vintage of files; when the requested vintage is missing
   * we walk back through the manifest's vintage list and use the most recent
   * one that does have a file. Without this fallback every non-exported
   * vintage drops to the neutral fill and the ZIP tier looks unshaded.
   */
  const { data: zctaMetricsPayload } = useQuery({
    queryKey: ['zcta-metrics', selectedStateFips, displayVintage, vintages.join(',')],
    queryFn: async (): Promise<{ values: Record<string, Record<string, number | null>> } | null> => {
      if (!selectedStateFips) return null
      const candidates = [displayVintage, ...vintages.slice().reverse().filter((v) => v !== displayVintage)]
      for (const v of candidates) {
        const r = await fetch(`/data/census-map/${v}/zcta_metrics_${selectedStateFips}.json`)
        const state = servedDataFileStatus(r.status, r.headers.get('content-type'))
        if (state === 'missing') continue
        if (state === 'error') throw new Error(`zcta metrics: HTTP ${r.status}`)
        try {
          return await r.json()
        } catch {
          continue // not readable as JSON: try the next vintage
        }
      }
      return null
    },
    enabled: !!selectedStateFips && view === 'zip',
    retry: false,
  })

  const selectableMetrics = useMemo(
    () => metrics.filter((m) => !CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS.has(m.slug)),
    [metrics],
  )

  const onMetricChange = useCallback(
    (slug: string) => {
      // #5286: picking a census measure leaves the meeting map.
      const next = new URLSearchParams(searchParams)
      if (next.has(MEETING_PARAM) || next.has('cameras')) for (const k of [MEETING_PARAM, 'cameras', 'proposition', 'map_state', 'map_county', 'show']) next.delete(k)
      navigate(`/data-explorer/map/us/${displayVintage}/${slug}?${next.toString()}`)
    },
    [navigate, displayVintage, searchParams],
  )
  const meeting = meetingTopic(searchParams.get(MEETING_PARAM))
  const onPickMeeting = useCallback(
    (topic: string, question: string | null) => {
      const next = new URLSearchParams(searchParams)
      // The drilled state carries over to the next topic; a question belongs to one topic.
      if (next.get(MEETING_PARAM) !== topic) next.delete('proposition')
      next.delete('cameras')
      next.set(MEETING_PARAM, topic)
      if (question) next.set('proposition', question)
      setSearchParams(next)
    },
    [searchParams, setSearchParams],
  )
  const cameras = searchParams.get('cameras') === '1'
  const onPickCameras = useCallback(() => {
    const next = new URLSearchParams(searchParams)
    for (const k of [MEETING_PARAM, 'proposition', 'show']) next.delete(k)
    next.set('cameras', '1')
    setSearchParams(next)
  }, [searchParams, setSearchParams])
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
      cameras={cameras}
      onPickCameras={onPickCameras}
    />
  )
  const onVintageChange = useCallback(
    (year: string) => navigate(`/data-explorer/map/us/${year}/${metricSlug}?${searchParams.toString()}`),
    [navigate, metricSlug, searchParams],
  )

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

  // ── Place display values, extents, ranks (mirrors county pattern) ────────
  // Two data sources, in priority order:
  //   1. ``place_trends_{fips}.json`` — multi-year sidecar built when the
  //      exporter runs with multiple ``--year`` values. Best for YoY mode.
  //   2. ``place_{fips}.geojson`` feature properties — single-vintage values
  //      embedded in the GeoJSON itself. Used as a fallback when the trends
  //      sidecar is absent (Georgia today: only the single 2022 vintage was
  //      exported, so no sidecar exists). Without this fallback every place
  //      in such a state renders neutral.
  const placeDisplayByGeoid = useMemo(() => {
    const out: Record<string, number | null> = {}
    if (!metricSlug) return out
    const nat = nationalBaselineWithFallback(manifest?.national_ref, displayVintage, metricSlug, { stateTrends })
    // (1) Trends sidecar — preferred when present.
    if (placeTrends?.byGeoid) {
      const trendsVintages = (placeTrends.vintages ?? []).slice().sort()
      const prevV = prevVintageInList(trendsVintages, displayVintage)
      const olderToNewer = trendsVintages.slice().reverse()
      for (const [gid, row] of Object.entries(placeTrends.byGeoid)) {
        const series = (row as Record<string, unknown>)[metricSlug]
        let raw = trendCell(series, displayVintage)
        if (raw == null) {
          for (const v of olderToNewer) {
            if (v === displayVintage) continue
            const candidate = trendCell(series, v)
            if (candidate != null) {
              raw = candidate
              break
            }
          }
        }
        let prev: number | null = null
        if (valueMode === 'yoy' && prevV) prev = trendCell(series, prevV)
        const cleaned = typeof raw === 'number' && Number.isFinite(raw) && raw > -1e7 ? raw : null
        const g7 = String(gid).padStart(7, '0')
        out[g7] = displayValueForMode(valueMode, cleaned, prev, nat)
      }
    }
    // (2) GeoJSON feature-property fallback — covers states whose trends
    //     sidecar wasn't built, and metric slugs absent from the sidecar
    //     even when present. Only fills entries the trends pass didn't.
    if (placesGeoJson?.features) {
      for (const f of placesGeoJson.features) {
        const gid = String(f.id ?? (f.properties as { GEOID?: string })?.GEOID ?? '').padStart(7, '0')
        if (!gid || out[gid] != null) continue
        const raw = (f.properties as Record<string, unknown> | null)?.[metricSlug]
        const cleaned = typeof raw === 'number' && Number.isFinite(raw) && raw > -1e7 ? raw : null
        if (cleaned == null) continue
        // YoY can't be derived from a single embedded vintage — skip in that
        // mode rather than pretend; cleaned vs raw mode + vs_natl still work.
        if (valueMode === 'yoy') continue
        out[gid] = displayValueForMode(valueMode, cleaned, null, nat)
      }
    }
    return out
  }, [placeTrends, placesGeoJson, metricSlug, displayVintage, valueMode, manifest?.national_ref, stateTrends])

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

  const placeRankByGeoid = useMemo(() => ranksOf(placeDisplayByGeoid, censusMetricRankDirection(metricSlug)), [placeDisplayByGeoid, metricSlug])

  // ── ZCTA display values, extents, ranks (mirrors county pattern) ──────────
  const zctaDisplayByZcta = useMemo(() => {
    const out: Record<string, number | null> = {}
    const rows = zctaMetricsPayload?.values
    if (!rows || !metricSlug) return out
    for (const [zcta, row] of Object.entries(rows)) {
      const cell = row[metricSlug]
      // Census ACS uses -666666666 / -555555555 / -333333333 / -222222222 for
      // "estimate not available / suppressed". Treat any large-magnitude
      // negative as null so they don't anchor the low end of the choropleth
      // ramp and wash everything else out. -1e7 is comfortably below any real
      // metric value (rent %, gini, etc) but above every sentinel.
      const raw =
        typeof cell === 'number' && Number.isFinite(cell) && cell > -1e7 ? cell : null
      // For now treat valueMode === 'raw' only — yoy/vs_natl need prior-vintage
      // ZCTA data which isn't ingested yet. Falls back to raw cleanly.
      out[zcta] = raw
    }
    return out
  }, [zctaMetricsPayload, metricSlug])

  const zctaRankByZcta = useMemo(() => ranksOf(zctaDisplayByZcta, censusMetricRankDirection(metricSlug)), [zctaDisplayByZcta, metricSlug])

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
      if (localPin) {
        const R = 0.4 // degrees ~25-30mi; bounds the overlay around the pin
        return feats.filter((f) => {
          const c = geoCentroid(f as never)
          return (
            Number.isFinite(c[0]) &&
            Math.abs(c[0] - localPin.lng) <= R &&
            Math.abs(c[1] - localPin.lat) <= R
          )
        })
      }
      return null
    } catch {
      return null
    }
  }, [zctaTopo, localCountyFeature, localPin])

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
  useEffect(() => {
    const level: DrillLevel | null = view === 'place' || view === 'zip' || view === 'county' ? view : null
    setSearchParams(
      (prev) => {
        const next = applyDrillParams(prev, { stateFips: selectedStateFips, countyGeoid: selectedCountyGeoid, level })
        return next.toString() === prev.toString() ? prev : next
      },
      { replace: true },
    )
  }, [view, selectedStateFips, selectedCountyGeoid, setSearchParams])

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
      lng: pinnedCounty.lngLat.lng,
      label: pinnedCounty.name,
      zoom: 13,
      basemap: 'streets',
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
      const zoom = { state: 6, county: 10, place: 13 }[r.granularity]
      setSearchedPlace({
        lat: r.lat,
        lng: r.lon,
        label: r.shortLabel || r.displayName,
        zoom,
      })
      setPinnedPlace(null)
      if (fips) {
        setSelectedStateFips(fips)
        setSelectedCountyGeoid(null)
      }
      // A search drops the user straight into LOCAL view with the streets
      // basemap so road context is legible; user can toggle to Satellite.
      setLocalPin({ lat: r.lat, lng: r.lon, label: r.shortLabel || r.displayName, zoom, basemap: 'streets' })
      setView('local')
    },
    [],
  )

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
  const countyListName = (geoid: string) => (countyFeatureById[geoid]?.properties as { name?: string } | null)?.name ?? null
  const mapList = useMemo(() => {
    const direction = censusMetricRankDirection(metricSlug)
    const order = lowestFirst(direction) ? 'lowest first' : 'highest first'
    const only = (values: Record<string, number | null>, ids: Set<string> | null) => (ids ? Object.fromEntries(Object.entries(values).filter(([id]) => ids.has(id))) : {})
    if (view === 'nation') {
      const places = rankedPlaces(stateDisplayById, (fips) => (fips === PUERTO_RICO ? 'Puerto Rico' : STATE_CODE_TO_NAME[FIPS2_TO_USPS[fips] ?? '']), direction)
      return { level: 'state', places, title: `States, ${order}`, noun: '' }
    }
    if (view === 'place') {
      return { level: 'place', places: rankedPlaces(only(placeDisplayByGeoid, placeIdsInCounty), (id) => placeNameById[id], direction), title: `Cities and towns here, ${order}`, noun: 'cities and towns' }
    }
    if (view === 'zip') {
      return { level: 'zip', places: rankedPlaces(only(zctaDisplayByZcta, zctaIdsInCounty), (id) => id, direction), title: `ZIP codes here, ${order}`, noun: 'ZIP codes' }
    }
    const noun = selectedStateFips === '22' ? 'parishes' : selectedStateFips === '02' ? 'boroughs and census areas' : selectedStateFips === '72' ? 'municipios' : 'counties'
    const places = rankedPlaces(countyDisplayByGeoid, (id) => (countyFeatureById[id]?.properties as { name?: string } | null)?.name, direction)
    return { level: 'county', places, title: `${stateName} ${noun}, ${order}`, noun }
  }, [view, metricSlug, stateDisplayById, countyDisplayByGeoid, countyFeatureById, placeDisplayByGeoid, placeIdsInCounty, placeNameById, zctaDisplayByZcta, zctaIdsInCounty, selectedStateFips, stateName])
  const stateOptions = useMemo(
    () => Object.entries(FIPS2_TO_USPS).flatMap(([value, usps]) => (STATE_CODE_TO_NAME[usps] ? [{ value, label: STATE_CODE_TO_NAME[usps] }] : [])).sort((a, b) => a.label.localeCompare(b.label)),
    [],
  )
  const countyOptions = useMemo(
    () => Object.keys(countyFeatureById).flatMap((value) => {
      const label = (countyFeatureById[value]?.properties as { name?: string } | null)?.name
      return label ? [{ value, label }] : []
    }).sort((a, b) => a.label.localeCompare(b.label)),
    [countyFeatureById],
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
    onPickCounty({ geoid, name: countyListName(geoid) ?? geoid, value: countyDisplayByGeoid[geoid] ?? null, rank: countyRankByGeoid[geoid] ?? null, lngLat: featureLngLat(drawn), feature: drawn })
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
  const statusText =
    view === 'local'
      ? (localPin?.label ?? `${press} any state${again}.`)
      : view === 'zip'
        ? zctaTopo
          ? `${stateName}: ${press.toLowerCase()} a ZIP code to see its figure.`
          : `${stateName}: we don't have ZIP code outlines for this state yet.`
        : view === 'place'
          ? placesGeoJson
            ? `${countyName ?? pinnedCounty?.name ?? stateName}: ${press.toLowerCase()} a city or town to see its figure.`
            : `${stateName}: we don't have city and town outlines for this state yet.`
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
      return deflate(v, displayVintage, cpiLatestYear, cpiByYear) ?? v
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
  const listSource = `Source: U.S. Census Bureau, American Community Survey 5-year estimates ending in ${displayVintage}.${currentMetric?.format === 'currency' && valueMode === 'raw' ? ` In ${displayVintage} dollars.` : ''}${view === 'nation' ? ' The list includes the District of Columbia and Puerto Rico; the map doesn’t draw Puerto Rico.' : ''}`
  const statusBar = <MapStatusBar level={statusLevel} status={statusText} onReset={view !== 'nation' ? goNation : undefined} />
  const mapTitle = censusMapTitle({
    label: metricLabel,
    mode: valueMode,
    year: displayVintage,
    places: mapList.places,
    where: view === 'nation' ? 'by state' : view === 'zip' ? 'by ZIP code' : view === 'place' ? 'by city and town' : 'by county',
  })
  const [shade, bubble] = { nation: [stateChoroExtent, stateBubbleExtent], place: [placeChoroExtent, placeBubbleExtent], zip: [zctaChoroExtent, zctaBubbleExtent] }[view] ?? [countyChoroExtent, countyBubbleExtent]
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
        among={view === 'nation' ? 'states' : view === 'zip' ? 'ZIP codes' : view === 'place' ? 'cities and towns' : `counties in ${stateName}`}
        values={phone ? 3 : 5}
      />
    ) : (
      <BubbleLegend min={bubble.min} max={bubble.max} scale={scale} format={fmt} metricHelp={metricFullHelp} />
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

  if (meeting || cameras) {
    return (
      <div className="mx-auto w-full min-w-0 space-y-1.5 sm:space-y-2.5">
        {kindSwitch}
        <div className="grid w-full min-w-0 grid-cols-1 items-start gap-3 xl:grid-cols-[17.5rem_minmax(0,1fr)]">
          <nav aria-label="Topics" className="hidden rounded-xl border border-slate-200 bg-white xl:block">
            <p className="m-0 border-b border-slate-200 px-3 py-3 text-[15px] font-semibold text-slate-900">Topics</p>
            {meetingGroup()}
          </nav>
          <div className="flex min-w-0 flex-col gap-2">
            {/* Below xl the list is hidden, so the topics, their questions and the cameras open from here (#5300). */}
            <SmallScreenTopics>{meetingGroup()}</SmallScreenTopics>
            {meeting ? <MeetingTopicView topic={meeting} /> : <CameraMapView />}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto w-full min-w-0 space-y-1.5 sm:space-y-2.5">
      {kindSwitch}
      {bundleMissing && (
        <div role="alert" className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <p className="font-semibold">The figures for this map could not be loaded.</p>
          <p className="mt-1">Local government maps still work. Try this page again later.</p>
        </div>
      )}
      {phone ? (
        <div className="space-y-1" data-testid="census-phone-header">
          <div className="flex items-center justify-between gap-2">
            {phoneBreadcrumb}
            <button
              type="button"
              aria-label="Search a city, county or ZIP code"
              aria-expanded={searchOpen}
              onClick={() => setSearchOpen((v) => !v)}
              className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border ${
                searchOpen ? 'border-teal-800 bg-teal-800 text-white' : 'border-slate-500 bg-white text-slate-800'
              }`}
            >
              <MagnifyingGlassIcon className="h-5 w-5" aria-hidden />
            </button>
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
          <div ref={mapCardRef} tabIndex={-1} className="relative scroll-mt-20 focus:outline-none" data-testid="census-map-card">
            {/* ZIP / places views: opt-in boundary overlays. Both off by default. */}
            {view === 'zip' || view === 'place' ? (
              <div
                className={
                  // A small control row above the map, never over it (#1238); on desktop too, where an overlay covered the
                  // map's title (#2252).
                  phone
                    ? 'absolute left-2 top-2 z-10 flex flex-wrap items-center gap-1'
                    : 'mb-2 flex flex-wrap items-center gap-1.5'
                }
              >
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
              <div className="relative h-[560px] w-full">
                <CensusDrilldownLocalView
                  key={`local-${localPin.basemap}`}
                  center={{ lat: localPin.lat, lng: localPin.lng }}
                  zoom={localPin.zoom}
                  label={localPin.label}
                  initialBasemap={localPin.basemap}
                  countyOutline={localCountyFeature}
                  zctaOutlines={localZctaFeatures}
                  topLeftSlot={
                    <button
                      type="button"
                      onClick={() => {
                        setLocalPin(null)
                        setSelectedCountyGeoid(null)
                        setPinnedCounty(null)
                        setView(selectedStateFips ? 'state' : 'nation')
                      }}
                      className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white min-h-11 px-3 text-[14px] font-semibold text-slate-700 shadow-md hover:bg-slate-50"
                    >
                      <ArrowLeftIcon className="h-3.5 w-3.5" aria-hidden />
                      Back to map
                    </button>
                  }
                />
              </div>
            ) : (
              <ChartFrame
                titleAs="h2"
                titleClassName="!font-sans !text-[17px]"
                title={mapTitle}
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
                  pinnedLngLat={searchedPlace ? { lng: searchedPlace.lng, lat: searchedPlace.lat } : null}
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
              // Card precedence: a pinned place > pinned county > transient hover > idle.
              // A place pin is a deeper drill than the surrounding county, so we
              // surface it on top — but keep the county pin's drill CTAs reachable
              // via the breadcrumb (cliking the county crumb re-frames).
              const isPinned = !!pinnedPlace || !!pinnedCounty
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
                : pinnedCounty
                  ? {
                      kind: 'county' as const,
                      id: pinnedCounty.geoid,
                      name: pinnedCounty.name,
                      value: pinnedCounty.value,
                      rank: pinnedCounty.rank,
                    }
                  : (hoverInfo ?? (touchUi ? (tapPreview?.info ?? null) : null) ?? stateFallback)
              // Pinned cards capture ``value``/``rank`` at click time, but the
              // active metric can change afterward via the dropdown. The label
              // and sparkline read ``metricSlug`` live, so without re-resolving
              // here the headline number/rank would keep showing the PREVIOUS
              // metric (e.g. a $111K home value under a "Median gross rent"
              // label). Re-look-up both from the live per-metric maps by id;
              // fall back to the captured value only when the region is absent
              // from the current map (``undefined`` key) — not on a genuine
              // ``null`` no-data, which should render as "—".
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
                    value: liveValue !== undefined ? liveValue : showingBase.value,
                    rank: liveRank !== undefined ? liveRank : showingBase.rank,
                  }
                : null
              const idle = !showing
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
              const rawCurrent = trendSeries ? trendCell(trendSeries, displayVintage) : null
              const prev1y = trendVintages.length ? prevVintageInList(trendVintages, displayVintage) : null
              const yoyPct =
                trendSeries && prev1y ? pctChangeBetween(rawCurrent, trendCell(trendSeries, prev1y)) : null
              const prev5y = trendVintages.length
                ? prevVintageCalendarYearsBack(trendVintages, displayVintage, 5)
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
              const cpiCoversYear = !!cpiByYear && cpiLatestYear != null && cpiByYear[displayVintage] != null
              const realMode = toggleActive && inflationMode === 'real' && cpiCoversYear
              // CPI fetch resolved without a usable deflator (e.g. /api/cpi/annual
              // 500'd): real dollars can't be computed, so the card shows nominal.
              // Surface that on the toggle rather than leaving "Real" highlighted.
              const cpiUnavailable =
                toggleActive && !cpi.isLoading && (!!cpi.isError || !cpiCoversYear)
              const displayValue = realMode
                ? deflate(showing?.value ?? null, displayVintage, cpiLatestYear, cpiByYear) ??
                  (showing?.value ?? null)
                : (showing?.value ?? null)
              const yoyPctEff =
                realMode && prev1y && trendSeries
                  ? pctChangeBetween(
                      deflate(rawCurrent, displayVintage, cpiLatestYear, cpiByYear),
                      deflate(trendCell(trendSeries, prev1y), prev1y, cpiLatestYear, cpiByYear),
                    )
                  : yoyPct
              const fiveYrPctEff =
                realMode && prev5y && trendSeries
                  ? pctChangeBetween(
                      deflate(rawCurrent, displayVintage, cpiLatestYear, cpiByYear),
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
              const peakYear = toggleActive ? peakYearOf(sparkPointsEff, displayVintage) : null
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
                        className="-mr-1 shrink-0 rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-500"
                        aria-label="Clear pin"
                      >
                        <XMarkIcon className="h-4 w-4" />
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
                        {metricLabel}, {displayVintage}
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
                                ? `Real, which takes inflation out, needs a price index for ${displayVintage}, and we don't have it yet.`
                                : `Real: every year's value is restated in ${cpiLatestYear ?? 'the latest'} dollars so amounts are comparable over time. ` +
                                  `We deflate using the BLS Consumer Price Index (CPI-U, U.S. city average, all items).\n\n` +
                                  `Formula: real = nominal × (CPI in ${cpiLatestYear ?? 'latest year'} ÷ CPI in that year). ` +
                                  `Only this card deflates; the map shading and rankings stay nominal.`)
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
                  Pinned place
                </div>
                <div className="mt-0.5 text-sm font-semibold text-slate-900">{searchedPlace.label}</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setLocalPin({ lat: searchedPlace.lat, lng: searchedPlace.lng, label: searchedPlace.label, zoom: searchedPlace.zoom, basemap: 'satellite' })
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
            barLabel={`${measureWords(metricLabel, valueMode)}, ${displayVintage}`}
            places={mapList.places}
            noun={mapList.noun}
            current={view === 'zip' ? pinnedZcta?.zcta : view === 'place' ? pinnedPlace?.geoid : null}
            format={(v) => exactFigure(v, metricSlug, currentMetric?.format, valueMode) ?? fmt(v)}
            onPick={openFromList}
            canOpen={(id) => !(mapList.level === 'state' && id === PUERTO_RICO)}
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
