import { createContext, memo, useContext, useSyncExternalStore, type ReactNode } from 'react'

/**
 * The screen the reader is on (#1411). Moving to the next screen used to re-render every panel of the story (all of them are
 * mounted at once), because `active` was a prop of each. It now lives in a small store: a panel subscribes to the one
 * question it asks ("am I the active screen?"), so a Next re-renders the two frames whose answer changed, and the rest of each
 * panel, held by `MemoPanel`, is left alone.
 *
 * The store holds the screen's id, not its position (#1731). A story drops its empty screens as their requests answer, which
 * moves every later screen up one place. Asked by position, the screen in view answered "no" for one render each time, which
 * reset its phone fit and replayed what plays on arrival. Its id does not change when a neighbour goes.
 */
export interface ActiveScreenStore {
  get: () => string | null
  set: (id: string | null) => void
  subscribe: (fn: () => void) => () => void
}

export function createActiveScreenStore(): ActiveScreenStore {
  let at: string | null = null
  const subs = new Set<() => void>()
  return {
    get: () => at,
    set: (id) => {
      if (id === at) return
      at = id
      subs.forEach((fn) => fn())
    },
    subscribe: (fn) => {
      subs.add(fn)
      return () => subs.delete(fn)
    },
  }
}

/** What a topic site puts in the store (#5254): its page shows a few screens one under the other, and every one of them is in view. */
export const ALL_SCREENS = '*'

export const ActiveScreenContext = createContext<ActiveScreenStore | null>(null)

/**
 * Whether the screen with this id is the one in view. Without a provider (a story that still passes `active`), `fallback`
 * decides. A reader with no id under a provider is never the one in view.
 */
export function useScreenActive(id: string | null | undefined, fallback = false): boolean {
  const store = useContext(ActiveScreenContext)
  const read = () => (store ? id != null && (store.get() === id || store.get() === ALL_SCREENS) : fallback)
  return useSyncExternalStore(store ? store.subscribe : noSubscribe, read, read)
}
const noSubscribe = () => () => {}

/** True on a topic site's page (#5254), where a screen is as tall as what is in it: nothing is fitted, folded or summed up. */
export function useAllScreens(): boolean {
  const store = useContext(ActiveScreenContext)
  const read = () => store?.get() === ALL_SCREENS
  return useSyncExternalStore(store ? store.subscribe : noSubscribe, read, read)
}

interface MemoPanelProps {
  /** Everything `render` reads other than the active screen; the panel is drawn again only when one of them changes. */
  deps: readonly unknown[]
  render: () => ReactNode
}

/** One screen's content, drawn again only when its `deps` change (never because the reader moved to another screen). */
export const MemoPanel = memo(
  function MemoPanel({ render }: MemoPanelProps) {
    return <>{render()}</>
  },
  (a, b) => a.deps.length === b.deps.length && a.deps.every((d, i) => Object.is(d, b.deps[i])),
)
