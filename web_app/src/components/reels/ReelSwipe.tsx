// What a swipe on a clip shows (owner, 2026-12-29): the clip coming in beside the one being dragged, the words that say what
// lifting the finger will do, and the slide of a new clip chosen with a button, a key or the wheel. Sideways moves through
// a meeting's clips; up and down move between meetings (owner, 2026-12-31).
import { useRef, useState, type ReactNode } from 'react'
import { formatDateOnly } from '../../lib/dates'
import { CLIP_DATE, type Reel } from '../../utils/reels'
import ReelStill from './ReelStill'
import { draggedAt, SLIDE_AWAY, SWIPE_DISTANCE, useWheelClips, type CardDrag } from './useCardSwipe'
import './reelSwipe.css'

/** The way a new clip comes in: from below, above, the right or the left. */
export type ReelMotion = 'up' | 'down' | 'left' | 'right'

/** The clip on its way in, from the side the finger is pulling it from. Seen, not read out. */
export function ReelPeek({ drag, previous, next, previousMeeting, nextMeeting }: {
  drag: CardDrag | null
  previous?: Reel
  next?: Reel
  previousMeeting?: Reel
  nextMeeting?: Reel
}) {
  if (!drag) return null
  const moved = drag.axis === 'x' ? drag.dx : drag.dy
  if (moved === 0) return null
  const forward = moved < 0
  const clip = drag.axis === 'x' ? (forward ? next : previous) : forward ? nextMeeting : previousMeeting
  if (!clip) return null
  const move = drag.axis === 'x' ? 'translateX' : 'translateY'
  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 flex flex-col justify-end overflow-hidden bg-stone-950 text-white md:rounded-2xl"
      style={{ transform: drag.leaving ? `${move}(0)` : `${move}(calc(${forward ? '' : '-'}100% + ${moved}px))`, transition: drag.leaving ? SLIDE_AWAY : 'none' }}
      data-testid="reel-peek"
    >
      <ReelStill id={clip.id} videoId={clip.videoId} player={clip.player} mediaUrl={clip.mediaUrl} side={clip.side} />
      <div className="relative px-4 pb-24">
        <p className="text-sm font-semibold">{[clip.place, formatDateOnly(clip.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
        <p className="mt-1 line-clamp-4 font-display text-[26px] font-bold leading-[1.15]">{clip.headline}</p>
      </div>
    </div>
  )
}

/** While the card is dragged: what lifting the finger will do. It turns solid once the drag is far enough. */
export function SwipeStamp({ drag, sameMeeting }: { drag: CardDrag | null; sameMeeting: { next: boolean; previous: boolean } }) {
  if (!drag) return null
  const moved = drag.axis === 'x' ? drag.dx : drag.dy
  if (moved === 0) return null
  const forward = moved < 0
  const words = drag.axis === 'y'
    ? forward ? 'Next meeting' : 'Meeting before'
    : forward
      ? sameMeeting.next ? 'Next in this meeting' : 'Next clip'
      : sameMeeting.previous ? 'Earlier in this meeting' : 'Clip before'
  const side = drag.axis === 'y' ? 'left-1/2 -translate-x-1/2 whitespace-nowrap' : forward ? 'right-4 max-w-[75%]' : 'left-4 max-w-[75%]'
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute top-1/3 z-10 rounded-xl border-2 border-teal-300 bg-[#0f766e] px-4 py-2 text-white shadow-lg ${side} ${Math.abs(moved) >= SWIPE_DISTANCE ? 'scale-110' : ''}`}
      style={{ opacity: Math.min(1, Math.abs(moved) / SWIPE_DISTANCE) }}
      data-testid="reel-stamp"
    >
      <p className="m-0 text-xl font-bold leading-tight">{words}</p>
    </div>
  )
}

/** A new clip slides in from the side it is on. The wheel over the card goes from meeting to meeting. */
export function ReelSlide({ id, index, motion, keep = false, canPrevious, canNext, onAction, children }: {
  id: string
  index: number
  /** The way the reader last went; without it, up for a clip further down the list and down for one before. */
  motion?: ReelMotion
  /** A video is playing: the card stays, and with it the player, which the next clip is sent to. */
  keep?: boolean
  canPrevious: boolean
  canNext: boolean
  onAction: (action: 'previous' | 'next') => void
  children: ReactNode
}) {
  const slot = useRef<HTMLDivElement>(null)
  useWheelClips(slot, { canPrevious, canNext, onAction })
  const [shown, setShown] = useState({ id, index, enter: '', card: 0 })
  if (shown.id !== id) {
    const enter = keep || performance.now() - draggedAt < 500 ? '' : `reel-enter-${motion ?? (index < shown.index ? 'down' : 'up')}`
    setShown({ id, index, enter, card: keep ? shown.card : shown.card + 1 })
  }
  return (
    // The slot cuts off the slide, so the page never grows under it.
    <div ref={slot} className="h-full overflow-hidden">
      <div key={shown.card} className={`h-full ${shown.enter}`}>
        {children}
      </div>
    </div>
  )
}
