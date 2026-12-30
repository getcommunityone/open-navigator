import { readableCase } from '../lib/readableCase'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import ReactPlayer from 'react-player/youtube'
import { popupPlace, scrolledAway } from '../lib/recordingPopup'
import { jumpAndPlay } from '../lib/youtubeEmbed'
import { useQuery } from '@tanstack/react-query'
import { PlayIcon } from '@heroicons/react/24/solid'
import { ArrowsPointingOutIcon, XMarkIcon, FilmIcon } from '@heroicons/react/24/outline'
import api from '../lib/api'
import { captionWords, mayQuote } from './record/momentWords'
import { buildCueIndex, extractKeywords, findBestMatchIndexed, isConfidentMatch, itemMoment, type Cue } from '../lib/transcriptMatch'

/**
 * MeetingVideoContext — "evidence links" model for the decision page.
 *
 * Any <EvidenceLink text="…the claim…" /> dropped next to an assertion resolves
 * that text against the meeting's timestamped transcript cues (the SAME IDF
 * matcher MeetingPlayer uses) and, on click, opens ONE persistent floating
 * player, seeked to that moment, with the matched cue quoted underneath. It opens
 * large; once the reader scrolls it moves to the bottom-left corner (the bottom
 * edge on a phone) and keeps playing, so it never covers what they are reading.
 *
 * ONE VIDEO: a page that shows its own player (MeetingPlayer) plays there instead.
 * Watch goes to it, and a claim's pill uses it when it is on screen (#5679).
 *
 * HONESTY: timestamps are DERIVED from the real transcript, never fabricated. If
 * a claim has no confident cue match (or the meeting has no transcript), the
 * pill renders nothing rather than inventing a moment.
 */

interface Resolved {
  seconds: number
  label: string
  cueText: string
}

/** The player drawn in the page itself, which `MeetingPlayer` hands over while it is on the page. */
export interface PagePlayer {
  onScreen: () => boolean
  /** Bring the player into view. */
  show: () => void
  play: (seconds: number) => void
}

interface MeetingVideoCtx {
  /** A video exists (popout can play it, even with no transcript to match). */
  hasVideoId: boolean
  resolve: (text: string) => Resolved | null
  playClip: (text: string) => void
  /** Where the meeting takes up this page's item (`itemText`), or null when we can't be sure (#5367). */
  item: Resolved | null
  /** Play from that moment, or the full recording from the start when there is none. */
  playItem: () => void
  videoId: string | null
  /** The recording's timed words, empty while they load or when we hold none. */
  cues: Cue[]
  /** Hands over the page's own player, or takes it back with null. */
  setPagePlayer: (player: PagePlayer | null) => void
}

const Ctx = createContext<MeetingVideoCtx | null>(null)

/** The page's recording and the moment it is about; null on a page with no `MeetingVideoProvider`. */
// eslint-disable-next-line react-refresh/only-export-components
export function useMeetingVideo(): MeetingVideoCtx | null {
  return useContext(Ctx)
}

// Minimum confidence gate is shared with MeetingPlayer via isConfidentMatch (#5377).

