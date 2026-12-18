import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { fetchAlprCameraClusters, fetchAlprCameraCounties, fetchAlprCameraStates, type AlprCameraCluster, type AlprCameraClusters } from '../../api/alprCameras'
import { CONE_ZOOM, conePoints } from '../../lib/cameraFacing'
import { cameraPopupHtml } from '../../lib/cameraPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { CAMERA_COLOR } from './cameraColor'
import { countyBubbleTitle, fitOf, isStreetLevel, showCountyBubbles, type Fit } from './cameraDrill'
import { cameraPinHtml } from './cameraPin'
import AreaBasemap from './AreaBasemap'
import type { StreetFocus } from './pointLayers'
import { STREET_MAP_ZOOM, mergeClose, paddedBbox } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, toBounds } from './clusterMap'
import { PIN_H, PIN_W } from './siteStreet'

export { countLabel } from './clusterMapMath'

/**
 * License plate reader cameras on a Leaflet map (#2229), clustered on the server (#2308).
 *
 * The map asks `GET /api/alpr-cameras/clusters` for its visible box (padded, so cells at the edge stay off screen) at
 * its zoom, and draws what comes back: a numbered bubble per grid cell, or a pin where a cell holds one camera. The page
 * never holds more than a few hundred features, at any zoom, for the whole country or one state. On a state's map at its
 * opening zoom, one bubble per county gives its count, and a click fits that county's cameras: the API sends each camera
 * on its own once the view holds few enough (#3492), so most counties reach the street in one click. A group bubble fits
 * its own cameras;
 * a pin (a camera teardrop, the shape of a data center site's pin) opens the camera card: its tags, which way it faces,
 * where it is and a Street View link (#2954). From `CONE_ZOOM` in, each camera whose direction is mapped also gets a
 * cone on the ground pointing the way it faces: the bearing is DeFlock's, the cone's 40 m reach and width are a drawing.
 *
 * Every number is a count of cameras DeFlock mapped on OpenStreetMap; nothing is invented. Lazy-loaded with its frame.
 */

const CREDIT = 'cameras: <a href="https://deflock.org/">DeFlock</a> (ODbL)'

const pinIcon = () =>
  L.divIcon({ className: 'camera-pin-icon', html: cameraPinHtml(CAMERA_COLOR), iconSize: [PIN_W, PIN_H], iconAnchor: [PIN_W / 2, PIN_H - 1], popupAnchor: [0, -PIN_H] })
const CONE_STYLE = { color: CAMERA_COLOR, weight: 1.5, opacity: 0.9, fillColor: CAMERA_COLOR, fillOpacity: 0.35, interactive: false } as const
const clusterIcon = (count: number) => roundCluster(count, CAMERA_COLOR)
/** The largest bubble is 48 px; closer than that, two bubbles merge. */
const MIN_GAP_PX = 48

function viewOf(map: L.Map): { bbox: readonly [number, number, number, number]; zoom: number } {
  const b = map.getBounds()
  return { bbox: paddedBbox({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() }), zoom: Math.floor(map.getZoom()) }
}

