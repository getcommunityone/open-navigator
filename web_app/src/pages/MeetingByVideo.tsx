import { Link, Navigate, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeftIcon, BuildingLibraryIcon } from '@heroicons/react/24/outline'
import MeetingPlayer from '../components/MeetingPlayer'
import OpenPublicaPanel from '../components/OpenPublicaPanel'
import { useQuery } from '@tanstack/react-query'
import { fetchMeetingByVideo, fetchOpenPublicaByVideo } from '../api/openpublica'
import { resolvedMeetingPath } from '../lib/meetingHref'
import { parseTimestamp } from '../lib/timestamp'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/**
 * A recording with no analyzed meeting page (#3069): the video on top, and below it whatever summary we hold (Open Publica's,
 * when it has the recording) or a plain "No summary yet". The timed transcript sits under the player. Nothing is invented.
 */
export default function MeetingByVideo() {
  const { videoId = '' } = useParams<{ videoId: string }>()
  const [sp] = useSearchParams()
  const navigate = useNavigate()
  const startAt = parseTimestamp(sp.get('t'))
  const { data: op, isLoading } = useQuery({
    queryKey: ['openpublica-by-video', videoId],
    queryFn: () => fetchOpenPublicaByVideo(videoId),
    enabled: Boolean(videoId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  // An analyzed meeting has its own page with the headline, votes and sides: go there, at the quoted moment (#3069).
  const { data: ref, isLoading: refLoading } = useQuery({
    queryKey: ['meeting-by-video', videoId],
    queryFn: () => fetchMeetingByVideo(videoId),
    enabled: Boolean(videoId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  const title = op?.title || 'Meeting recording'
  useDocumentTitle(title)
  const caption = [op?.body_name, op?.meeting_date].filter(Boolean).join(' · ')

  const analyzed = ref?.event_meeting_id != null ? resolvedMeetingPath(ref, sp.get('t')) : undefined
  if (analyzed) return <Navigate replace to={analyzed} />
  if (refLoading) return <div className="min-h-screen page-bg py-8" data-testid="meeting-resolving" />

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
        {!isLoading && !op && (
          <div className="rounded-lg border border-dashed border-gray-200 bg-white p-8 text-center text-sm text-gray-500" data-testid="no-summary">
            No summary yet. The recording and its transcript, where we hold one, are above.{' '}
            <Link to="/search" className="text-[#1d6b5f] hover:underline">Search meetings</Link>
          </div>
        )}
      </div>
    </div>
  )
}
