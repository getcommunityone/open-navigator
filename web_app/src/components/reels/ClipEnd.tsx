// What happens when a clip ends. The next clip of the same meeting plays at once (owner, 2026-12-31: no count down). One
// from another meeting is named first, in the box where the video was, and starts after 2 seconds (owner, 2026-12-31: it
// had jumped to a different topic); "Stay here", any press on the box, or the keyboard reaching it, stops that. The box also stays while something
// is open over the card, or the page is out of sight. A YouTube player is put away first, since its rules allow nothing in
// front of it, and kept for the next clip; our own file player stays under this.
import { useEffect, useRef, useState } from 'react'
import { Play, RotateCcw, SkipForward } from 'lucide-react'
import type { Reel } from '../../utils/reels'

/** How long a clip from another meeting is named before it starts. */
const OTHER_MEETING_WAIT_MS = 2000

const link = 'inline-flex min-h-[44px] items-center justify-center gap-1.5 text-[14px] font-semibold text-stone-200 underline underline-offset-4'
const button = 'inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-full px-4 text-[15px] font-bold text-white'

export default function ClipEnd({ next, inMeeting, otherSide = false, hold = false, onNext, onKeep, onAgain }: {
  /** The clip that comes next; null at the end of the list. */
  next: Reel | null
  /** It is from the same meeting as the clip that ended. */
  inMeeting: boolean
  /** It is the other side of the same decision (#6095): it plays at once, as a clip of the same meeting does. */
  otherSide?: boolean
  /** Something is open over the card: the reader is busy, so they press for the next one. */
  hold?: boolean
  /** `pressed` is true when the reader pressed for it, false when it followed by itself. */
  onNext: (pressed: boolean) => void
  /** Plays on from where the clip ended. */
  onKeep: () => void
  onAgain: () => void
}) {
  // Once something has been open over the card, it doesn't jump away as the reader closes it.
  const [stayed, setStayed] = useState(hold)
  if (hold && !stayed) setStayed(true)
  const auto = next !== null && !stayed && !hold
  const wait = inMeeting || otherSide ? 0 : OTHER_MEETING_WAIT_MS
  const go = useRef(onNext)
  useEffect(() => {
    go.current = onNext
  })
  const went = useRef(false)
  useEffect(() => {
    if (!auto) return
    // Only while the page is in sight, so clips don't run through in a tab nobody is looking at.
    let timer: number | undefined
    const run = () => {
      went.current = true
      go.current(false)
    }
    const goIfSeen = () => {
      window.clearTimeout(timer)
      if (went.current || document.visibilityState !== 'visible') return
      if (wait) timer = window.setTimeout(run, wait)
      else run()
    }
    goIfSeen()
    document.addEventListener('visibilitychange', goIfSeen)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', goIfSeen)
    }
  }, [auto, wait])
  const town = next ? (next.townName ?? next.place) : null
  const counting = auto && wait > 0
  // "Stay here" keeps its place once it is there: taking it out would slide "Watch again" under the finger pressing it.
  const [offered] = useState(() => counting)
  return (
    <div className="absolute inset-0 z-10 flex overflow-y-auto bg-stone-950 px-4 py-1 text-center" onPointerDown={() => setStayed(true)} onFocus={() => setStayed(true)} data-testid="clip-end">
      <div className="m-auto flex w-full max-w-[340px] flex-col gap-1.5">
        <p role="status" className="sr-only">{counting ? 'Clip ended. The next one, from another meeting, starts in 2 seconds.' : 'Clip ended.'}</p>
        <button type="button" onClick={onKeep} className={`${button} bg-[#0f766e] hover:bg-[#115e59]`}>
          <Play size={16} fill="currentColor" aria-hidden="true" />Keep watching this meeting
        </button>
        {next && (
          <button type="button" onClick={() => onNext(true)} className={`${button} min-w-0 border border-white/40 py-1 text-left hover:bg-[#292524]`} data-testid="clip-end-next">
            <SkipForward size={16} aria-hidden="true" className="shrink-0" />
            <span className="line-clamp-2 min-w-0 text-[13px] leading-snug">
              <span className="text-amber-300">{counting ? 'Next in 2 seconds' : otherSide ? 'Next, the other side' : inMeeting ? 'Next in this meeting' : 'Next'}:</span> {next.headline}
              {!inMeeting && !otherSide && town ? `, ${town}` : ''}
            </span>
          </button>
        )}
        <div className="flex items-center justify-center gap-6">
          <button type="button" onClick={onAgain} className={link}>
            <RotateCcw size={15} aria-hidden="true" />Watch again
          </button>
          {offered && (
            <button type="button" onClick={() => setStayed(true)} className={`${link} ${counting ? '' : 'invisible'}`}>
              Stay here
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
