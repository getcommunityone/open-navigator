// The still picture of a clip whose recording is a video file (#5834, #6055).
import { apiBaseUrl } from '../../lib/api'
import { archiveStill } from '../../lib/youtubeThumbnail'

/**
 * archive.org's own picture for a recording it hosts; for a file on a city's meeting portal, the frame we took from the clip
 * (`GET /api/reels/stills/{reel_id}.jpg`, a 404 when we hold none). One side of a decision always has our frame, of its speaker:
 * the recording's own picture would be the same for both sides (#6095). Null for a clip that isn't a file.
 */
export function fileStill(clip: { id: string; player: 'youtube' | 'file' | 'vimeo'; mediaUrl: string | null; side?: string | null }): string | null {
  if (clip.player !== 'file') return null
  return (clip.side ? null : archiveStill(clip.mediaUrl)) ?? `${apiBaseUrl}/reels/stills/${encodeURIComponent(clip.id)}.jpg`
}
