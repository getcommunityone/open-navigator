import RecordActions from '../components/actions/RecordActions'
import { useMemo, useState } from 'react'
import { Link, Navigate, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowTopRightOnSquareIcon,
  DocumentTextIcon,
  PlayCircleIcon,
} from '@heroicons/react/24/outline'
import { fetchOpenPublicaMeeting, fetchOpenPublicaTranscript } from '../api/openpublica'
import OpenPublicaTranscript from '../components/OpenPublicaTranscript'
import { fmtDate, youtubeAt } from '../lib/openpublicaFormat'
import OpenPublicaSummary from '../components/OpenPublicaSummary'
import MeetingThumbnail from '../components/MeetingThumbnail'
import MeetingPlayer from '../components/MeetingPlayer'
import MeetingBreakdown from '../components/meeting/MeetingBreakdown'
import { TopicFilterProvider, type TopicLines } from '../components/meeting/TopicFilter'
import { useMeetingWords } from '../hooks/useMeetingWords'
import { useTopicLines } from '../hooks/useTopicLines'
import { pickTopic, topicShares } from '../lib/meetingBreakdown'
import ReportMistake from '../components/ReportMistake'
import { parseTimestamp } from '../lib/timestamp'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import PageSkeleton from '../components/loading/PageSkeleton'
import { MeetingVideoProvider, WatchRecordingLink } from '../components/MeetingVideoContext'
import OfficialDocuments from '../components/record/OfficialDocuments'
import RecordSource from '../components/record/RecordSource'
import RecordTop, { WATCH_CLASS } from '../components/record/RecordTop'
import RecordTrail from '../components/record/RecordTrail'
import { meetingName } from '../components/record/recordText'
import { expandStateName } from '../utils/formatters'
import { meetingEntryId } from '../lib/savedDecisions'
import { townPath } from '../utils/townPaths'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { fetchMeetingByVideo, meetingRedirectPath } from './MeetingByVideo'

/**
 * An Open Publica meeting (#2191, story #2186): a meeting for a place we don't record ourselves.
 *
 * Shows the title, date, body and place; Open Publica's AI summary, clearly labelled as theirs; topics; links to the
 * Open Publica page (their citation rule), the government's own recording and the archive copy; and the transcript,
 * loaded only when asked for (it is fetched from Open Publica on first view). Text is privacy-redacted by the API,
 * and speakers are "Speaker N", never names.
 *
 * When the meeting is a copy of a YouTube meeting we hold (#3218, meeting_source_map), this page redirects to that one
 * meeting page, which shows Open Publica's summary under ours.
 */

