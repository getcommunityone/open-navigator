import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { fetchStationClusters, fetchStationStates, type StationClusters, type StationKind, type StationPoint } from '../../api/publicSafetyStations'
import { stationPopupHtml } from '../../lib/stationPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { STATION_COLOR } from './stationColor'
import AreaBasemap from './AreaBasemap'
import type { StreetFocus } from './pointLayers'
import { STREET_MAP_ZOOM, mergeClose, paddedBbox } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, pinIcon as roundPin, toBounds } from './clusterMap'

/**
 * USGS fire, EMS and police stations on a Leaflet map (#4220), clustered on the server like the camera layer (#2308).
 *
 * The map asks `GET /api/public-safety/station-clusters` for its visible box (padded) at its zoom and draws what comes back: a
 * numbered bubble per grid cell, or a pin where a cell holds one site. The page never holds more than a few thousand
 * features, whatever the zoom. A bubble zooms in; a pin opens the site's name, address and update date.
 *
 * Every number counts sites in USGS's own file; nothing is invented. Lazy-loaded with its frame.
 */

const CREDIT = 'stations: <a href="https://www.usgs.gov/programs/national-geospatial-program/national-map">U.S. Geological Survey, The National Map</a> (public domain)'

/** The words for each kind of station, in the plural. */
export const STATION_WORDS: Record<StationKind, string> = { fire_ems: 'fire and EMS stations', police: 'police stations' }

const pinIcon = () => roundPin(STATION_COLOR, '#ffffff', 10)
const clusterIcon = (count: number) => roundCluster(count, STATION_COLOR)
/** The largest bubble is 48 px; closer than that, two bubbles merge. */
const MIN_GAP_PX = 48
/** The API's street-level zoom: from here every site comes back on its own (`INDIVIDUAL_ZOOM` in the route). */
const INDIVIDUAL_ZOOM = 14

function viewOf(map: L.Map): { bbox: readonly [number, number, number, number]; zoom: number } {
  const b = map.getBounds()
  return { bbox: paddedBbox({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() }), zoom: Math.floor(map.getZoom()) }
}

/** Fetches the clusters for the map's current view and draws them; refetches after each pan or zoom. */
function ServerClusters({ kind, stateCode, onData }: { kind: StationKind; stateCode: string | null; onData: (d: StationClusters | undefined, failed: boolean) => void }) {
  const map = useMap()
  const [view, setView] = useState(() => viewOf(map))
  useMapEvents({ moveend: () => setView(viewOf(map)) })
  const q = useQuery({
    queryKey: ['stations', kind, 'clusters', stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchStationClusters({ kind, bbox: view.bbox, zoom: view.zoom, state: stateCode }),
    staleTime: 10 * 60_000,
    retry: 1,
    placeholderData: keepPreviousData,
  })
  useEffect(() => onData(q.data, q.isError), [q.data, q.isError, onData])
  useEffect(() => {
    const d = q.data
    if (!d) return
    const layer = L.layerGroup()
    const pin = pinIcon()
    // Bubbles closer than a bubble's width merge, so neighbouring grid cells never overlap on screen. At street level
    // the server sends each site on its own and nothing merges, so sites in one building can each be opened.
    const located = [
      ...d.clusters.map((c) => ({ c, p: map.latLngToLayerPoint([c.lat, c.lon]), pt: null as StationPoint | null })),
      ...d.points.map((pt) => ({ c: { lat: pt.lat, lon: pt.lon, count: 1 }, p: map.latLngToLayerPoint([pt.lat, pt.lon]), pt })),
    ].map(({ c, p, pt }) => ({ x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: pt }))
    const placed = d.zoom >= INDIVIDUAL_ZOOM ? located : mergeClose(located, MIN_GAP_PX)
    for (const p of placed) {
      const pt = p.item
      if (p.count === 1 && pt) {
        const m = L.marker([pt.lat, pt.lon], { icon: pin, keyboard: false, title: pt.name })
        m.bindPopup(() => stationPopupHtml(pt), MAP_POPUP_OPTIONS)
        layer.addLayer(m)
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count), title: `${p.count.toLocaleString('en-US')} ${STATION_WORDS[kind]}`, keyboard: false })
        if (d.zoom >= INDIVIDUAL_ZOOM) m.bindTooltip(`${p.count} ${STATION_WORDS[kind]} at this one spot`)
        else m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
        layer.addLayer(m)
      }
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, kind, q.data, view])
  return null
}

