import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type ReactPlayer from 'react-player/youtube'
import { firstPlayJump, jumpAndPlay } from '../lib/youtubeEmbed'
import { useQuery } from '@tanstack/react-query'
import { VideoCameraIcon, MagnifyingGlassIcon, PlayIcon, MapPinIcon } from '@heroicons/react/24/outline'
import api from '../lib/api'
import { isOnScreen } from '../lib/recordingPopup'
import { extractKeywords, findBestMatch, isConfidentMatch, itemMoment } from '../lib/transcriptMatch'
import { formatTimestamp } from '../lib/timestamp'
import { archiveIdentifier, archivePageAt } from '../lib/archiveOrg'
import { useMeetingVideo } from './MeetingVideoContext'
import RecordingPlayer from './RecordingPlayer'
import ReportMistake from './ReportMistake'
import SpeakerTurnTranscript, { type SpeakerTurn } from './SpeakerTurnTranscript'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs'
import { SUMMARY_HEIGHT, TRANSCRIPT_LIST_HEIGHT, useFollowRow } from '../hooks/useFollowRow'

/**
 * Embedded meeting recording (`RecordingPlayer`: YouTube or archive.org) plus a timed, clickable transcript.
 *
 * The transcript cues come from /meeting/{videoId}/transcript. Clicking a cue
 * seeks the player to that second ("jump to points in the meeting"); the cue
 * under the playhead is highlighted and auto-scrolled into view as the video
 * plays. If no transcript exists the player still embeds, sans cues.
 *
 * The video stays in view while the reader reads (#5678): on the left of the transcript on a computer, at the top of
 * the screen on a phone. A page that gives a `summary` gets Summary and Transcript tabs beside the video. On a computer a
 * long summary scrolls in its own panel, as the transcript does, and `underVideo` fills the space under the video, so
 * neither side is left empty (#5713).
 *
 * Reused on the decision and legislation drilldowns — anywhere a meeting has a
 * `meeting_video_id`.
 *
 * On a meeting page whose meeting Claude Pass 2 read (`transcriptKind === 'speaker_turns'`), the transcript is the
 * speaker-turn one from /meeting/{id}/turns instead (#3090 part 2); if that comes back empty, the caption cues show.
 */

interface TranscriptCue {
  start: number
  text: string
}

interface MeetingTranscript {
  video_id: string
  has_transcript: boolean
  language?: string | null
  segment_count: number
  segments: TranscriptCue[]
}

interface MeetingPlayerProps {
  videoId: string
  /** Optional caption shown under the player (e.g. the meeting name + date). */
  caption?: string
  /**
   * Optional text describing the specific decision/bill on this page (headline +
   * statement). When supplied, the player tries to locate where it was discussed
   * in the transcript and offers a "jump to this moment" seek + cue highlighting.
   */
  targetText?: string
  /**
   * `targetText` is one agenda item: use the stricter search for where it is taken up, the same one as the page's
   * Watch button (#5367), so both give the same time, or neither does.
   */
  targetIsItem?: boolean
  /** Where `decision_clip` starts that item, checked against the words the way the Watch button does (#5569). */
  clipStart?: number | null
  /**
   * Seconds to start the recording at, from a citation's deep link (`/meetings/:id?t=…`, CORE-2.1 #240).
   * The player seeks there once it's ready.
   */
  startAt?: number | null
  /**
   * The meeting page's summary (#3090), in its own tab next to the transcript's (#5678). Pages without one leave it
   * out, and then there are no tabs.
   */
  summary?: ReactNode
  /** Page content under the video on a computer, and after the words on a phone (#5713). */
  underVideo?: ReactNode
  /** The page's address: a `#summary` or `#transcript` link opens that tab, each time it is pressed (`key`). */
  link?: { hash: string; key: string } | null
  /** What the meeting page's transcript is made of (GET /api/meeting/{id} `transcript_kind`, #3090). */
  transcriptKind?: 'speaker_turns' | 'captions'
  /** The meeting whose speaker turns to read when `transcriptKind` is 'speaker_turns'. */
  meetingId?: number | string
}

