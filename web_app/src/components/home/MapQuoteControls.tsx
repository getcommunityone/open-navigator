import { createPortal } from 'react-dom'
import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode, type RefObject } from 'react'
import { positionChipColors } from '../stance/quoteCardUtils'
import type { MeetingLinks } from './meetingPopupLinks'

/**
 * #3197 (owner, 11 Dec 2026: "simple controls to go next back through meetings and put volume indicator there not on
 * left - so user does not have to move their mouse so much"): the quote card's Previous / Next and sound buttons sit on
 * the map, in a small card beside the place whose meeting the card is playing. The video and the quote stay in the
 * left column. Nothing else is laid over the map (AGENTS.md, the home numbers card rule's dated exception).
 *
 * #3221 (owner: "awkward and unclear, should be closer to pointer, on the same hover as the click to drill down, with a
 * better light explanation"): that card is now ONE hover card. It sits beside the pointer's resting point on the place
 * (not the place's bounding box), carries the national map's "Click to drill down" line, and names every button in words.
 *
 * #3269 (owner: "we need a close button top right, it gets in the way of navigating to other states"): an ✕ at the card's
 * top right hides it until the pointer rests on another place, so the card never blocks the next state or county.
 *
 * #3295 (owner: "include an indicator if the comment is for or against at state on national and county on state"): the
 * card names the side of the quote shown, in the same stance colours as the left card's position chip. Only a recorded
 * for or against gets a chip; a question, a split meeting, a vote or no side gets none, so no side is ever guessed.
 *
 * #3399 (owner, 2026-12-12: "not showing the left-hand meeting as an overlay popup, it is too far down"): the hovered
 * meeting (video preview, quote, speaker and position, place and date) now opens in this same card as an overlay popup
 * beside the pointer, with Summary, Transcript and Watch video buttons. The left column keeps only the numbers card.
 * On a phone the same content is a bottom sheet (`sheet`).
 */

/** The sound choice for the map cards, shared by the national and drilled maps for the visit. */
export const CARD_SOUND_KEY = 'map-card-sound'

export function useCardSound(): [boolean, () => void] {
  const [sound, setSound] = useState(() => {
    try {
      return sessionStorage.getItem(CARD_SOUND_KEY) === '1'
    } catch {
      return false
    }
  })
  const toggle = useCallback(
    () =>
      setSound((on) => {
        try {
          sessionStorage.setItem(CARD_SOUND_KEY, on ? '0' : '1')
        } catch {
          /* private mode: the choice lasts for this page only */
        }
        return !on
      }),
    [],
  )
  return [sound, toggle]
}

/** #3295: the quote's side for the card's chip: a speaker's own side, or a meeting's public stance. */
export type CardSide = 'for' | 'against'

/** #3295: only a recorded for or against becomes a chip; anything else (question, neutral, split, silent, none) is none. */
export function cardSide(value: unknown): CardSide | null {
  return value === 'for' || value === 'against' ? value : null
}

/**
 * #3295: a quote's chip: a speaker's own side when the quote has a speaker side (a question gets none), else the
 * meeting passage's public stance.
 */
export function quoteCardSide(speakerSide: unknown, meetingStance: unknown): { side: CardSide | null; source: 'speaker' | 'meeting' } {
  return speakerSide ? { side: cardSide(speakerSide), source: 'speaker' } : { side: cardSide(meetingStance), source: 'meeting' }
}

/** #3295: the chip's words: a speaker "Spoke for", a meeting passage "Public for". */
export function cardSideLabel(side: CardSide, source: 'speaker' | 'meeting' = 'speaker'): string {
  if (source === 'meeting') return side === 'for' ? 'Public for' : 'Public against'
  return side === 'for' ? 'Spoke for' : 'Spoke against'
}

export interface Point {
  x: number
  y: number
}

/** The gap between the pointer and the card, in pixels: close, so the mouse goes straight from the place to the card. */
export const CARD_GAP = 10

/**
 * Where the card goes, in pixels inside the map's frame: beside the pointer (right of it and below it), flipped to the
 * left of it near the right edge and above it near the bottom, and kept inside the frame.
 */