function fmt(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(sec)}` : `${m}:${pad(sec)}`
}

/** The words shown under the player, each said once, or none when they may not be quoted (`mayQuote`, #5569). The video still plays. */
function quotable(cues: Cue[]): string {
  const words = captionWords(cues).filter(Boolean).join(' ')
  return mayQuote(words, '') ? words : ''
}

export function MeetingVideoProvider({
  videoId,
  caption,
  itemText,
  clipStart,
  startAt,
  children,
}: {
  videoId?: string | null
  caption?: string
  /** The page's own agenda item (headline and decision), for the Watch button's start time. */
  itemText?: string
  /** Where `decision_clip` starts the item, used only when its words are heard there (`itemMoment`, #5569). */
  clipStart?: number | null
  /** The moment a citation's link asked for (`?t=`), on a page that is about the whole meeting. */
  startAt?: number | null
  children: ReactNode
}) {
  const playerRef = useRef<ReactPlayer>(null)
  const pagePlayer = useRef<PagePlayer | null>(null)
  const setPagePlayer = useCallback((player: PagePlayer | null) => {
    pagePlayer.current = player
  }, [])
  const [mounted, setMounted] = useState(false) // player mounted after first open
  const [open, setOpen] = useState(false)
  const [docked, setDocked] = useState(false) // small, in the corner, once the reader scrolls
  const [playing, setPlaying] = useState(false)
  const [ready, setReady] = useState(false)
  const pendingRef = useRef<number | null>(null) // seek queued until player ready
  const [active, setActive] = useState<Resolved | null>(null)
  // The first moment asked for. The player is built with it, so a phone that waits for a second tap still starts there.
  const [firstStart, setFirstStart] = useState(0)

  const { data } = useQuery({
    queryKey: ['meeting-transcript', videoId],
    enabled: !!videoId,
    staleTime: 10 * 60 * 1000,
    queryFn: async () => (await api.get(`/meeting/${videoId}/transcript`)).data,
  })
  const cues: Cue[] = data?.segments ?? []

  // Tokenize the transcript ONCE per video; every claim/badge match reuses this
  // index instead of re-tokenizing all cues (the old hot path: 15-30 badges ×
  // thousands of cues re-tokenized on each render = the slow page render).
  const cueIndex = useMemo(() => buildCueIndex(cues), [cues])

  const matchText = useCallback(
    (text: string): Resolved | null => {
      if (!videoId || cueIndex.cues.length === 0 || !text?.trim()) return null
      const keywords = extractKeywords(text)
      const m = findBestMatchIndexed(cueIndex, keywords)
      if (!m || !isConfidentMatch(m, keywords.length)) return null
      const idxs = m.windowIndices.length ? m.windowIndices : [0]
      return { seconds: m.startSeconds, label: fmt(m.startSeconds), cueText: quotable(idxs.map((i) => cueIndex.cues[i])) }
    },
    [videoId, cueIndex],
  )

  const seek = useCallback((seconds: number) => {
    const p = playerRef.current
    if (p && ready) {
      jumpAndPlay(p, seconds)
      setPlaying(true)
    } else {
      pendingRef.current = seconds
    }
  }, [ready])

  const item = useMemo<Resolved | null>(() => {
    if (videoId && startAt != null) return { seconds: startAt, label: fmt(startAt), cueText: '' }
    const m = videoId && itemText ? itemMoment(cueIndex.cues, itemText, clipStart) : null
    if (!m) return null
    return { seconds: m.startSeconds, label: fmt(m.startSeconds), cueText: quotable(m.windowIndices.map((i) => cueIndex.cues[i])) }
  }, [videoId, itemText, clipStart, startAt, cueIndex])

  const play = useCallback(
    (moment: Resolved | null) => {
      const seconds = moment?.seconds ?? 0
      setActive(moment ?? { seconds: 0, label: fmt(0), cueText: '' })
      if (!mounted) setFirstStart(Math.floor(seconds))
      setMounted(true)
      setOpen(true)
      seek(seconds)
    },
    [mounted, seek],
  )

  const close = useCallback(() => {
    setOpen(false)
    setPlaying(false)
    setDocked(false)
  }, [])

  /** Play in the page's own player, so the same recording is never on screen twice. False when the popup must do it. */
  const playInPage = useCallback(
    (moment: Resolved | null, goThere: boolean): boolean => {
      const player = pagePlayer.current
      if (!player || !(goThere || player.onScreen())) return false
      close()
      if (goThere) player.show()
      player.play(moment?.seconds ?? 0)
      return true
    },
    [close],
  )

  const playClip = useCallback(
    (text: string) => {
      const moment = matchText(text)
      if (!playInPage(moment, false)) play(moment)
    },
    [matchText, play, playInPage],
  )
  const playItem = useCallback(() => {
    if (!playInPage(item, true)) play(item)
  }, [item, play, playInPage])

  // Only classes change when it docks: moving or remounting the iframe would restart the video.
  useEffect(() => {
    if (!open || docked) return
    const from = window.scrollY
    const onScroll = () => {
      if (scrolledAway(from, window.scrollY)) setDocked(true)
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [open, docked])

  const onReady = () => {
    setReady(true)
    if (pendingRef.current != null) {
      jumpAndPlay(playerRef.current, pendingRef.current)
      setPlaying(true)
      pendingRef.current = null
    }
  }

  const ctx = useMemo<MeetingVideoCtx>(
    () => ({ hasVideoId: !!videoId, resolve: matchText, playClip, item, playItem, videoId: videoId || null, cues: cueIndex.cues, setPagePlayer }),
    [videoId, matchText, playClip, item, playItem, cueIndex, setPagePlayer],
  )

  return (
    <Ctx.Provider value={ctx}>
      {children}

      {mounted && videoId && (
        <div
          data-testid="recording-popup"
          data-docked={docked}
          className={`fixed z-50 max-h-[90vh] supports-[height:100dvh]:max-h-[90dvh] overflow-y-auto transition-opacity ${popupPlace(docked)} ${open ? 'opacity-100' : 'pointer-events-none opacity-0'}`}
        >
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl ring-1 ring-slate-900/5">
            <div className="flex items-center justify-between bg-slate-900 px-3 py-2">
              <span className="flex min-w-0 items-center gap-2 font-mono text-[11px] text-slate-300">
                <FilmIcon className="h-3.5 w-3.5 shrink-0 text-teal-400" />
                <span className={docked ? 'line-clamp-1' : ''}>{caption || 'Meeting recording'}</span>
              </span>
              <span className="flex shrink-0 items-center gap-1">
                {docked && (
                  <button
                    type="button"
                    onClick={() => setDocked(false)}
                    aria-label="Make the video bigger"
                    title="Make the video bigger"
                    className="rounded p-1 text-slate-400 hover:bg-slate-700 hover:text-white"
                  >
                    <ArrowsPointingOutIcon className="h-4 w-4" />
                  </button>
                )}
                <button
                  onClick={close}
                  aria-label="Close video"
                  className="rounded p-1 text-slate-400 hover:bg-slate-700 hover:text-white"
                >
                  <XMarkIcon className="h-4 w-4" />
                </button>
              </span>
            </div>
            <div className="relative w-full bg-black" style={{ aspectRatio: '16 / 9' }}>
              <ReactPlayer
                ref={playerRef}
                url={`https://www.youtube.com/watch?v=${videoId}`}
                width="100%"
                height="100%"
                controls
                playing={playing}
                onReady={onReady}
                onPlay={() => setPlaying(true)}
                onPause={() => setPlaying(false)}
                config={{ playerVars: { modestbranding: 1, rel: 0, start: firstStart } }}
              />
            </div>
            {active?.cueText && !docked && (
              <div className="px-3 py-3">
                <div className="font-mono text-[10px] text-teal-600">
                  ▶ {active.label}
                </div>
                <p className="mt-1 text-sm italic leading-relaxed text-slate-600">“{readableCase(active.cueText)}”</p>
              </div>
            )}
          </div>
        </div>
      )}
    </Ctx.Provider>
  )
}

