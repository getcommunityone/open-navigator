import type { MapSite } from './siteMarkers'
import { JOB_SOURCE_NAME, JOB_SOURCE_URL, OSM_COPYRIGHT_URL, OSM_GEOCODING_CREDIT } from './siteMarkers'

/**
 * The credit under the Job centers layer (#2709): the Department of Labor file, and, when any center drawn was placed by
 * OpenStreetMap's geocoder, "Geocoding © OpenStreetMap contributors" linked to its copyright page (ODbL).
 */
export default function SiteCreditLine({ sites }: { sites: readonly MapSite[] }) {
  if (!sites.some((s) => s.status === 'job_center')) return null
  const osm = sites.some((s) => s.geocodeSource === 'nominatim')
  return (
    <span data-site-credit="">
      Job centers: <a href={JOB_SOURCE_URL} target="_blank" rel="noopener noreferrer">{JOB_SOURCE_NAME}</a>.
      {osm && (
        <>
          {' '}
          <a href={OSM_COPYRIGHT_URL} target="_blank" rel="noopener noreferrer">{OSM_GEOCODING_CREDIT}</a>.
        </>
      )}
    </span>
  )
}
