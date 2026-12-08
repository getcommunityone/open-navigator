import { youtubeVideoId } from '../../lib/youtubeEmbed'
import type { MeetingVideo } from './MeetingVideoModal'

/** The fields of a "What's moving" place the video preview needs (#2462). */
export interface MovingVideoSource {
  source_url?: string | null
  jurisdiction_name?: string | null
  state?: string | null
  title?: string | null
  evidence_passage?: string | null
}

/** The start time of a YouTube link's `t=` / `start=` (seconds, "90s" or "1m30s"), or null. */
export function youtubeStart(url: string): number | null {
  let u: URL
  try {
    u = new URL(url)
  } catch {
    return null
  }
  const raw = u.searchParams.get('t') ?? u.searchParams.get('start')
  if (!raw) return null
  if (/^\d+s?$/.test(raw)) return parseInt(raw, 10)
  const m = raw.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/)
  if (!m || !(m[1] || m[2] || m[3])) return null
  return (parseInt(m[1] ?? '0', 10) * 60 + parseInt(m[2] ?? '0', 10)) * 60 + parseInt(m[3] ?? '0', 10)
}

/**
 * The in-page video for a moving place (#2462): only when its link is a YouTube recording; anything else stays an outside
 * link. The quote is the item's own verbatim passage (its <mark>s stripped for the modal's plain text).
 */
export function movingVideo(p: MovingVideoSource, date: string): MeetingVideo | null {
  const id = youtubeVideoId(p.source_url)
  if (!id || !p.source_url) return null
  const place = [p.jurisdiction_name, p.state].filter(Boolean).join(', ') || null
  return {
    videoId: id,
    start: youtubeStart(p.source_url),
    title: p.title || (place ? `${place} meeting` : 'Meeting recording'),
    url: p.source_url,
    quote: p.evidence_passage ? p.evidence_passage.replace(/<\/?mark>/g, '') : null,
    place,
    date: date || null,
  }
}
