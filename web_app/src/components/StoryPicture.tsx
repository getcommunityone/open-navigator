import { docsUrl } from '../utils/docsLinks'
import type { StoryPictureName } from '../utils/storyPictures'

/**
 * A subject's picture (#4347, #4369). It says nothing the words beside it don't, so it has no alt text, and its 16:9 size
 * is set so the page doesn't move when it loads. A page that shows one also shows its credit: `PictureCredit` on a story
 * card, `PictureNote` under small tiles.
 */
export default function StoryPicture({ name, className = '', sizes = '100px' }: {
  name: StoryPictureName
  className?: string
  /** How wide it is drawn, so a small tile loads the small file. */
  sizes?: string
}) {
  return (
    <img
      src={`/story-photos/${name}.webp`}
      srcSet={`/story-photos/${name}-400.webp 400w, /story-photos/${name}.webp 1344w`}
      sizes={sizes}
      alt=""
      width={1344}
      height={756}
      loading="lazy"
      decoding="async"
      data-story-picture={name}
      className={`aspect-video object-cover ${className}`}
    />
  )
}

/** How the pictures are made, and why they are CC0 (#4788). */
export const PICTURE_SOURCE_URL = docsUrl('/development/story-pictures#where-the-pictures-come-from')
export const CC0_URL = 'https://creativecommons.org/publicdomain/zero/1.0/'

/**
 * The pictures' credit, written like a Wikimedia photo's (`PlacePhotoCredit`): what it is, its licence and where it is
 * from (#4788). They look like photos, so the credit says first that they are made with AI. Made by a model with no human
 * author, they carry no copyright, so they are marked CC0.
 */
export function PictureCredit({ plural = false }: { plural?: boolean }) {
  return (
    <>
      <a href={PICTURE_SOURCE_URL} target="_blank" rel="noopener noreferrer">
        {plural ? 'AI illustrations' : 'AI illustration'}
      </a>
      ,{' '}
      <a href={CC0_URL} target="_blank" rel="noopener noreferrer">
        CC0
      </a>
      , via Google Gemini
    </>
  )
}

/**
 * The credit for a page of small tiles, too small to carry it on the picture. When only one of them is ours, `of` names it, so
 * a real photo beside it isn't taken for a drawing (#5552).
 */
export function PictureNote({ className = '', of }: { className?: string; of?: string }) {
  return (
    <p className={`text-xs text-gray-600 [&_a]:underline [&_a]:underline-offset-2 ${className}`} data-testid="picture-note">
      {of ? `${of} picture` : 'Pictures'}: <PictureCredit plural={!of} />
    </p>
  )
}
