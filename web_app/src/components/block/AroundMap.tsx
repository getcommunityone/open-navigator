import { useEffect, useMemo, useState } from 'react'
import { MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { aroundPopupHtml } from '../../lib/aroundPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { itemName, type Placed } from '../../utils/aroundYou'
import { fromHome, milesFrom, type Home } from '../../utils/savedHome'
import { boxOf, mergeClose } from '../stance/clusterMapMath'
import { homeIcon } from './homePin'
import { FitAndFloor, MAP_LIMITS, clusterIcon, pinIcon, toBounds } from '../stance/clusterMap'

/** The one layer the reader picked under My block (#5864): a pin a place, a line a bike path. Five hundred of a kind at most. */
const MIN_GAP_PX = 30

function Marks({ rows, color, many, home }: { rows: readonly Placed[]; color: string; many: string; home: Home | null }) {
  const map = useMap()
  const [zoom, setZoom] = useState(() => map.getZoom())
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) })
  useEffect(() => {
    const layer = L.layerGroup()
    const popup = (r: Placed) => () => aroundPopupHtml(r.item, home ? fromHome(milesFrom(home, r)) : undefined)
    for (const r of rows)
      if (r.lines.length > 0) layer.addLayer(L.polyline(r.lines, { color, weight: 5, opacity: 0.85 }).bindPopup(popup(r), MAP_POPUP_OPTIONS))
    const points = rows.filter((r) => r.lines.length === 0).map((r) => {
      const p = map.latLngToLayerPoint([r.lat, r.lon])
      return { x: p.x, y: p.y, lat: r.lat, lon: r.lon, count: 1, item: r as Placed | null }
    })
    for (const p of mergeClose(points, MIN_GAP_PX)) {
      if (p.count === 1 && p.item) {
        const r = p.item
        layer.addLayer(L.marker([r.lat, r.lon], { icon: pinIcon(color, '#ffffff', 16), keyboard: false, title: itemName(r.item) }).bindPopup(popup(r), MAP_POPUP_OPTIONS))
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count, color), title: `${p.count} ${many}`, keyboard: false })
        m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
        layer.addLayer(m)
      }
    }
    if (home) layer.addLayer(L.marker([home.lat, home.lon], { icon: homeIcon(), title: 'Your home', alt: 'Your home', keyboard: false, interactive: false, zIndexOffset: 1000 }))
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, rows, zoom, color, many, home])
  return null
}

export default function AroundMap({ rows, color, many, label, home = null }: { rows: readonly Placed[]; color: string; many: string; label: string; /** Shown too, so the reader sees how near each place is. */ home?: Home | null }) {
  const bounds = useMemo(() => {
    const spots = rows.flatMap((r) => (r.lines.length > 0 ? r.lines.flat() : [[r.lat, r.lon] as [number, number]]))
    const b = boxOf(home ? [...spots, [home.lat, home.lon]] : spots)
    // A little room with a home on it: the zoom buttons would cover a pin in the corner of a phone's map.
    return b ? toBounds(b).pad(home ? 0.22 : 0) : null
  }, [rows, home])
  if (!bounds) return null
  return (
    <div className="isolate h-[300px] w-full overflow-hidden rounded-xl min-[900px]:h-[380px]" data-around-map="" role="region" aria-label={label}>
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Marks rows={rows} color={color} many={many} home={home} />
        <FitAndFloor bounds={bounds} slack={2} maxZoom={16} />
      </MapContainer>
    </div>
  )
}
