export interface ArchiveOrgMeeting {
  identifier: string
  jurisdiction_id: string
  source_url: string
  embed_url: string
  title: string | null
  meeting_date: string | null
  creator: string | null
  youtube_video_id: string | null
  youtube_url: string | null
  match_method: string
  in_meeting_video_jurisdiction: boolean
  has_transcript: boolean
  transcript_segment_count: number
  summary_status: string
}

export interface ArchiveOrgMeetingsResponse {
  jurisdiction_id: string
  since: string | null
  total: number
  meetings: ArchiveOrgMeeting[]
}

export interface TranscriptSegment {
  start: number
  end: number
  text: string
}

export interface ArchiveOrgTranscriptResponse {
  identifier: string
  source: string
  segment_count: number
  duration_seconds: number | null
  segments: TranscriptSegment[]
}

export async function fetchArchiveOrgMeetings(
  jurisdictionId: string,
  opts?: { since?: string; limit?: number },
): Promise<ArchiveOrgMeetingsResponse> {
  const qs = new URLSearchParams({ jurisdiction_id: jurisdictionId })
  if (opts?.since) qs.set('since', opts.since)
  if (opts?.limit != null) qs.set('limit', String(opts.limit))
  const res = await fetch(`/api/internet-archive-meetings?${qs}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function fetchArchiveOrgTranscript(identifier: string): Promise<ArchiveOrgTranscriptResponse> {
  const res = await fetch(`/api/internet-archive-meetings/${encodeURIComponent(identifier)}/transcript`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}
