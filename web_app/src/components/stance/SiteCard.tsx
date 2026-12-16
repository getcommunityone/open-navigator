import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { topicPlaceCard } from './mapLayer'
import { OSM_COPYRIGHT_URL, OSM_GEOCODING_CREDIT, SITE_STYLE, type MapSite } from './siteMarkers'
import { APPROXIMATE_LINE, addressCreditLine, capacityLines, countyLine, isApproximate, siteAddressLine, sourcesLine, statusLine } from './siteDetails'
import { googleDirectionsUrl, googleSatelliteUrl } from './siteLinks'
import { helpSiteAddress } from '../../lib/helpSitePopup'
// #2599: the card's white background, border and shadow (qcard--card) live here; never rely on a quote card loading first.
import './QuoteCard.css'

const SiteBuildingDialog = lazy(() => import('./SiteBuildingDialog'))

/**
 * #2641, #2815: for one site with coordinates, a button that opens its building in a large popup (satellite and street
 * views framed on the matched outline, with the building's facts), and two plain Google Maps links.
 */
function FromAbove({ site, initiallyOpen = false }: { site: MapSite; initiallyOpen?: boolean }) {
  const [open, setOpen] = useState(initiallyOpen)
  const sat = googleSatelliteUrl(site.latitude, site.longitude)
  const dir = googleDirectionsUrl(site.latitude, site.longitude)
  if (!sat || !dir || site.latitude == null || site.longitude == null) return null
  return (
    <div data-site-above="" style={{ marginTop: 6 }}>
      <button type="button" className="folio-link-btn" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        {site.hasStructure ? 'See the building' : 'See it from above'}
      </button>
      {open && (
        <Suspense fallback={<p className="stance-note" role="status">Loading the map…</p>}>
          <SiteBuildingDialog site={site} onClose={() => setOpen(false)} />
        </Suspense>
      )}
      <div>
        <a href={sat} target="_blank" rel="noopener noreferrer">Satellite view in Google Maps</a>{' · '}
        <a href={dir} target="_blank" rel="noopener noreferrer">Directions</a>
      </div>
    </div>
  )
}

/** #2675: one shelter's row: what the source holds (name, place, phone, website), its credit, and directions. */
function ShelterRow({ s }: { s: MapSite }) {
  const job = s.status === 'job_center'
  const place = helpSiteAddress(s)
  const dir = googleDirectionsUrl(s.latitude, s.longitude)
  const tel = s.phone ? s.phone.replace(/[^0-9+]/g, '') : ''
  return (
    <li data-site-row={s.id} data-shelter-row="" style={{ margin: '0 0 8px' }}>
      <strong>{s.name}</strong>
      {job && s.operator && <div>{s.operator}</div>}
      {place && <div>{place}</div>}
      {s.phone && <div>{tel ? <a href={`tel:${tel}`}>{s.phone}</a> : s.phone}</div>}
      {s.websiteUrl && (
        <div>
          <a href={s.websiteUrl} target="_blank" rel="noopener noreferrer">Website</a>
        </div>
      )}
      {(s.sourceName || s.attribution) && (
        <div className="stance-note" style={{ margin: 0 }}>
          {s.sourceUrl ? (
            <a href={s.sourceUrl} target="_blank" rel="noopener noreferrer">{s.sourceName ? `Source: ${s.sourceName}` : 'Source'}</a>
          ) : (
            s.sourceName && `Source: ${s.sourceName}`
          )}
          {s.attribution ? `${s.sourceName ? ' · ' : ''}${s.attribution}` : ''}
        </div>
      )}
      {job && s.geocodeSource === 'nominatim' && (
        <div className="stance-note" style={{ margin: 0 }}>
          <a href={OSM_COPYRIGHT_URL} target="_blank" rel="noopener noreferrer">{OSM_GEOCODING_CREDIT}</a>
        </div>
      )}
      {dir && (
        <div>
          <a href={dir} target="_blank" rel="noopener noreferrer">Directions</a>
        </div>
      )}
    </li>
  )
}

/**
 * The card a data center site mark opens (#2483): each site's name, operator, status, city and a link to its source,
 * leaving out any field the inventory doesn't hold. It sits in the map's existing card slot.
 */
