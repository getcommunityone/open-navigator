/**
 * Which parts of a block the phone fit may leave behind "More on this screen" (#1359).
 *
 * A figure used to stay whole whatever its size (#1349: split by height alone, its title could stay while its map
 * waited). Whole, a figure with a note, a keyboard hint, a caption and two table buttons under its chart was zoomed to
 * the floor, 55%, and still ran under the bar. What may wait is everything after the figure's drawing; the drawing and
 * whatever stands before it never do.
 */
export function partsAfterDrawing<T>(parts: readonly T[], isDrawing: (part: T) => boolean): T[] {
  const at = parts.findIndex(isDrawing)
  return at < 0 ? [] : parts.slice(at + 1)
}

/**
 * Whether a wrapper the fit split into its parts now shows nothing: every part is hidden or has no height. Such a
 * wrapper was left on screen as an empty box with its own padding, which pushed "More on this screen" down. A wrapper
 * with no parts at all is not judged: its own text may be what it shows.
 *
 * #4566 (as #4503 did for the desktop fold): a heading is not something the wrapper shows on its own. When every other
 * part waits, the heading would stand alone ("Across the U.S." with nothing under it), so the wrapper counts as empty. A
 * wrapper of headings only is not judged.
 */
export function wrapperShowsNothing(parts: readonly { hidden: boolean; height: number; heading?: boolean }[]): boolean {
  const body = parts.filter((p) => !p.heading)
  return body.length > 0 && body.every((p) => p.hidden || !(p.height > 0))
}
