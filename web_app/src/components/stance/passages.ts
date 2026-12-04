import { hasQuoteText } from '../../lib/highlight'
import { youtubeVideoId } from '../../lib/youtubeEmbed'
import type { Stance } from '../../utils/boxSplit'
import type { MeetingVideo } from './MeetingVideoModal'
import type { Passage } from './SidesBlock'

/** A start time is on record when it is a real second at or after the start of the recording. */
const timed = (p: Passage): boolean => p.startSeconds != null && Number.isFinite(p.startSeconds) && p.startSeconds >= 0

/** The recording at the moment of the quote: a `t=` parameter, or none when the start time is not known. */
export function passageLink(p: Passage): string | null {
  if (!p.videoUrl) return null
  if (!timed(p)) return p.videoUrl
  try {
    const u = new URL(p.videoUrl)
    u.searchParams.set('t', `${Math.max(0, Math.floor(p.startSeconds!))}s`)
    return u.toString()
  } catch {
    return p.videoUrl
  }
}


/** #1676: the control promises a moment only when the quote's start time is on record. */
export function watchLabel(p: Passage): string {
  return timed(p) ? 'Watch this moment' : 'Watch the meeting'
}

/** The passage as the in-page player takes it (#1676); null when the recording is not on YouTube. */
export function passageVideo(p: Passage, side: Stance | null): MeetingVideo | null {
  const videoId = youtubeVideoId(p.videoUrl)
  if (!videoId) return null
  return {
    videoId,
    start: timed(p) ? Math.max(0, Math.floor(p.startSeconds!)) : null,
    title: p.about ?? p.jurisdictionName,
    sub: [p.jurisdictionName, p.meetingDate].filter(Boolean).join(' · '),
    url: passageLink(p),
    quote: hasQuoteText(p.quote) ? p.quote : null,
    place: p.jurisdictionName,
    date: p.meetingDate ?? null,
    speakerName: p.speakerName ?? null,
    side,
    role: p.speakerRole ?? null,
    item: p.about ?? null,
  }
}