/** `aboveOpen` (#2813, #2815, #2831): a single site opens straight into its building popup, matched building or not. */
export default function SiteCard({ sites, onClose, aboveOpen = false, openSeq = 0 }: { sites: readonly MapSite[]; onClose?: () => void; aboveOpen?: boolean; openSeq?: number }) {
  if (sites.length === 0) return null
  const jobs = sites.every((s) => s.status === 'job_center')
  const shelters = jobs || sites.every((s) => s.status === 'shelter')
  const noun = jobs ? 'job center' : shelters ? 'shelter' : 'data center site'
  return (
    <div className="map-hover-card qcard qcard--card qcard--compact site-card" data-site-card="" role="region" aria-label={sites.length === 1 ? (jobs ? 'Job center' : shelters ? 'Shelter' : 'Data center site') : `${sites.length} ${noun}s`}>
      <div className="qcard-in" style={{ display: 'block', padding: '10px 12px' }}>
        {sites.length > 1 && <p className="stance-note" style={{ marginTop: 0 }}>{sites.length} {noun}s close together</p>}
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, maxHeight: 260, overflowY: 'auto' }}>
          {sites.map((s) => {
            if (shelters) return <ShelterRow key={s.id} s={s} />
            const status = s.status && s.status in SITE_STYLE ? SITE_STYLE[s.status as keyof typeof SITE_STYLE].words : s.status
            const county = countyLine(s.county)
            const statusText = statusLine(s.status, s.statusAsOf)
            const line = [s.operator, statusText ?? status, s.city, county].filter(Boolean).join(' · ')
            const capacity = capacityLines(s.capacityMwPlanned, s.capacityMwOperational).join(' · ')
            const reported = sourcesLine(s.sourceCount)
            // #3482: the street address under the name; a looked-up one reads "Near ..." and carries its credit.
            const address = siteAddressLine(s.address, s.addressApproximate)
            const addressCredit = s.addressApproximate ? addressCreditLine(s.addressSource) : null
            return (
              <li key={s.id} data-site-row={s.id} style={{ margin: '0 0 8px' }}>
                <strong>{s.name}</strong>
                {address && <div data-site-address="">{address}</div>}
                {line && <div>{line}</div>}
                {capacity && <div data-site-capacity="">{capacity}</div>}
                {isApproximate(s.coordinatePrecision) && <div data-site-approximate="">{APPROXIMATE_LINE}</div>}
                {reported && (
                  <div data-site-sources="">
                    {s.sourceUrl ? (
                      <a href={s.sourceUrl} target="_blank" rel="noopener noreferrer">{reported}</a>
                    ) : (
                      reported
                    )}
                  </div>
                )}
                {s.sourceUrl && !reported && (
                  <a href={s.sourceUrl} target="_blank" rel="noopener noreferrer">
                    {s.sourceName ? `Source: ${s.sourceName}` : 'Source'}
                  </a>
                )}
                {addressCredit && <div className="stance-note" style={{ margin: 0 }} data-address-credit="">{addressCredit}</div>}
                {sites.length === 1 && <FromAbove key={`${s.id}-${openSeq}`} site={s} initiallyOpen={aboveOpen} />}
              </li>
            )
          })}
        </ul>
        {onClose && (
          <button type="button" className="map-hover-close" aria-label="Close this card" onClick={onClose}>
            <span aria-hidden="true">×</span>
          </button>
        )}
      </div>
    </div>
  )
}

/** A map's site card state: hover shows it, a click or Enter keeps it until closed. */
export function useSiteCard() {
  const [picked, setPicked] = useState<MapSite[] | null>(null)
  const [hovered, setHovered] = useState<MapSite[] | null>(null)
  const close = useCallback(() => {
    setPicked(null)
    setHovered(null)
  }, [])
  return {
    sites: hovered ?? picked,
    pick: useCallback((s: MapSite[]) => setPicked(s), []),
    hover: useCallback((s: MapSite[] | null) => setHovered(s), []),
    close,
  }
}

/**
 * #3979: the places the left column may show for this topic. A card opened on another topic is dropped,
 * and the map's own card state is cleared so it does not come back if the reader returns.
 */
export function useTopicPlaceSites(slug: string | null | undefined, card: { sites: readonly MapSite[] | null; close: () => void }): readonly MapSite[] | null {
  const { sites, close } = card
  const shown = topicPlaceCard(slug, sites)
  useEffect(() => {
    if (sites && shown == null) close()
  }, [slug, sites, close, shown])
  return shown
}
