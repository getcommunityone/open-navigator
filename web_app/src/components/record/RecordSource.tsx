// Where the page comes from (#5569): the meeting's own recording, named, opened at the moment the page is about.
import { ExternalLink } from 'lucide-react'
import { formatTimestamp } from '../../lib/timestamp'
import { archiveIdentifier, archivePageAt, isRecordingId } from '../../lib/archiveOrg'
import { youtubeAt } from '../../lib/openpublicaFormat'
import { useMeetingVideo } from '../MeetingVideoContext'

export default function RecordSource({ of }: { of: string }) {
  const video = useMeetingVideo()
  if (!isRecordingId(video?.videoId)) return null
  const at = video?.item?.seconds ?? null
  const archiveId = archiveIdentifier(video?.videoId)
  const site = archiveId ? 'archive.org' : 'YouTube'
  return (
    <p className="m-0 mt-3 text-sm text-stone-700" data-testid="record-source">
      Source: {of}.{' '}
      <a
        href={archiveId ? archivePageAt(archiveId, at) : youtubeAt(video?.videoId as string, at)}
        target="_blank"
        rel="noopener noreferrer"
        className="flex min-h-[44px] w-fit items-center gap-1 font-semibold text-teal-800 underline underline-offset-2 hover:text-teal-950 sm:inline-flex sm:min-h-0"
      >
        {at ? `The recording on ${site}, at ${formatTimestamp(at)}` : `The recording on ${site}`}
        <ExternalLink size={14} aria-hidden="true" className="shrink-0" />
      </a>
    </p>
  )
}
