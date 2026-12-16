import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { fetchCrashClusters, type CrashClusters, type CrashPoint } from '../../api/deadlyCrashes'
import { crashPlace, deadlyCrashPopupHtml } from '../../lib/deadlyCrashPopup'
import { useCrashStates } from './useCrashStates'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { CRASH_COLOR } from './crashColor'
import AreaBasemap from './AreaBasemap'
import type { StreetFocus } from './pointLayers'
import { STREET_MAP_ZOOM, mergeClose, paddedBbox } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, pinIcon as roundPin, toBounds } from './clusterMap'

/**
 * Deadly road crashes on a Leaflet map (#4022), clustered on the server like the health center layer (#2960).
 *
 * The map asks `GET /api/traffic-safety/crash-clusters` for its visible box (padded) at its zoom and draws what comes
 * back: a numbered bubble per grid cell, or a pin where a cell holds one crash. The page never holds more than a few
 * thousand features, whatever the zoom. A bubble zooms in; a pin opens where and when, and how many people died.
 *
 * Every number counts crashes in NHTSA's own file; nothing is invented. Lazy-loaded with its frame.
 */

const CREDIT = 'deadly crashes: <a href="https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars">NHTSA</a>'

const pinIcon = () => roundPin(CRASH_COLOR, '#ffffff', 10)
const clusterIcon = (count: number) => roundCluster(count, CRASH_COLOR)
/** The largest bubble is 48 px; closer than that, two bubbles merge. */
const MIN_GAP_PX = 48
/** The API's street-level zoom: from here every crash comes back on its own (`INDIVIDUAL_ZOOM` in the route). */
const INDIVIDUAL_ZOOM = 14

function viewOf(map: L.Map): { bbox: readonly [number, number, number, number]; zoom: number } {
  const b = map.getBounds()
  return { bbox: paddedBbox({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() }), zoom: Math.floor(map.getZoom()) }
}

/** Fetches the clusters for the map's current view and draws them; refetches after each pan or zoom. */
function ServerClusters({ stateCode, onData }: { stateCode: string | null; onData: (d: CrashClusters | undefined, failed: boolean) => void }) {
  const map = useMap()
  const [view, setView] = useState(() => viewOf(map))
  useMapEvents({ moveend: () => setView(viewOf(map)) })
  const q = useQuery({
    queryKey: ['deadly-crashes', 'clusters', stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchCrashClusters({ bbox: view.bbox, zoom: view.zoom, state: stateCode }),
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
    // the server sends each crash on its own and nothing merges, so crashes at one junction can each be opened.
    const located = [
      ...d.clusters.map((c) => ({ c, p: map.latLngToLayerPoint([c.lat, c.lon]), pt: null as CrashPoint | null })),
      ...d.points.map((pt) => ({ c: { lat: pt.lat, lon: pt.lon, count: 1 }, p: map.latLngToLayerPoint([pt.lat, pt.lon]), pt })),
    ].map(({ c, p, pt }) => ({ x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: pt }))
    const placed = d.zoom >= INDIVIDUAL_ZOOM ? located : mergeClose(located, MIN_GAP_PX)
    for (const p of placed) {
      const pt = p.item
      if (p.count === 1 && pt) {
        const m = L.marker([pt.lat, pt.lon], { icon: pin, keyboard: false, title: `Deadly crash, ${crashPlace(pt)}` })
        m.bindPopup(() => deadlyCrashPopupHtml(pt), MAP_POPUP_OPTIONS)
        layer.addLayer(m)
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count), title: `${p.count.toLocaleString('en-US')} deadly crashes`, keyboard: false })
        if (d.zoom >= INDIVIDUAL_ZOOM) m.bindTooltip(`${p.count} deadly crashes at this one spot`)
        else m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
        layer.addLayer(m)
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
    <div style={BOX} className={`health-map health-map--${kind}`} role={kind === 'error' ? 'alert' : 'status'} aria-live="polite" data-crash-status={kind}>
      {children}
    </div>
  )
}

/** A state's bounds from the per-state counts, so its map opens fitted to its crashes without loading them. */
function useStateBounds(stateCode: string | null) {
  const q = useCrashStates()
  const bounds = useMemo(() => {
    if (!stateCode) return US_BOUNDS
    const s = q.data?.states.find((x) => x.state_code === stateCode)
    return s ? toBounds([s.south, s.west, s.north, s.east]) : null
  }, [stateCode, q.data])
  return { bounds, pending: !!stateCode && q.isPending, error: !!stateCode && q.isError, empty: !!stateCode && !!q.data && !bounds, refetch: q.refetch }
}

export default function CrashClusterMap({ stateCode = null, scopeLabel, onStreet, focus = null, height = BOX.height }: { stateCode?: string | null; scopeLabel: string; /** #3978: open on this spot (a mark clicked on the state's shapes) instead of the whole state. */ focus?: StreetFocus | null; height?: string; onStreet?: (street: boolean) => void }) {
  const sb = useStateBounds(stateCode)
  const [data, setData] = useState<{ d: CrashClusters | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(() => (d: CrashClusters | undefined, failed: boolean) => setData({ d, failed }), [])

  if (sb.pending) return <Status kind="loading">Loading deadly crashes for {scopeLabel}…</Status>
  if (sb.error)
    return (
      <Status kind="error">
        Deadly crash locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void sb.refetch()}>Try again</button>
      </Status>
    )
  if (sb.empty || !sb.bounds) return <Status kind="empty">No deadly crashes are mapped for {scopeLabel} yet.</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  return (
    <div style={{ ...BOX, height, position: 'relative' }} className="health-map" data-crash-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of deadly crashes, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#ffffff' }}>
        <AreaBasemap stateCode={stateCode} credit={CREDIT} onStreet={onStreet} />
        <ServerClusters stateCode={stateCode} onData={onData} />
        <FitAndFloor bounds={sb.bounds} maxZoom={STREET_MAP_ZOOM - 1} slack={stateCode ? 1 : 0} focus={focus} />
      </MapContainer>
      {(!d || data.failed || unavailable) && (
        <div className="health-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-crash-status={data.failed ? 'error' : unavailable ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed ? 'Deadly crash locations could not be loaded right now.' : unavailable ? `No deadly crashes are mapped for ${scopeLabel} yet.` : `Loading deadly crashes for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}
