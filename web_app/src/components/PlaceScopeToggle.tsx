import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import type { HomeSection } from '../hooks/useSectionReached'
import { headerPlaceLabel, type HeaderPlace } from '../utils/headerPlace'

/** The header's menu: where each item goes, and which one is lit. */
export interface SectionNav {
  current: HomeSection | null
  href: (section: HomeSection) => string
  go: (section: HomeSection) => (event: MouseEvent<HTMLAnchorElement>) => void
}

/**
 * The header's `Feed | Reels | Your Town | Maps` menu items (#1331, #5385), the same on desktop and phones. With a town known,
 * the middle one is named after it and ▾ changes it.
 */
export function PlaceScopeToggle({ town, onPickPlace, nav }: { town: HeaderPlace | null; onPickPlace: () => void; nav: SectionNav }) {
  const lit = (section: HomeSection) => (nav.current === section ? 'true' : undefined)
  const name = headerPlaceLabel(town)
  const item = (section: 'feed' | 'reels' | 'maps', label: string) => (
    <Link to={nav.href(section)} onClick={nav.go(section)} className="sh-ptoggle-btn" data-side={section} aria-current={lit(section)}>
      {label}
    </Link>
  )
  return (
    <div className="sh-ptoggle" role="group" aria-label="Feed, Reels, Your Town or Maps" data-testid="header-place-toggle">
      {item('feed', 'Feed')}
      {item('reels', 'Reels')}
      {/* One item: the underline covers the name and its ▾. */}
      <span className="sh-ptoggle-town" data-active={nav.current === 'town' ? '' : undefined}>
        <Link
          to={nav.href('town')}
          onClick={nav.go('town')}
          className="sh-ptoggle-btn"
          data-side="place"
          aria-current={lit('town')}
          title={name ? `Your Town: ${name}` : 'Your Town'}
        >
          <span aria-hidden="true">📍</span>
          <span className="sh-ptoggle-text">{name || 'Your Town'}</span>
        </Link>
        {name && (
          <button
            type="button"
            className="sh-ptoggle-btn sh-ptoggle-change"
            data-side="change"
            aria-haspopup="dialog"
            aria-label="Change town"
            title="Change town"
            onClick={onPickPlace}
          >
            <span aria-hidden="true" className="sh-ptoggle-caret">
              ▾
            </span>
          </button>
        )}
      </span>
      {item('maps', 'Maps')}
    </div>
  )
}
