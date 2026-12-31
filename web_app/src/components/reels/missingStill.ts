// Pure helpers for hiding YouTube clips whose video has been removed or made private (#5785).
import { isYoutubePlaceholder } from '../../lib/youtubeThumbnail'
import type { Reel } from '../../utils/reels'

/**
 * True when YouTube has answered that the video is gone: the last of its stills (`last`), which every public video has, loaded
 * as the small grey picture it gives for a removed or private video. Browsers draw that picture even though it comes with a 404,
 * so it arrives as a load, not an error. An error means the picture couldn't be fetched, which says nothing about the video:
 * counting it would hide every clip from a reader whose connection drops or blocks YouTube's pictures. Never true for file clips.
 */
export function saysVideoGone(player: 'youtube' | 'file', img: { naturalWidth: number }, last = true): boolean {
  return player === 'youtube' && last && isYoutubePlaceholder(img)
}

/**
 * Clips shown on Home's ReelsStrip after dropping YouTube videos that are gone (#5785).
 * Backfills from ``pool`` when available so the strip keeps showing working clips.
 */
export function visibleStripReels(
  reels: readonly Reel[],
  pool: readonly Reel[] | undefined,
  missingVideos: readonly string[],
  max = 4,
): Reel[] {
  if (missingVideos.length === 0) return [...reels]
  const candidates = pool && pool.length > reels.length ? pool : reels
  return candidates.filter((r) => r.player !== 'youtube' || !missingVideos.includes(r.videoId)).slice(0, max)
}
