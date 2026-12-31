import { useEffect, useMemo, useState } from 'react'
import { MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { aroundPopupHtml } from '../../lib/aroundPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { itemName, type Placed } from '../../utils/aroundYou'
import { boxOf, mergeClose } from '../stance/clusterMapMath'
import { FitAndFloor, MAP_LIMITS, clusterIcon, pinIcon, toBounds } from '../stance/clusterMap'

/** The one layer the reader picked under My block (#5864): a pin a place, a line a bike path. Five hundred of a kind at most. */
const MIN_GAP_PX = 30

function Marks({ rows, color, many }: { rows: readonly Placed[]; color: string; many: string }) {
  const map = useMap()
  const [zoom, setZoom] = useState(() => map.getZoom())
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) })
  useEffect(() => {
    const layer = L.layerGroup()
    for (const r of rows)
      if (r.lines.length > 0) layer.addLayer(L.polyline(r.lines, { color, weight: 5, opacity: 0.85 }).bindPopup(() => aroundPopupHtml(r.item), MAP_POPUP_OPTIONS))
    const points = rows.filter((r) => r.lines.length === 0).map((r) => {
      const p = map.latLngToLayerPoint([r.lat, r.lon])
      return { x: p.x, y: p.y, lat: r.lat, lon: r.lon, count: 1, item: r as Placed | null }
    })
    for (const p of mergeClose(points, MIN_GAP_PX)) {
      if (p.count === 1 && p.item) {
        const r = p.item
        layer.addLayer(L.marker([r.lat, r.lon], { icon: pinIcon(color, '#ffffff', 16), keyboard: false, title: itemName(r.item) }).bindPopup(() => aroundPopupHtml(r.item), MAP_POPUP_OPTIONS))
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count, color), title: `${p.count} ${many}`, keyboard: false })
        m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
        layer.addLayer(m)
      }
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, rows, zoom, color, many])
  return null
}

export default function AroundMap({ rows, color, many, label }: { rows: readonly Placed[]; color: string; many: string; label: string }) {
  const bounds = useMemo(() => {
    const b = boxOf(rows.flatMap((r) => (r.lines.length > 0 ? r.lines.flat() : [[r.lat, r.lon] as [number, number]])))
    return b ? toBounds(b) : null
  }, [rows])
  if (!bounds) return null
  return (
    <div className="isolate h-[300px] w-full overflow-hidden rounded-xl min-[900px]:h-[380px]" data-around-map="" role="region" aria-label={label}>
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Marks rows={rows} color={color} many={many} />
        <FitAndFloor bounds={bounds} slack={2} maxZoom={16} />
      </MapContainer>
    </div>
  )
}
