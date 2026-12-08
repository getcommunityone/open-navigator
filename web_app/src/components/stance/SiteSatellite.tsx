import { MapContainer, Marker, TileLayer } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { ESRI_ATTRIBUTION, ESRI_IMAGERY_URL } from './siteLinks'

const PIN = L.divIcon({ className: '', html: '<span style="display:block;width:16px;height:16px;border-radius:50%;background:#354F52;border:2px solid #fff;box-shadow:0 0 3px rgba(0,0,0,.6)"></span>', iconSize: [16, 16], iconAnchor: [8, 8] })

/** Esri World Imagery centred on one site at zoom 18 (#2641). Lazy-loaded by SiteCard, so Leaflet stays out of the story's bundle. */
export default function SiteSatellite({ lat, lng, name }: { lat: number; lng: number; name: string }) {
  return (
    <div data-site-satellite="" role="region" aria-label={`Satellite view of ${name}`} style={{ height: 200, width: '100%', marginTop: 6 }}>
      <MapContainer center={[lat, lng]} zoom={18} maxZoom={19} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution={ESRI_ATTRIBUTION} url={ESRI_IMAGERY_URL} maxZoom={19} />
        <Marker position={[lat, lng]} icon={PIN} />
      </MapContainer>
    </div>
  )
}