export function cardPosition(
  point: Point,
  frame: { width: number; height: number },
  card: { width: number; height: number },
  opts: { gap?: number; minX?: number; minY?: number } = {},
): { left: number; top: number; flipX: boolean; flipY: boolean } {
  const gap = opts.gap ?? CARD_GAP
  const minX = opts.minX ?? 0
  const minY = opts.minY ?? 0
  const flipX = point.x + gap + card.width > frame.width && point.x - gap - card.width >= minX
  const flipY = point.y + gap + card.height > frame.height && point.y - gap - card.height >= minY
  const rawLeft = flipX ? point.x - gap - card.width : point.x + gap
  const rawTop = flipY ? point.y - gap - card.height : point.y + gap
  return {
    left: Math.max(minX, Math.min(frame.width - card.width, rawLeft)),
    top: Math.max(minY, Math.min(frame.height - card.height, rawTop)),
    flipX,
    flipY,
  }
}

/**
 * #3399: the room the popup may use, in screen pixels: the whole visible window less a margin. The popup is drawn in the
 * page body, not inside the map, so the map's own box, its overflow and the lines above it never clip or cover it.
 */
export const POPUP_MARGIN = 8
export function visibleRoom(viewport: { width: number; height: number }): { minX: number; minY: number; maxX: number; maxY: number } {
  return { minX: POPUP_MARGIN, minY: POPUP_MARGIN, maxX: viewport.width - POPUP_MARGIN, maxY: viewport.height - POPUP_MARGIN }
}

/** The popup's gap from the pointer: wider than the small card's, so the pointer and the place under it stay clear. */
export const POPUP_GAP = 18

/** The pointer's position inside `wrap`, in pixels. */
export function pointInWrap(wrap: HTMLElement, clientX: number, clientY: number): Point {
  const w = wrap.getBoundingClientRect()
  return { x: clientX - w.left, y: clientY - w.top }
}

/**
 * The place the card follows: the pointed-at place once the pointer has rested on it for `ms`, so crossing other places
 * on the way to the card never moves it. `anchor` is where the pointer was (from `getPoint`) when the place was rested
 * on, and stays there while the same place stays rested. `hold()` keeps the current place (the pointer is on the card).
 */
export function useRestedPlace<T>(pointed: T | null, ms = 250, getPoint?: () => Point | null): { rested: T | null; anchor: Point | null; hold: () => void } {
  const [rested, setRested] = useState<T | null>(pointed)
  const [anchor, setAnchor] = useState<Point | null>(null)
  const restedRef = useRef<T | null>(pointed)
  const held = useRef(false)
  const release = useRef<ReturnType<typeof setTimeout> | null>(null)
  // Bumped when a hold ends, so the place the pointer is on by then is picked up even if it never changed after.
  const [released, setReleased] = useState(0)
  useEffect(() => {
    if (pointed == null) return
    if (held.current) return
    const t = setTimeout(() => {
      if (restedRef.current !== pointed) {
        const pt = getPoint?.() ?? null
        if (pt) setAnchor(pt)
      }
      restedRef.current = pointed
      setRested(pointed)
    }, ms)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pointed, ms, released])
  useEffect(() => () => {
    if (release.current) clearTimeout(release.current)
  }, [])
  const hold = useCallback(() => {
    held.current = true
    if (release.current) clearTimeout(release.current)
    release.current = setTimeout(() => {
      held.current = false
      setReleased((n) => n + 1)
    }, ms * 2)
  }, [ms])
  return { rested, anchor, hold }
}

/** #3269: which card a close applies to: the place and the pointer's resting point on it. Resting on another place
 * gives a new anchor, so a new key, and the card shows again. */
export function cardKey(placeName: string, anchor: Point | null): string {
  return `${placeName}|${anchor?.x ?? ''}|${anchor?.y ?? ''}`
}

/**
 * #3308: the one plain line a county's pointer card carries when it has no quotes: the reading the line above the map
 * gives for it. A county with no meetings on the topic gets none, so no card is drawn for it and nothing is made up.
 */
export function pointerCardReading(meetings: number, line: string | null | undefined): string | null {
  return meetings > 0 && line ? line : null
}

