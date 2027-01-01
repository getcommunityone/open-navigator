// HTML5 video player for Open Publica MP4 files on archive.org (#5702) and a city's own meeting portal (#5988).
// Starts at the clip's start second, pauses at its end second, replays from start after ending, and matches the
// YouTube player's play, pause, sound, and end-of-clip behaviour without copying or re-hosting any media.
import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState, type MutableRefObject } from 'react'
import { clipWindow, fileClipMediaUrl, hasReachedClipEnd, type FilePlayerState } from './fileReelPlayer'
import type { PlayerClock } from './useClipPlayer'

export type { FilePlayerState }

export interface FileReelPlayerHandle {
  play: () => void
  pause: () => void
  toggle: () => void
  toggleMute: () => void
  replay: () => void
  /** Back or on by `by` seconds; the clip's end no longer stops the recording. False with no video. */
  seek: (by: number) => boolean
  /** On from the clip's last second, with no end. */
  keepWatching: () => void
}

export interface FileReelPlayerProps {
  /** Direct media URL (Open Publica MP4 on archive.org, or a city portal's own file). Only http(s) URLs are played. */
  src: string
  /** Clip start second (>= 0). */
  start: number
  /** Clip end second (> start). Playback pauses once currentTime reaches end. */
  end: number
  /** Accessible label describing the clip (matches the YouTube iframe title). */
  title: string
  /** Start muted when true (default false: the reader pressed Play to open the player). */
  muted?: boolean
  /** Start playing once metadata loads (default true, matching YouTube's autoplay=1 after click). */
  autoPlay?: boolean
  /** Called when playback state changes ('running' | 'stopped' | 'ended'), matching useClipPlayer. */
  onStateChange?: (state: FilePlayerState) => void
  /** Called once when the clip reaches its end second or the recording ends. */
  onEnded?: () => void
  /** Optional clock ref updated with playback currentTime so ClipCaptions stays synced (#5801). */
  clockRef?: MutableRefObject<PlayerClock | null>
  /** Optional classes for the <video> element. */
  className?: string
}

const END_EPSILON = 0.1

