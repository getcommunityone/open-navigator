import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'

/**
 * #3197 (owner, 11 Dec 2026: "simple controls to go next back through meetings and put volume indicator there not on
 * left - so user does not have to move their mouse so much"): the quote card's Previous / Next and sound buttons sit on
 * the map, in a small pill right beside the place whose meeting the card is playing. The video and the quote stay in the
 * left column. Nothing else is laid over the map (AGENTS.md, the home numbers card rule's dated exception).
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

export interface Rect {
  left: number
  top: number
  width: number
  height: number
}

/** The gap between the place and the pill, in pixels: close, so the mouse goes straight from one to the other. */
export const PILL_GAP = 6

/**
 * Where the pill goes, in pixels inside the map's frame: centred under the place, flipped above it when there is no room
 * below, and kept inside the frame so a border place never pushes it off the map.
 */
export function controlsPosition(place: Rect, frame: { width: number; height: number }, pill: { width: number; height: number }): { left: number; top: number; placed: 'below' | 'above' } {
  const below = place.top + place.height + PILL_GAP
  const above = place.top - pill.height - PILL_GAP
  const placed: 'below' | 'above' = below + pill.height <= frame.height || above < 0 ? 'below' : 'above'
  const rawTop = placed === 'below' ? below : above
  const top = Math.max(0, Math.min(frame.height - pill.height, rawTop))
  const centre = place.left + place.width / 2
  const left = Math.max(0, Math.min(frame.width - pill.width, centre - pill.width / 2))
  return { left, top, placed }
}

/** A box in the svg's user units ([x0, y0, x1, y1]) as pixels inside `wrap`, through the svg's own screen matrix. */
export function bboxInWrap(svg: SVGSVGElement, wrap: HTMLElement, bbox: readonly [number, number, number, number]): Rect | null {
  const m = svg.getScreenCTM?.()
  if (!m) return null
  const w = wrap.getBoundingClientRect()
  const corner = (x: number, y: number) => ({ x: m.a * x + m.c * y + m.e - w.left, y: m.b * x + m.d * y + m.f - w.top })
  const p0 = corner(bbox[0], bbox[1])
  const p1 = corner(bbox[2], bbox[3])
  return { left: Math.min(p0.x, p1.x), top: Math.min(p0.y, p1.y), width: Math.abs(p1.x - p0.x), height: Math.abs(p1.y - p0.y) }
}

/**
 * The place the pill follows: the pointed-at place once the pointer has rested on it for `ms`, so crossing other places
 * on the way to the pill never moves it. `hold()` keeps the current one (the pointer is on the pill).
 */
export function useRestedPlace<T>(pointed: T | null, ms = 250): { rested: T | null; hold: () => void } {
  const [rested, setRested] = useState<T | null>(pointed)
  const held = useRef(false)
  const release = useRef<ReturnType<typeof setTimeout> | null>(null)
  // Bumped when a hold ends, so the place the pointer is on by then is picked up even if it never changed after.
  const [released, setReleased] = useState(0)
  useEffect(() => {
    if (pointed == null) return
    if (held.current) return
    const t = setTimeout(() => setRested(pointed), ms)
    return () => clearTimeout(t)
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
  return { rested, hold }
}

interface Props {
  svgRef: RefObject<SVGSVGElement | null>
  wrapRef: RefObject<HTMLElement | null>
  /** The place's box in the svg's user units. */
  bbox: readonly [number, number, number, number]
  /** 0-based quote shown, of `total`. */
  step: number
  total: number
  onStep: (next: number) => void
  sound: boolean
  onSound: () => void
  /** Only a playing recording has sound to turn on. */
  showSound: boolean
  /** The place's name, for screen readers ("Quotes from Jefferson County"). */
  placeName: string
  /** #3195: what the card steps through (the Official votes layer steps through votes). */
  noun?: 'quote' | 'vote'
  /** The pointer is on the pill: keep the card on this place. */
  onHold: () => void
}

export default function MapQuoteControls({ svgRef, wrapRef, bbox, step, total, onStep, sound, onSound, showSound, placeName, noun = 'quote', onHold }: Props) {
  const pillRef = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null)
  const [x0, y0, x1, y1] = bbox
  useLayoutEffect(() => {
    const place = () => {
      const svg = svgRef.current
      const wrap = wrapRef.current
      const pill = pillRef.current
      if (!svg || !wrap || !pill) return
      const box = bboxInWrap(svg, wrap, [x0, y0, x1, y1])
      if (!box) return
      const p = controlsPosition(box, { width: wrap.clientWidth, height: wrap.clientHeight }, { width: pill.offsetWidth, height: pill.offsetHeight })
      setPos({ left: p.left, top: p.top })
    }
    place()
    window.addEventListener('resize', place)
    return () => window.removeEventListener('resize', place)
  }, [svgRef, wrapRef, x0, y0, x1, y1, total, showSound])
  const many = total > 1
  if (!many && !showSound) return null
  const shown = Math.min(step, Math.max(0, total - 1))
  return (
    <div
      ref={pillRef}
      className="map-quote-controls"
      role="group"
      aria-label={`${noun === 'vote' ? 'Votes' : 'Quotes'} from ${placeName}`}
      data-map-quote-controls=""
      style={{ left: pos?.left ?? 0, top: pos?.top ?? 0, visibility: pos ? 'visible' : 'hidden' }}
      onMouseEnter={onHold}
      onMouseMove={onHold}
    >
      {many ? (
        <>
          <button type="button" className="map-card-btn" disabled={shown === 0} onClick={() => onStep(Math.max(0, shown - 1))} aria-label={`Previous ${noun}`}>
            <span aria-hidden="true">‹</span>
          </button>
          <span className="map-card-step" aria-live="polite">
            {shown + 1} of {total}
          </span>
          <button type="button" className="map-card-btn" disabled={shown >= total - 1} onClick={() => onStep(Math.min(total - 1, shown + 1))} aria-label={`Next ${noun}`}>
            <span aria-hidden="true">›</span>
          </button>
        </>
      ) : null}
      {showSound ? (
        <button type="button" className="map-card-btn" aria-pressed={sound} onClick={onSound} aria-label={sound ? 'Turn sound off' : 'Turn sound on'} title={sound ? 'Turn sound off' : 'Turn sound on'}>
          <span aria-hidden="true">{sound ? '🔊' : '🔇'}</span>
        </button>
      ) : null}
    </div>
  )
}
