import { forwardRef, useImperativeHandle, useState, type ComponentProps, type Ref } from 'react'
import YouTubePlayer from 'react-player/youtube'
import FilePlayer from 'react-player/file'
import { useQuery } from '@tanstack/react-query'
import { archiveEmbedAt, archiveIdentifier, fetchPlayableFile } from '../lib/archiveOrg'

type PlayerProps = Pick<
  ComponentProps<typeof YouTubePlayer>,
  'playing' | 'onReady' | 'onPlay' | 'onPause' | 'onProgress' | 'progressInterval'
>

interface Props extends PlayerProps {
  /** A YouTube id, or 'ia:<identifier>' for a recording on archive.org (#5700). */
  videoId: string
  /** Seconds the recording is built to start at. */
  start?: number
}

/**
 * The video itself, wherever the recording is (#5700): YouTube's player, or the archive.org file in the browser's own
 * player. Both move and report their time the same way, so the transcript beside them works for either. A recording whose
 * file can't be played gets archive.org's player, which can be moved but doesn't report its time.
 */
const RecordingPlayer = forwardRef<YouTubePlayer, Props>(function RecordingPlayer({ videoId, start = 0, ...player }, ref) {
  const identifier = archiveIdentifier(videoId)
  if (identifier) return <ArchivePlayer key={identifier} ref={ref} identifier={identifier} start={start} {...player} />
  return (
    <YouTubePlayer
      ref={ref}
      url={`https://www.youtube.com/watch?v=${videoId}`}
      width="100%"
      height="100%"
      controls
      config={{ playerVars: { modestbranding: 1, rel: 0, ...(start > 0 ? { start } : {}) } }}
      {...player}
    />
  )
})

export default RecordingPlayer

const ArchivePlayer = forwardRef<YouTubePlayer, PlayerProps & { identifier: string; start: number }>(function ArchivePlayer(
  { identifier, start, ...player },
  ref,
) {
  const [unplayable, setUnplayable] = useState(false)
  const { data: file, isLoading } = useQuery({
    queryKey: ['archive-org-file', identifier],
    queryFn: () => fetchPlayableFile(identifier),
    staleTime: 60 * 60 * 1000,
    retry: 1,
  })
  if (isLoading) {
    return <div className="flex h-full items-center justify-center text-sm text-white">Loading the video…</div>
  }
  if (!file || unplayable) return <ArchiveEmbed ref={ref} identifier={identifier} start={start} />
  return (
    <FilePlayer
      // Both players have the same methods; only the types of their settings differ.
      ref={ref as Ref<unknown> as Ref<FilePlayer>}
      url={start > 0 ? `${file}#t=${start}` : file}
      width="100%"
      height="100%"
      controls
      config={{ attributes: { preload: 'metadata', playsInline: true } }}
      onError={() => setUnplayable(true)}
      {...player}
    />
  )
})

const ArchiveEmbed = forwardRef<YouTubePlayer, { identifier: string; start: number }>(function ArchiveEmbed({ identifier, start }, ref) {
  const [at, setAt] = useState(start)
  useImperativeHandle(ref, () => ({ seekTo: (seconds: number) => setAt(seconds), getCurrentTime: () => at }) as unknown as YouTubePlayer, [at])
  return <iframe src={archiveEmbedAt(identifier, at)} title="Meeting recording on archive.org" className="h-full w-full" allow="fullscreen" />
})