export default function OpenPublicaMeeting() {
  const { meetingId = '' } = useParams<{ meetingId: string }>()
  const [showTranscript, setShowTranscript] = useState(false)
  const [params] = useSearchParams()
  const startAt = parseTimestamp(params.get('t'))
  const { search } = useLocation()
  const { data: page, isLoading: pageLoading } = useQuery({
    queryKey: ['meeting-by-video', `openpublica:${meetingId}`],
    queryFn: () => fetchMeetingByVideo(`openpublica:${meetingId}`),
    enabled: Boolean(meetingId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  const redirectTo = meetingRedirectPath(page, search)
  const { data, isLoading, isError } = useQuery({
    queryKey: ['openpublica-meeting', meetingId],
    queryFn: () => fetchOpenPublicaMeeting(meetingId),
    enabled: Boolean(meetingId) && !pageLoading && !redirectTo,
    retry: false,
  })
  useDocumentTitle(data?.title || 'Meeting')

  // Pressing a topic asks for the transcript too (#5835): it is where the topic's words are.
  const onTopic = !!data?.transcript_available && pickTopic(params.get('topic'), topicShares(data.topics)) !== null
  const transcript = useQuery({
    queryKey: ['openpublica-transcript', data?.meeting_id],
    queryFn: () => fetchOpenPublicaTranscript(data?.meeting_id as string),
    enabled: onTopic,
    staleTime: Infinity,
    retry: false,
  })
  const isYt = /^[A-Za-z0-9_-]{11}$/.test(data?.video_id ?? '')
  const captions = useTopicLines(useMeetingWords(isYt ? { video_id: data?.video_id } : null))
  const theirs = useMemo<TopicLines>(
    () => ({ lines: transcript.data?.segments.map((s) => s.text) ?? [], noun: 'line', across: false, loading: transcript.isLoading, failed: transcript.isError, at: 'openpublica-transcript' }),
    [transcript.data, transcript.isLoading, transcript.isError],
  )

  if (redirectTo) return <Navigate to={redirectTo} replace />
  if (isLoading || pageLoading) {
    return <PageSkeleton what="the meeting" />
  }
  if (isError || !data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div className="rounded-lg border border-gray-200 bg-white p-12 text-center text-gray-600">
          Meeting not found.
        </div>
      </div>
    )
  }

  const place = [data.jurisdiction_name, expandStateName(data.state_code)].filter(Boolean).join(', ')
  const title = data.title || 'Untitled meeting'
  const when = data.body_name || data.meeting_date ? meetingName(data.body_name, data.meeting_date) : ''
  const pagePath = `/meetings/openpublica/${encodeURIComponent(meetingId)}`
  // The key its agenda and minutes are filed under (#5714): this meeting's main copy. A YouTube copy redirected above.
  const recordKey = page?.video_id?.startsWith('openpublica:') ? page.video_id : `openpublica:${meetingId}`
  return (
    <MeetingVideoProvider videoId={isYt ? data.video_id : null} caption={title} startAt={startAt}>
    <TopicFilterProvider topics={data.topics} transcript={data.transcript_available ? theirs : captions}>
    <div className="min-h-screen page-bg">
      <div className="mx-auto max-w-4xl px-4 pb-8 pt-3 sm:px-6 sm:pt-8">
        <RecordTrail
          items={[
            { label: 'Home', to: '/' },
            ...(data.jurisdiction_id && data.jurisdiction_name
              ? [
                  { label: data.jurisdiction_name, to: townPath(data.jurisdiction_id) },
                  { label: `${data.jurisdiction_name} meetings`, to: townPath(data.jurisdiction_id, 'meetings') },
                ]
              : []),
            { label: 'This meeting' },
          ]}
        />

        {/* The same top as a meeting we have read (#5569). We hold no decisions for this one, so it shows no result. */}
        <RecordTop
          key={meetingId}
          title={title}
          town={{ label: place, id: data.jurisdiction_id, name: data.jurisdiction_name, stateCode: data.state_code }}
          meeting={when ? { label: when, to: null } : null}
          videoId={data.video_id}
          watch={<WatchRecordingLink className={WATCH_CLASS} />}
          save={{ id: meetingEntryId(pagePath), headline: title, place, date: data.meeting_date ?? null }}
          path={pagePath}
        >
          <div className="mb-3">
            <OfficialDocuments videoId={recordKey} townName={data.jurisdiction_name} townId={data.jurisdiction_id} />
          </div>
          <div className="flex flex-wrap gap-2 text-sm">
            {data.source_url && (
              <a
                href={data.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-gray-300 bg-white px-3 py-1.5 text-gray-700 hover:bg-gray-50"
              >
                <PlayCircleIcon className="h-4 w-4" />
                Government recording
              </a>
            )}
            {data.video_url && (
              <a
                href={data.video_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-gray-300 bg-white px-3 py-1.5 text-gray-700 hover:bg-gray-50"
              >
                <ArrowTopRightOnSquareIcon className="h-4 w-4" />
                Archive copy
              </a>
            )}
            {data.our_event_meeting_id != null && (
              <Link
                to={`/meetings/${data.our_event_meeting_id}`}
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-indigo-800 hover:bg-indigo-100"
              >
                Our analysis of this meeting
              </Link>
            )}
            <a
              href={data.openpublica_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-teal-300 bg-teal-50 px-3 py-1.5 text-teal-800 hover:bg-teal-100"
            >
              <ArrowTopRightOnSquareIcon className="h-4 w-4" />
              View on Open Publica
            </a>
          </div>
          <RecordSource of={when || title} />
        </RecordTop>
        <MeetingBreakdown topicsUrl={data.openpublica_url} />

        {/* #3069: the recording plays here when it is on YouTube. */}
        {isYt && data.video_id && (
          <div className="mb-5">
            <MeetingPlayer videoId={data.video_id} startAt={startAt} caption={title} />
          </div>
        )}
        {data.video_id && !isYt && (
          <a href={youtubeAt(data.video_id, null)} target="_blank" rel="noopener noreferrer" className="block w-full sm:w-64">
            <MeetingThumbnail videoId={data.video_id} alt={data.title ?? undefined} className="rounded-lg" place={place} date={data.meeting_date} />
          </a>
        )}

        <section className="mt-6 rounded-lg border border-gray-200 bg-white p-6">
          <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-lg font-semibold text-gray-900">Summary</h2>
            <span className="text-xs font-medium text-teal-700">Summary by Open Publica</span>
          </div>
          {data.summary ? (
            <OpenPublicaSummary markdown={data.summary} />
          ) : (
            <p className="text-sm text-gray-500">No summary for this meeting.</p>
          )}
          <p className="mt-4 border-t border-gray-100 pt-3 text-xs text-gray-500">
            {data.attribution} Source:{' '}
            <a href={data.openpublica_url} target="_blank" rel="noopener noreferrer" className="underline">
              {data.title || 'this meeting'}
              {data.meeting_date ? `, ${fmtDate(data.meeting_date)}` : ''}
            </a>
            .
          </p>
          {data.summary && (
            <ReportMistake
              about={{ recordType: 'meeting_summary', recordId: `openpublica:${data.meeting_id}`, stateCode: data.state_code, place: data.jurisdiction_name }}
            />
          )}
        </section>

        {/* #4252: contact an official of the place, then follow it. */}
        <RecordActions
          kind="meeting"
          jurisdictionId={data.jurisdiction_id}
          placeName={data.jurisdiction_name}
          jurisdictionType={data.jurisdiction_type}
          stateCode={data.state_code}
          meeting={{ date: data.meeting_date, title: data.title, bodyName: data.body_name, url: data.source_url }}
        />

        {data.transcript_available && (
          <section id="openpublica-transcript" className="mt-6 scroll-mt-4 rounded-lg border border-gray-200 bg-white p-6">
            <div className="mb-4 flex items-center justify-between gap-2">
              <h2 className="inline-flex items-center gap-2 text-lg font-semibold text-gray-900">
                <DocumentTextIcon className="h-5 w-5 text-gray-500" />
                Transcript
              </h2>
              <span className="text-xs text-gray-500">Machine transcript by Open Publica</span>
            </div>
            {showTranscript || onTopic ? (
              <OpenPublicaTranscript meetingId={data.meeting_id} videoId={data.video_id} />
            ) : (
              <button
                type="button"
                onClick={() => setShowTranscript(true)}
                className="min-h-[44px] rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Show transcript
              </button>
            )}
          </section>
        )}
        <p className="mt-4 text-xs text-gray-600">{NEUTRAL_LINE}</p>
      </div>
    </div>
    </TopicFilterProvider>
    </MeetingVideoProvider>
  )
}
