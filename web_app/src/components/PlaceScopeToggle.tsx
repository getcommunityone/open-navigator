import { Link } from 'react-router-dom'
import { headerPlaceLabel, NATIONAL_HREF, yourTownHref, type HeaderModes } from '../utils/headerPlace'

/**
 * The header's `Your Town | National` switch (#1331, #5205), the same on desktop and phones. Each half is a link to its
 * own front page: Your Town opens the named town (or asks which one), National opens every topic nationwide. With a town
 * known, ▾ changes it. The lit half says what the page is about; a page about neither lights neither.
 */
export function PlaceScopeToggle({ modes, onPickPlace }: { modes: HeaderModes; onPickPlace: () => void }) {
  const { active, town } = modes
  const name = headerPlaceLabel(town)
  return (
    <div className="sh-ptoggle" role="group" aria-label="Your Town or National" data-testid="header-place-toggle">
      <Link
        to={yourTownHref(town)}
        className="sh-ptoggle-btn"
        data-side="place"
        aria-current={active === 'place' ? 'true' : undefined}
        title={name ? `Your Town: ${name}` : 'Your Town'}
      >
        <span aria-hidden="true">📍</span>
        <span className="sh-ptoggle-text">Your Town{name ? ` · ${name}` : ''}</span>
      </Link>
      {name && (
        <button
          type="button"
          className="sh-ptoggle-btn sh-ptoggle-change"
          data-side="change"
          data-active={active === 'place' ? '' : undefined}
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
      <Link to={NATIONAL_HREF} className="sh-ptoggle-btn" data-side="national" aria-current={active === 'national' ? 'true' : undefined}>
        National
      </Link>
    </div>
  )
}
