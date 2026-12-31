// The clip card follows the finger (owner, 2026-12-29: a swipeable page, as in the mockup's Reels). Left and right go through
// a meeting's clips, up and down from meeting to meeting (owner, 2026-12-31), and the card shows which before the finger
// lifts. A mouse drag does the same, and one wheel or trackpad gesture moves one meeting. Skip and Follow are in Details.
import { useEffect, useRef, useState, type DragEvent, type MouseEvent, type PointerEvent, type RefObject } from 'react'
import { swipeAction, type Swipe } from '../../utils/reels'

/** How far a slow drag must go to change the clip. */
export const SWIPE_DISTANCE = 72
/** A quick flick acts from here, at this speed or faster (px a millisecond). */
const FLICK_DISTANCE = 30
const FLICK_SPEED = 0.45
/** A press that has gone this far is a drag: lifting it presses nothing, even if it came back. */
const TAP_SLOP = 10
/** Before the finger has moved this far, the drag has no direction yet. Not less than a tap, or a shaky click presses nothing. */
const AXIS_LOCK = TAP_SLOP
/** The card's way off the screen, after the finger lifts. */
export const LEAVE_MS = 180

export interface CardDrag {
  axis: 'x' | 'y'
  dx: number
  dy: number
  /** The finger has lifted and the card is on its way off, to what it was swiped to. */
  leaving: Exclude<Swipe, null> | null
}

export const SLIDE_AWAY = `transform ${LEAVE_MS}ms ease-out`
const SETTLE = 'transform 240ms cubic-bezier(0.34, 1.4, 0.64, 1)'

/** Where the dragged card is. */
export function cardStyle(drag: CardDrag | null, landed = false) {
  const base = { touchAction: 'none' } as const
  // Just swiped to another clip: a card that stays is put back at once, not sprung back from where it left.
  if (!drag) return { ...base, transition: landed ? 'none' : SETTLE }
  const { axis, dx, dy, leaving } = drag
  const transition = leaving ? SLIDE_AWAY : 'none'
  if (axis === 'y') return { ...base, transform: leaving ? `translateY(${leaving === 'nextMeeting' ? '-' : ''}100%)` : `translateY(${dy}px)`, transition }
  return { ...base, transform: leaving ? `translateX(${leaving === 'next' ? '-' : ''}100%)` : `translateX(${dx}px)`, transition }
}

/** When a drag last changed the clip: the new card is then already where the finger left it, so it doesn't slide in again. */
export let draggedAt = -Infinity

const reducedMotion = () => typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches)

interface Press {
  id: number
  x: number
  y: number
  time: number
  onPicture: boolean
  axis: 'x' | 'y' | null
  far: boolean
}

export function useCardSwipe({ canPrevious, canNext, canPreviousMeeting = canPrevious, canNextMeeting = canNext, onAction, onTap }: {
  /** A clip before or after: a swipe right or left. */
  canPrevious: boolean
  canNext: boolean
  /** A meeting before or after: a swipe down or up. */
  canPreviousMeeting?: boolean
  canNextMeeting?: boolean
  onAction: (action: Exclude<Swipe, null>) => void
  /** A press on the picture that didn't move. */
  onTap: () => void
}) {
  const [drag, setDrag] = useState<CardDrag | null>(null)
  const [landed, setLanded] = useState(false)
  const from = useRef<Press | null>(null)
  /** The click that may follow a drag begun on a link or button isn't a press of it. */
  const swallow = useRef(false)
  const leaving = useRef<number>()
  const latest = useRef(onAction)
  latest.current = onAction
  useEffect(() => () => window.clearTimeout(leaving.current), [])

  const release = () => {
    from.current = null
    setDrag(null)
  }

  const onPointerDown = (e: PointerEvent) => {
    // The main button and one finger: a second finger starts nothing. A first pointer pressing again means the last press
    // was let go out of sight.
    if (leaving.current || e.button > 0 || (from.current && !e.isPrimary)) return
    setLanded(false)
    const at = e.target as HTMLElement
    const onControl = Boolean(at.closest('a,button'))
    const onPicture = !onControl && !at.closest('[data-testid="reel-words"],[data-testid="reel-row"]')
    from.current = { id: e.pointerId, x: e.clientX, y: e.clientY, time: e.timeStamp, onPicture, axis: null, far: false }
    swallow.current = false
    // Held from the start, so a mouse that leaves the card at once is still seen letting go. Not on a link or button, which
    // must still click.
    if (!onControl) e.currentTarget.setPointerCapture?.(e.pointerId)
  }

  const onPointerMove = (e: PointerEvent) => {
    const start = from.current
    if (!start || e.pointerId !== start.id) return
    if (e.pointerType === 'mouse' && e.buttons === 0) return release()
    const [dx, dy] = [e.clientX - start.x, e.clientY - start.y]
    const gone = Math.hypot(dx, dy)
    if (gone >= TAP_SLOP) start.far = true
    if (!start.axis) {
      if (gone < AXIS_LOCK) return
      start.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y'
      // The drag goes on when the pointer leaves the card.
      e.currentTarget.setPointerCapture?.(e.pointerId)
    }
    // At an end the card gives only a little, so the reader feels there is nothing that way.
    const end = start.axis === 'x' ? (dx > 0 ? !canPrevious : !canNext) : dy > 0 ? !canPreviousMeeting : !canNextMeeting
    const give = end ? 0.25 : 1
    setDrag({ axis: start.axis, dx: start.axis === 'x' ? dx * give : 0, dy: start.axis === 'y' ? dy * give : 0, leaving: null })
  }

  const onPointerUp = (e: PointerEvent) => {
    const start = from.current
    if (!start || e.pointerId !== start.id) return
    from.current = null
    const [x, y] = [e.clientX - start.x, e.clientY - start.y]
    const far = start.far || Math.hypot(x, y) >= TAP_SLOP
    swallow.current = far
    const side = start.axis ? start.axis === 'x' : Math.abs(x) > Math.abs(y)
    const [dx, dy] = side ? [x, 0] : [0, y]
    const flick = start.axis !== null && Math.abs(side ? dx : dy) / Math.max(1, e.timeStamp - start.time) >= FLICK_SPEED
    const action = swipeAction(dx, dy, flick ? FLICK_DISTANCE : SWIPE_DISTANCE)
    const allowed = { next: canNext, previous: canPrevious, nextMeeting: canNextMeeting, previousMeeting: canPreviousMeeting, follow: true, skip: true }
    if (!action || !allowed[action]) {
      setDrag(null)
      if (!far && start.onPicture) onTap()
      return
    }
    // With no drag seen, or for a reader who asks for less motion, the clip changes at once.
    if (!start.axis || reducedMotion()) {
      setDrag(null)
      onAction(action)
      return
    }
    setDrag({ axis: start.axis, dx, dy, leaving: action })
    leaving.current = window.setTimeout(() => {
      leaving.current = undefined
      draggedAt = performance.now()
      // All at once: a card that stays, or a new one, is in its place without a jump.
      setLanded(true)
      setDrag(null)
      latest.current(action)
    }, LEAVE_MS)
  }

  const onPointerCancel = (e: PointerEvent) => {
    if (from.current?.id === e.pointerId) release()
  }

  const onClickCapture = (e: MouseEvent) => {
    // A click from the keyboard has no count and is never the end of a drag.
    if (!swallow.current || e.detail === 0) return
    swallow.current = false
    e.preventDefault()
    e.stopPropagation()
  }

  // A mouse drag from the headline moves the card, not a copy of the link.
  const onDragStart = (e: DragEvent) => e.preventDefault()

  return { drag, landed, handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel, onClickCapture, onDragStart } }
}

