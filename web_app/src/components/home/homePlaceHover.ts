import { useEffect, useSyncExternalStore } from 'react'

/**
 * #3068: the one place the home page's numbers card describes. The map publishes the state or county under the pointer (or
 * the finger); the card reads it. None: the card shows its own place (the state the page is drilled into, else the nation).
 */
export type HoverPlace =
  | { kind: 'state'; code: string; name: string }
  /** A county: its name with the state ("Jefferson County, Alabama"), and its real meeting count (null while unknown). */
  | { kind: 'county'; name: string; meetings: number | null }

let current: HoverPlace | null = null
const listeners = new Set<() => void>()

const same = (a: HoverPlace | null, b: HoverPlace | null) =>
  a === b || (a != null && b != null && a.kind === b.kind && a.name === b.name && (a.kind === 'state' ? a.code === (b as typeof a).code : a.meetings === (b as typeof a).meetings))

export function setHoverPlace(next: HoverPlace | null) {
  if (same(current, next)) return
  current = next
  listeners.forEach((l) => l())
}

export function useHoverPlace(): HoverPlace | null {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => void listeners.delete(l)
    },
    () => current,
    () => current,
  )
}

/** A map calls this with what is pointed at; it lets go when the pointer leaves and when the map goes away. */
export function usePublishHoverPlace(place: HoverPlace | null) {
  const key = place ? (place.kind === 'state' ? `s:${place.code}:${place.name}` : `c:${place.name}:${place.meetings ?? ''}`) : ''
  useEffect(() => {
    setHoverPlace(place)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  useEffect(() => () => setHoverPlace(null), [])
}