const FileReelPlayer = forwardRef<FileReelPlayerHandle, FileReelPlayerProps>(function FileReelPlayer(
  {
    src,
    start: rawStart,
    end: rawEnd,
    title,
    muted = false,
    autoPlay = true,
    onStateChange,
    onEnded,
    clockRef,
    className = 'h-full w-full bg-black object-contain',
  },
  ref,
) {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const initialSeekDone = useRef(false)
  const endedRef = useRef(false)
  /** The reader moved about, or asked for more: the end second no longer stops the recording. */
  const freeRef = useRef(false)
  const lastStateRef = useRef<FilePlayerState | null>(null)
  const [failed, setFailed] = useState(false)
  const [take, setTake] = useState(0)

  const { start, end, hasEnd } = clipWindow(rawStart, rawEnd)
  const mediaUrl = fileClipMediaUrl(src, start, end)

  const report = useCallback(
    (next: FilePlayerState) => {
      if (lastStateRef.current === next) return
      lastStateRef.current = next
      onStateChange?.(next)
    },
    [onStateChange],
  )

  const startPlayback = useCallback(
    (video: HTMLVideoElement) => {
      let result: Promise<void> | undefined
      try {
        result = video.play()
      } catch {
        report('stopped')
        return
      }
      if (!result || typeof result.catch !== 'function') return
      void result.catch(() => {
        // If browser autoplay policy blocked unmuted playback after a delayed metadata load, retry muted once.
        if (!video.muted) {
          video.muted = true
          try {
            const retry = video.play()
            if (retry && typeof retry.catch === 'function') {
              void retry.catch(() => report('stopped'))
            }
          } catch {
            report('stopped')
          }
        } else {
          report('stopped')
        }
      })
    },
    [report],
  )

  const syncClock = useCallback(
    (video: HTMLVideoElement) => {
      if (clockRef) clockRef.current = { second: video.currentTime, heard: performance.now() }
    },
    [clockRef],
  )

  useEffect(() => {
    initialSeekDone.current = false
    endedRef.current = false
    lastStateRef.current = null
    freeRef.current = false
    if (clockRef) clockRef.current = null
    setFailed(false)
  }, [mediaUrl, take, clockRef])

  const seekToStart = useCallback(
    (video: HTMLVideoElement) => {
      if (Math.abs(video.currentTime - start) > 0.5) {
        video.currentTime = start
      }
    },
    [start],
  )

  const markEnded = useCallback(
    (video: HTMLVideoElement) => {
      if (endedRef.current) return
      endedRef.current = true
      if (!video.paused) video.pause()
      if (hasEnd && !freeRef.current && video.currentTime > end) video.currentTime = end
      syncClock(video)
      report('ended')
      onEnded?.()
    },
    [end, hasEnd, onEnded, report, syncClock],
  )

  const replay = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    endedRef.current = false
    freeRef.current = false
    video.currentTime = start
    startPlayback(video)
  }, [start, startPlayback])

  const seek = useCallback(
    (by: number) => {
      const video = videoRef.current
      if (!video) return false
      const wasOver = endedRef.current || video.ended
      freeRef.current = true
      endedRef.current = false
      video.currentTime = Math.max(0, video.currentTime + by)
      if (wasOver) startPlayback(video)
      return true
    },
    [startPlayback],
  )

  const keepWatching = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    freeRef.current = true
    endedRef.current = false
    // Setting the time also lifts the end the address gave the browser (#t=start,end).
    video.currentTime = end
    startPlayback(video)
  }, [end, startPlayback])

  const play = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    if (endedRef.current || video.ended || (hasEnd && !freeRef.current && video.currentTime >= end - END_EPSILON)) {
      endedRef.current = false
      freeRef.current = false
      video.currentTime = start
    }
    startPlayback(video)
  }, [end, hasEnd, start, startPlayback])

  const pause = useCallback(() => {
    videoRef.current?.pause()
  }, [])

  const toggle = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    if (!video.paused && !video.ended && !endedRef.current) {
      video.pause()
    } else {
      play()
    }
  }, [play])

  const toggleMute = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    video.muted = !video.muted
  }, [])

  useImperativeHandle(ref, () => ({ play, pause, toggle, toggleMute, replay, seek, keepWatching }), [
    keepWatching,
    seek,
    pause,
    play,
    replay,
    toggle,
    toggleMute,
  ])

  const handleLoadedMetadata = () => {
    const video = videoRef.current
    if (!video || initialSeekDone.current) return
    initialSeekDone.current = true
    seekToStart(video)
    syncClock(video)
    if (autoPlay) startPlayback(video)
  }

  const handleTimeUpdate = () => {
    const video = videoRef.current
    if (!video) return
    syncClock(video)
    if (hasReachedClipEnd(video.currentTime, end, hasEnd && !freeRef.current)) {
      markEnded(video)
    }
  }

  const handleSeeked = () => {
    const video = videoRef.current
    if (!video) return
    syncClock(video)
  }

  const handlePlay = () => {
    const video = videoRef.current
    if (!video) return
    if (endedRef.current || (hasEnd && !freeRef.current && video.currentTime >= end - END_EPSILON)) {
      endedRef.current = false
      video.currentTime = start
    }
    syncClock(video)
    report('running')
  }

  const handlePause = () => {
    const video = videoRef.current
    if (!video) return
    syncClock(video)
    if (endedRef.current || video.ended || hasReachedClipEnd(video.currentTime, end, hasEnd && !freeRef.current)) return
    report('stopped')
  }

  const handleEnded = () => {
    const video = videoRef.current
    if (!video) return
    markEnded(video)
  }

  const handleError = () => {
    setFailed(true)
    report('stopped')
  }

  if (!mediaUrl || failed) {
    return (
      <div
        role="alert"
        data-testid="file-reel-error"
        className="flex h-full w-full flex-col items-center justify-center gap-3 bg-black px-4 text-center text-sm text-stone-200"
      >
        <p>This recording could not be played right now.</p>
        {mediaUrl && (
          <button
            type="button"
            onClick={() => {
              setFailed(false)
              setTake((n) => n + 1)
            }}
            className="min-h-[44px] rounded-full bg-[#0f766e] px-5 font-semibold text-white hover:bg-[#115e59]"
          >
            Try again
          </button>
        )}
      </div>
    )
  }

  return (
    <video
      key={`${mediaUrl}-${take}`}
      ref={videoRef}
      src={mediaUrl}
      aria-label={title}
      title={title}
      controls
      playsInline
      preload="metadata"
      autoPlay={autoPlay}
      muted={muted}
      data-testid="file-reel-video"
      data-clip-start={start}
      data-clip-end={end}
      className={className}
      onLoadedMetadata={handleLoadedMetadata}
      onTimeUpdate={handleTimeUpdate}
      onSeeked={handleSeeked}
      onPlay={handlePlay}
      onPause={handlePause}
      onEnded={handleEnded}
      onError={handleError}
    />
  )
})

export default FileReelPlayer
