import { useState, type PointerEvent, type ReactNode } from 'react'
import type { PlacePhoto } from '../api/placePhoto'
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import './PlacePhotoHeader.css'

/**
 * A place page banner: the town's own photo with the masthead on it and the photo's credit (#2327, #4326).
 *
 * The photo is a freely licensed Wikimedia Commons file. Its credit line names the author and licence, says
 * "via Wikimedia Commons" and links to the file's Commons page. With no photo, or one that fails to load, the banner is
 * a plain gradient with no credit: a stock or invented image is never used (CLAUDE.md "No Fabricated Data").
 *
 * `children` is the masthead at the bottom left: `place-banner__eyebrow`, `__name` and `__dateline`.
 */
export interface PlacePhotoHeaderProps {
  placeName: string
  /** Undefined while the photo is being looked up: the banner keeps the photo's height, so the page doesn't jump. */
  photo: PlacePhoto | null | undefined
  children?: ReactNode
}

export function PlacePhotoCredit({ photo }: { photo: PlacePhoto }) {
  const licence = photo.license_url ? (
    <a href={photo.license_url} target="_blank" rel="noopener noreferrer">
      {photo.license}
    </a>
  ) : (
    photo.license
  )
  return (
    <p className="place-banner__credit" data-testid="place-photo-credit">
      Photo:{' '}
      <a href={photo.commons_page_url} target="_blank" rel="noopener noreferrer">
        {photo.credit_author}
      </a>
      , {licence}, via Wikimedia Commons
    </p>
  )
}

/** Where the pointer is in the banner, as the percentages the spotlight reads. */
// eslint-disable-next-line react-refresh/only-export-components
export function spotlightAt(x: number, y: number, box: { left: number; top: number; width: number; height: number }): { mx: string; my: string } {
  const pct = (v: number, size: number) => `${(size > 0 ? Math.min(100, Math.max(0, (v / size) * 100)) : 0).toFixed(1)}%`
  return { mx: pct(x - box.left, box.width), my: pct(y - box.top, box.height) }
}

export default function PlacePhotoHeader({ placeName, photo, children }: PlacePhotoHeaderProps) {
  const still = usePrefersReducedMotion()
  // The address that failed, not a flag, so another town's photo is still tried.
  const [failed, setFailed] = useState<string | null>(null)
  const shown = photo && photo.image_url !== failed ? photo : null

  // Set on the element, not in state: following the pointer re-renders nothing. A finger scrolling past doesn't move it.
  const follow = (e: PointerEvent<HTMLElement>) => {
    if (still || e.pointerType === 'touch') return
    const { mx, my } = spotlightAt(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect())
    e.currentTarget.style.setProperty('--mx', mx)
    e.currentTarget.style.setProperty('--my', my)
  }

  return (
    <header
      className={shown || photo === undefined ? 'place-banner' : 'place-banner place-banner--plain'}
      data-testid={shown ? 'place-header-photo' : 'place-header-plain'}
      onPointerMove={shown ? follow : undefined}
    >
      {shown && (
        <>
          <img
            src={shown.image_url}
            alt={`${placeName}, photo by ${shown.credit_author}`}
            className="place-banner__photo"
            onError={() => setFailed(shown.image_url)}
          />
          <div className="place-banner__scrim" aria-hidden="true" />
        </>
      )}
      <div className="place-banner__overlay">
        <div className="place-banner__text">{children}</div>
        {shown && <PlacePhotoCredit photo={shown} />}
      </div>
    </header>
  )
}
