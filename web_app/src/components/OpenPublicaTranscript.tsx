import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchOpenPublicaTranscript, type OpenPublicaTranscriptSegment } from '../api/openpublica'
import { fmtClock, youtubeAt } from '../lib/openpublicaFormat'
import ReportMistake from './ReportMistake'
import PanelSkeleton from './loading/PanelSkeleton'

/**
 * An Open Publica machine transcript (#2191), fetched when this component mounts (only after the reader asks).
 * Speakers are "Speaker N", never names; text arrives privacy-redacted. Timestamps link the YouTube recording.
 */

const SEGMENTS_SHOWN = 60




export default function OpenPublicaTranscript({ meetingId, videoId }: { meetingId: string; videoId: string | null }) {
  const [all, setAll] = useState(false)
  const { data, isLoading, isError } = useQuery({
    queryKey: ['openpublica-transcript', meetingId],
    queryFn: () => fetchOpenPublicaTranscript(meetingId),
    staleTime: Infinity,
    retry: false,
  })
  const segments: OpenPublicaTranscriptSegment[] = useMemo(() => data?.segments ?? [], [data])
  const shown = all ? segments : segments.slice(0, SEGMENTS_SHOWN)

  if (isLoading) {
    return <PanelSkeleton what="the transcript" minHeight={128} />
  }
  if (isError) {
    return <p className="text-sm text-gray-500">The transcript isn’t available right now.</p>
  }
  if (!segments.length) {
    return <p className="text-sm text-gray-500">No transcript for this meeting.</p>
  }
  return (
    <div>
      <ol className="space-y-2">
        {shown.map((s, i) => (
          <li key={i} className="flex gap-3 text-sm">
            <span className="w-16 shrink-0 text-right font-mono text-xs text-gray-500">
              {videoId && s.start != null ? (
                <a
                  href={youtubeAt(videoId, s.start)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="hover:text-indigo-600"
                >
                  {fmtClock(s.start)}
                </a>
              ) : (
                fmtClock(s.start)
              )}
            </span>
            <span className="min-w-0 text-gray-700">
              {s.speaker && <span className="mr-1.5 text-xs font-semibold text-gray-500">{s.speaker}:</span>}
              {s.text}
            </span>
          </li>
        ))}
      </ol>
      {segments.length > SEGMENTS_SHOWN && (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          className="mt-4 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
        >
          {all ? 'Show less' : `Show all ${segments.length.toLocaleString()} lines`}
        </button>
      )}
      <ReportMistake about={{ recordType: 'transcript', recordId: `openpublica:${meetingId}` }} className="mt-2" />
    </div>
  )
}

