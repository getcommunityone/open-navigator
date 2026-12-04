/** Which corner of its box a record overlay sits in (#1706): the one farthest from the point it describes. The county map's hover card no longer uses it (#1768). */
export interface CardCorner {
  h: 'left' | 'right'
  v: 'top' | 'bottom'
}

/**
 * The county's centre as a fraction of the map's box (0 to 1 each way) → the opposite corner, so the card never covers the
 * county it describes. A centre exactly in the middle goes top-left.
 */
export function pickCardCorner(fx: number, fy: number): CardCorner {
  return { h: fx < 0.5 ? 'right' : 'left', v: fy < 0.5 ? 'bottom' : 'top' }
}
