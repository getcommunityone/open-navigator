// Where the page comes from (#5569): the meeting's own recording, named, opened at the moment the page is about.
import { ExternalLink } from 'lucide-react'
import { formatTimestamp } from '../../lib/timestamp'
import { youtubeAt } from '../../lib/openpublicaFormat'
import { useMeetingVideo } from '../MeetingVideoContext'

const YT_ID = /^[A-Za-z0-9_-]{11}$/

export default function RecordSource({ of }: { of: string }) {
  const video = useMeetingVideo()
  if (!video?.videoId || !YT_ID.test(video.videoId)) return null
  const at = video.item?.seconds ?? null
  return (
    <p className="m-0 mt-3 text-sm text-stone-700" data-testid="record-source">
      Source: {of}.{' '}
      <a
        href={youtubeAt(video.videoId, at)}
        target="_blank"
        rel="noopener noreferrer"
        className="flex min-h-[44px] w-fit items-center gap-1 font-semibold text-teal-800 underline underline-offset-2 hover:text-teal-950 sm:inline-flex sm:min-h-0"
      >
        {at ? `The recording on YouTube, at ${formatTimestamp(at)}` : 'The recording on YouTube'}
        <ExternalLink size={14} aria-hidden="true" className="shrink-0" />
      </a>
    </p>
  )
}
