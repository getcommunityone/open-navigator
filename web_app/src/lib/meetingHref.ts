// One place that says where a meeting headline goes (#3069): always one of our own meeting pages, never off-site.
// An analyzed meeting opens /meetings/:id; an Open Publica meeting /meetings/openpublica/:id; any other recording
// /meetings/video/:videoId (video on top, whatever summary we hold below). A quoted second rides along as ?t=.
import { youtubeVideoId } from './youtubeEmbed'

const YT_ID = /^[A-Za-z0-9_-]{11}$/

export interface MeetingRef {
  /** event_meeting id of an analyzed meeting. */
  meetingId?: number | string | null
  /** Our video_id: a YouTube id, or 'openpublica:<id>'. */
  videoId?: string | null
  /** The recording's YouTube id when videoId is not one (Open Publica meetings). */
  youtubeId?: string | null
  /** A served URL: an in-app path is kept; a YouTube URL yields its video id; anything else is ignored. */
  url?: string | null
  startSeconds?: number | null
}

const withT = (path: string, s?: number | null) => (s != null && Number.isFinite(s) && s > 0 ? `${path}?t=${Math.floor(s)}` : path)

/** The in-app href of a meeting, or undefined when we hold neither an id nor a recording for it. */
export function meetingPageHref(r: MeetingRef): string | undefined {
  if (r.url && r.url.startsWith('/') && !r.url.startsWith('//')) return r.url
  if (r.meetingId != null && r.meetingId !== '') return withT(`/meetings/${encodeURIComponent(String(r.meetingId))}`, r.startSeconds)
  if (r.videoId?.startsWith('openpublica:')) {
    const id = r.videoId.slice('openpublica:'.length)
    if (id) return `/meetings/openpublica/${encodeURIComponent(id)}`
  }
  if (r.videoId?.startsWith('platform:')) {
    const id = r.videoId.slice('platform:'.length)
    if (id) return withT(`/meetings/platform/${encodeURIComponent(id)}`, r.startSeconds)
  }
  const yt = [r.youtubeId, r.videoId].find((v): v is string => !!v && YT_ID.test(v)) ?? youtubeVideoId(r.url)
  return yt ? withT(`/meetings/video/${encodeURIComponent(yt)}`, r.startSeconds) : undefined
}

/** The same, for a served URL alone: an in-app path stays, a YouTube URL becomes our video page (at its ?t= / &t=). */
export function internalMeetingUrl(url: string | null | undefined): string | undefined {
  if (!url) return undefined
  let start: number | null = null
  try {
    const t = new URL(url).searchParams.get('t') ?? new URL(url).searchParams.get('start')
    start = t ? parseInt(t, 10) || null : null
  } catch {
    /* in-app path */
  }
  return meetingPageHref({ url, startSeconds: start })
}

/**
 * The in-app link of a read meeting's quote or vote (#3217): an Open Publica meeting ('openpublica:<id>', read from its own
 * recording) opens /meetings/openpublica/:id, whose page shows the recording and source links; any other id opens
 * /meetings/video/:videoId, whose player is YouTube's. The quoted second rides along as ?t=. Null without an id.
 */
export function readMeetingHref(videoId: string | null | undefined, startSeconds?: number | null): string | null {
  const id = videoId?.trim()
  if (!id) return null
  const t = startSeconds != null ? `?t=${startSeconds}` : ''
  if (id.startsWith('openpublica:')) {
    const op = id.slice('openpublica:'.length)
    return op ? `/meetings/openpublica/${encodeURIComponent(op)}${t}` : null
  }
  return `/meetings/video/${encodeURIComponent(id)}${t}`
}
