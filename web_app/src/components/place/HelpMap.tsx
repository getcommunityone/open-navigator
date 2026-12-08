import { useEffect, useMemo, useState } from 'react'
import { MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { type HelpResource, pinnable } from '../../api/homelessResources'
import { helpPopupHtml } from '../../lib/helpPopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { boxOf, mergeClose } from '../stance/clusterMapMath'
import { FitAndFloor, MAP_LIMITS, clusterIcon, pinIcon, toBounds } from '../stance/clusterMap'

/**
 * The one map layer of "Get help here" (#2314): the listed rows as clustered pins, nothing else. Rows are already
 * filtered by the page's one tag. A row with `location_withheld` is never drawn (see `pinnable`). Listings are a few
 * hundred at most, so they are clustered in the browser. Lazy-loaded with the section.
 */

const COLOR = '#1d6b5f'
const MIN_GAP_PX = 40

function Pins({ rows }: { rows: ReturnType<typeof pinRows> }) {
  const map = useMap()
  const [zoom, setZoom] = useState(() => map.getZoom())
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) })
  useEffect(() => {
    const layer = L.layerGroup()
    const located = rows.map((r) => {
      const p = map.latLngToLayerPoint([r.latitude, r.longitude])
      return { x: p.x, y: p.y, lat: r.latitude, lon: r.longitude, count: 1, item: r as (typeof rows)[number] | null }
    })
    for (const p of mergeClose(located, MIN_GAP_PX)) {
      if (p.count === 1 && p.item) {
        const r = p.item
        const m = L.marker([r.latitude, r.longitude], { icon: pinIcon(COLOR, '#ffffff', 12), keyboard: false, title: r.name })
        m.bindPopup(() => helpPopupHtml(r), MAP_POPUP_OPTIONS)
        layer.addLayer(m)
      } else {
        const m = L.marker([p.lat, p.lon], { icon: clusterIcon(p.count, COLOR), title: `${p.count} listings`, keyboard: false })
        m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
        layer.addLayer(m)
      }
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, rows, zoom])
  return null
}

function pinRows(items: readonly HelpResource[]) {
  return items.filter(pinnable)
}

export default function HelpMap({ items, scopeLabel }: { items: readonly HelpResource[]; scopeLabel: string }) {
  const rows = useMemo(() => pinRows(items), [items])
  const bounds = useMemo(() => {
    const b = boxOf(rows.map((r) => [r.latitude, r.longitude] as const))
    return b ? toBounds(b) : null
  }, [rows])
  if (!bounds) return null
  return (
    <div style={{ height: 'min(50vh, 380px)', width: '100%' }} data-help-map="" role="region" aria-label={`Map of help listings, ${scopeLabel}`}>
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Pins rows={rows} />
        <FitAndFloor bounds={bounds} slack={2} maxZoom={14} />
      </MapContainer>
    </div>
  )
}
