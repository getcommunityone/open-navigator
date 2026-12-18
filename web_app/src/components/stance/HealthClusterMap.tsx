import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { CARE_KINDS, fetchHealthCenterClusters, fetchHealthCenterStates, type CareKind, type HealthCenterClusters, type HealthCenterPoint } from '../../api/healthCenters'
import { healthCenterPopupHtml } from '../../lib/healthCenterPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { HEALTH_COLOR, HOSPITAL_COLOR } from './healthColor'
import AreaBasemap from './AreaBasemap'
import type { StreetFocus } from './pointLayers'
import { STREET_MAP_ZOOM, mergeClose, paddedBbox } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, pinIcon as roundPin, toBounds } from './clusterMap'

/**
 * Care locations on a Leaflet map (#2960, #3128): HRSA health center sites (round, grey) and HIFLD hospitals (square,
 * magenta), clustered on the server like the camera layer (#2308).
 *
 * The map asks `GET /api/health/center-clusters` for its visible box (padded) at its zoom, for both kinds, and draws what
 * comes back: a numbered bubble per grid cell of one kind, or a pin where a cell holds one site. The page never holds
 * more than a few thousand features, whatever the zoom. A bubble zooms in; a pin opens the site's name, kind, address,
 * phone and website, and a hospital's CMS emergency room figure where CMS reports one (#3136).
 *
 * Every number counts sites in the sources' own files; nothing is invented. Lazy-loaded with its frame.
 */

const CREDIT =
  'health centers: <a href="https://data.hrsa.gov/data/download">HRSA</a>; hospitals: <a href="https://www.arcgis.com/home/item.html?id=f36521f6e07f4a859e838f0ad7536898">HIFLD</a>'

const COLOR: Record<CareKind, string> = { health_center: HEALTH_COLOR, hospital: HOSPITAL_COLOR }
const WORDS: Record<CareKind, [string, string]> = { health_center: ['health center', 'health centers'], hospital: ['hospital', 'hospitals'] }
const kindOf = (k: CareKind | undefined): CareKind => (k === 'hospital' ? 'hospital' : 'health_center')
const pinIcon = (k: CareKind) => (k === 'hospital' ? squarePin(HOSPITAL_COLOR, 11) : roundPin(HEALTH_COLOR, '#ffffff', 10))
const clusterIcon = (count: number, k: CareKind) => roundCluster(count, COLOR[k])

