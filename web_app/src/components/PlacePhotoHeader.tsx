import type { ReactNode } from 'react'
import type { PlacePhoto } from '../api/placePhoto'

/**
 * A place page header with the town's own photo and its credit (#2327).
 *
 * The photo is a freely licensed Wikimedia Commons file. Its credit line names the author and licence, says
 * "via Wikimedia Commons" and links to the file's Commons page. With no photo the header has a plain background:
 * a stock or invented image is never used (CLAUDE.md "No Fabricated Data").
 *
 * `children` is the card drawn over the photo (the place's name, date and key figures).
 */
export interface PlacePhotoHeaderProps {
  placeName: string
  photo: PlacePhoto | null
  children?: ReactNode
}

export function PlacePhotoCredit({ photo }: { photo: PlacePhoto }) {
  const licence = photo.license_url ? (
    <a href={photo.license_url} target="_blank" rel="noopener noreferrer" className="underline">
      {photo.license}
    </a>
  ) : (
    photo.license
  )
  return (
    <p className="text-xs text-white/90" data-testid="place-photo-credit">
      Photo:{' '}
      <a href={photo.commons_page_url} target="_blank" rel="noopener noreferrer" className="underline">
        {photo.credit_author}
      </a>
      , {licence}, via Wikimedia Commons
    </p>
  )
}

export default function PlacePhotoHeader({ placeName, photo, children }: PlacePhotoHeaderProps) {
  if (!photo) {
    return (
      <header className="relative rounded-lg bg-slate-100 p-6 dark:bg-slate-800" data-testid="place-header-plain">
        {children}
      </header>
    )
  }
  return (
    <header className="relative overflow-hidden rounded-lg" data-testid="place-header-photo">
      <img
        src={photo.image_url}
        alt={`${placeName}, photo by ${photo.credit_author}`}
        className="h-64 w-full object-cover"
        loading="lazy"
      />
      <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" aria-hidden="true" />
      {children ? <div className="absolute left-4 top-4 right-4">{children}</div> : null}
      <div className="absolute bottom-2 right-3 left-3 text-right">
        <PlacePhotoCredit photo={photo} />
      </div>
    </header>
  )
}
