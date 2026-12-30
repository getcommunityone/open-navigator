import { useMemo, useRef, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchPlacesByCounty, hasCounties } from '../../api/placesMap'
import { useMapDrill } from '../../hooks/useMapDrill'
import { COUNTIES_ALBERS_TOPO, albersPoint, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { prefersLessMotion } from '../../utils/heroZoom'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { stateMapTopologyQuery } from '../home/StoryStatesMap'
import InlineSkeleton from '../loading/InlineSkeleton'
import LoadError from '../loading/LoadError'
import { PointCredit } from '../stance/PointLayer'
import SiteCreditLine from '../stance/SiteCreditLine'
import { SHELTER_PRIVACY_NOTE } from '../stance/mapLayer'
import { siteCredit, type MapSite } from '../stance/siteMarkers'
import ExplorerMapLayout, { RegionDetails } from './ExplorerMapLayout'
import PlacesPinsMap from './PlacesPinsMap'
import RankedPlaces from './RankedPlaces'
import SiteList from './SiteList'
import { placesTitle, type PlacesMap } from './placesMaps'
import { ASPECT, marksIn, stateFrame, stepToCounty, stepToSite, type Step } from './placesZoom'
import { isSiteLayer, pointLayerFor, usePlacesData } from './usePlacesData'

const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const countiesQuery = { queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: Infinity }

const nameOf = (code: string) => STATE_CODE_TO_NAME[code] ?? code
const plural = (m: PlacesMap, n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? m.one : m.many}`
const byName = (a: { site: MapSite }, b: { site: MapSite }) => a.site.name.localeCompare(b.site.name, 'en', { numeric: true })
/** The atlas names a county "Jefferson"; Louisiana's parishes and Virginia's cities have no "County" to add. */
const NO_COUNTY_WORD: readonly string[] = ['LA', 'AK', 'VA', 'CT', 'DC']
const countyName = (f: Feat, state: string) => (NO_COUNTY_WORD.includes(state) || / (County|City)$/.test(f.name) ? f.name : `${f.name} County`)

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

/** One state's places by county, beside the map: the same rows the state's pins are counted from (#5638). */
function CountyList({ m, state, counties, current, onPick }: { m: PlacesMap; state: string; counties: readonly Feat[]; current: string | null; onPick: (geoid: string) => void }) {
  const layer = hasCounties(m.layer) ? m.layer : null
  const q = useQuery({ queryKey: ['places-map', 'counties', layer, state], queryFn: () => fetchPlacesByCounty(layer!, state), enabled: layer != null, staleTime: 10 * 60_000, retry: 1 })
  const drawable = useMemo(() => new Set(counties.map((f) => f.id)), [counties])
  if (!layer) return null
  if (q.isError) return <LoadError what="the counties" onRetry={() => void q.refetch()} />
  if (!q.data?.available || q.data.counties.length === 0) return null
  const { counties: rows, no_county: none } = q.data
  return (
    <div>
      <RankedPlaces
        key={state}
        title={`${m.label} in ${nameOf(state)}, by county`}
        barLabel="A longer bar is more places on the map"
        places={rows.map((c) => ({ id: c.county_geoid, name: c.county, value: c.places }))}
        format={(v) => v.toLocaleString('en-US')}
        onPick={onPick}
        canOpen={(id) => drawable.has(id)}
        current={current}
        noun="counties"
      />
      {none > 0 ? <p className="mt-1 px-1 text-[13px] text-slate-600">{plural(m, none)} more, with no county on record.</p> : null}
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
  // Asked for as soon as a reader points at a state, so its counties are there when the camera arrives.
  const countiesTopo = useQuery({ ...countiesQuery, enabled: Boolean(mapState || hover) })
  const stateFeats = useMemo(() => (statesTopo.data ? toFeats(statesTopo.data, 'states').filter((f) => STATE_FIPS_TO_CODE[f.id] && f.id !== '72') : []), [statesTopo.data])
  const drawable = useMemo(() => new Set(stateFeats.map((f) => STATE_FIPS_TO_CODE[f.id])), [stateFeats])
  const fips = mapState ? CODE_TO_FIPS[mapState] : null
  const outline = fips ? stateFeats.find((f) => f.id === fips) ?? null : null
  const counties = useMemo(() => (countiesTopo.data && fips ? toFeats(countiesTopo.data, 'counties').filter((f) => f.id.startsWith(fips)) : []), [countiesTopo.data, fips])

  // The steps taken into the open state. Another state or another kind of place starts again from the whole state.
  const at = `${m.layer}:${mapState}`
  const [stack, setStack] = useState<{ at: string; taken: Step[] }>({ at, taken: [] })
  const taken = useMemo(() => (stack.at === at ? stack.taken : []), [stack, at])
  const whole = useMemo<Step | null>(() => (outline ? { frame: stateFrame(outline), county: null } : null), [outline])
  const steps = useMemo(() => (whole ? [whole, ...taken] : []), [whole, taken])
  const set = (next: Step[]) => setStack({ at, taken: next })
  /** The closest view of the counties, under any streets: what the list beside the map is about. */
  const drawn = taken.filter((s) => !s.street)
  const view = drawn[drawn.length - 1] ?? whole
  const step = (next: Step) => set([...drawn, next])

  const marks = useMemo(
    () =>
      mapState
        ? data.sites.flatMap((site) => {
            const pt = site.stateCode === mapState ? albersPoint(site.longitude, site.latitude) : null
            return pt ? [{ site, x: pt[0], y: pt[1] }] : []
          })
        : [],
    [data.sites, mapState],
  )
  const listed = useMemo(() => (view && drawn.length > 0 ? marksIn(marks, view) : [...marks]).sort(byName), [marks, view, drawn.length])

  // On a phone the lists are under the map: a press there brings the map back into view.
  const mapBox = useRef<HTMLDivElement>(null)
  const fromList = (next: Step[]) => {
    set(next)
    mapBox.current?.scrollIntoView({ block: 'nearest', behavior: prefersLessMotion() ? 'auto' : 'smooth' })
  }

  const place = mapState ? nameOf(mapState) : 'the United States'
  const area = view?.county && mapState ? countyName(view.county, mapState) : null
  const total = data.total(mapState)
  const open = (code: string | null) => {
    setHover(null)
    if (code === mapState) set([])
    drill.open(code)
  }
  const title = placesTitle(m, total, place)
  const support = data.basis(mapState)
  const caption = mapState ? 'A number is that many close together. Press it to come closer, down to the streets and their buildings.' : 'Each number is the total for its state. Press one to see the pins.'
  const failed = data.isError || statesTopo.isError
  const loading = data.isPending || statesTopo.isPending
  const siteLayer = isSiteLayer(m.layer)
  const status = loading || failed ? place : !mapState ? 'Pick any state to see its pins.' : drawn.length === 0 ? `${place}: ${plural(m, total)}.` : siteLayer ? `${area ?? `Part of ${place}`}: ${plural(m, listed.length)}.` : `${area ?? `Part of ${place}`}.`
  const map = (bar: ReactNode) => (
    <div ref={mapBox} className="scroll-mt-20">
      {failed ? (
        <LoadError what="the map" onRetry={() => { data.retry(); void statesTopo.refetch() }} />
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
      ) : (
        <PlacesPinsMap
          m={m}
          data={data}
          states={stateFeats}
          code={mapState}
          outline={outline}
          counties={counties}
          steps={steps}
          marks={marks}
          hover={hover}
          onHover={setHover}
          onOpen={open}
          onStep={step}
          onBack={() => set(taken.slice(0, -1))}
          onWhole={() => set([])}
          title={title}
          support={support}
          caption={caption}
          bar={bar}
        />
      )}
    </div>
  )
  const ranked = [...data.states].filter((s) => s.n > 0).sort((a, b) => b.n - a.n || a.code.localeCompare(b.code)).map((s) => ({ id: s.code, name: nameOf(s.code), value: s.n }))
  const hovered = hover && !mapState ? data.total(hover) : null
  const detail = data.detail(mapState)
  const street = taken[taken.length - 1]?.street
  return (
    <ExplorerMapLayout
      map={map}
      state={mapState}
      onState={open}
      status={status}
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
          {/* What is listed is what the map shows: the states, or the open state's own places (#5638). */}
          {!mapState && ranked.length ? (
            <RankedPlaces
              title={`${m.label} by state`}
              barLabel="A longer bar is more places on the map"
              places={ranked}
              format={(v) => v.toLocaleString('en-US')}
              onPick={open}
              canOpen={(code) => drawable.has(code)}
              noun={ranked.every((r) => drawable.has(r.id)) ? 'states' : 'states and territories'}
            />
          ) : null}
          {mapState && siteLayer && outline && !loading && !failed && total > 0 ? (
            <SiteList
              key={`${at}:${view?.county?.id ?? drawn.length}`}
              title={`${m.label} in ${area ?? (drawn.length > 0 ? 'this view' : place)}`}
              sites={listed.map((k) => k.site)}
              many={m.many}
              current={street?.kind === 'sites' ? street.centre?.id ?? null : null}
              onPick={(s) => {
                const k = marks.find((x) => x.site.id === s.id)
                if (k && view) fromList([...drawn, stepToSite(k.site, [k.x, k.y], view)])
              }}
            />
          ) : null}
          {mapState && pointLayerFor(m.layer) ? (
            <CountyList
              m={m}
              state={mapState}
              counties={counties}
              current={view?.county?.id ?? null}
              onPick={(id) => {
                const f = counties.find((c) => c.id === id)
                const next = f && whole ? stepToCounty(f, whole) : null
                if (next) fromList([next])
              }}
            />
          ) : null}
          {!loading && !failed ? <PlacesCredit m={m} sites={siteLayer ? (mapState ? data.sites.filter((s) => s.stateCode === mapState) : data.sites) : []} /> : null}
        </>
      }
    />
  )
}
