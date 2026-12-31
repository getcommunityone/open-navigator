// Leaving out clips whose YouTube video has been removed or made private (#5785).
import { useEffect, useRef } from 'react'
import { isYoutubePlaceholder } from '../../lib/youtubeThumbnail'
import type { Reel } from '../../utils/reels'

/** How many clips are looked at: the one on the card and the two after it. */
const AHEAD = 3

/** The YouTube videos of the clip on the card and the next ones, each once. A file clip has none. */
export function videosAhead(shown: readonly Pick<Reel, 'player' | 'videoId'>[], at: number, count = AHEAD): string[] {
  return [...new Set(shown.slice(Math.max(at, 0), Math.max(at, 0) + count).filter((r) => r.player === 'youtube').map((r) => r.videoId))]
}

/**
 * Fetches a video's still and calls `onGone` when YouTube answers with the small grey picture it gives for a removed or private
 * video. Browsers draw that picture even though it comes with a 404, so it arrives as a load. An error means the picture couldn't
 * be fetched, which says nothing about the video: counting it would hide every clip from a reader whose connection drops.
 */
export function lookAtStill(videoId: string, onGone: (videoId: string) => void, img: Pick<HTMLImageElement, 'naturalWidth' | 'src' | 'onload'> = new Image()): void {
  img.onload = () => {
    if (isYoutubePlaceholder(img)) onGone(videoId)
  }
  // The one still every public video has.
  img.src = `https://i.ytimg.com/vi/${encodeURIComponent(videoId)}/hqdefault.jpg`
}

/** Looks at each of these videos once, playing or not, so a clip that is gone leaves the list before the reader reaches it. */
export function useGoneVideos(videoIds: readonly string[], onGone: (videoId: string) => void): void {
  const looked = useRef(new Set<string>())
  const ids = videoIds.join(',')
  useEffect(() => {
    for (const id of ids ? ids.split(',') : []) {
      if (looked.current.has(id)) continue
      looked.current.add(id)
      lookAtStill(id, onGone)
    }
    // A clip is looked at once, with the answer it had then: onGone only adds to a list.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids])
}

/** The clips without those whose video is gone. File clips always stay. */
export function withoutGone(reels: readonly Reel[], gone: readonly string[]): Reel[] {
  return reels.filter((r) => r.player !== 'youtube' || !gone.includes(r.videoId))
}

/** The clips on Home's strip once the gone ones are out: ``pool`` fills their places, so the strip stays full (#5785). */
export function visibleStripReels(reels: readonly Reel[], pool: readonly Reel[] | undefined, gone: readonly string[], max = 4): Reel[] {
  if (gone.length === 0) return [...reels]
  return withoutGone(pool && pool.length > reels.length ? pool : reels, gone).slice(0, max)
}
