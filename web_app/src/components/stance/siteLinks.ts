/** Plain links for one data center site with coordinates (#2641). Never build one without both numbers. */
const ok = (lat: number | null | undefined, lng: number | null | undefined): lat is number =>
  typeof lat === 'number' && typeof lng === 'number' && Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180

export function googleSatelliteUrl(lat: number | null | undefined, lng: number | null | undefined): string | null {
  return ok(lat, lng) ? `https://www.google.com/maps/@?api=1&map_action=map&center=${lat},${lng}&zoom=18&basemap=satellite` : null
}

export function googleDirectionsUrl(lat: number | null | undefined, lng: number | null | undefined): string | null {
  return ok(lat, lng) ? `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}` : null
}

export const ESRI_IMAGERY_URL = 'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
export const ESRI_ATTRIBUTION = 'Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community'
