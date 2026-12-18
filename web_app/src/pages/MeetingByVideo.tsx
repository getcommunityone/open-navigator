import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeftIcon, BuildingLibraryIcon } from '@heroicons/react/24/outline'
import MeetingPlayer from '../components/MeetingPlayer'
import OpenPublicaPanel from '../components/OpenPublicaPanel'
import ReportMistake from '../components/ReportMistake'
import RecordActions from '../components/actions/RecordActions'
import { useQuery } from '@tanstack/react-query'
import { fetchOpenPublicaByVideo } from '../api/openpublica'
import { parseTimestamp } from '../lib/timestamp'
import { useScrollToHash } from '../hooks/useScrollToHash'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import api from '../lib/api'
import HeadlineSummary, { pickHeadline, type HeadlineFields } from '../components/HeadlineSummary'

/**
 * GET /api/meeting/by-video/{video_id} (#3090): the meeting page for a recording, or 404 when there is none.
 * `video_id` is the meeting's main copy (#3218): an Open Publica id ('openpublica:<id>') merged onto a YouTube meeting
 * comes back with that YouTube id, and `event_meeting_id` null when the YouTube copy has no analysed page. With no
 * meeting page, the recording's light AI headline (`headline_*`, #1846) comes along when we hold one (#2602).
 */
export interface MeetingByVideoLookup extends HeadlineFields {
  video_id: string
  event_meeting_id?: number | null
}

/** The recording's meeting page, or null when it has none (a 404 is "none", not an error). */
export async function fetchMeetingByVideo(videoId: string): Promise<MeetingByVideoLookup | null> {
  try {
    const res = await api.get(`/meeting/by-video/${encodeURIComponent(videoId)}`)
    return res.data as MeetingByVideoLookup
  } catch (err) {
    if ((err as { response?: { status?: number } })?.response?.status === 404) return null
    throw err
  }
}

const YT_ID = /^[A-Za-z0-9_-]{11}$/

/**
 * Where a recording's link goes (#3090): its meeting page, keeping the query (?t= jumps the video); else, for a copy
 * merged onto another recording (#3218), that recording's page; null to stay.
 */
export function meetingRedirectPath(
  lookup: MeetingByVideoLookup | null | undefined,
  search: string,
  currentVideoId?: string,
  hash = '',
): string | null {
  // #3399: the link's #summary / #transcript anchor rides along to the meeting page.
  const q = (search && search !== '?' ? (search.startsWith('?') ? search : `?${search}`) : '') + (hash && hash !== '#' ? hash : '')
  const id = lookup?.event_meeting_id
  if (id != null && Number.isInteger(id) && id >= 1) return `/meetings/${id}${q}`
  const key = lookup?.video_id
  if (key && YT_ID.test(key) && key !== currentVideoId) return `/meetings/video/${encodeURIComponent(key)}${q}`
  return null
}

/**
 * A recording's link (#3069). When we hold a meeting page for the recording, it redirects there, keeping ?t= (#3090), so
 * a headline click lands on the one page with the video, the summary and the transcript. Otherwise this page stays: the
 * video on top, and below it whatever summary we hold (Open Publica's, when it has the recording) or a plain "No summary
 * yet". The timed transcript sits under the player. Nothing is invented.
 */
export default function MeetingByVideo() {
  const { videoId = '' } = useParams<{ videoId: string }>()
  const [sp] = useSearchParams()
  const { search, hash } = useLocation()
  const navigate = useNavigate()
  const startAt = parseTimestamp(sp.get('t'))
  const { data: page, isLoading: pageLoading } = useQuery({
    queryKey: ['meeting-by-video', videoId],
    queryFn: () => fetchMeetingByVideo(videoId),
    enabled: Boolean(videoId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  const redirectTo = meetingRedirectPath(page, search, videoId, hash)
  const { data: op, isLoading } = useQuery({
    queryKey: ['openpublica-by-video', videoId],
    queryFn: () => fetchOpenPublicaByVideo(videoId),
    enabled: Boolean(videoId) && !pageLoading && !redirectTo,
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  // #2602: a recording with no meeting page still shows the light AI summary we hold, labelled (never invented).
  const light = page ? pickHeadline(false, page) : null
  const title = op?.title || light?.title || 'Meeting recording'
  useDocumentTitle(title)
  const caption = [op?.body_name, op?.meeting_date].filter(Boolean).join(' · ')

  useScrollToHash(!isLoading && !pageLoading && !redirectTo)
  if (redirectTo) return <Navigate to={redirectTo} replace />
  if (pageLoading) {
    return (
      <div className="min-h-screen page-bg py-8" data-testid="meeting-by-video-loading">
        <div className="mx-auto max-w-4xl px-4">
          <div className="h-40 animate-pulse rounded-lg bg-white shadow-sm" />
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen page-bg py-8">
      <div className="mx-auto max-w-4xl px-4">
        <button type="button" onClick={() => navigate(-1)} className="mb-4 inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
          <ArrowLeftIcon className="h-4 w-4" />
          Back
        </button>
        <div className="mb-6 rounded-lg bg-white p-6 shadow-sm">
          <div className="mb-2 flex items-center gap-2 text-[12px] font-semibold text-[#1d6b5f]">
            <BuildingLibraryIcon className="h-4 w-4" />
            Meeting
          </div>
          <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
          {caption && <p className="mt-2 text-sm text-gray-600">{caption}</p>}
        </div>
        <div className="mb-6 rounded-lg bg-white p-6 shadow-sm" data-testid="meeting-video">
          <h2 className="mb-4 text-lg font-bold text-gray-900">Watch the meeting</h2>
          <MeetingPlayer videoId={videoId} caption={caption} startAt={startAt} />
        </div>
        <OpenPublicaPanel videoId={videoId} />
        {!isLoading && !op && light && page && (
          <div id="summary" className="mb-6 rounded-lg bg-white p-6 shadow-sm" data-testid="light-summary">
            <h2 className="text-lg font-bold text-gray-900">Summary</h2>
            <HeadlineSummary hasAnalysis={false} headline={page} clamp={false} />
            <ReportMistake about={{ recordType: 'meeting_summary', recordId: `video:${videoId}` }} className="mt-2" />
          </div>
        )}
        {/* #4210: only when Open Publica's record of this recording names the place (it carries the id and type). */}
        {op && (
          <RecordActions
            kind="meeting"
            jurisdictionId={op.jurisdiction_id}
            placeName={op.jurisdiction_name}
            jurisdictionType={op.jurisdiction_type}
            stateCode={op.state_code}
          />
        )}
        {!isLoading && !op && !light && (
          <div id="summary" className="rounded-lg border border-dashed border-gray-200 bg-white p-8 text-center text-sm text-gray-500" data-testid="no-summary">
            No summary yet. The recording and its transcript, where we hold one, are above.{' '}
            <Link to="/search" className="text-[#1d6b5f] hover:underline">Search meetings</Link>
          </div>
        )}
      </div>
    </div>
  )
}
