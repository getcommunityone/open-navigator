import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { GeoJSON, MapContainer, Marker, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import type { GeoJsonObject } from 'geojson'
import 'leaflet/dist/leaflet.css'
import { useQuery } from '@tanstack/react-query'
import { fetchDataCenterSiteStructure } from '../../api/dataCenters'
import { SITE_INK, type MapSite } from './siteMarkers'
import { APPROXIMATE_LINE, addressCreditLine, buildingFactLines, capacityLines, countyLine, isApproximate, outlineCreditLine, outlineLine, siteAddressLine, sourcesLine, statusLine } from './siteDetails'
import { ESRI_ATTRIBUTION, ESRI_IMAGERY_URL, googleDirectionsUrl, googleSatelliteUrl } from './siteLinks'
import { OUTLINE_FILL, OUTLINE_STROKE } from './siteStreet'

/**
 * #2815: one data center's building in a large popup. The map frames the matched USA Structures outline (or the point at
 * zoom 18 without one), on Satellite (Esri World Imagery) or Street map (OpenStreetMap). Beside it: what the registry
 * holds about the site and what USA Structures holds about the building, each line shown only when known. Rendered in a
 * portal, so the site card's scroll can't clip it. Closes on Esc, the × or a click outside. Lazy-loaded by SiteCard.
 */

type View = 'satellite' | 'street'
const PIN = L.divIcon({ className: '', html: `<span style="display:block;width:14px;height:14px;border-radius:50%;background:${SITE_INK};border:2px solid #fff;box-shadow:0 0 3px rgba(0,0,0,.6)"></span>`, iconSize: [14, 14], iconAnchor: [7, 7] })
const OSM_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
// Yellow reads on the photo; the street map uses the street drill's amber (#2813).
const OUTLINE_ON: Record<View, L.PathOptions> = {
  satellite: { color: '#ffd400', weight: 3, fillColor: '#ffd400', fillOpacity: 0.12 },
  street: { color: OUTLINE_STROKE, weight: 3, fillColor: OUTLINE_FILL, fillOpacity: 0.45 },
}

/** Frames the outline with room around it, once per building. */
function Frame({ bounds }: { bounds: L.LatLngBounds | null }) {
  const map = useMap()
  useEffect(() => {
    if (bounds?.isValid()) map.fitBounds(bounds, { padding: [40, 40], maxZoom: 19 })
  }, [map, bounds])
  return null
}

export default function SiteBuildingDialog({ site, onClose }: { site: MapSite; onClose: () => void }) {
  const [view, setView] = useState<View>('satellite')
  const box = useRef<HTMLDivElement>(null)
  const { data: structure, isLoading } = useQuery({
    queryKey: ['data-centers', 'site-structure', site.id],
    queryFn: () => fetchDataCenterSiteStructure(site.id),
    enabled: Boolean(site.hasStructure),
    staleTime: Infinity,
    retry: 0,
  })
  const bounds = useMemo(() => (structure?.footprint ? L.geoJSON(structure.footprint as never).getBounds() : null), [structure])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    box.current?.focus()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
    }
  }, [onClose])
  if (site.latitude == null || site.longitude == null) return null
  const lat = site.latitude
  const lng = site.longitude
  const facts = [site.operator, statusLine(site.status, site.statusAsOf), site.city, countyLine(site.county)].filter(Boolean) as string[]
  const capacity = capacityLines(site.capacityMwPlanned, site.capacityMwOperational)
  const building = structure ? buildingFactLines(structure.square_feet, structure.height_m) : []
  const reported = sourcesLine(site.sourceCount)
  const sat = googleSatelliteUrl(lat, lng)
  const dir = googleDirectionsUrl(lat, lng)
  return createPortal(
    <div className="site-building-backdrop" data-site-building-dialog="" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={box} className="site-building-box" role="dialog" aria-modal="true" aria-label={`The building at ${site.name}`} tabIndex={-1}>
        <div className="site-building-map">
          <div className="site-building-views" role="group" aria-label="Map view">
            {(['satellite', 'street'] as const).map((v) => (
              <button key={v} type="button" data-building-view={v} aria-pressed={view === v} onClick={() => setView(v)}>
                {v === 'satellite' ? 'Satellite' : 'Street map'}
              </button>
            ))}
          </div>
          <MapContainer center={[lat, lng]} zoom={18} maxZoom={19} scrollWheelZoom style={{ height: '100%', width: '100%' }}>
            {view === 'satellite' ? <TileLayer key="sat" attribution={ESRI_ATTRIBUTION} url={ESRI_IMAGERY_URL} maxZoom={19} /> : <TileLayer key="osm" attribution={OSM_ATTRIBUTION} url={OSM_URL} maxZoom={19} />}
            {structure?.footprint && <GeoJSON key={`${structure.data_center_site_id}-${view}`} data={structure.footprint as unknown as GeoJsonObject} style={OUTLINE_ON[view]} attribution={structure.attribution ?? undefined} />}
            <Marker position={[lat, lng]} icon={PIN} />
            <Frame bounds={bounds} />
          </MapContainer>
        </div>
        <div className="site-building-facts">
          <h2>{site.name}</h2>
          {/* #3482: the address under the name; a looked-up one reads "Near ..." with its credit. */}
          {siteAddressLine(site.address, site.addressApproximate) && <p data-site-address="">{siteAddressLine(site.address, site.addressApproximate)}</p>}
          {site.addressApproximate && addressCreditLine(site.addressSource) && <p className="stance-note" data-address-credit="">{addressCreditLine(site.addressSource)}</p>}
          {facts.length > 0 && <p>{facts.join(' · ')}</p>}
          {capacity.length > 0 && <p data-site-capacity="">{capacity.join(' · ')}</p>}
          {isApproximate(site.coordinatePrecision) && <p>{APPROXIMATE_LINE}</p>}
          {site.hasStructure && isLoading && <p className="stance-note" role="status">Loading the building outline…</p>}
          {structure && (
            <div data-building-facts="">
              <h3>The building</h3>
              <p>{outlineLine(site.status, structure.match_method, structure.distance_m)}</p>
              {building.map((b) => <p key={b}>{b}</p>)}
              <p className="stance-note" data-outline-credit="">{outlineCreditLine(structure.attribution, structure.license)}</p>
            </div>
          )}
          {!site.hasStructure && (
            <div data-building-none="">
              <h3>The building</h3>
              <p>We couldn't match a building to this site, so the map shows the point the source reported. Use the satellite view to look around it.</p>
            </div>
          )}
          {reported ? (
            <p>{site.sourceUrl ? <a href={site.sourceUrl} target="_blank" rel="noopener noreferrer">{reported}</a> : reported}</p>
          ) : site.sourceUrl ? (
            <p><a href={site.sourceUrl} target="_blank" rel="noopener noreferrer">{site.sourceName ? `Source: ${site.sourceName}` : 'Source'}</a></p>
          ) : null}
          <p>
            {sat && <a href={sat} target="_blank" rel="noopener noreferrer">Satellite view in Google Maps</a>}
            {sat && dir && ' · '}
            {dir && <a href={dir} target="_blank" rel="noopener noreferrer">Directions</a>}
          </p>
        </div>
        <button type="button" className="site-building-close" aria-label="Close" onClick={onClose}>×</button>
      </div>
    </div>,
    document.body,
  )
}
