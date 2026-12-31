// Pure helpers for hiding YouTube clips whose video has been removed or made private (#5785).
import { youtubeThumbnailCandidates, type ThumbnailState } from '../../lib/youtubeThumbnail'
import type { Reel } from '../../utils/reels'

/** True when every YouTube thumbnail candidate has failed (404 or 120x90 unavailable placeholder). Never true for file clips. */
export function isStillExhausted(player: 'youtube' | 'file', videoId: string, state: ThumbnailState): boolean {
  if (player !== 'youtube') return false
  const candidates = youtubeThumbnailCandidates(videoId)
  return candidates.length > 0 && state.idx >= candidates.length
}

/**
 * Clips shown on Home's ReelsStrip after dropping YouTube videos whose stills failed (#5785).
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
