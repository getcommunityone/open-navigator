import { useEffect, useState } from 'react'
import { GeoJSON, MapContainer, Marker, TileLayer } from 'react-leaflet'
import L from 'leaflet'
import type { GeoJsonObject } from 'geojson'
import 'leaflet/dist/leaflet.css'
import { fetchDataCenterSiteStructure, type DataCenterSiteStructure } from '../../api/dataCenters'
import { OUTLINE_CREDIT, outlineLine } from './siteDetails'
import { ESRI_ATTRIBUTION, ESRI_IMAGERY_URL } from './siteLinks'

const PIN = L.divIcon({ className: '', html: '<span style="display:block;width:16px;height:16px;border-radius:50%;background:#354F52;border:2px solid #fff;box-shadow:0 0 3px rgba(0,0,0,.6)"></span>', iconSize: [16, 16], iconAnchor: [8, 8] })

/**
 * Esri World Imagery centred on one site at zoom 18 (#2641), with the matched building outline when there is one (#2663).
 * Lazy-loaded by SiteCard, so Leaflet stays out of the story's bundle.
 */
export default function SiteSatellite({ lat, lng, name, siteId, status, hasStructure }: { lat: number; lng: number; name: string; siteId?: string; status?: string | null; hasStructure?: boolean }) {
  const [structure, setStructure] = useState<DataCenterSiteStructure | null>(null)
  useEffect(() => {
    if (!hasStructure || !siteId) return
    let live = true
    fetchDataCenterSiteStructure(siteId)
      .then((s) => live && setStructure(s))
      .catch(() => live && setStructure(null))
    return () => {
      live = false
    }
  }, [siteId, hasStructure])
  return (
    <div>
      <div data-site-satellite="" role="region" aria-label={`Satellite view of ${name}`} style={{ height: 200, width: '100%', marginTop: 6 }}>
        <MapContainer center={[lat, lng]} zoom={18} maxZoom={19} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
          <TileLayer attribution={ESRI_ATTRIBUTION} url={ESRI_IMAGERY_URL} maxZoom={19} />
          {structure && <GeoJSON key={structure.data_center_site_id} data={structure.footprint as unknown as GeoJsonObject} style={{ color: '#ffd400', weight: 2, fillOpacity: 0.08 }} />}
          <Marker position={[lat, lng]} icon={PIN} />
        </MapContainer>
      </div>
      {structure && (
        <p className="stance-note" data-site-outline="" style={{ margin: '4px 0 0' }}>
          {outlineLine(status, structure.match_method, structure.distance_m)}. <span>{OUTLINE_CREDIT}</span>
        </p>
      )}
    </div>
  )
}
