import { useState, type ReactNode } from 'react'
import type { PlacePhoto } from '../api/placePhoto'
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

export default function PlacePhotoHeader({ placeName, photo, children }: PlacePhotoHeaderProps) {
  // The address that failed, not a flag, so another town's photo is still tried.
  const [failed, setFailed] = useState<string | null>(null)
  const shown = photo && photo.image_url !== failed ? photo : null

  return (
    <header
      className={shown || photo === undefined ? 'place-banner' : 'place-banner place-banner--plain'}
      data-testid={shown ? 'place-header-photo' : 'place-header-plain'}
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
