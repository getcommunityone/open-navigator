import RecordActions from '../components/actions/RecordActions'
import { useState } from 'react'
import { Link, Navigate, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowLeftIcon,
  ArrowTopRightOnSquareIcon,
  DocumentTextIcon,
  MapPinIcon,
  PlayCircleIcon,
} from '@heroicons/react/24/outline'
import { fetchOpenPublicaMeeting } from '../api/openpublica'
import OpenPublicaTranscript from '../components/OpenPublicaTranscript'
import { fmtDate, youtubeAt } from '../lib/openpublicaFormat'
import OpenPublicaSummary from '../components/OpenPublicaSummary'
import MeetingThumbnail from '../components/MeetingThumbnail'
import MeetingPlayer from '../components/MeetingPlayer'
import ReportMistake from '../components/ReportMistake'
import { parseTimestamp } from '../lib/timestamp'
import { useDocumentTitle } from '../utils/useDocumentTitle'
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
  const startAt = parseTimestamp(useSearchParams()[0].get('t'))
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

  if (redirectTo) return <Navigate to={redirectTo} replace />
  if (isLoading || pageLoading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <div className="h-64 animate-pulse rounded-lg bg-gray-100" />
      </div>
    )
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

  const isYt = /^[A-Za-z0-9_-]{11}$/.test(data.video_id ?? '')
  const place = [data.jurisdiction_name, data.state_code].filter(Boolean).join(', ')
  return (
    <div className="min-h-screen page-bg">
      <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        {data.jurisdiction_id && (
          <Link
            to={`/jurisdiction/${encodeURIComponent(data.jurisdiction_id)}/meetings`}
            className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-gray-500 hover:text-gray-700"
          >
            <ArrowLeftIcon className="h-4 w-4" />
            {data.jurisdiction_name ? `${data.jurisdiction_name} meetings` : 'Meetings'}
          </Link>
        )}

        {/* #3069: the recording plays here, at the top, when it is on YouTube. */}
        {isYt && data.video_id && (
          <div className="mb-5">
            <MeetingPlayer videoId={data.video_id} startAt={startAt} caption={data.title ?? undefined} />
          </div>
        )}
        <div className="flex flex-col gap-5 sm:flex-row">
          {data.video_id && !isYt && (
            <a
              href={youtubeAt(data.video_id, null)}
              target="_blank"
              rel="noopener noreferrer"
              className="w-full shrink-0 sm:w-64"
            >
              <MeetingThumbnail
                videoId={data.video_id}
                alt={data.title ?? undefined}
                className="rounded-lg"
                place={place}
                date={data.meeting_date}
              />
            </a>
          )}
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-bold text-gray-900">{data.title || 'Untitled meeting'}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600">
              {place && (
                <span className="inline-flex items-center gap-1">
                  <MapPinIcon className="h-4 w-4" />
                  {place}
                </span>
              )}
              {data.meeting_date && <span>{fmtDate(data.meeting_date)}</span>}
              {data.body_name && <span>{data.body_name}</span>}
            </div>
            <div className="mt-4 flex flex-wrap gap-2 text-sm">
              {data.source_url && (
                <a
                  href={data.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-gray-300 bg-white px-3 py-1.5 text-gray-700 hover:bg-gray-50"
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
                  className="inline-flex items-center gap-1.5 rounded-full border border-gray-300 bg-white px-3 py-1.5 text-gray-700 hover:bg-gray-50"
                >
                  <ArrowTopRightOnSquareIcon className="h-4 w-4" />
                  Archive copy
                </a>
              )}
              {data.our_event_meeting_id != null && (
                <Link
                  to={`/meetings/${data.our_event_meeting_id}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-indigo-800 hover:bg-indigo-100"
                >
                  Our analysis of this meeting
                </Link>
              )}
              <a
                href={data.openpublica_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-full border border-teal-300 bg-teal-50 px-3 py-1.5 text-teal-800 hover:bg-teal-100"
              >
                <ArrowTopRightOnSquareIcon className="h-4 w-4" />
                View on Open Publica
              </a>
            </div>
          </div>
        </div>

        {data.topics.length > 0 && (
          <div className="mt-6 flex flex-wrap gap-2">
            {data.topics.map((t) => (
              <span key={t.topic} className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
                {t.topic}
                {t.conversation_percentage != null && (
                  <span className="ml-1 text-indigo-400">{Math.round(t.conversation_percentage)}%</span>
                )}
              </span>
            ))}
          </div>
        )}

        <section className="mt-6 rounded-lg border border-gray-200 bg-white p-6">
          <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-lg font-semibold text-gray-900">Summary</h2>
            <span className="text-xs font-medium text-teal-700">AI summary by Open Publica</span>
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
          <section className="mt-6 rounded-lg border border-gray-200 bg-white p-6">
            <div className="mb-4 flex items-center justify-between gap-2">
              <h2 className="inline-flex items-center gap-2 text-lg font-semibold text-gray-900">
                <DocumentTextIcon className="h-5 w-5 text-gray-500" />
                Transcript
              </h2>
              <span className="text-xs text-gray-500">Machine transcript by Open Publica</span>
            </div>
            {showTranscript ? (
              <OpenPublicaTranscript meetingId={data.meeting_id} videoId={data.video_id} />
            ) : (
              <button
                type="button"
                onClick={() => setShowTranscript(true)}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Show transcript
              </button>
            )}
          </section>
        )}
      </div>
    </div>
  )
}
