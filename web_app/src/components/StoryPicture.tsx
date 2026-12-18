import type { StoryPictureName } from '../utils/storyPictures'

/**
 * A subject's picture (#4347, #4369). It says nothing the words beside it don't, so it has no alt text, and its 16:9 size
 * is set so the page doesn't move when it loads. A page that shows one also shows `PictureNote`.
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

/** The pictures look like photos, so every page that shows them says they aren't. */
export function PictureNote({ className = '' }: { className?: string }) {
  return <p className={`text-xs text-gray-600 ${className}`}>Pictures are illustrations made with AI, not photos of real places.</p>
}
