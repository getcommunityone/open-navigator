// Which loader speaks for the page (#3687). Every loader on screen joins a list; the oldest one is the holder, and only the
// holder shows its slow line and is read out, so a page with six boxes loading has one line and one spoken status.

export interface LoadingStore {
  /** Join the list; the returned function leaves it. */
  add: (id: string, text: string) => () => void
  /** The oldest loader still loading, or null when nothing is. */
  holder: () => { id: string; text: string } | null
  subscribe: (fn: () => void) => () => void
}

export function createLoadingStore(): LoadingStore {
  let list: { id: string; text: string }[] = []
  const listeners = new Set<() => void>()
  const set = (next: typeof list) => {
    list = next
    for (const fn of [...listeners]) fn()
  }
  return {
    add(id, text) {
      const item = { id, text }
      set([...list, item])
      return () => set(list.filter((x) => x !== item))
    },
    holder: () => list[0] ?? null,
    subscribe(fn) {
      listeners.add(fn)
      return () => {
        listeners.delete(fn)
      }
    },
  }
}