/** Fetches the clusters for the map's current view and draws them; refetches after each pan or zoom. */
function ServerClusters({ stateCode, bounds, onData }: { stateCode: string | null; bounds: L.LatLngBoundsExpression; onData: (d: AlprCameraClusters | undefined, failed: boolean) => void }) {
  const map = useMap()
  const [view, setView] = useState(() => viewOf(map))
  useMapEvents({ moveend: () => setView(viewOf(map)) })
  // #3492: the state's opening zoom; at it or wider the map shows the county bubbles.
  const stateZoom = useMemo(() => (stateCode ? Math.min(STREET_MAP_ZOOM - 1, Math.floor(map.getBoundsZoom(bounds))) : null), [map, stateCode, bounds])
  const counties = useQuery({
    queryKey: ['alpr-cameras', 'counties', stateCode],
    queryFn: () => fetchAlprCameraCounties(stateCode!),
    enabled: !!stateCode,
    staleTime: 30 * 60_000,
    retry: 1,
  })
  const countyView = showCountyBubbles(stateCode, view.zoom, stateZoom) && !!counties.data?.available && counties.data.counties.length > 0
  const fit = (f: Fit) => map.fitBounds(f.bounds, { maxZoom: f.maxZoom, padding: [32, 32] })
  const q = useQuery({
    queryKey: ['alpr-cameras', 'clusters', stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchAlprCameraClusters({ bbox: view.bbox, zoom: view.zoom, state: stateCode }),
    staleTime: 10 * 60_000,
    retry: 1,
    placeholderData: keepPreviousData,
  })
  useEffect(() => onData(q.data, q.isError), [q.data, q.isError, onData])
  // The camera whose card is open. Opening a card can pan the map, the pan refetches and redraws the layer, and the redraw
  // would close the card: so a redraw reopens it on the same camera, and only the reader closing it forgets it.
  const openId = useRef<string | null>(null)
  useEffect(() => {
    const d = q.data
    // #2413: the API's street-level zoom; before its first answer a fit stops at the map's own limit
    const streetZoom = d?.individual_zoom ?? MAP_LIMITS.maxZoom
    if (countyView) {
      // #3492: the high-level view, one bubble per county with its real count; a click goes to its cameras.
      const layer = L.layerGroup()
      for (const c of counties.data!.counties) {
        const m = L.marker([c.latitude, c.longitude], { icon: clusterIcon(c.cameras), title: countyBubbleTitle(c.county_name, c.cameras), keyboard: false })
        const f = fitOf(c, streetZoom)
        if (f) m.on('click', () => fit(f))
        layer.addLayer(m)
      }
      layer.addTo(map)
      return () => {
        layer.remove()
      }
    }
    if (!d) return
    const layer = L.layerGroup()
    let reopen: L.Marker | null = null
    const pin = pinIcon()
    // Bubbles closer than a bubble's width merge, so neighbouring grid cells never overlap on screen. At street level
    // the server sends each camera on its own and nothing merges, so cameras at one corner can each be opened.
    const located = d.clusters.map((c) => {
      const p = map.latLngToLayerPoint([c.lat, c.lon])
      return { x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: c as AlprCameraCluster | null }
    })
    const street = isStreetLevel(d)
    const placed = street ? located : mergeClose(located, MIN_GAP_PX)
    for (const p of placed) {
      const c = p.item
      if (p.count === 1 && c?.id) {
        // the cone first, so the pin sits on top of it
        if (view.zoom >= CONE_ZOOM) for (const d of c.facing ?? []) layer.addLayer(L.polygon(conePoints(c.lat, c.lon, d), CONE_STYLE))
        const m = L.marker([c.lat, c.lon], { icon: pin, keyboard: false, title: c.brand ?? 'License plate reader camera' })
        m.bindPopup(
          () =>
            cameraPopupHtml({
              id: c.id!,
              brand: c.brand,
              operator: c.operator,
              lat: c.lat,
              lon: c.lon,
              facing: c.facing ?? null,
              mount_type: c.mount_type ?? null,
              place_name: c.place_name ?? null,
              county_name: c.county_name ?? null,
              state_code: c.state_code ?? null,
              last_seen: c.last_seen ?? null,
            }),
          // a card reopened after a redraw doesn't pan again, so the redraw doesn't loop
          { ...MAP_POPUP_OPTIONS, autoPan: openId.current !== c.id },
        )
        m.on('popupopen', () => (openId.current = c.id))
        m.on('popupclose', () => {
          if (openId.current === c.id) openId.current = null
        })
        if (openId.current === c.id) reopen = m
        layer.addLayer(m)
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count), title: `${p.count.toLocaleString('en-US')} cameras`, keyboard: false })
        // At street level a bubble is cameras sharing one position (several on one pole): no zoom splits them.
        if (street) m.bindTooltip(`${p.count} cameras at this one spot`)
        else {
          // #3492: a group fits its own cameras; a bubble merged on screen from several cells steps in.
          const f = c ? fitOf(c, streetZoom) : null
          m.on('click', () => (f ? fit(f) : map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom))))
        }
        layer.addLayer(m)
      }
    }
    layer.addTo(map)
    reopen?.openPopup()
    return () => {
      // a redraw isn't the reader closing the card: drop the handlers before the card closes with its layer
      layer.eachLayer((l) => l.off('popupclose').off('popupopen'))
      layer.remove()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `fit` only closes over `map`
  }, [map, q.data, view, countyView, counties.data])
  return null
}

const BOX = { height: 'min(70vh, 560px)', width: '100%' } as const

function Status({ kind, children }: { kind: 'loading' | 'error' | 'empty'; children: ReactNode }) {
  return (
    <div style={BOX} className={`camera-map camera-map--${kind}`} role={kind === 'error' ? 'alert' : 'status'} aria-live="polite" data-camera-status={kind}>
      {children}
    </div>
  )
}

/** A state's bounds from the per-state counts, so its map opens fitted to its cameras without loading them. */
function useStateBounds(stateCode: string | null) {
  const q = useQuery({ queryKey: ['alpr-cameras', 'states'], queryFn: fetchAlprCameraStates, staleTime: 30 * 60_000, retry: 1, enabled: !!stateCode })
  const bounds = useMemo(() => {
    if (!stateCode) return US_BOUNDS
    const s = q.data?.states.find((x) => x.state_code === stateCode)
    return s ? toBounds([s.south, s.west, s.north, s.east]) : null
  }, [stateCode, q.data])
  return { bounds, pending: !!stateCode && q.isPending, error: !!stateCode && q.isError, empty: !!stateCode && !!q.data && !bounds, refetch: q.refetch }
}

export default function CameraClusterMap({ stateCode = null, scopeLabel, onStreet, focus = null, height = BOX.height }: { stateCode?: string | null; scopeLabel: string; /** #3978: open on this spot (a mark clicked on the state's shapes) instead of the whole state. */ focus?: StreetFocus | null; height?: string; onStreet?: (street: boolean) => void }) {
  const sb = useStateBounds(stateCode)
  const [data, setData] = useState<{ d: AlprCameraClusters | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(() => (d: AlprCameraClusters | undefined, failed: boolean) => setData({ d, failed }), [])

  if (sb.pending) return <Status kind="loading">Loading license plate reader cameras for {scopeLabel}…</Status>
  if (sb.error)
    return (
      <Status kind="error">
        Camera locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void sb.refetch()}>Try again</button>
      </Status>
    )
  if (sb.empty || !sb.bounds) return <Status kind="empty">No license plate reader cameras are mapped for {scopeLabel} yet.</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  return (
    <div style={{ ...BOX, height, position: 'relative' }} className="camera-map" data-camera-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of license plate reader cameras, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#ffffff' }}>
        <AreaBasemap stateCode={stateCode} credit={CREDIT} onStreet={onStreet} />
        <ServerClusters stateCode={stateCode} bounds={sb.bounds} onData={onData} />
        <FitAndFloor bounds={sb.bounds} maxZoom={STREET_MAP_ZOOM - 1} slack={stateCode ? 1 : 0} focus={focus} />
      </MapContainer>
      {(!d || data.failed || unavailable) && (
        <div className="camera-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-camera-status={data.failed ? 'error' : unavailable ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed ? 'Camera locations could not be loaded right now.' : unavailable ? `No license plate reader cameras are mapped for ${scopeLabel} yet.` : `Loading license plate reader cameras for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}
