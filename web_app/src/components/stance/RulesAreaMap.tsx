import { useEffect, useMemo } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { RuleArea, RulePlace } from '../../api/rentalRules'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { ruleAreaPopupHtml } from '../../lib/ruleAreaPopup'
import { FitAndFloor, MAP_LIMITS } from './clusterMap'
import { ruleColor } from './ruleColors'

/**
 * The areas of a place's rental rules on a street map (#3102): zones inside a city are too small for the county shapes,
 * and a reader looks for their own street. A click opens the rule and the section it comes from. Lazy-loaded.
 */
function layerOf(a: RuleArea, popupWidth: number): L.GeoJSON {
  return L.geoJSON(a.geometry as unknown as GeoJSON.Geometry, {
    style: { fillColor: ruleColor(a.palette_key), fillOpacity: 0.6, color: '#1f2937', weight: 0.75, opacity: 0.6 },
  }).bindPopup(() => ruleAreaPopupHtml(a), { ...MAP_POPUP_OPTIONS, maxWidth: popupWidth })
}

function Areas({ areas }: { areas: readonly RuleArea[] }) {
  const map = useMap()
  useEffect(() => {
    // The card fits a phone's narrow map: its width plus the popup's own margins and the pan padding.
    const popupWidth = Math.max(160, Math.min(300, map.getSize().x - 130))
    const group = L.layerGroup(areas.map((a) => layerOf(a, popupWidth))).addTo(map)
    return () => {
      group.remove()
    }
  }, [map, areas])
  return null
}

export default function RulesAreaMap({ places, scopeLabel }: { places: readonly RulePlace[]; scopeLabel: string }) {
  const areas = useMemo(() => places.flatMap((p) => p.areas.filter((a) => a.geometry)), [places])
  // Open where the rules differ street by street (downtown, the historic districts); at whole-city zoom those are specks.
  const bounds = useMemo(() => {
    const small = areas.filter((a) => a.area_kind !== 'rest_of_city')
    const b = L.latLngBounds([])
    for (const a of small.length > 0 ? small : areas) b.extend(L.geoJSON(a.geometry as unknown as GeoJSON.Geometry).getBounds())
    return b
  }, [areas])
  if (!bounds.isValid()) return null
  return (
    <div style={{ height: 'min(70vh, 560px)', width: '100%', position: 'relative' }} data-rules-map="" role="region" aria-label={`Map of short-term rental rules, ${scopeLabel}`}>
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Areas areas={areas} />
        <FitAndFloor bounds={bounds} maxZoom={14} slack={4} />
      </MapContainer>
    </div>
  )
}