interface Props {
  wrapRef: RefObject<HTMLElement | null>
  /** Where the pointer rested on the place, in pixels inside the wrapper. */
  anchor: Point | null
  /** 0-based quote shown, of `total`. */
  step: number
  total: number
  onStep: (next: number) => void
  sound: boolean
  onSound: () => void
  /** Only a playing recording has sound to turn on. */
  showSound: boolean
  /** The place's name, for screen readers and button titles ("Quotes from Jefferson County"). */
  placeName: string
  /** #3195: what the card steps through (the Official votes layer steps through votes). */
  noun?: 'quote' | 'vote'
  /** The pointer is on the card: keep it on this place. */
  onHold: () => void
  /** #3221: the national map's "<State> · Click to drill down" line, in the same card; absent on a drilled map. */
  drillLabel?: string | null
  onDrill?: () => void
  /** #3295: the side of the quote shown, when the record gives one. */
  side?: CardSide | null
  /** #3295: a speaker's own side, or the public's stance at a meeting passage. */
  sideSource?: 'speaker' | 'meeting'
  /** #3308: the county's plain reading, one line under the place name. When set the card shows even with no quotes. */
  reading?: string | null
  /** #3399: the hovered meeting's card (video, quote, place, date) and where its buttons go; when set the card is the popup. */
  meeting?: { card: ReactNode; links: MeetingLinks } | null
  /** #3566: more for the popup under the meeting card (a Divided county's "Why people were against / for"). */
  extra?: ReactNode
  /** #3399: a phone's bottom sheet instead of a card beside the pointer (no hover on a phone). */
  sheet?: boolean
  /** The sheet's close (a tap on ✕). */
  onClose?: () => void
}

/** #3399: Summary, Transcript and Watch video, as labelled buttons; one with no page to open is disabled and says why. */
export function MeetingButtons({ links }: { links: MeetingLinks }) {
  const items: { key: 'summary' | 'transcript' | 'watch'; label: string; href: string | null; icon: string }[] = [
    { key: 'summary', label: 'Summary', href: links.summary, icon: '☰' },
    { key: 'transcript', label: 'Transcript', href: links.transcript, icon: '❝' },
    { key: 'watch', label: 'Watch video', href: links.watch, icon: '▶' },
  ]
  const missing = items.filter((i) => !i.href)
  return (
    <div className="map-meeting-actions" data-meeting-actions="">
      <div className="map-meeting-buttons">
        {items.map((i) =>
          i.href ? (
            <a key={i.key} className="map-meeting-btn" href={i.href} data-meeting-btn={i.key}>
              <span aria-hidden="true">{i.icon}</span> {i.label}
            </a>
          ) : (
            <button key={i.key} type="button" className="map-meeting-btn" disabled aria-disabled="true" data-meeting-btn={i.key} title={`${i.label} isn't available: ${NO_PAGE}`}>
              <span aria-hidden="true">{i.icon}</span> {i.label}
            </button>
          ),
        )}
      </div>
      {missing.length ? (
        <p className="map-meeting-why" data-meeting-why="">
          {missing.map((i) => i.label).join(' and ')} {missing.length > 1 ? 'are' : 'is'} not available: {NO_PAGE}
        </p>
      ) : null}
    </div>
  )
}

/**
 * #3519: the popup's left bound. The map's own left edge when the popup fits between it and the screen's right edge
 * (so it never covers the numbers card in the column beside the map), else the screen's.
 */
export function popupMinX(room: { minX: number; maxX: number }, mapLeft: number, cardWidth: number): number {
  return room.maxX - mapLeft >= cardWidth ? Math.max(room.minX, mapLeft) : room.minX
}

const NO_PAGE = 'we hold no recording or meeting page for this quote.'

const subscribeNothing = () => () => {}