type PlayerTab = 'summary' | 'transcript'

/** The tab a link on the page names, if any. */
export function linkTab(hash: string | null | undefined): PlayerTab | null {
  return hash === '#summary' ? 'summary' : hash === '#transcript' ? 'transcript' : null
}

const NO_TURNS: SpeakerTurn[] = []
const NO_CUES: TranscriptCue[] = []

export default function MeetingPlayer({
  videoId,
  caption,
  targetText,
  targetIsItem = false,
  clipStart,
  startAt,
  summary,
  underVideo,
  link,
  transcriptKind = 'captions',
  meetingId,
}: MeetingPlayerProps) {
  const playerRef = useRef<ReactPlayer>(null)
  const topRef = useRef<HTMLDivElement>(null)
  const videoRef = useRef<HTMLDivElement>(null)
  const [playedSeconds, setPlayedSeconds] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [query, setQuery] = useState('')
  // A link to a moment is about the words said there, so it opens on the transcript.
  const [tab, setTab] = useState<PlayerTab>(
    () => linkTab(link?.hash) ?? (startAt != null && startAt >= 0 ? 'transcript' : 'summary'),
  )
  const linkHash = link?.hash
  const linkKey = link?.key
  useEffect(() => {
    const want = linkTab(linkHash)
    if (!want) return
    setTab(want)
    // Once the tab shows: the video at the top of the screen with the words next to it, and the keyboard in that part.
    const frame = requestAnimationFrame(() => {
      topRef.current?.scrollIntoView({ block: 'start' })
      document.getElementById(want)?.focus({ preventScroll: true })
    })
    return () => cancelAnimationFrame(frame)
  }, [linkHash, linkKey])
  const startedAtRef = useRef(false)
  // The player is built with the cited moment, so its first play is already there.
  const [firstStart] = useState(() => (startAt != null && startAt > 0 ? Math.floor(startAt) : 0))

  const wantTurns = transcriptKind === 'speaker_turns' && meetingId != null && meetingId !== ''
  const { data: turnsData, isLoading: turnsLoading } = useQuery<SpeakerTurn[]>({
    queryKey: ['meeting-turns', meetingId],
    queryFn: async () => {
      const response = await api.get(`/meeting/${meetingId}/turns`)
      return Array.isArray(response.data) ? response.data : []
    },
    enabled: wantTurns,
    staleTime: 5 * 60 * 1000,
  })
  const turns = turnsData ?? NO_TURNS
  const showTurns = wantTurns && turns.length > 0

  const { data, isLoading: captionsLoading } = useQuery<MeetingTranscript>({
    queryKey: ['meeting-transcript', videoId],
    queryFn: async () => {
      const response = await api.get(`/meeting/${videoId}/transcript`)
      return response.data
    },
    // Captions only when there is no speaker-turn transcript to show.
    enabled: !!videoId && (!wantTurns || (!turnsLoading && turns.length === 0)),
    staleTime: 5 * 60 * 1000,
  })
  const isLoading = wantTurns ? turnsLoading || (!showTurns && captionsLoading) : captionsLoading

  // With speaker turns, their served text stands in for the cues, so "jump to where this was discussed" still works.
  const cues = useMemo<TranscriptCue[]>(
    () =>
      showTurns
        ? turns.filter((t) => !!t.text).map((t) => ({ start: t.start_seconds, text: t.text as string }))
        : (data?.segments ?? NO_CUES),
    [showTurns, turns, data],
  )

  // Best-guess location of *this* decision/bill within the transcript, derived
  // by IDF-weighted keyword matching against the page's target text.
  const match = useMemo(() => {
    if (!targetText || cues.length === 0) return null
    if (targetIsItem) return itemMoment(cues, targetText, clipStart)
    const keywords = extractKeywords(targetText)
    const m = findBestMatch(cues, keywords)
    return isConfidentMatch(m, keywords.length) ? m : null
  }, [cues, targetText, targetIsItem, clipStart])

  // A decision's page opens its recording and transcript where the item is taken up, not at 0:00 (#5569).
  const openAt = startAt != null && startAt >= 0 ? startAt : targetIsItem ? (match?.startSeconds ?? null) : null

  const highlightSet = useMemo(() => new Set(match?.windowIndices ?? []), [match])

  // Index of the cue currently under the playhead: the last cue whose start is
  // <= the current time. Recomputed only when time or cues change.
  const activeIndex = useMemo(() => {
    if (cues.length === 0) return -1
    let lo = 0
    let hi = cues.length - 1
    let found = -1
    while (lo <= hi) {
      const mid = (lo + hi) >> 1
      if (cues[mid].start <= playedSeconds + 0.25) {
        found = mid
        lo = mid + 1
      } else {
        hi = mid - 1
      }
    }
    return found
  }, [cues, playedSeconds])

  // Filtered view of the transcript (case-insensitive substring on cue text).
  const visibleCues = useMemo(() => {
    if (!query.trim()) return cues.map((cue, idx) => ({ cue, idx }))
    const q = query.trim().toLowerCase()
    return cues.map((cue, idx) => ({ cue, idx })).filter(({ cue }) => cue.text.toLowerCase().includes(q))
  }, [cues, query])

  // The line being spoken stays in view inside the list, but not while the reader searches it (it may not be there).
  const hasTabs = !!summary
  const reading = !hasTabs || tab === 'transcript'
  const followCue = useFollowRow(activeIndex, reading && !query.trim())
  const cueListRef = followCue.ref
  useEffect(() => {
    const list = cueListRef.current
    const row =
      targetIsItem && match ? list?.querySelector<HTMLElement>(`[data-cue="${match.windowIndices[0]}"]`) : null
    if (list && row) list.scrollTop = row.offsetTop - list.offsetTop
  }, [match, targetIsItem, cueListRef])

  // Nothing moves the player until the reader asks to play (#5626).
  const seekTo = (seconds: number) => {
    startedAtRef.current = true
    jumpAndPlay(playerRef.current, seconds)
    setPlaying(true)
  }

  // The Watch button and a claim's time play here rather than in a second copy of the video (#5679).
  const setPagePlayer = useMeetingVideo()?.setPagePlayer
  const seekRef = useRef(seekTo)
  seekRef.current = seekTo
  useEffect(() => {
    if (!setPagePlayer) return
    setPagePlayer({
      onScreen: () => isOnScreen(videoRef.current?.getBoundingClientRect(), window.innerHeight),
      show: () => topRef.current?.scrollIntoView({ block: 'start' }),
      play: (seconds) => seekRef.current(seconds),
    })
    return () => setPagePlayer(null)
  }, [setPagePlayer])

  // With no words to show beside the video, that side would be the empty one, so the page's own content goes there.
  const noWords = !hasTabs && !isLoading && cues.length === 0
  const archiveId = archiveIdentifier(videoId)

  const transcript = (
    <>
      {isLoading ? (
        <div className="mt-4 text-sm text-gray-500">Loading transcript…</div>
      ) : showTurns ? (
        <SpeakerTurnTranscript turns={turns} playedSeconds={playedSeconds} follow={reading} onSeek={seekTo} />
      ) : cues.length > 0 ? (
        <div className="mt-5">
          <div className="flex items-center justify-between gap-3 mb-2">
            <h3 className="text-sm font-semibold text-gray-900">
              Transcript
              <span className="ml-2 font-normal text-gray-500">
                {cues.length.toLocaleString()} lines · press one to play it
              </span>
            </h3>
          </div>

          <div className="relative mb-2">
            <MagnifyingGlassIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search the transcript…"
              className="min-h-[44px] w-full rounded-md border border-gray-200 py-2 pl-9 pr-3 text-sm focus:border-blue-400 focus:outline-none focus:ring-1 focus:ring-blue-400"
            />
          </div>

          <div
            {...followCue}
            data-testid="cue-list"
            className={`${TRANSCRIPT_LIST_HEIGHT} overflow-y-auto rounded-md border border-gray-100 divide-y divide-gray-50`}
          >
            {visibleCues.length === 0 ? (
              <div className="p-4 text-sm text-gray-500">No cues match “{query}”.</div>
            ) : (
              visibleCues.map(({ cue, idx }) => {
                const isActive = idx === activeIndex
                const isMatch = highlightSet.has(idx)
                return (
                  <button
                    key={idx}
                    data-cue={idx}
                    data-active={isActive || undefined}
                    onClick={() => seekTo(cue.start)}
                    className={`group flex min-h-[44px] w-full items-start gap-3 px-3 py-2 text-left transition-colors ${
                      isActive ? 'bg-blue-50' : isMatch ? 'bg-amber-50/60 hover:bg-amber-50' : 'hover:bg-gray-50'
                    } ${isMatch ? 'border-l-2 border-amber-400' : 'border-l-2 border-transparent'}`}
                  >
                    <span
                      className={`mt-0.5 inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 font-mono text-xs tabular-nums ${
                        isActive
                          ? 'bg-blue-600 text-white'
                          : 'bg-gray-100 text-gray-600 group-hover:bg-blue-100 group-hover:text-blue-700'
                      }`}
                    >
                      <PlayIcon className="h-3 w-3" />
                      {formatTimestamp(cue.start)}
                    </span>
                    <span className={`text-sm leading-relaxed ${isActive ? 'text-gray-900' : 'text-gray-700'}`}>
                      {cue.text}
                    </span>
                  </button>
                )
              })
            )}
          </div>
        </div>
      ) : (
        <a
          href={archiveId ? archivePageAt(archiveId) : `https://www.youtube.com/watch?v=${videoId}`}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 inline-flex min-h-[44px] items-center gap-1.5 text-sm text-blue-600 hover:text-blue-700 hover:underline"
        >
          <VideoCameraIcon className="h-4 w-4" />
          {archiveId ? 'Open on archive.org →' : 'Open on YouTube →'}
        </a>
      )}
      {!isLoading && (showTurns || cues.length > 0) && (
        <p className="mt-2 text-xs text-gray-500" data-testid="machine-transcript-note">
          Machine transcript made from the video's audio or captions. It can mishear names and places, so check the
          video before quoting it.
        </p>
      )}
      {/* #4284: the transcript is the recording's, whichever page shows it. */}
      {!isLoading && cues.length > 0 && (
        <ReportMistake about={{ recordType: 'transcript', recordId: `video:${videoId}` }} />
      )}
    </>
  )

  return (
    <div className="mb-6 rounded-lg bg-white p-4 shadow-sm sm:p-6">
      <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
        <VideoCameraIcon className="h-5 w-5" />
        Watch the meeting
      </h2>

      {/* #3399: the page's #transcript anchor, which the home map's popup opens. It sits above the video, so the reader
          lands on the video with the words next to it (#5678). */}
      <div ref={topRef} id="transcript" className="scroll-mt-[calc(var(--site-header-h,0px)+8px)] focus:outline-none" />
      <div className="flex flex-col lg:grid lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:items-start lg:gap-6">
        {/* On a computer the whole left side stays in view; on a phone (`contents`) only the video does. */}
        <div className="max-lg:contents lg:sticky lg:top-[calc(var(--site-header-h,0px)+16px)]">
          {/* Player */}
          <div className="z-20 max-lg:sticky max-lg:top-[var(--site-header-h,0px)] max-lg:-mx-4 max-lg:bg-white max-lg:pb-2 sm:max-lg:mx-0">
            <div ref={videoRef} className="relative w-full overflow-hidden bg-black sm:rounded-lg" style={{ aspectRatio: '16 / 9' }}>
              <RecordingPlayer
                ref={playerRef}
                videoId={videoId}
                start={firstStart}
                playing={playing}
                onReady={() => {
                  // The transcript shows the moment the recording will start at.
                  if (openAt != null && !startedAtRef.current) setPlayedSeconds(openAt)
                }}
                onPlay={() => {
                  setPlaying(true)
                  // The first play starts at the cited moment, or on a decision's page at its item, found once the transcript is in.
                  if (openAt == null || startedAtRef.current) return
                  startedAtRef.current = true
                  const jump = firstPlayJump(openAt, playerRef.current?.getCurrentTime())
                  if (jump != null) jumpAndPlay(playerRef.current, jump)
                }}
                onPause={() => setPlaying(false)}
                progressInterval={500}
                onProgress={({ playedSeconds }) => setPlayedSeconds(playedSeconds)}
              />
            </div>
          </div>

          {/* The page's title says it already, and a phone needs the room for the words. */}
          {caption && <p className="mt-3 text-sm text-gray-600 max-lg:hidden">{caption}</p>}

          {startAt != null && startAt >= 0 && (
            <button
              onClick={() => seekTo(startAt)}
              className="mt-3 inline-flex min-h-[44px] items-center gap-2 rounded-md bg-teal-50 px-3 py-2 text-sm font-medium text-teal-800 ring-1 ring-inset ring-teal-200 transition-colors hover:bg-teal-100"
            >
              <PlayIcon className="h-4 w-4" />
              Starting at the cited moment
              <span className="font-mono text-xs tabular-nums text-teal-600">{formatTimestamp(startAt)}</span>
            </button>
          )}

          {/* Auto-located moment for this specific decision/bill */}
          {match && (
            <button
              onClick={() => {
                setQuery('')
                seekTo(match.startSeconds)
              }}
              className="mt-3 inline-flex min-h-[44px] items-center gap-2 rounded-md bg-amber-50 px-3 py-2 text-sm font-medium text-amber-800 ring-1 ring-inset ring-amber-200 transition-colors hover:bg-amber-100"
            >
              <MapPinIcon className="h-4 w-4" />
              Jump to where this was discussed
              <span className="font-mono text-xs tabular-nums text-amber-800">
                {formatTimestamp(match.startSeconds)}
              </span>
            </button>
          )}

          {!noWords && underVideo && <div className="mt-5 min-w-0 empty:hidden max-lg:order-last">{underVideo}</div>}
        </div>

        <div className="mt-4 min-w-0 lg:mt-0">
          {hasTabs ? (
            <Tabs value={tab} onValueChange={(v) => setTab(v as PlayerTab)}>
              <TabsList aria-label="Read along with the video">
                <TabsTrigger value="summary" className="min-h-[44px] focus-visible:ring-inset">
                  Summary
                </TabsTrigger>
                <TabsTrigger value="transcript" className="min-h-[44px] focus-visible:ring-inset">
                  Transcript
                </TabsTrigger>
              </TabsList>
              {/* Both stay on the page, so a search on the page and a link to either part still find them. */}
              <TabsContent value="summary" forceMount className="data-[state=inactive]:hidden">
                <div
                  role="region"
                  aria-label="Summary of the meeting"
                  tabIndex={0}
                  className={`${SUMMARY_HEIGHT} rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-700`}
                >
                  {summary}
                </div>
              </TabsContent>
              <TabsContent value="transcript" forceMount className="data-[state=inactive]:hidden">
                {transcript}
              </TabsContent>
            </Tabs>
          ) : (
            transcript
          )}
          {noWords && underVideo && <div className="mt-5 min-w-0 empty:hidden">{underVideo}</div>}
        </div>
      </div>
    </div>
  )
}
