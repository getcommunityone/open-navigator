import { useState } from 'react'
import { SITE_STYLE, type MapSite } from './siteMarkers'
// #2599: the card's white background, border and shadow (qcard--card) live here; never rely on a quote card loading first.
import './QuoteCard.css'

/**
 * The card a data center site mark opens (#2483): each site's name, operator, status, city and a link to its source,
 * leaving out any field the inventory doesn't hold. It sits in the map's existing card slot.
 */
export default function SiteCard({ sites, onClose }: { sites: readonly MapSite[]; onClose?: () => void }) {
  if (sites.length === 0) return null
  return (
    <div className="map-hover-card qcard qcard--card qcard--compact site-card" data-site-card="" role="region" aria-label={sites.length === 1 ? 'Data center site' : `${sites.length} data center sites`}>
      <div className="qcard-in" style={{ display: 'block', padding: '10px 12px' }}>
        {sites.length > 1 && <p className="stance-note" style={{ marginTop: 0 }}>{sites.length} data center sites close together</p>}
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, maxHeight: 260, overflowY: 'auto' }}>
          {sites.map((s) => {
            const status = s.status && s.status in SITE_STYLE ? SITE_STYLE[s.status as keyof typeof SITE_STYLE].words : s.status
            const line = [s.operator, status, s.city].filter(Boolean).join(' · ')
            return (
              <li key={s.id} data-site-row={s.id} style={{ margin: '0 0 8px' }}>
                <strong>{s.name}</strong>
                {line && <div>{line}</div>}
                {s.sourceUrl && (
                  <a href={s.sourceUrl} target="_blank" rel="noopener noreferrer">
                    {s.sourceName ? `Source: ${s.sourceName}` : 'Source'}
                  </a>
                )}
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
  return {
    sites: hovered ?? picked,
    pick: (s: MapSite[]) => setPicked(s),
    hover: (s: MapSite[] | null) => setHovered(s),
    close: () => {
      setPicked(null)
      setHovered(null)
    },
  }
}