/** The window is too short for the page (a small window, or a page made larger): then the wheel and Page Down scroll it. */
export const pageScrolls = () => document.documentElement.scrollHeight > document.documentElement.clientHeight + 1

/** Events closer together than this are one gesture. */
const WHEEL_GAP_MS = 200
const WHEEL_DISTANCE = 40
export const newWheel = () => ({ at: -Infinity, sum: 0, spent: false })

/** One wheel or trackpad gesture is many events in a row and changes one clip: the step to take now, if any. */
export function wheelStep(wheel: ReturnType<typeof newWheel>, e: Pick<WheelEvent, 'timeStamp' | 'deltaY' | 'deltaMode'>): 'next' | 'previous' | null {
  if (e.timeStamp - wheel.at > WHEEL_GAP_MS) Object.assign(wheel, { sum: 0, spent: false })
  wheel.at = e.timeStamp
  if (wheel.spent) return null
  wheel.sum += e.deltaY * (e.deltaMode === 1 ? 40 : 1)
  if (Math.abs(wheel.sum) < WHEEL_DISTANCE) return null
  wheel.spent = true
  return wheel.sum > 0 ? 'next' : 'previous'
}

/** Whether this turn of the wheel is for the clips, not for something that scrolls or zooms. */
export function wheelIsForClips(e: Pick<WheelEvent, 'target' | 'ctrlKey' | 'deltaX' | 'deltaY'>, slot: HTMLElement): boolean {
  // Only over the card: the sheet of Details scrolls as any sheet does. A pinch zooms, and sideways isn't a change.
  // While a card slides in, the slot itself shows beside it: that is still the card, or the page would scroll.
  const on = e.target as Element
  if ((on !== slot && !on.closest('[data-testid="reel"]')) || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return false
  // With the sign-in box up on a short window the column scrolls, so every button stays in reach.
  const column = slot.closest('[data-testid="reel-column"]')
  return !(column && column.scrollHeight > column.clientHeight + 1) && !pageScrolls()
}

// Kept here, so it is still one gesture on the next clip's card.
const wheel = newWheel()

/** The wheel over the card changes the clip. `slot` stays in place from clip to clip, so no event slips past. */
export function useWheelClips(slot: RefObject<HTMLElement>, steps: {
  canPrevious: boolean
  canNext: boolean
  onAction: (action: 'previous' | 'next') => void
}) {
  const latest = useRef(steps)
  latest.current = steps
  useEffect(() => {
    const el = slot.current
    if (!el) return
    const turn = (e: WheelEvent) => {
      if (!wheelIsForClips(e, el)) return
      e.preventDefault()
      const step = wheelStep(wheel, e)
      if (step && (step === 'next' ? latest.current.canNext : latest.current.canPrevious)) latest.current.onAction(step)
    }
    el.addEventListener('wheel', turn, { passive: false })
    return () => el.removeEventListener('wheel', turn)
  }, [slot])
}
