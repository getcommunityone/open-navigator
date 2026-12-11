import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeftIcon, BuildingLibraryIcon } from '@heroicons/react/24/outline'
import { useQuery } from '@tanstack/react-query'
import { fetchMeetingByVideo } from '../api/openpublica'
import { resolvedMeetingPath } from '../lib/meetingHref'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/**
 * An Open Publica recording served only as its archive.org file (#3069): find the Open Publica meeting that holds it and
 * open our page for it. When none is found, say so and keep the recording as a plainly labelled outside link.
 */
export default function MeetingRecording() {
  const [sp] = useSearchParams()
  const navigate = useNavigate()
  const url = sp.get('u') ?? ''
  useDocumentTitle('Meeting recording')
  const { data, isLoading } = useQuery({
    queryKey: ['meeting-by-recording-url', url],
    queryFn: () => fetchMeetingByVideo('recording', url),
    enabled: Boolean(url),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  const found = resolvedMeetingPath(data)
  if (found) return <Navigate replace to={found} />
  if (isLoading) return <div className="min-h-screen page-bg py-8" data-testid="meeting-resolving" />
  const external = /^https:\/\/archive\.org\/download\/openpublica-/.test(url) ? url : null
  return (
    <div className="min-h-screen page-bg py-8">
      <div className="mx-auto max-w-4xl px-4">
        <button type="button" onClick={() => navigate(-1)} className="mb-4 inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
          <ArrowLeftIcon className="h-4 w-4" />
          Back
        </button>
        <div className="rounded-lg border border-dashed border-gray-200 bg-white p-8 text-center text-sm text-gray-500" data-testid="no-meeting">
          <BuildingLibraryIcon className="mx-auto mb-2 h-5 w-5 text-[#1d6b5f]" />
          We could not find a meeting page for this recording.
          {external && (
            <>
              {' '}
              <a href={external} target="_blank" rel="noopener noreferrer" className="text-[#1d6b5f] hover:underline">Open the recording on archive.org</a>
              {' · '}
            </>
          )}
          <Link to="/search" className="text-[#1d6b5f] hover:underline">Search meetings</Link>
        </div>
      </div>
    </div>
  )
}
