import type { StoryPictureName } from '../utils/storyPictures'

/**
 * A story's drawing (#4347). It says nothing the headline doesn't, so it has no alt text, and its size is fixed by the
 * 16:9 frame so the page doesn't move when it loads.
 */
export default function StoryPicture({ name, className = '' }: { name: StoryPictureName; className?: string }) {
  return (
    <img
      src={`/story-pictures/${name}.svg`}
      alt=""
      width={1200}
      height={675}
      loading="lazy"
      decoding="async"
      data-story-picture={name}
      className={`aspect-video h-auto object-cover ${className}`}
    />
  )
}
