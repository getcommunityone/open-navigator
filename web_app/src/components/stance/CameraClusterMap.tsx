import { useEffect, useMemo } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import { fetchAlprCameraPoints, type AlprCameraPoints } from '../../api/alprCameras'
import { cameraPopupHtml } from '../../lib/cameraPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { CAMERA_COLOR } from './cameraColor'

/**
 * License plate reader cameras as clustered pins (#2229), the data explorer's approach (`PlaceClusterMap`): one Leaflet
 * markercluster group, a bubble with the real count where pins crowd, single pins when zoomed in. Every pin is a camera
 * DeFlock mapped on OpenStreetMap; nothing is invented. Lazy-loaded so Leaflet only ships when the layer is picked.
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

function clusterIcon(count: number): L.DivIcon {
  const size = count < 100 ? 32 : count < 1000 ? 40 : 48
  const label = count >= 10_000 ? `${Math.round(count / 1000)}k` : count.toLocaleString()
  return L.divIcon({
    className: 'camera-cluster-bubble',
    html:
      `<div style="display:flex;align-items:center;justify-content:center;width:${size}px;height:${size}px;` +
      `border-radius:9999px;color:#fff;font-size:12px;font-weight:700;background:${CAMERA_COLOR};` +
      `border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35)">${label}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  })
}

function Clusters({ data }: { data: AlprCameraPoints }) {
  const map = useMap()
  useEffect(() => {
    const icon = pinIcon()
    const group = L.markerClusterGroup({
      chunkedLoading: true,
      showCoverageOnHover: false,
      maxClusterRadius: 60,
      iconCreateFunction: (cluster) => clusterIcon(cluster.getChildCount()),
    })
    const markers: L.Marker[] = new Array(data.ids.length)
    for (let i = 0; i < data.ids.length; i++) {
      const m = L.marker([data.lat[i]!, data.lon[i]!], { icon, keyboard: false })
      const b = data.brand[i]!
      const o = data.operator[i]!
      // Built on open, so 148,000 popups aren't rendered up front.
      m.bindPopup(() => cameraPopupHtml({ id: data.ids[i]!, brand: b >= 0 ? data.brands[b]! : null, operator: o >= 0 ? data.operators[o]! : null }), MAP_POPUP_OPTIONS)
      markers[i] = m
    }
    group.addLayers(markers)
    map.addLayer(group)
    return () => {
      map.removeLayer(group)
      group.clearLayers()
    }
  }, [map, data])
  return null
}

function FitTo({ bounds }: { bounds: L.LatLngBounds }) {
  const map = useMap()
  useEffect(() => {
    map.fitBounds(bounds, { padding: [20, 20], maxZoom: 11 })
  }, [map, bounds])
  return null
}

export default function CameraClusterMap({ stateCode = null, scopeLabel }: { stateCode?: string | null; scopeLabel: string }) {
  const q = useQuery({
    queryKey: ['alpr-cameras', 'points', stateCode ?? 'all'],
    queryFn: () => fetchAlprCameraPoints(stateCode ? { state: stateCode } : {}),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  const bounds = useMemo(() => {
    const d = q.data
    if (!stateCode || !d || d.total === 0) return US_BOUNDS
    let s = 90, w = 180, n = -90, e = -180
    for (let i = 0; i < d.total; i++) {
      const la = d.lat[i]!, lo = d.lon[i]!
      if (la < s) s = la
      if (la > n) n = la
      if (lo < w) w = lo
      if (lo > e) e = lo
    }
    return L.latLngBounds([s, w], [n, e])
  }, [q.data, stateCode])

  const box = { height: 'min(70vh, 560px)', width: '100%' } as const
  if (q.isPending) return <div style={box} className="camera-map camera-map--loading" role="status" aria-live="polite">Loading license plate reader cameras for {scopeLabel}…</div>
  if (q.isError)
    return (
      <div style={box} className="camera-map camera-map--error" role="alert">
        Camera locations could not be loaded right now.{' '}
        <button type="button" className="folio-link-btn" onClick={() => void q.refetch()}>Try again</button>
      </div>
    )
  if (!q.data.available || q.data.total === 0)
    return <div style={box} className="camera-map camera-map--empty" data-camera-empty="">No license plate reader cameras are mapped for {scopeLabel} yet.</div>

  return (
    <div style={box} className="camera-map" data-camera-map="" aria-label={`Map of ${q.data.total.toLocaleString()} license plate reader cameras, ${scopeLabel}`} role="region">
      <MapContainer bounds={US_BOUNDS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · cameras: <a href="https://deflock.org/">DeFlock</a> (ODbL)'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Clusters data={q.data} />
        <FitTo bounds={bounds} />
      </MapContainer>
    </div>
  )
}