/**
 * Inline ▶ mm:ss pill next to a claim. Renders only when the claim text matches
 * a real transcript cue with enough confidence — otherwise nothing.
 */
export function EvidenceLink({ text }: { text?: string | null }) {
  const ctx = useContext(Ctx)
  const resolved = useMemo(() => (ctx && text ? ctx.resolve(text) : null), [ctx, text])
  if (!ctx || !text || !resolved) return null
  return (
    <button
      onClick={() => ctx.playClip(text)}
      title={`Jump to ${resolved.label} in the recording`}
      className="relative ml-1.5 inline-flex translate-y-px items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-2 py-0.5 align-middle font-mono text-[11px] font-medium text-teal-700 transition-colors hover:border-teal-400 hover:bg-teal-100 max-sm:after:absolute max-sm:after:-inset-x-1 max-sm:after:-inset-y-3 max-sm:after:content-['']"
    >
      <PlayIcon className="h-2.5 w-2.5" />
      {resolved.label}
    </button>
  )
}

/** Opens the recording from inside a sentence, at the page's item. With no video the words stay, as plain text. */
export function RecordingTextLink({ children }: { children: ReactNode }) {
  const ctx = useContext(Ctx)
  if (!ctx || !ctx.hasVideoId) return <>{children}</>
  return (
    <button
      type="button"
      onClick={ctx.playItem}
      className="min-h-[44px] font-medium text-[#1d6b5f] underline underline-offset-2 hover:text-[#155448] sm:min-h-[32px]"
    >
      {children}
    </button>
  )
}

/**
 * The Watch button at the top of a decision's or a meeting's page (#5367, #5569). It names the time when we know where the
 * meeting takes the item up, and plays from there. Otherwise it says it plays the full recording: a wrong moment is worse
 * than none.
 */
export function WatchRecordingLink({ className = '' }: { className?: string }) {
  const ctx = useContext(Ctx)
  if (!ctx || !ctx.hasVideoId) return null
  return (
    <button type="button" onClick={ctx.playItem} className={className} data-testid="record-watch">
      <PlayIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
      {ctx.item ? `Watch from ${ctx.item.label}` : 'Watch the full recording'}
    </button>
  )
}