/** A hospital's pin: a small square, so the kinds read apart without colour. */
function squarePin(fill: string, size: number): L.DivIcon {
  return L.divIcon({
    className: 'map-pin-square',
    html: `<span style="display:block;width:${size}px;height:${size}px;background:${fill};border:2px solid #ffffff;box-shadow:0 0 0 1px rgba(0,0,0,0.3)"></span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 1],
  })
}
/** The largest bubble is 48 px; closer than that, two bubbles merge. */
const MIN_GAP_PX = 48
/** The API's street-level zoom: from here every site comes back on its own (`INDIVIDUAL_ZOOM` in the route). */
const INDIVIDUAL_ZOOM = 14

function viewOf(map: L.Map): { bbox: readonly [number, number, number, number]; zoom: number } {
  const b = map.getBounds()
  return { bbox: paddedBbox({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() }), zoom: Math.floor(map.getZoom()) }
}

/** Fetches the clusters for the map's current view and draws them; refetches after each pan or zoom. */
function ServerClusters({ stateCode, onData }: { stateCode: string | null; onData: (d: HealthCenterClusters | undefined, failed: boolean) => void }) {
  const map = useMap()
  const [view, setView] = useState(() => viewOf(map))
  useMapEvents({ moveend: () => setView(viewOf(map)) })
  const q = useQuery({
    queryKey: ['health-centers', 'clusters', CARE_KINDS.join(','), stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchHealthCenterClusters({ bbox: view.bbox, zoom: view.zoom, state: stateCode, kinds: CARE_KINDS }),
    staleTime: 10 * 60_000,
    retry: 1,
    placeholderData: keepPreviousData,
  })
  useEffect(() => onData(q.data, q.isError), [q.data, q.isError, onData])
  useEffect(() => {
    const d = q.data
    if (!d) return
    const layer = L.layerGroup()
    // Each kind merges on its own, so a count never mixes kinds. Bubbles closer than a bubble's width merge, so
    // neighbouring grid cells never overlap on screen. At street level the server sends each site on its own and
    // nothing merges, so sites in one building can each be opened.
    for (const kind of CARE_KINDS) {
      const pin = pinIcon(kind)
      const [one, many] = WORDS[kind]
      const located = [
        ...d.clusters.filter((c) => kindOf(c.kind) === kind).map((c) => ({ c, p: map.latLngToLayerPoint([c.lat, c.lon]), pt: null as HealthCenterPoint | null })),
        ...d.points.filter((pt) => kindOf(pt.kind) === kind).map((pt) => ({ c: { lat: pt.lat, lon: pt.lon, count: 1 }, p: map.latLngToLayerPoint([pt.lat, pt.lon]), pt })),
      ].map(({ c, p, pt }) => ({ x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: pt }))
      const placed = d.zoom >= INDIVIDUAL_ZOOM ? located : mergeClose(located, MIN_GAP_PX)
      for (const p of placed) {
        const pt = p.item
        if (p.count === 1 && pt) {
          const m = L.marker([pt.lat, pt.lon], { icon: pin, keyboard: false, title: `${pt.name} · ${one}` })
          m.bindPopup(() => healthCenterPopupHtml(pt), MAP_POPUP_OPTIONS)
          layer.addLayer(m)
        } else {
          const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count, kind), title: `${p.count.toLocaleString('en-US')} ${p.count === 1 ? one : many}`, keyboard: false })
          if (d.zoom >= INDIVIDUAL_ZOOM) m.bindTooltip(`${p.count} ${many} at this one spot`)
          else m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
          layer.addLayer(m)
        }
      }
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, q.data, view])
  return null
}

const BOX = { height: 'min(70vh, 560px)', width: '100%' } as const

function Status({ kind, children }: { kind: 'loading' | 'error' | 'empty'; children: ReactNode }) {
  return (
    <div style={BOX} className={`health-map health-map--${kind}`} role={kind === 'error' ? 'alert' : 'status'} aria-live="polite" data-health-status={kind}>
      {children}
    </div>
  )
}

/** A state's bounds from the per-state counts, so its map opens fitted to its sites without loading them. */
function useStateBounds(stateCode: string | null) {
  const q = useQuery({ queryKey: ['health-centers', 'states'], queryFn: fetchHealthCenterStates, staleTime: 30 * 60_000, retry: 1, enabled: !!stateCode })
  const bounds = useMemo(() => {
    if (!stateCode) return US_BOUNDS
    const s = q.data?.states.find((x) => x.state_code === stateCode)
    return s ? toBounds([s.south, s.west, s.north, s.east]) : null
  }, [stateCode, q.data])
  return { bounds, pending: !!stateCode && q.isPending, error: !!stateCode && q.isError, empty: !!stateCode && !!q.data && !bounds, refetch: q.refetch }
}

export default function HealthClusterMap({ stateCode = null, scopeLabel, onStreet, focus = null, height = BOX.height }: { stateCode?: string | null; scopeLabel: string; /** #3978: open on this spot (a mark clicked on the state's shapes) instead of the whole state. */ focus?: StreetFocus | null; height?: string; onStreet?: (street: boolean) => void }) {
  const sb = useStateBounds(stateCode)
  const [data, setData] = useState<{ d: HealthCenterClusters | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(() => (d: HealthCenterClusters | undefined, failed: boolean) => setData({ d, failed }), [])

  if (sb.pending) return <Status kind="loading">Loading care locations for {scopeLabel}…</Status>
  if (sb.error)
    return (
      <Status kind="error">
        Care locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void sb.refetch()}>Try again</button>
      </Status>
    )
  if (sb.empty || !sb.bounds) return <Status kind="empty">No health centers or hospitals are mapped for {scopeLabel} yet.</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  return (
    <div style={{ ...BOX, height, position: 'relative' }} className="health-map" data-health-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of health centers and hospitals, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#ffffff' }}>
        <AreaBasemap stateCode={stateCode} credit={CREDIT} onStreet={onStreet} />
        <ServerClusters stateCode={stateCode} onData={onData} />
        <FitAndFloor bounds={sb.bounds} maxZoom={STREET_MAP_ZOOM - 1} slack={stateCode ? 1 : 0} focus={focus} />
      </MapContainer>
      {(!d || data.failed || unavailable) && (
        <div className="health-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-health-status={data.failed ? 'error' : unavailable ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed ? 'Care locations could not be loaded right now.' : unavailable ? `No health centers or hospitals are mapped for ${scopeLabel} yet.` : `Loading care locations for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}
