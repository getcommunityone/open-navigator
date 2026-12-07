import { useEffect, useMemo, type ReactNode } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import { fetchAlprCameraPoints, fetchAlprCameraStates, type AlprCameraPoints, type AlprCameraStates } from '../../api/alprCameras'
import { cameraPopupHtml } from '../../lib/cameraPopup'
import { MAP_POPUP_OPTIONS, escapeHtml } from '../../lib/mapPopup'
import { CAMERA_COLOR } from './cameraColor'

/**
 * License plate reader cameras on a Leaflet map (#2229), the data explorer's approach (`PlaceClusterMap`).
 *
 * - A state: every camera as a pin in one markercluster group; a bubble with the real count where pins crowd, single
 *   pins when zoomed in, each with its tags and OpenStreetMap link.
 * - The country: about 148,000 cameras are too many to cluster in a browser (a minute or more), so the map draws one
 *   numbered bubble per state from server counts, styled like the clusters; a bubble opens that state's pins.
 *
 * Every number is a count of cameras DeFlock mapped on OpenStreetMap; nothing is invented. Lazy-loaded with its frame.
 */

const US_BOUNDS = L.latLngBounds([24.4, -125], [49.5, -66.9])

function pinIcon(): L.DivIcon {
  return L.divIcon({
    className: 'camera-cluster-pin',
    html: `<span style="display:block;width:10px;height:10px;border-radius:9999px;background:${CAMERA_COLOR};border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,0.3)"></span>`,
    iconSize: [10, 10],
    iconAnchor: [5, 5],
    popupAnchor: [0, -6],
  })
}

/** A bubble's number: exact under 10,000, else rounded thousands ("43k"). */
export function countLabel(count: number): string {
  return count >= 10_000 ? `${Math.round(count / 1000)}k` : count.toLocaleString('en-US')
}

