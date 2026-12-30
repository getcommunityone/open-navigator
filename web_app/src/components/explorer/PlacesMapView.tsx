import { Suspense, lazy, useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useMapDrill } from '../../hooks/useMapDrill'
import { COUNTIES_ALBERS_TOPO, albersPoint, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { COUNTRY_FRAME } from '../../utils/heroZoom'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { LOCATIONS_COUNTY_FILL } from '../home/locationsLayer'
import { fitFrame } from '../home/shapeMeasure'
import { featPath, stateMapTopologyQuery } from '../home/StoryStatesMap'
import InlineSkeleton from '../loading/InlineSkeleton'
import LoadError from '../loading/LoadError'
import { PointCredit, PointMarks, PointStreet } from '../stance/PointLayer'
import SiteCreditLine from '../stance/SiteCreditLine'
import SiteMarks, { StateSiteBubbles } from '../stance/SiteMarks'
import { areaKey } from '../stance/areaKey'
import { SHELTER_PRIVACY_NOTE } from '../stance/mapLayer'
import { POINT_LAYERS, pointMarks, pointStateBubbles, pointStateKey, streetFocus, usePointGroups, type StreetFocus } from '../stance/pointLayers'
import { STREET_OUTLINES_CREDIT } from '../stance/siteDetails'
import { JOB_STATE_BUBBLE_KEY, SHELTER_STATE_BUBBLE_KEY, STATE_BUBBLE_FILL, STATE_BUBBLE_KEY, featCentre, layerClusterKey, siteCredit, siteLayerKey, spreadBubbles, type MapSite } from '../stance/siteMarkers'
import { OUTLINE_KEY_LABEL, OUTLINE_STROKE } from '../stance/siteStreet'
import { useChartWidth } from '../stance/useChartWidth'
import ExplorerMapLayout, { RegionDetails } from './ExplorerMapLayout'
import RankedPlaces from './RankedPlaces'
import { placesTitle, type PlacesMap } from './placesMaps'
import { isSiteLayer, pointLayerFor, usePlacesData, type PlacesData } from './usePlacesData'

// Leaflet loads only when a reader opens the streets (#2563).
const SiteStreetMap = lazy(() => import('../stance/SiteStreetMap'))

const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const countiesQuery = { queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: Infinity }
const ASPECT = COUNTRY_FRAME[2] / COUNTRY_FRAME[3]
/** A numbered circle stays readable on a phone: the map's 12-unit step grows as the map is drawn narrower. */
export const bubbleUnit = (drawnWidth: number): number => Math.min(20, Math.max(12, (12 * 620) / Math.max(1, drawnWidth)))

const nameOf = (code: string) => STATE_CODE_TO_NAME[code] ?? code
const plural = (m: PlacesMap, n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? m.one : m.many}`

interface FrameProps {
  title: string
  support: string | null
  caption: string
  bar: ReactNode
}

/** The country: one numbered circle a state, on plain shapes. The number is the count, so no shape is shaded (#5631). */
function NationPins({ m, data, feats, hover, onHover, onOpen, title, support, caption, bar }: FrameProps & { m: PlacesMap; data: PlacesData; feats: readonly Feat[]; hover: string | null; onHover: (code: string) => void; onOpen: (code: string) => void }) {
  const { ref, width } = useChartWidth<HTMLDivElement>(700)
  const unit = bubbleUnit(width)
  const byCode = useMemo(() => new Map(feats.map((f) => [STATE_FIPS_TO_CODE[f.id] ?? '', f])), [feats])
  const bubbles = useMemo(() => {
    const centreOf = (c: string) => {
      const f = byCode.get(c)
      return f ? featCentre(f) : null
    }
    return spreadBubbles(pointStateBubbles(data.states, centreOf, unit), 1)
  }, [data.states, byCode, unit])
  const layer = pointLayerFor(m.layer)
  const countKey = layer ? { ...POINT_LAYERS[layer].nationalKey, color: STATE_BUBBLE_FILL } : m.layer === 'jobs' ? JOB_STATE_BUBBLE_KEY : m.layer === 'shelters' ? SHELTER_STATE_BUBBLE_KEY : STATE_BUBBLE_KEY
  const undrawn = data.total(null) - bubbles.reduce((a, b) => a + b.n, 0)
  return (
    <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} titleSupport={support} caption={caption} legend={[countKey, areaKey(null)]}>
      <div ref={ref}>
        <svg viewBox={COUNTRY_FRAME.join(' ')} className="block h-auto w-full" role="group" aria-label={title} data-places-map="nation">
          <g strokeLinejoin="round">
            {[...byCode].map(([code, f]) => (
              <path key={f.id} d={featPath(f)} data-state={code} fill={HOUSE_THEME.neutral} stroke="#57534e" strokeOpacity={0.55} strokeWidth={0.8} vectorEffect="non-scaling-stroke" style={{ cursor: 'pointer' }} onMouseEnter={() => onHover(code)} onClick={() => onOpen(code)} />
            ))}
            {hover && byCode.get(hover) ? <path d={featPath(byCode.get(hover)!)} fill="none" stroke="#1c1917" strokeWidth={2} vectorEffect="non-scaling-stroke" pointerEvents="none" /> : null}
          </g>
          <StateSiteBubbles bubbles={bubbles} unit={unit} nameOf={nameOf} onEnter={onHover} onPick={onOpen} />
        </svg>
      </div>
      {undrawn > 0 ? (
        <p className="mt-1 text-[13px] text-slate-600" data-places-undrawn="">
          {plural(m, undrawn)} in the total {undrawn === 1 ? 'is' : 'are'} not on this map: in a U.S. territory, or listed without a state.
        </p>
      ) : null}
      <div className="mt-2">{bar}</div>
    </ChartFrame>
  )
}

/** One state: its places as pins on plain counties, numbered where they are close together; a press opens the streets there. */
function StatePins({ m, data, code, outline, counties, title, support, caption, bar }: FrameProps & { m: PlacesMap; data: PlacesData; code: string; outline: Feat; counties: readonly Feat[] }) {
  const { ref, width } = useChartWidth<HTMLDivElement>(700)
  const [siteStreet, setSiteStreet] = useState<{ fit: MapSite[]; centre: string | null } | null>(null)
  const [pointStreet, setPointStreet] = useState<StreetFocus | null>(null)
  const [outlines, setOutlines] = useState(0)
  const name = nameOf(code)
  const frame = useMemo(() => fitFrame(outline.bbox, ASPECT, 0.06, 40), [outline])
  // Map units to a screen pixel, so a pin is the same size in Rhode Island and in Texas.
  const px = frame[2] / Math.max(240, width)
  const layer = pointLayerFor(m.layer)
  const groups = usePointGroups(layer, layer ? code : null, px)
  const points = useMemo(() => (layer && groups.data ? pointMarks(layer, groups.data.groups, albersPoint, px * 7) : []), [layer, groups.data, px])
  const sites = useMemo(() => data.sites.filter((s) => s.stateCode === code), [data.sites, code])
  const marks = useMemo(
    () =>
      sites.flatMap((site) => {
        const pt = albersPoint(site.longitude, site.latitude)
        return pt ? [{ site, x: pt[0], y: pt[1] }] : []
      }),
    [sites],
  )
  const pinKey: LegendItem[] = layer ? pointStateKey(layer, points) : siteLayerKey(marks, px * 7 * 3, layerClusterKey({ jobLayer: m.layer === 'jobs', shelterLayer: m.layer === 'shelters' }))
  const legend: LegendItem[] = [...pinKey, areaKey(code), ...(siteStreet && outlines > 0 ? [{ key: 'site-outline', label: OUTLINE_KEY_LABEL, color: OUTLINE_STROKE, shape: 'box' as const }] : [])]
  const streetOpen = Boolean(siteStreet || pointStreet)
  const waiting = layer != null && groups.isPending
  return (
    <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} titleSupport={support} caption={caption} legend={legend}>
      {/* The streets need more height than a phone's map gives them. */}
      <div ref={ref} className="relative" style={streetOpen ? { minHeight: 420 } : undefined}>
        <svg viewBox={frame.join(' ')} className="block h-auto w-full" role="group" aria-label={title} data-places-map="state">
          <g strokeLinejoin="round">
            {counties.map((f) => (
              <path key={f.id} d={featPath(f)} fill={LOCATIONS_COUNTY_FILL} stroke="#ffffff" strokeWidth={1.25} vectorEffect="non-scaling-stroke" />
            ))}
            <path d={featPath(outline)} fill="none" stroke="#44403c" strokeWidth={1.6} vectorEffect="non-scaling-stroke" pointerEvents="none" />
          </g>
          {layer ? (
            <PointMarks layer={layer} marks={points} unit={px * 7} onPick={(p) => setPointStreet(streetFocus(p, groups.zoom))} />
          ) : (
            <SiteMarks
              marks={marks}
              unit={px * 7}
              near={3}
              onPick={(picked) => picked.length > 0 && setSiteStreet({ fit: picked, centre: picked.length === 1 ? picked[0]!.id : null })}
              onCluster={(members) => setSiteStreet({ fit: members, centre: null })}
            />
          )}
        </svg>
        {waiting ? (
          <p role="status" className="absolute left-1/2 top-2 -translate-x-1/2 rounded bg-white px-3 py-1 text-sm text-slate-800 shadow">
            Loading the pins…
          </p>
        ) : null}
        {layer && groups.isError ? (
          <div className="absolute inset-x-4 top-2 rounded bg-white p-2 shadow">
            <LoadError what="the pins" onRetry={() => void groups.refetch()} />
          </div>
        ) : null}
        {layer && pointStreet ? <PointStreet layer={layer} stateCode={code} scopeLabel={name} focus={pointStreet} onBack={() => setPointStreet(null)} /> : null}
        {siteStreet ? (
          <div className="absolute inset-0 z-10 bg-white" data-street-drill="">
            <Suspense
              fallback={
                <p role="status" className="p-4 text-sm">
                  Loading the street map…
                </p>
              }
            >
              {/* One place opens at its own pin, with its details there. */}
              <SiteStreetMap sites={sites} fitSites={siteStreet.fit} centreSiteId={siteStreet.centre} focusSiteId={siteStreet.centre} scopeLabel={name} height="100%" onOutlineCount={setOutlines} />
            </Suspense>
            <button
              type="button"
              className="absolute right-2 top-2 z-[1000] min-h-11 rounded bg-white px-3 text-sm font-semibold text-teal-800 shadow"
              data-street-back=""
              onClick={() => {
                setSiteStreet(null)
                setOutlines(0)
              }}
            >
              ← Back to {name}
            </button>
          </div>
        ) : null}
      </div>
      {siteStreet && outlines > 0 ? <p className="mt-1 text-[11px] text-slate-600">{STREET_OUTLINES_CREDIT}</p> : null}
      <div className="mt-2">{bar}</div>
    </ChartFrame>
  )
}

/** A credit longer than this many letters is folded under a line of its own. */
const LONG_CREDIT = 240

/** Who the places come from, beside the map: each source and its licence. */
function PlacesCredit({ m, sites }: { m: PlacesMap; sites: readonly MapSite[] }) {
  const layer = pointLayerFor(m.layer)
  const listed = layer || m.layer === 'jobs' ? null : siteCredit(sites)
  return (
    <div className="text-[11px] leading-snug text-slate-600 [&_a]:underline">
      {m.layer === 'shelters' ? <p className="mb-1">{SHELTER_PRIVACY_NOTE}</p> : null}
      {layer ? (
        <PointCredit layer={layer} />
      ) : m.layer === 'jobs' ? (
        <SiteCreditLine sites={sites} />
      ) : listed && listed.length > LONG_CREDIT ? (
        // Shelters come from dozens of cities' open data: all named, one press away.
        <details>
          <summary className="min-h-11 cursor-pointer py-3 text-[13px] font-semibold text-teal-800">Where these come from</summary>
          {listed}
        </details>
      ) : (
        <p>{listed}</p>
      )}
    </div>
  )
}

/** The places we hold a location for, as pins on Maps (#5631): data centers, cameras, shelters and the rest, never shades. */
export default function PlacesMapView({ places: m }: { places: PlacesMap }) {
  const drill = useMapDrill()
  const mapState = drill.state
  const [hover, setHover] = useState<string | null>(null)
  const data = usePlacesData(m)
  const statesTopo = useQuery(stateMapTopologyQuery)
  const countiesTopo = useQuery({ ...countiesQuery, enabled: Boolean(mapState) })
  const stateFeats = useMemo(() => (statesTopo.data ? toFeats(statesTopo.data, 'states').filter((f) => STATE_FIPS_TO_CODE[f.id] && f.id !== '72') : []), [statesTopo.data])
  const drawable = useMemo(() => new Set(stateFeats.map((f) => STATE_FIPS_TO_CODE[f.id])), [stateFeats])
  const fips = mapState ? CODE_TO_FIPS[mapState] : null
  const outline = fips ? stateFeats.find((f) => f.id === fips) ?? null : null
  const counties = useMemo(() => (countiesTopo.data && fips ? toFeats(countiesTopo.data, 'counties').filter((f) => f.id.startsWith(fips)) : []), [countiesTopo.data, fips])

  const place = mapState ? nameOf(mapState) : 'the United States'
  const total = data.total(mapState)
  const open = (code: string | null) => {
    setHover(null)
    drill.open(code)
  }
  const title = placesTitle(m, total, place)
  const support = data.basis(mapState)
  const caption = mapState ? 'A number is that many close together. Press a number or a pin to see it on the streets.' : 'Each number is the total for its state. Press one to see the pins.'
  const failed = data.isError || statesTopo.isError || countiesTopo.isError
  const loading = data.isPending || statesTopo.isPending || (mapState != null && countiesTopo.isPending)
  const map = (bar: ReactNode) =>
    failed ? (
      <LoadError what="the map" onRetry={() => { data.retry(); void statesTopo.refetch(); if (mapState) void countiesTopo.refetch() }} />
    ) : loading ? (
      <p className="p-4 text-sm" style={{ aspectRatio: String(ASPECT) }}>
        <InlineSkeleton width="30ch" />
      </p>
    ) : !data.available ? (
      <p className="p-4 text-[15px] text-slate-800" role="status">
        {m.label}: not available yet.
      </p>
    ) : mapState && !outline ? (
      <p className="p-4 text-[15px] text-slate-800" role="status">
        {title}. This map has no outline of {place} to draw them on.
      </p>
    ) : mapState && outline ? (
      <StatePins key={`${m.layer}:${mapState}`} m={m} data={data} code={mapState} outline={outline} counties={counties} title={title} support={support} caption={caption} bar={bar} />
    ) : (
      <NationPins m={m} data={data} feats={stateFeats} hover={hover} onHover={setHover} onOpen={open} title={title} support={support} caption={caption} bar={bar} />
    )
  const ranked = [...data.states].filter((s) => s.n > 0).sort((a, b) => b.n - a.n || a.code.localeCompare(b.code)).map((s) => ({ id: s.code, name: nameOf(s.code), value: s.n }))
  const hovered = hover && !mapState ? data.total(hover) : null
  const detail = data.detail(mapState)
  return (
    <ExplorerMapLayout
      map={map}
      state={mapState}
      onState={open}
      status={loading || failed ? place : mapState ? `${place}: ${plural(m, total)}.` : 'Pick any state to see its pins.'}
      aside={
        <>
          <RegionDetails
            name={hovered != null ? nameOf(hover!) : null}
            level={mapState ? 'state' : 'nation'}
            hint={mapState ? place : 'Point at a state to see its number. Pick it to see the pins.'}
            showing={m.label.charAt(0).toLowerCase() + m.label.slice(1)}
          >
            {hovered != null ? (
              <p className="mt-1 text-sm text-slate-800" aria-live="polite">
                {hovered > 0 ? plural(m, hovered) : `No ${m.many} mapped`}
              </p>
            ) : detail && !loading ? (
              <p className="mt-1 text-sm text-slate-800">{detail}</p>
            ) : null}
          </RegionDetails>
          {ranked.length ? (
            <RankedPlaces
              title={`${m.label} by state`}
              barLabel="A longer bar is more places on the map"
              places={ranked}
              format={(v) => v.toLocaleString('en-US')}
              onPick={open}
              canOpen={(code) => drawable.has(code)}
              current={mapState}
              noun={ranked.every((r) => drawable.has(r.id)) ? 'states' : 'states and territories'}
            />
          ) : null}
          {!loading && !failed ? <PlacesCredit m={m} sites={isSiteLayer(m.layer) ? (mapState ? data.sites.filter((s) => s.stateCode === mapState) : data.sites) : []} /> : null}
        </>
      }
    />
  )
}
