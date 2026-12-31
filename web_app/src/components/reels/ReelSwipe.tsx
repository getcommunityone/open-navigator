// What a swipe on a clip shows (owner, 2026-12-29): the clip rising behind the one being dragged, the words that say what
// lifting the finger will do, and the slide of a new clip chosen with a button, a key or the wheel.
import { useRef, useState, type ReactNode } from 'react'
import { formatDateOnly } from '../../lib/dates'
import { CLIP_DATE, type Reel } from '../../utils/reels'
import ReelStill from './ReelStill'
import { draggedAt, SIDE_DISTANCE, SLIDE_AWAY, useWheelClips, type CardDrag } from './useCardSwipe'
import './reelSwipe.css'

/** The clip on its way in: below the card while it goes up, above it while it comes down. Seen, not read out. */
export function ReelPeek({ drag, previous, next }: { drag: CardDrag | null; previous?: Reel; next?: Reel }) {
  if (!drag || drag.axis !== 'y' || drag.dy === 0) return null
  const up = drag.dy < 0
  const clip = up ? next : previous
  if (!clip) return null
  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 flex flex-col justify-end overflow-hidden bg-stone-950 text-white md:rounded-2xl"
      style={{ transform: drag.leaving ? 'translateY(0)' : `translateY(calc(${up ? '' : '-'}100% + ${drag.dy}px))`, transition: drag.leaving ? SLIDE_AWAY : 'none' }}
      data-testid="reel-peek"
    >
      <ReelStill videoId={clip.videoId} player={clip.player} mediaUrl={clip.mediaUrl} />
      <div className="relative px-4 pb-24">
        <p className="text-sm font-semibold">{[clip.place, formatDateOnly(clip.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
        <p className="mt-1 line-clamp-4 font-display text-[26px] font-bold leading-[1.15]">{clip.headline}</p>
      </div>
    </div>
  )
}

/** On a sideways drag: what lifting the finger will do. It turns solid once the drag is far enough. */
export function SwipeStamp({ drag, town, following }: { drag: CardDrag | null; town: string | null; following: boolean }) {
  if (!drag || drag.axis !== 'x' || drag.dx === 0) return null
  const right = drag.dx > 0
  const sure = Math.abs(drag.dx) >= SIDE_DISTANCE
  const follows = right && town !== null && !following
  const colour = right ? 'border-teal-300 bg-[#0f766e]' : 'border-rose-300 bg-[#9f1239]'
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute top-1/3 z-10 max-w-[75%] rounded-xl border-2 px-4 py-2 text-white shadow-lg ${colour} ${right ? 'left-4 -rotate-6' : 'right-4 rotate-6'} ${sure ? 'scale-110' : ''}`}
      style={{ opacity: Math.min(1, Math.abs(drag.dx) / SIDE_DISTANCE) }}
      data-testid="reel-stamp"
    >
      <p className="text-xl font-bold leading-tight">{follows ? `Follow ${town}` : right ? 'Next clip' : 'Skip'}</p>
      {follows && <p className="text-xs font-semibold">Turns on its weekly email</p>}
    </div>
  )
}

/** A new clip slides in from the side it is on: up from below for the next one, down for the one before. */
export function ReelSlide({ id, index, canPrevious, canNext, onAction, children }: {
  id: string
  index: number
  canPrevious: boolean
  canNext: boolean
  onAction: (action: 'previous' | 'next') => void
  children: ReactNode
}) {
  const slot = useRef<HTMLDivElement>(null)
  useWheelClips(slot, { canPrevious, canNext, onAction })
  const [shown, setShown] = useState({ id, index, enter: '' })
  if (shown.id !== id) {
    const enter = performance.now() - draggedAt < 500 ? '' : index < shown.index ? 'reel-enter-down' : 'reel-enter-up'
    setShown({ id, index, enter })
  }
  return (
    // The slot cuts off the slide, so the page never grows under it.
    <div ref={slot} className="h-full overflow-hidden">
      <div key={shown.id} className={`h-full ${shown.enter}`}>
        {children}
      </div>
    </div>
  )
}
