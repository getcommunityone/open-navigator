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
 */
export function wrapperShowsNothing(parts: readonly { hidden: boolean; height: number }[]): boolean {
  return parts.length > 0 && parts.every((p) => p.hidden || !(p.height > 0))
}
