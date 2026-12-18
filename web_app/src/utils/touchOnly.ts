/** True on a device whose main pointer can't hover or is a finger (a phone or tablet), so hints say "Tap", not "Hover"
 *  (#1057), and the story maps drill on a tap with no card (#1277). */
export function isTouchOnly(): boolean {
  try {
    return typeof window !== 'undefined' && !!window.matchMedia?.('(hover: none), (pointer: coarse)').matches
  } catch {
    return false
  }
}

/**
 * True on a narrow screen (640px or less), whatever the pointer (#4566). A phone can report a hover pointer, and a narrow
 * mouse window can still click, so the story maps' hints say "Tap or click" there, never "Hover" alone.
 */
export function isNarrowScreen(): boolean {
  try {
    return typeof window !== 'undefined' && !!window.matchMedia?.('(max-width: 640px)').matches
  } catch {
    return false
  }
}

/**
 * True when the reader asked for less motion or less data (#1277): `prefers-reduced-motion: reduce`, `prefers-reduced-data:
 * reduce`, or the browser's Save-Data hint. The map hover card then shows the recording's still image instead of playing it.
 */
export function prefersStillMedia(): boolean {
  try {
    if (typeof window === 'undefined') return false
    const mq = (q: string) => !!window.matchMedia?.(q).matches
    if (mq('(prefers-reduced-motion: reduce)') || mq('(prefers-reduced-data: reduce)')) return true
    const conn = (typeof navigator !== 'undefined' ? (navigator as Navigator & { connection?: { saveData?: boolean } }).connection : undefined)
    return !!conn?.saveData
  } catch {
    return false
  }
}

/** A press made with a finger or a pen, not a mouse or trackpad (#1252). */
export function isFingerPointer(type: string | null | undefined): boolean {
  return type === 'touch' || type === 'pen'
}

/** How long after a finger press its emulated mouse events (`mouseenter`, `click`) still count as that tap (#1252). */
export const FINGER_TAP_MS = 800

/**
 * True while a finger press is recent (#1252). A touch-screen laptop or an iPad with a trackpad reports `hover: hover`, so
 * `isTouchOnly()` is false there, but a finger tap still sends an emulated `mouseenter` before its `click`. The story maps
 * ignore that hover (no card, no pinned card), the same as on a phone (#1277); a mouse on the same device is unchanged.
 */
export function fingerPressRecent(lastFingerAt: number | null, now: number, windowMs: number = FINGER_TAP_MS): boolean {
  return lastFingerAt != null && now >= lastFingerAt && now - lastFingerAt < windowMs
}
