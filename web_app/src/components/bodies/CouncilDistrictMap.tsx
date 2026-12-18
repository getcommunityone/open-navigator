import { useEffect, useMemo } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import './CouncilDistrictMap.css'
import type { CouncilDistrict } from '../../lib/councilDistricts'
import { FitAndFloor, MAP_LIMITS } from '../stance/clusterMap'
import { DISTRICT_COLORS } from './councilDistrictColors'

export interface PickedPoint {
  lat: number
  lon: number
}

/** Every district with its number on it; the picked one filled darker. A tap anywhere hands the point back. */
function Districts({ districts, pickedId, point, onPick }: { districts: readonly CouncilDistrict[]; pickedId: string | null; point: PickedPoint | null; onPick: (p: PickedPoint) => void }) {
  const map = useMap()
  useEffect(() => {
    const group = L.layerGroup(
      districts.map((d) => {
        const picked = d.council_district_id === pickedId
        const shape = L.geoJSON(d.geometry as GeoJSON.Geometry, {
          style: {
            fillColor: picked ? DISTRICT_COLORS.picked : DISTRICT_COLORS.district,
            fillOpacity: picked ? 0.45 : 0.18,
            color: DISTRICT_COLORS.edge,
            weight: picked ? 2.5 : 1.25,
            opacity: 0.9,
          },
        })
        // The number sits on a point inside the district (the database's ST_PointOnSurface).
        const label = L.tooltip({ permanent: true, direction: 'center', className: 'council-district-label' })
          .setLatLng([d.label_lat, d.label_lon])
          .setContent(String(d.district_number ?? d.district_label))
        return L.layerGroup([shape, label])
      }),
    ).addTo(map)
    const marker = point
      ? L.circleMarker([point.lat, point.lon], { radius: 7, color: '#ffffff', weight: 2, fillColor: DISTRICT_COLORS.point, fillOpacity: 1 }).addTo(map)
      : null
    return () => {
      group.remove()
      marker?.remove()
    }
  }, [map, districts, pickedId, point])
  useEffect(() => {
    const click = (e: L.LeafletMouseEvent) => onPick({ lat: e.latlng.lat, lon: e.latlng.lng })
    map.on('click', click)
    return () => {
      map.off('click', click)
    }
  }, [map, onPick])
  useEffect(() => {
    if (point) map.panTo([point.lat, point.lon])
  }, [map, point])
  return null
}

/** The district map (#4218). Lazy-loaded with Leaflet. */
export default function CouncilDistrictMap({
  districts,
  pickedId,
  point,
  onPick,
  placeName,
}: {
  districts: readonly CouncilDistrict[]
  pickedId: string | null
  point: PickedPoint | null
  onPick: (p: PickedPoint) => void
  placeName: string
}) {
  const bounds = useMemo(() => {
    const b = L.latLngBounds([])
    for (const d of districts) b.extend(L.geoJSON(d.geometry as GeoJSON.Geometry).getBounds())
    return b
  }, [districts])
  // Open on the town, where the districts' centres sit: a district that reaches far out (Tuscaloosa's runs up the lake)
  // would otherwise shrink the streets to specks. The reader can still zoom out to the whole of it.
  const focus = useMemo(() => {
    const centres = L.latLngBounds([])
    for (const d of districts) centres.extend([d.label_lat, d.label_lon])
    return centres.isValid() ? centres.pad(0.35) : null
  }, [districts])
  if (!bounds.isValid()) return null
  return (
    <div
      style={{ height: 'min(60vh, 460px)', width: '100%', position: 'relative', cursor: 'crosshair' }}
      data-testid="council-district-map"
      role="region"
      aria-label={`Map of ${placeName} council districts. Tap a spot to see its district.`}
    >
      <MapContainer bounds={bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Districts districts={districts} pickedId={pickedId} point={point} onPick={onPick} />
        <FitAndFloor bounds={focus ?? bounds} maxZoom={14} slack={3} />
      </MapContainer>
    </div>
  )
}
