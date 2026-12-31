import { Link, Navigate, useLocation, useParams, useSearchParams } from 'react-router-dom'
import MeetingPlayer from '../components/MeetingPlayer'
import OpenPublicaPanel from '../components/OpenPublicaPanel'
import ReportMistake from '../components/ReportMistake'
import RecordActions from '../components/actions/RecordActions'
import { useQuery } from '@tanstack/react-query'
import { fetchOpenPublicaByVideo } from '../api/openpublica'
import { isRecordingId } from '../lib/archiveOrg'
import { parseTimestamp } from '../lib/timestamp'
import { useScrollToHash } from '../hooks/useScrollToHash'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import api from '../lib/api'
import HeadlineSummary, { pickHeadline, type HeadlineFields } from '../components/HeadlineSummary'
import PageSkeleton from '../components/loading/PageSkeleton'
import { MeetingVideoProvider, WatchRecordingLink } from '../components/MeetingVideoContext'
import OfficialDocuments from '../components/record/OfficialDocuments'
import RecordSource from '../components/record/RecordSource'
import RecordTop, { WATCH_CLASS } from '../components/record/RecordTop'
import RecordTrail from '../components/record/RecordTrail'
import { dayBeside, meetingName } from '../components/record/recordText'
import { expandStateName } from '../utils/formatters'
import { meetingEntryId } from '../lib/savedDecisions'
import { townPath } from '../utils/townPaths'

/**
 * GET /api/meeting/by-video/{video_id} (#3090): the meeting page for a recording, or 404 when there is none.
 * `video_id` is the meeting's main copy (#3218): an Open Publica id ('openpublica:<id>') merged onto a YouTube meeting
 * comes back with that YouTube id, and `event_meeting_id` null when the YouTube copy has no analysed page. So does an
 * archive.org copy ('ia:<identifier>', #5700); one that is the meeting's only recording keeps its own id and page. With no
 * meeting page, the recording's light AI headline (`headline_*`, #1846) comes along when we hold one (#2602).
 */
export interface MeetingByVideoLookup extends HeadlineFields {
  video_id: string
  event_meeting_id?: number | null
  /** What a meeting list holds on a recording nobody has read yet (#5569): the same title, day and town as its card. */
  title?: string | null
  meeting_date?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  jurisdiction_id?: string | null
  jurisdiction_place_name?: string | null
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
  if (isRecordingId(key) && key !== currentVideoId) return `/meetings/video/${encodeURIComponent(key)}${q}`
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
  const title = op?.title || light?.title || page?.title || 'Meeting recording'
  useDocumentTitle(title)
  const caption = op?.body_name || op?.meeting_date ? meetingName(op.body_name, op.meeting_date) : ''
  // Under an AI headline the recording's own title says which meeting it was; a title that gives no day has it beside it.
  const own = [title !== page?.title && page?.title, dayBeside(page?.title ?? '', page?.meeting_date)].filter(Boolean).join(', ')
  const meeting = caption || (op ? '' : own)
  const town = op?.jurisdiction_name ? op : page
  const place = [town?.jurisdiction_name, expandStateName(town?.state_code)].filter(Boolean).join(', ')
  const townName = op?.jurisdiction_name || page?.jurisdiction_place_name
  const pagePath = `/meetings/video/${encodeURIComponent(videoId)}`

  useScrollToHash(!isLoading && !pageLoading && !redirectTo)
  if (redirectTo) return <Navigate to={redirectTo} replace />
  if (pageLoading) {
    return (
      <div className="min-h-screen page-bg py-8" data-testid="meeting-by-video-loading">
        <PageSkeleton what="the meeting" />
      </div>
    )
  }

  return (
    <MeetingVideoProvider videoId={isRecordingId(videoId) ? videoId : null} caption={caption || title} startAt={startAt}>
    <div className="min-h-screen page-bg pb-8 pt-3 sm:pt-8">
      <div className="mx-auto max-w-4xl px-4">
        <RecordTrail
          items={[
            { label: 'Home', to: '/' },
            ...(town?.jurisdiction_id && townName ? [{ label: townName, to: townPath(town.jurisdiction_id) }] : []),
            { label: 'This meeting' },
          ]}
        />
        {/* The same top as a meeting we have read (#5569). We hold no decisions for this one, so it shows no result. */}
        <RecordTop
          key={videoId}
          title={title}
          town={{ label: place, id: town?.jurisdiction_id, name: townName, stateCode: town?.state_code }}
          meeting={meeting ? { label: meeting, to: null } : null}
          videoId={videoId}
          watch={<WatchRecordingLink className={WATCH_CLASS} />}
          save={{ id: meetingEntryId(pagePath), headline: title, place, date: op?.meeting_date ?? page?.meeting_date ?? null }}
          path={pagePath}
        >
          <OfficialDocuments videoId={videoId} townName={townName} townId={town?.jurisdiction_id} />
          <RecordSource of={meeting || title} />
        </RecordTop>
        <div className="xl:-mx-24" data-testid="meeting-video">
          <MeetingPlayer videoId={videoId} caption={caption} startAt={startAt} underVideo={<OpenPublicaPanel videoId={videoId} />} />
        </div>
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
    </MeetingVideoProvider>
  )
}
