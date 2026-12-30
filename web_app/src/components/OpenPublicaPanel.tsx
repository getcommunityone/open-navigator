import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowTopRightOnSquareIcon } from '@heroicons/react/24/outline'
import { fetchOpenPublicaByVideo, openPublicaMeetingPath } from '../api/openpublica'
import OpenPublicaSummary from './OpenPublicaSummary'
import OpenPublicaTranscript from './OpenPublicaTranscript'

/**
 * On one of our meeting pages: Open Publica's summary and transcript of the same recording (#2191; owner,
 * 2026-12-06: "it has transcripts and analysis we can use"). Renders nothing when Open Publica doesn't have it.
 * Clearly labelled as Open Publica's AI text, with their citation link.
 *
 * `showSummary={false}` (our meeting page, #3090): the page's own Summary section already shows the one summary (Open
 * Publica's only when we hold none), so the panel keeps just the links, the transcript and the attribution.
 *
 * It sits under the video (`MeetingPlayer.underVideo`, #5713), so its transcript scrolls in a list of its own.
 */
export default function OpenPublicaPanel({
  videoId,
  showSummary = true,
}: {
  videoId: string | null | undefined
  showSummary?: boolean
}) {
  const [openSummary, setOpenSummary] = useState(false)
  const [showTranscript, setShowTranscript] = useState(false)
  const { data } = useQuery({
    queryKey: ['openpublica-by-video', videoId],
    queryFn: () => fetchOpenPublicaByVideo(videoId as string),
    enabled: Boolean(videoId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  if (!data) return null

  return (
    <section className="rounded-lg border border-teal-200 bg-white p-4 sm:p-5">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold text-gray-900">Also from Open Publica</h2>
        <div className="flex flex-wrap gap-3 text-sm">
          <Link to={openPublicaMeetingPath(data.meeting_id)} className="inline-flex min-h-[44px] items-center text-teal-700 hover:underline sm:min-h-0">
            Their meeting page here
          </Link>
          <a
            href={data.openpublica_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-[44px] items-center gap-1 text-teal-700 hover:underline sm:min-h-0"
          >
            openpublica.com
            <ArrowTopRightOnSquareIcon className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
      {showSummary && data.summary && (
        <div>
          <button
            type="button"
            onClick={() => setOpenSummary((v) => !v)}
            className="min-h-[44px] text-sm font-medium text-gray-700 hover:text-gray-900 sm:min-h-0"
            aria-expanded={openSummary}
          >
            {openSummary ? '▾' : '▸'} Summary by Open Publica
          </button>
          {openSummary ? (
            <div className="mt-2">
              <OpenPublicaSummary markdown={data.summary} />
            </div>
          ) : (
            data.summary_preview && <p className="mt-1 line-clamp-2 text-sm text-gray-600">{data.summary_preview}</p>
          )}
        </div>
      )}
      {data.transcript_available && (
        <div className="mt-4">
          {showTranscript ? (
            <div role="region" aria-label="Open Publica’s transcript" tabIndex={0} className="max-h-[45dvh] overflow-y-auto pr-3 lg:max-h-80">
              <OpenPublicaTranscript meetingId={data.meeting_id} videoId={data.video_id} />
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setShowTranscript(true)}
              className="min-h-[44px] rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
            >
              Show Open Publica’s transcript
            </button>
          )}
        </div>
      )}
      <p className="mt-3 text-xs text-gray-500">{data.attribution}</p>
    </section>
  )
}
