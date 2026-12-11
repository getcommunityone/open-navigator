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

const OP_PAGE = /^https?:\/\/(?:www\.)?openpublica\.com\/meetings\/([A-Za-z0-9_-]+)\/?(?:[?#].*)?$/
const OP_ARCHIVE = /^https?:\/\/archive\.org\/download\/openpublica-/

/** An Open Publica meeting page URL becomes our page; their archive.org recording goes to a resolver page that finds the meeting. */
function openPublicaMeetingPath(url: string): string | undefined {
  const page = OP_PAGE.exec(url)
  if (page) return `/meetings/openpublica/${encodeURIComponent(page[1])}`
  if (OP_ARCHIVE.test(url)) return `/meetings/recording?u=${encodeURIComponent(url)}`
  return undefined
}

/** The in-app href of a meeting, or undefined when we hold neither an id nor a recording for it. */
export function meetingPageHref(r: MeetingRef): string | undefined {
  if (r.url && r.url.startsWith('/') && !r.url.startsWith('//')) return r.url
  if (r.meetingId != null && r.meetingId !== '') return withT(`/meetings/${encodeURIComponent(String(r.meetingId))}`, r.startSeconds)
  if (r.videoId?.startsWith('openpublica:')) {
    const id = r.videoId.slice('openpublica:'.length)
    if (id) return `/meetings/openpublica/${encodeURIComponent(id)}`
  }
  // Open Publica rows are served as their openpublica.com page or the archive.org MP4 of the recording (#3069).
  const op = r.url ? openPublicaMeetingPath(r.url) : undefined
  if (op) return op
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

/** Our page for a recording once the API has resolved it (#3069): the analyzed meeting (at the quoted second), else the
 *  Open Publica meeting; undefined when we hold neither. */
export function resolvedMeetingPath(
  ref: { event_meeting_id?: number | null; openpublica_meeting_id?: string | null } | null | undefined,
  t?: string | null,
): string | undefined {
  if (ref?.event_meeting_id != null) return `/meetings/${ref.event_meeting_id}${t ? `?t=${encodeURIComponent(t)}` : ''}`
  if (ref?.openpublica_meeting_id) return `/meetings/openpublica/${encodeURIComponent(ref.openpublica_meeting_id)}`
  return undefined
}
