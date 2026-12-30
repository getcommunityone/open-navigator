import { useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { MapContainer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { feature } from 'topojson-client'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import InlineSkeleton from '../loading/InlineSkeleton'
import { PointStreet } from '../stance/PointLayer'
import SiteStreetMap from '../stance/SiteStreetMap'
import SpotMarks, { StreetTiles } from '../stance/SpotLayer'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS } from '../stance/clusterMap'
import { POINT_LAYERS } from '../stance/pointLayers'
import { layerClusterKey, siteKey } from '../stance/siteMarkers'
import { STREET_OUTLINES_CREDIT } from '../stance/siteDetails'
import { OUTLINE_KEY_LABEL, OUTLINE_STROKE } from '../stance/siteStreet'
import { COUNTY_LINE, SPOT_COLOR, SpotContext, ZIP_LINE, zoomToSee, type Spot, type SpotView } from '../stance/spot'
import { pinnedTitle, spotWords, useNearbySites, zipsAround } from './pinned'
import type { PlacesMap } from './placesMaps'
import { pointLayerFor } from './usePlacesData'

const COUNTIES_LNGLAT = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'
const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const HOUR = 60 * 60_000
const HEIGHT = 'min(70vh, 560px)'

/** A file of shapes, or null where we hold none for the state. */
async function shapes(url: string) {
  const r = await fetch(url)
  if (r.status === 404) return null
  if (!r.ok) throw new Error('outlines')
  return r.json()
}
const featuresOf = (topo: { objects: Record<string, unknown> }, name: string) => (feature(topo as never, topo.objects[name] as never) as unknown as GeoJSON.FeatureCollection).features

/** The outlines, fetched only when the reader asks for one. */
function useOutlines(spot: Spot, wantCounty: boolean, wantZips: boolean) {
  const fips = spot.stateCode ? CODE_TO_FIPS[spot.stateCode] : null
  const counties = useQuery({ queryKey: ['us-atlas-counties-lnglat'], queryFn: () => shapes(COUNTIES_LNGLAT), enabled: Boolean(spot.countyGeoid) && (wantCounty || wantZips), staleTime: HOUR, retry: false })
  const zctas = useQuery({ queryKey: ['zcta-topo', fips], queryFn: () => shapes(`/data/zctas/state-${fips}.json`), enabled: Boolean(fips) && wantZips, staleTime: HOUR, retry: false })
  const county = useMemo(() => (counties.data && spot.countyGeoid ? (featuresOf(counties.data, 'counties').find((f) => String(f.id).padStart(5, '0') === spot.countyGeoid) ?? null) : null), [counties.data, spot.countyGeoid])
  const zips = useMemo(() => (zctas.data?.objects?.zctas ? zipsAround(featuresOf(zctas.data, 'zctas'), county, spot) : []), [zctas.data, county, spot])
  const missing = [wantCounty && (counties.isError || (counties.isSuccess && !county)) ? 'county' : '', wantZips && (zctas.isError || (zctas.isSuccess && !zips.length)) ? 'ZIP code' : ''].filter(Boolean)
  return { county: wantCounty ? county : null, zips: wantZips ? zips : [], missing }
}

interface Props {
  spot: Spot
  /** The kind of place to show around it, or null for the streets alone. */
  places: PlacesMap | null
  satelliteFirst?: boolean
  onBack: () => void
}

/** The streets around an address or a town the reader searched for (#5639): streets or the view from above, county and ZIP
 *  outlines, and the places the open topic is about. */
export default function PinnedStreets(props: Props) {
  return props.places ? <WithPlaces {...props} m={props.places} /> : <Frame {...props} title={pinnedTitle(props.spot, null, null, null)} legend={[]} map={<Streets spot={props.spot} />} />
}

const useFocus = ({ lat, lon, zoom }: Pick<Spot, 'lat' | 'lon' | 'zoom'>) => useMemo(() => ({ lat, lon, zoom }), [lat, lon, zoom])

function Streets({ spot }: { spot: Spot }) {
  return (
    <MapContainer center={[spot.lat, spot.lon]} zoom={spot.zoom} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
      <StreetTiles />
      <SpotMarks />
      <FitAndFloor bounds={US_BOUNDS} slack={0} focus={useFocus(spot)} />
    </MapContainer>
  )
}

function WithPlaces({ m, ...props }: Props & { m: PlacesMap }) {
  const { spot } = props
  const { data, near } = useNearbySites(m, spot)
  const first = near[0]?.miles ?? null
  // The nearest place is often past the edge of a street-level view; one press brings it in with the pin.
  const seen = first == null || spot.kind !== 'address' ? spot.zoom : Math.min(spot.zoom, zoomToSee(first, spot.lat))
  const [wide, setWide] = useState(false)
  const focus = useFocus(wide ? { ...spot, zoom: seen } : spot)
  const layer = pointLayerFor(m.layer)
  const sites = useMemo(() => near.map((n) => n.site), [near])
  const ready = !data.isPending && !data.isError && data.available
  const mapped = !ready ? null : layer ? (spot.stateCode ? data.total(spot.stateCode) : null) : near.length
  const drawn = mapped != null && mapped > 0
  const [buildings, setBuildings] = useState(0)
  const scope = spot.stateCode ? (STATE_CODE_TO_NAME[spot.stateCode] ?? spot.stateCode) : spotWords(spot)
  const legend: LegendItem[] = !drawn ? [] : layer ? POINT_LAYERS[layer].stateKey.slice() : [...siteKey(sites), ...(sites.length > 1 ? [layerClusterKey({ jobLayer: m.layer === 'jobs', shelterLayer: m.layer === 'shelters' })] : []), ...(buildings > 0 ? [{ key: 'site-outline', label: OUTLINE_KEY_LABEL, color: OUTLINE_STROKE, shape: 'box' as const }] : [])]
  const basis = data.basis(spot.stateCode)
  return (
    <Frame
      {...props}
      title={pinnedTitle(spot, m, first, mapped)}
      caption={
        drawn && seen < spot.zoom ? (
          <button type="button" onClick={() => setWide(!wide)} className="min-h-11 text-[15px] font-semibold text-teal-800 underline">
            {wide ? 'Back to the pinned streets' : 'Show it on the map'}
          </button>
        ) : null
      }
      support={drawn && !layer && spot.kind === 'address' ? `Measured in a straight line from the pin. ${basis ?? ''}`.trim() : basis}
      legend={legend}
      note={data.isError ? `${m.label} could not be loaded right now, so the map shows the streets alone.` : buildings > 0 ? STREET_OUTLINES_CREDIT : null}
      map={
        data.isPending ? (
          <p className="p-4 text-sm">
            <InlineSkeleton width="30ch" />
          </p>
        ) : !drawn ? (
          <Streets spot={spot} />
        ) : layer ? (
          <PointStreet layer={layer} stateCode={spot.stateCode!} scopeLabel={scope} focus={focus} />
        ) : (
          <SiteStreetMap sites={sites} scopeLabel={scope} focus={focus} height="100%" onOutlineCount={setBuildings} />
        )
      }
    />
  )
}

function Frame({ spot, satelliteFirst = false, onBack, title, caption, support, legend, note, map }: Omit<Props, 'places'> & { title: string; caption?: ReactNode; support?: string | null; legend: LegendItem[]; note?: string | null; map: ReactNode }) {
  const [satellite, setSatellite] = useState(satelliteFirst)
  const [county, setCounty] = useState(false)
  const [zip, setZip] = useState(false)
  const [noTiles, setNoTiles] = useState(false)
  const lines = useOutlines(spot, county, zip)
  const view = useMemo<SpotView>(() => ({ spot, satellite, county: lines.county, zips: lines.zips, onNoTiles: () => setNoTiles(true) }), [spot, satellite, lines.county, lines.zips])
  const show = (above: boolean) => {
    setNoTiles(false)
    setSatellite(above)
  }
  const key: LegendItem[] = [
    { key: 'spot', label: spot.kind === 'address' ? 'Pinned address' : 'Pinned place', color: SPOT_COLOR, shape: 'pin' },
    ...legend,
    ...(lines.county ? [{ key: 'county', label: 'County line', color: COUNTY_LINE, shape: 'line' as const }] : []),
    ...(lines.zips.length ? [{ key: 'zip', label: 'ZIP code lines', color: ZIP_LINE, shape: 'line' as const }] : []),
  ]
  const tab = (on: boolean) => `min-h-11 px-3 text-[14px] font-semibold ${on ? 'bg-teal-800 text-white' : 'bg-white text-slate-800 hover:bg-slate-50'}`
  const check = 'inline-flex min-h-11 cursor-pointer items-center gap-1.5 text-[14px] font-semibold text-slate-800'
  return (
    <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} caption={caption} titleSupport={support ?? null} legend={key}>
      {/* A row over the map, never on it (#1238). */}
      <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1">
        <button type="button" onClick={onBack} className="min-h-11 rounded-md border border-slate-500 bg-white px-3 text-[14px] font-semibold text-slate-800 hover:bg-slate-50" data-pin-back="">
          ← Back to the map
        </button>
        <div role="group" aria-label="Kind of map" className="flex overflow-hidden rounded-md border border-slate-500">
          <button type="button" aria-pressed={!satellite} onClick={() => show(false)} className={tab(!satellite)}>
            Streets
          </button>
          <button type="button" aria-pressed={satellite} onClick={() => show(true)} className={`border-l border-slate-500 ${tab(satellite)}`}>
            Satellite
          </button>
        </div>
        <div role="group" aria-label="Outlines" className="flex flex-wrap gap-x-4">
          {spot.countyGeoid ? (
            <label className={check}>
              <input type="checkbox" checked={county} onChange={(e) => setCounty(e.target.checked)} className="h-4 w-4 accent-teal-800" />
              County line
            </label>
          ) : null}
          {spot.stateCode ? (
            <label className={check}>
              <input type="checkbox" checked={zip} onChange={(e) => setZip(e.target.checked)} className="h-4 w-4 accent-teal-800" />
              ZIP codes
            </label>
          ) : null}
        </div>
      </div>
      <div className="relative isolate overflow-hidden rounded-lg bg-slate-100" style={{ height: HEIGHT, minHeight: 380 }} data-pinned-streets={spot.kind}>
        <SpotContext.Provider value={view}>{map}</SpotContext.Provider>
      </div>
      <div aria-live="polite" className="text-[13px] text-slate-700">
        {noTiles ? <p className="mt-1">The {satellite ? 'satellite pictures' : 'streets'} didn&rsquo;t load. A blocked site or a lost connection can cause this.</p> : null}
        {lines.missing.length ? <p className="mt-1">We don&rsquo;t have the {lines.missing.join(' or ')} lines here right now.</p> : null}
        {note ? <p className="mt-1">{note}</p> : null}
      </div>
    </ChartFrame>
  )
}