const BOX = { height: 'min(70vh, 560px)', width: '100%' } as const

function Status({ kind, children }: { kind: 'loading' | 'error' | 'empty'; children: ReactNode }) {
  return (
    <div style={BOX} className={`station-map station-map--${kind}`} role={kind === 'error' ? 'alert' : 'status'} aria-live="polite" data-station-status={kind}>
      {children}
    </div>
  )
}

/** A state's bounds from the per-state counts, so its map opens fitted to its sites without loading them. */
function useStateBounds(kind: StationKind, stateCode: string | null) {
  const q = useQuery({ queryKey: ['stations', kind, 'states'], queryFn: () => fetchStationStates(kind), staleTime: 30 * 60_000, retry: 1, enabled: !!stateCode })
  const bounds = useMemo(() => {
    if (!stateCode) return US_BOUNDS
    const s = q.data?.states.find((x) => x.state_code === stateCode)
    return s ? toBounds([s.south, s.west, s.north, s.east]) : null
  }, [stateCode, q.data])
  return { bounds, pending: !!stateCode && q.isPending, error: !!stateCode && q.isError, empty: !!stateCode && !!q.data && !bounds, refetch: q.refetch }
}

export default function StationClusterMap({ kind, stateCode = null, scopeLabel, onStreet, focus = null, height = BOX.height }: { kind: StationKind; stateCode?: string | null; scopeLabel: string; /** #3978: open on this spot (a mark clicked on the state's shapes) instead of the whole state. */ focus?: StreetFocus | null; height?: string; onStreet?: (street: boolean) => void }) {
  const sb = useStateBounds(kind, stateCode)
  const words = STATION_WORDS[kind]
  const [data, setData] = useState<{ d: StationClusters | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(() => (d: StationClusters | undefined, failed: boolean) => setData({ d, failed }), [])

  if (sb.pending) return <Status kind="loading">Loading {words} for {scopeLabel}…</Status>
  if (sb.error)
    return (
      <Status kind="error">
        Station locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void sb.refetch()}>Try again</button>
      </Status>
    )
  if (sb.empty || !sb.bounds) return <Status kind="empty">No stations on record for {scopeLabel} yet.</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  return (
    <div style={{ ...BOX, height, position: 'relative' }} className="station-map" data-station-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of ${words}, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#ffffff' }}>
        <AreaBasemap stateCode={stateCode} credit={CREDIT} onStreet={onStreet} />
        <ServerClusters kind={kind} stateCode={stateCode} onData={onData} />
        <FitAndFloor bounds={sb.bounds} maxZoom={STREET_MAP_ZOOM - 1} slack={stateCode ? 1 : 0} focus={focus} />
      </MapContainer>
      {(!d || data.failed || unavailable) && (
        <div className="station-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-station-status={data.failed ? 'error' : unavailable ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed ? 'Station locations could not be loaded right now.' : unavailable ? `No stations on record for ${scopeLabel} yet.` : `Loading ${words} for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}

/** One component for each kind, so the street map is picked by the layer's name like the other layers. */
type StreetProps = Omit<Parameters<typeof StationClusterMap>[0], 'kind'>
export const FireEmsStationMap = (p: StreetProps) => <StationClusterMap kind="fire_ems" {...p} />
export const PoliceStationMap = (p: StreetProps) => <StationClusterMap kind="police" {...p} />