function clusterIcon(count: number): L.DivIcon {
  const size = count < 100 ? 32 : count < 1000 ? 40 : 48
  return L.divIcon({
    className: 'camera-cluster-bubble',
    html:
      `<div style="display:flex;align-items:center;justify-content:center;width:${size}px;height:${size}px;` +
      `border-radius:9999px;color:#fff;font-size:12px;font-weight:700;background:${CAMERA_COLOR};` +
      `border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35)">${countLabel(count)}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  })
}

/** One state's pins, clustered. */
function Clusters({ data }: { data: AlprCameraPoints }) {
  const map = useMap()
  useEffect(() => {
    const icon = pinIcon()
    // chunkedLoading clusters in one pass on timers, so the page stays responsive. Its timers can't be cancelled and
    // read the map, which react-leaflet may tear down first on unmount (twice in dev): guardWhileOffMap makes them no-ops
    // once the group is off its map, whatever order the cleanups run in.
    const group = L.markerClusterGroup({
      chunkedLoading: true,
      showCoverageOnHover: false,
      maxClusterRadius: 60,
      iconCreateFunction: (cluster) => clusterIcon(cluster.getChildCount()),
    })
    guardWhileOffMap(group)
    const markers: L.Marker[] = new Array(data.ids.length)
    for (let i = 0; i < data.ids.length; i++) {
      const m = L.marker([data.lat[i]!, data.lon[i]!], { icon, keyboard: false })
      const b = data.brand[i]!
      const o = data.operator[i]!
      // Built on open, so thousands of popups aren't rendered up front.
      m.bindPopup(() => cameraPopupHtml({ id: data.ids[i]!, brand: b >= 0 ? data.brands[b]! : null, operator: o >= 0 ? data.operators[o]! : null }), MAP_POPUP_OPTIONS)
      markers[i] = m
    }
    // On the map first: chunked loading runs only on a group that is on a map.
    map.addLayer(group)
    group.addLayers(markers)
    return () => {
      map.removeLayer(group)
    }
  }, [map, data])
  return null
}

/** Internals the chunked addLayers loop calls with the map (leaflet.markercluster 1.5); not public API. */
interface ClusterInternals {
  _map: L.Map | null
  _addLayer: (...a: unknown[]) => void
  _refreshClustersIcons: () => void
  _topClusterLevel: { _recursivelyAddChildrenToMap: (...a: unknown[]) => void }
  options: { chunkProgress?: (processed: number, total: number, elapsed: number) => void }
}

/**
 * A group whose map is gone (removed mid-load) skips the rest of its chunked load instead of reading a null map: each
 * marker add is skipped, and the final placement (run right after the last progress report) does nothing.
 */
function guardWhileOffMap(group: L.MarkerClusterGroup) {
  const g = group as unknown as ClusterInternals
  const add = g._addLayer
  g._addLayer = function (this: ClusterInternals, ...a: unknown[]) {
    if (this._map) add.apply(this, a)
  }
  g.options.chunkProgress = (processed, total) => {
    if (processed < total || g._map) return
    g._refreshClustersIcons = () => {}
    g._topClusterLevel._recursivelyAddChildrenToMap = () => {}
  }
}

/** A state's bubble carries its camera count, so a cluster of states shows their sum. */
interface StateMarkerOptions extends L.MarkerOptions {
  cameras: number
}

/**
 * The country: one numbered bubble per state, clustered like the pins so small neighbouring states (the Northeast) never
 * overlap: a cluster shows the states' summed count and splits as you zoom; a single state's bubble opens that state.
 */
function StateBubbles({ data, onPickState }: { data: AlprCameraStates; onPickState?: (stateCode: string) => void }) {
  const map = useMap()
  useEffect(() => {
    const group = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      iconCreateFunction: (cluster) =>
        clusterIcon(cluster.getAllChildMarkers().reduce((n, m) => n + ((m.options as StateMarkerOptions).cameras ?? 0), 0)),
    })
    for (const s of data.states) {
      const name = s.state ?? s.state_code
      const count = s.cameras.toLocaleString('en-US')
      const opts: StateMarkerOptions = { icon: clusterIcon(s.cameras), title: `${name}: ${count} cameras`, cameras: s.cameras }
      const m = L.marker([s.latitude, s.longitude], opts)
      m.bindTooltip(`${escapeHtml(name)}: ${count} cameras${onPickState ? ' · click to see them' : ''}`)
      if (onPickState) m.on('click', () => onPickState(s.state_code))
      group.addLayer(m)
    }
    map.addLayer(group)
    return () => {
      map.removeLayer(group)
    }
  }, [map, data, onPickState])
  return null
}

function FitTo({ bounds }: { bounds: L.LatLngBounds }) {
  const map = useMap()
  useEffect(() => {
    map.fitBounds(bounds, { padding: [20, 20], maxZoom: 11 })
  }, [map, bounds])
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

function Tiles() {
  return (
    <TileLayer
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · cameras: <a href="https://deflock.org/">DeFlock</a> (ODbL)'
      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
    />
  )
}

function NationalCameraMap({ scopeLabel, onPickState }: { scopeLabel: string; onPickState?: (stateCode: string) => void }) {
  const q = useQuery({ queryKey: ['alpr-cameras', 'states'], queryFn: fetchAlprCameraStates, staleTime: 30 * 60_000, retry: 1 })
  if (q.isPending) return <Status kind="loading">Loading license plate reader cameras for {scopeLabel}…</Status>
  if (q.isError)
    return (
      <Status kind="error">
        Camera counts could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void q.refetch()}>Try again</button>
      </Status>
    )
  if (!q.data.available || q.data.total === 0) return <Status kind="empty">No license plate reader cameras are mapped for {scopeLabel} yet.</Status>
  return (
    <div style={BOX} className="camera-map" data-camera-map="national" role="region" aria-label={`${q.data.total.toLocaleString('en-US')} license plate reader cameras by state, ${scopeLabel}`}>
      <MapContainer bounds={US_BOUNDS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <Tiles />
        <StateBubbles data={q.data} onPickState={onPickState} />
      </MapContainer>
    </div>
  )
}

function StateCameraMap({ stateCode, scopeLabel }: { stateCode: string; scopeLabel: string }) {
  const q = useQuery({ queryKey: ['alpr-cameras', 'points', stateCode], queryFn: () => fetchAlprCameraPoints({ state: stateCode }), staleTime: 30 * 60_000, retry: 1 })
  const bounds = useMemo(() => {
    const d = q.data
    if (!d || d.total === 0) return US_BOUNDS
    let s = 90, w = 180, n = -90, e = -180
    for (let i = 0; i < d.total; i++) {
      const la = d.lat[i]!, lo = d.lon[i]!
      if (la < s) s = la
      if (la > n) n = la
      if (lo < w) w = lo
      if (lo > e) e = lo
    }
    return L.latLngBounds([s, w], [n, e])
  }, [q.data])
  if (q.isPending) return <Status kind="loading">Loading license plate reader cameras for {scopeLabel}…</Status>
  if (q.isError)
    return (
      <Status kind="error">
        Camera locations could not be loaded right now. <button type="button" className="folio-link-btn" onClick={() => void q.refetch()}>Try again</button>
      </Status>
    )
  if (!q.data.available || q.data.total === 0) return <Status kind="empty">No license plate reader cameras are mapped for {scopeLabel} yet.</Status>
  return (
    <div style={BOX} className="camera-map" data-camera-map="state" role="region" aria-label={`Map of ${q.data.total.toLocaleString('en-US')} license plate reader cameras, ${scopeLabel}`}>
      <MapContainer bounds={US_BOUNDS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <Tiles />
        <Clusters data={q.data} />
        <FitTo bounds={bounds} />
      </MapContainer>
    </div>
  )
}

export default function CameraClusterMap({ stateCode = null, scopeLabel, onPickState }: { stateCode?: string | null; scopeLabel: string; onPickState?: (stateCode: string) => void }) {
  return stateCode ? <StateCameraMap stateCode={stateCode} scopeLabel={scopeLabel} /> : <NationalCameraMap scopeLabel={scopeLabel} onPickState={onPickState} />
}
