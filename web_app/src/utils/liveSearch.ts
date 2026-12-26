/** The results run by themselves once typing has paused this long (#5277). */
export const LIVE_SEARCH_WAIT_MS = 500

/**
 * The search to run for what is in the box, or undefined to leave the results alone: nothing changed, or only one letter
 * so far. `null` clears the search.
 */
export function liveQuery(typed: string, current: string): string | null | undefined {
  const next = typed.trim()
  if (next === current || next.length === 1) return undefined
  return next || null
}
