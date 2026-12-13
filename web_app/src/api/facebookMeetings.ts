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