export default function MapQuoteControls({ wrapRef, anchor, step, total, onStep, sound, onSound, showSound, placeName, noun = 'quote', onHold, drillLabel = null, onDrill, side = null, sideSource = 'speaker', reading = null, meeting = null, extra = null, sheet = false, onClose }: Props) {
  const cardRef = useRef<HTMLDivElement>(null)
  const onClient = useSyncExternalStore(subscribeNothing, () => true, () => false)
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null)
  const ax = anchor?.x
  const ay = anchor?.y
  const many = total > 1
  // #3269: the card closed for this place and resting point; resting on another place (a new anchor) shows it again.
  const openKey = cardKey(placeName, anchor)
  const [closedKey, setClosedKey] = useState<string | null>(null)
  useLayoutEffect(() => {
    const place = () => {
      const wrap = wrapRef.current
      const card = cardRef.current
      if (!wrap || !card || ax == null || ay == null) return
      if (meeting) {
        // #3399: the popup stays inside what is on screen (the map can run below the fold), flipping beside or above the pointer.
        const r = wrap.getBoundingClientRect()
        const room = visibleRoom({ width: document.documentElement.clientWidth, height: window.innerHeight })
        // #3519: on a wide screen it stays in the map's own column, so it never covers the numbers card beside the map.
        const minX = popupMinX(room, r.left, card.offsetWidth)
        const p = cardPosition({ x: r.left + ax, y: r.top + ay }, { width: room.maxX, height: room.maxY }, { width: card.offsetWidth, height: card.offsetHeight }, { gap: POPUP_GAP, minX, minY: room.minY })
        setPos({ left: p.left, top: p.top })
        return
      }
      const p = cardPosition({ x: ax, y: ay }, { width: wrap.clientWidth, height: wrap.clientHeight }, { width: card.offsetWidth, height: card.offsetHeight })
      setPos({ left: p.left, top: p.top })
    }
    place()
    window.addEventListener('resize', place)
    if (meeting) window.addEventListener('scroll', place, true)
    // #3399: the popup grows when its video and quote load; place it again so its foot is never cut off.
    const ro = meeting && typeof ResizeObserver !== 'undefined' && cardRef.current ? new ResizeObserver(place) : null
    if (ro && cardRef.current) ro.observe(cardRef.current)
    return () => {
      window.removeEventListener('resize', place)
      window.removeEventListener('scroll', place, true)
      ro?.disconnect()
    }
  }, [wrapRef, ax, ay, total, showSound, drillLabel, side, reading, meeting, step])
  const shownSide = noun === 'vote' ? null : side
  if (!meeting && !many && !showSound && !drillLabel && !shownSide && !reading) return null
  if (closedKey === openKey) return null
  const shown = Math.min(step, Math.max(0, total - 1))
  const nouns = noun === 'vote' ? 'votes' : 'quotes'
  const prevTitle = `Show the previous ${noun} from ${placeName}`
  const nextTitle = `Show the next ${noun} from ${placeName}`
  const soundTitle = sound ? 'Turn sound off' : 'Turn sound on'
  const node = (
    <div
      ref={cardRef}
      className={`map-quote-controls${meeting ? ' map-quote-controls--meeting' : ''}${sheet ? ' map-quote-sheet' : ''}`}
      role="group"
      aria-label={`${noun === 'vote' ? 'Votes' : 'Quotes'} from ${placeName}`}
      data-map-quote-controls=""
      data-map-meeting-popup={meeting ? '' : undefined}
      style={sheet ? undefined : { left: pos?.left ?? 0, top: pos?.top ?? 0, visibility: pos ? 'visible' : 'hidden' }}
      onMouseEnter={onHold}
      onMouseMove={onHold}
    >
      <button
        type="button"
        className="map-quote-close"
        onClick={(e) => {
          e.stopPropagation()
          setClosedKey(openKey)
          onClose?.()
        }}
        aria-label="Close"
        title="Close this card"
        data-map-quote-close=""
      >
        <span aria-hidden="true">✕</span>
      </button>
      {reading ? (
        <p className="map-quote-reading" data-map-quote-reading="">
          <strong>{placeName}</strong>
          <br />
          {reading}
        </p>
      ) : null}
      {drillLabel ? (
        <button type="button" className="map-quote-drill" onClick={onDrill} title={`Open ${placeName} on the map`} data-hover-drill-cue="">
          {drillLabel} <span aria-hidden="true">→</span>
        </button>
      ) : null}
      {meeting ? <div className="map-meeting-card">{meeting.card}</div> : null}
      {meeting && extra ? <div className="map-meeting-reasons" data-map-meeting-reasons="">{extra}</div> : null}
      {many ? (
        <div className="map-quote-row">
          <button type="button" className="map-card-btn" disabled={shown === 0} onClick={() => onStep(Math.max(0, shown - 1))} aria-label={prevTitle} title={prevTitle}>
            <span aria-hidden="true">◀ Previous</span>
          </button>
          <span className="map-card-step" aria-live="polite">
            {shown + 1} of {total} {nouns}
          </span>
          <button type="button" className="map-card-btn" disabled={shown >= total - 1} onClick={() => onStep(Math.min(total - 1, shown + 1))} aria-label={nextTitle} title={nextTitle}>
            <span aria-hidden="true">Next ▶</span>
          </button>
        </div>
      ) : null}
      {shownSide && (!meeting || sideSource === 'meeting') ? (
        <span className="map-quote-side" data-map-quote-side={shownSide} style={positionChipColors(shownSide)}>
          {cardSideLabel(shownSide, sideSource)}
        </span>
      ) : null}
      {meeting ? <MeetingButtons links={meeting.links} /> : null}
      {showSound ? (
        <button type="button" className="map-card-btn map-quote-sound" aria-pressed={sound} onClick={onSound} aria-label={soundTitle} title={soundTitle}>
          <span aria-hidden="true">{sound ? '🔊 Sound on' : '🔇 Sound off'}</span>
        </button>
      ) : null}
    </div>
  )
  // #3399: the popup and the sheet are drawn in the page body (never on the server), so nothing around the map clips them.
  return meeting && onClient ? createPortal(node, document.body) : node
}
