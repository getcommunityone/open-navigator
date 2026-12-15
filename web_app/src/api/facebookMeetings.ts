/** Admin client for saving public Facebook meetings one video at a time (#3473). */
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export interface UnheldMeeting {
  meeting_lookup_id: number
  place_text: string | null
  body_text: string | null
  meeting_date: string | null
  /** The page Google named for this meeting (news story, minutes or a post), not a video. */
  link: string | null
  jurisdiction_id: string | null
  place: string | null
  proposition_slug: string | null
}

export interface UnheldList {
  state_code: string
  count: number
  meetings: UnheldMeeting[]
}

export interface DownloadJob {
  job_id: string
  state: 'running' | 'saved' | 'stopped'
  url: string
  meeting_lookup_id: number | null
  reason: string | null
  recording_id: string | null
  file_path: string | null
  duration_seconds: number | null
  place: string | null
  meeting_date: string | null
}

export interface DownloadRequest {
  url: string
  jurisdiction_id: string
  meeting_date: string
  meeting_lookup_id: number | null
}

const BASE = '/admin/facebook-meetings'

/**
 * #3510: one video on Facebook (/videos/<id>, /<page>/videos/<slug>/<id>, /watch?v=<id>, /reel/<id>, /share/v|r/<code>,
 * or an fb.watch short link), the same rule the downloader checks. A government's own page is an official source of
 * its meetings; a page, post or group link isn't a video.
 */
export function isFacebookVideoLink(link: string | null | undefined): boolean {
  if (!link) return false
  let u: URL
  try {
    u = new URL(link.trim())
  } catch {
    return false
  }
  const host = u.hostname.toLowerCase()
  if (!['http:', 'https:'].includes(u.protocol)) return false
  if (host === 'fb.watch' || host === 'www.fb.watch') return /^\/[A-Za-z0-9_-]+\/?$/.test(u.pathname)
  if (!['facebook.com', 'www.facebook.com', 'm.facebook.com', 'web.facebook.com'].includes(host)) return false
  if (u.pathname.replace(/\/$/, '') === '/watch') return /^\d+$/.test(u.searchParams.get('v') ?? '')
  return /^\/(?:[^/]+\/)?videos\/(?:[^/]+\/)?\d+\/?$|^\/reel\/\d+\/?$|^\/share\/[vr]\/[A-Za-z0-9]+\/?$/.test(u.pathname)
}

export async function fetchUnheldMeetings(stateCode: string): Promise<UnheldList> {
  return withSpan('admin.facebook-meetings.list', async () =>
    (await api.get<UnheldList>(`${BASE}?state_code=${encodeURIComponent(stateCode)}`)).data,
  )
}

export async function startDownload(req: DownloadRequest): Promise<DownloadJob> {
  return withSpan('admin.facebook-meetings.download', async () =>
    (await api.post<DownloadJob>(`${BASE}/download`, req)).data,
  )
}

export async function fetchDownload(jobId: string): Promise<DownloadJob> {
  return (await api.get<DownloadJob>(`${BASE}/download/${encodeURIComponent(jobId)}`)).data
}
