import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { feature } from 'topojson-client'
import { fetchHealthCenterClusters, fetchHealthCenterStates, type HealthCenterClusters, type HealthCenterPoint } from '../../api/healthCenters'
import { healthCenterPopupHtml } from '../../lib/healthCenterPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { HEALTH_COLOR } from './healthColor'
import { mergeClose, paddedBbox } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, pinIcon as roundPin, toBounds } from './clusterMap'

/**
 * WGS-84 us-atlas topojson for US state polygons in Leaflet (the Albers variant is SVG-only).
 * Same CDN as the Albers files but the -10m (not -albers-10m) file has geographic coordinates.
 */
const STATES_GEO_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json'

/**
 * The flat fill for US states on the national health-center map (#3765).
 * Matches `HOUSE_THEME.neutral` (#D3D9DB) — the same neutral the data-center locations map
 * uses for state fills when the sites layer is active (StoryStatesMap `colorOf` → `HOUSE_THEME.neutral`).
 */
const STATE_SHAPES_FILL = '#D3D9DB'

/**
 * Draws US state polygon fills under the cluster markers on the national map (#3765).
 * Rendered only when `stateCode === null` (national view); state-level views use the tile basemap.
 * Matches the data-center locations map: flat `STATE_SHAPES_FILL` for every state, white outlines.
 * A state with no health centers gets the fill but no marker — "plain" in the sense of the data-center map.
 */
function StateShapes() {
  const map = useMap()
  const q = useQuery({
    queryKey: ['us-states-geo-topo'],
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    queryFn: async (): Promise<any> => {
      const r = await fetch(STATES_GEO_TOPO)
      if (!r.ok) throw new Error(`state shapes ${r.status}`)
      return r.json()
    },
    staleTime: 60 * 60_000,
    retry: 1,
  })
  useEffect(() => {
    if (!q.data) return
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const topo = q.data as any
    // topojson → GeoJSON FeatureCollection (the states object in us-atlas@3 states-10m.json)
    const geo = feature(topo, topo.objects.states) as unknown as GeoJSON.FeatureCollection
    const layer = L.geoJSON(geo, {
      style: {
        fillColor: STATE_SHAPES_FILL,
        fillOpacity: 1,
        color: '#ffffff',
        weight: 1,
      },
      interactive: false,
    })
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, q.data])
  return null
}

/**
 * HRSA health center sites on a Leaflet map (#2960), clustered on the server like the camera layer (#2308).
 *
 * The map asks `GET /api/health/center-clusters` for its visible box (padded) at its zoom and draws what comes back: a
 * numbered bubble per grid cell, or a pin where a cell holds one site. The page never holds more than a few thousand
 * features, whatever the zoom. A bubble zooms in; a pin opens the site's name, address, phone and website.
 *
 * Every number counts sites in HRSA's own file; nothing is invented. Lazy-loaded with its frame.
 */

const pinIcon = () => roundPin(HEALTH_COLOR, '#ffffff', 10)
const clusterIcon = (count: number) => roundCluster(count, HEALTH_COLOR)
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
    queryKey: ['health-centers', 'clusters', stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchHealthCenterClusters({ bbox: view.bbox, zoom: view.zoom, state: stateCode }),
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
      ...d.clusters.map((c) => ({ c, p: map.latLngToLayerPoint([c.lat, c.lon]), pt: null as HealthCenterPoint | null })),
      ...d.points.map((pt) => ({ c: { lat: pt.lat, lon: pt.lon, count: 1 }, p: map.latLngToLayerPoint([pt.lat, pt.lon]), pt })),
    ].map(({ c, p, pt }) => ({ x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: pt }))
    const placed = d.zoom >= INDIVIDUAL_ZOOM ? located : mergeClose(located, MIN_GAP_PX)
    for (const p of placed) {
      const pt = p.item
      if (p.count === 1 && pt) {
        const m = L.marker([pt.lat, pt.lon], { icon: pin, keyboard: false, title: pt.name })
        m.bindPopup(() => healthCenterPopupHtml(pt), MAP_POPUP_OPTIONS)
        layer.addLayer(m)
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count), title: `${p.count.toLocaleString('en-US')} health centers`, keyboard: false })
        if (d.zoom >= INDIVIDUAL_ZOOM) m.bindTooltip(`${p.count} health centers at this one spot`)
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

export default function HealthClusterMap({ stateCode = null, scopeLabel }: { stateCode?: string | null; scopeLabel: string }) {
  const sb = useStateBounds(stateCode)
  const [data, setData] = useState<{ d: HealthCenterClusters | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(() => (d: HealthCenterClusters | undefined, failed: boolean) => setData({ d, failed }), [])

  if (sb.pending) return <Status kind="loading">Loading health centers for {scopeLabel}…</Status>
  if (sb.error)
    return (
      <Status kind="error">
        Health center locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void sb.refetch()}>Try again</button>
      </Status>
    )
  if (sb.empty || !sb.bounds) return <Status kind="empty">No health centers are mapped for {scopeLabel} yet.</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  // The national map (#3765): state fills under cluster markers, matching the data-center locations map.
  // State-level maps keep the street basemap for street-level context.
  const isNational = stateCode === null
  return (
    <div style={{ ...BOX, position: 'relative' }} className="health-map" data-health-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of health centers, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        {isNational
          ? <StateShapes />
          : (
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · health centers: <a href="https://data.hrsa.gov/data/download">HRSA</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
          )
        }
        <ServerClusters stateCode={stateCode} onData={onData} />
        <FitAndFloor bounds={sb.bounds} slack={stateCode ? 1 : 0} />
      </MapContainer>
      {(!d || data.failed || unavailable) && (
        <div className="health-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-health-status={data.failed ? 'error' : unavailable ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed ? 'Health center locations could not be loaded right now.' : unavailable ? `No health centers are mapped for ${scopeLabel} yet.` : `Loading health centers for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}
