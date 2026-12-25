import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import type { HomeSection } from '../hooks/useSectionReached'
import { headerPlaceLabel, type HeaderModes } from '../utils/headerPlace'

/** Home is one page: every menu item scrolls to its section, and the underline follows the reader. */
export interface SectionNav {
  current: HomeSection | null
  href: (section: HomeSection) => string
  go: (section: HomeSection) => (event: MouseEvent<HTMLAnchorElement>) => void
}

/**
 * The header's `Your Town | National` switch (#1331, #5205), the same on desktop and phones. Each half is a link to its
 * own front page: Your Town opens the named town (or asks which one), National opens every topic nationwide. With a town
 * known, ▾ changes it. The lit half says what the page is about; a page about neither lights neither.
 */
export function PlaceScopeToggle({ modes, onPickPlace, nav }: { modes: HeaderModes; onPickPlace: () => void; nav: SectionNav }) {
  const { town } = modes
  const lit = (section: HomeSection) => (nav.current === section ? 'true' : undefined)
  const name = headerPlaceLabel(town)
  return (
    <div className="sh-ptoggle" role="group" aria-label="Your Town or National" data-testid="header-place-toggle">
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
      <Link to={nav.href('national')} onClick={nav.go('national')} className="sh-ptoggle-btn" data-side="national" aria-current={lit('national')}>
        National
      </Link>
    </div>
  )
}
