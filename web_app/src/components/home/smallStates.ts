/**
 * Which states are too small to tap on the home map at a phone's width (#1690). The answer comes from the drawn geometry,
 * not a hand-written list: a state whose box is under `TAP_MIN_PX` in either direction at the width the map is drawn at.
 */

/** The smallest touch target the site allows (WCAG 2.2 target size, minimum). */
export const TAP_MIN_PX = 24
/** The width the home map is drawn at on a 390px-wide phone (measured on the live site, #1690). */
export const PHONE_MAP_PX = 327

export interface StateBox {
  code: string | null
  /** The state's outline box in the map's view-box units: [minX, minY, maxX, maxY]. */
  bbox: [number, number, number, number]
}

/**
 * Codes (in the order given) of the states whose drawn box is under `minPx` wide or tall when a view box `viewBoxWidth`
 * units wide is drawn `drawnWidthPx` pixels wide. Boxes with no code are skipped.
 */
export function smallStateCodes(boxes: readonly StateBox[], viewBoxWidth: number, drawnWidthPx: number, minPx: number = TAP_MIN_PX): string[] {
  if (!(viewBoxWidth > 0) || !(drawnWidthPx > 0)) return []
  const scale = drawnWidthPx / viewBoxWidth
  const px = (units: number) => Math.round(units * scale * 100) / 100
  const out: string[] = []
  for (const { code, bbox } of boxes) {
    if (!code) continue
    if (px(bbox[2] - bbox[0]) < minPx || px(bbox[3] - bbox[1]) < minPx) out.push(code)
  }
  return out
}

/** The accessible name of a state's button: the same wording the keyboard hint uses ("Press Enter to open the X story"). */
export const openStateLabel = (name: string) => `Open the ${name} story`

/** One drawn square of the map: its centre and side in the map's own (view-box) units. */
export interface DrawnSquare {
  code: string | null
  x: number
  y: number
  size: number
}

/**
 * Each state's box as the reader taps it: the union of the squares actually drawn for it (the same squares that carry the tap
 * handler), not the state's outline. A state in separate groups of squares (islands) gets the union of all of them. Squares
 * with no code are skipped; states come out in the order they first appear.
 */
export function stateBoxesFromSquares(squares: readonly DrawnSquare[]): StateBox[] {
  const by = new Map<string, [number, number, number, number]>()
  for (const { code, x, y, size } of squares) {
    if (!code) continue
    const h = size / 2
    const b = by.get(code)
    if (!b) by.set(code, [x - h, y - h, x + h, y + h])
    else {
      b[0] = Math.min(b[0], x - h)
      b[1] = Math.min(b[1], y - h)
      b[2] = Math.max(b[2], x + h)
      b[3] = Math.max(b[3], y + h)
    }
  }
  return [...by].map(([code, bbox]) => ({ code, bbox }))
}
