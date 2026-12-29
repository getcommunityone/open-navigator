// A street map in the Topic map (#5525): the addresses of one meeting's clips, numbered as in the list under it, or just
// the town when no clip has one. Lazy-loaded with its tab.
import { useEffect, useMemo } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { boxOf } from '../../stance/clusterMapMath'
import { FitAndFloor, MAP_LIMITS, pinIcon, toBounds } from '../../stance/clusterMap'
import { PIN_COLOR, PIN_CURRENT } from './mapColors'
import type { MapPin } from '../../../utils/reelMap'

const SIZE = 30
/** Degrees each way around a town's own point: about 7 miles, so the town and its neighbours show. */
const AROUND = 0.1

function numbered(pin: MapPin, on: boolean): L.DivIcon {
  return L.divIcon({
    className: 'map-pin-round',
    html:
      `<div class="map-pin-round" style="display:flex;align-items:center;justify-content:center;width:${SIZE}px;height:${SIZE}px;border-radius:9999px;` +
      `background:${on ? PIN_CURRENT : PIN_COLOR};color:${on ? '#1c1917' : '#ffffff'};font-size:14px;font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.5)">${pin.n}</div>`,
    iconSize: [SIZE, SIZE],
    iconAnchor: [SIZE / 2, SIZE / 2],
  })
}

interface Props {
  town: string
  currentId: string
  /** Empty: only the town is drawn. */
  pins: readonly MapPin[]
  /** The town's own point, drawn when there are no pins. */
  townAt: readonly [number, number] | null
  onPick: (pin: MapPin) => void
}

function Marks({ pins, currentId, onPick, town, townAt }: Props) {
  const map = useMap()
  useEffect(() => {
    const layer = L.layerGroup()
    if (pins.length === 0 && townAt) {
      layer.addLayer(L.marker([townAt[0], townAt[1]], { icon: pinIcon(PIN_COLOR, '#ffffff', 22), title: town, alt: town, interactive: false, keyboard: false }))
    }
    for (const p of pins) {
      const on = p.moments.some((m) => m.event_decision_id === currentId)
      const marker = L.marker([p.latitude, p.longitude], { icon: numbered(p, on), title: `${p.n}. ${p.label}`, alt: `${p.n}. ${p.label}`, keyboard: true, zIndexOffset: on ? 1000 : 0 })
      marker.on('click', () => onPick(p))
      marker.on('keypress', (e) => {
        if ((e as L.LeafletKeyboardEvent).originalEvent.key === 'Enter') onPick(p)
      })
      layer.addLayer(marker)
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, pins, currentId, onPick, town, townAt])
  return null
}

export default function StreetMap(props: Props) {
  const { pins, town, townAt } = props
  const bounds = useMemo(() => {
    const b = boxOf(pins.map((p) => [p.latitude, p.longitude] as const))
    if (b) return toBounds(b)
    return townAt ? toBounds([townAt[0] - AROUND, townAt[1] - AROUND, townAt[0] + AROUND, townAt[1] + AROUND]) : null
  }, [pins, townAt])
  if (!bounds) return null
  return (
    <div className="h-[min(38vh,300px)] w-full overflow-hidden rounded-lg" role="region" aria-label={`Street map of ${town}`}>
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Marks {...props} />
        <FitAndFloor bounds={bounds} slack={3} maxZoom={15} />
      </MapContainer>
    </div>
  )
}
