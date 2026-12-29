import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import { documentReturned, entryId, entryMemory, type EntryMemory } from '../utils/scrollMemory'

/** The sessionStorage name the values are kept under, so a reload keeps them too. */
export const ENTRY_STATE_KEY = 'c1:entry-state'
/** How many values are kept; the oldest is dropped first. */
export const ENTRY_VALUES = 200

const isPlain = (value: unknown): value is number | string | boolean =>
  (typeof value === 'number' && Number.isFinite(value)) || typeof value === 'string' || typeof value === 'boolean'

let values: EntryMemory<number | string | boolean> | null = null

function memory(): EntryMemory<number | string | boolean> {
  if (values) return values
  let store: Storage | null = null
  try {
    store = typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    store = null
  }
  values = entryMemory({ name: ENTRY_STATE_KEY, store, most: ENTRY_VALUES, valid: isPlain, fresh: !documentReturned() })
  // A reload keeps them: written as the document goes away.
  if (typeof window !== 'undefined') window.addEventListener?.('pagehide', () => values?.flush())
  return values
}

/** The id a value is kept under: the history entry (its key and path, never its query string) and the value's name. */
export function entryValueId(key: string, pathname: string, name: string): string {
  return `${entryId(key, pathname)} ${name}`
}

export function keepEntryValue(id: string, value: number | string | boolean): void {
  memory().remember(id, value)
}

export function keptEntryValue(id: string): number | string | boolean | null {
  return memory().recall(id)
}

/**
 * A `useState` that belongs to the history entry (#5496): what the reader built up on a page, such as how many cards
 * "Show more" has loaded, is there again when Back, Forward or a reload returns them to it.
 *
 * The kept value is read when the component mounts, and only if it is the same kind of value as `initial`. While the
 * component stays on screen its value goes with the reader: every entry it is shown on keeps the value it had there
 * last. Keep only plain values that say nothing about the reader (a count, a tab name).
 */
export function useEntryState<T extends number | string | boolean>(name: string, initial: T): [T, (next: T | ((previous: T) => T)) => void] {
  const { key, pathname } = useLocation()
  const id = entryValueId(key, pathname, name)
  const [value, setValue] = useState<T>(() => {
    const kept = keptEntryValue(id)
    return typeof kept === typeof initial ? (kept as T) : initial
  })
  // Kept as it is drawn, so there is one path: a new value, or the same value on a new entry of this page (a search
  // made from the page adds one), is kept the moment it is on screen. Writing the same value twice changes nothing.
  keepEntryValue(id, value)
  return [value, setValue]
}
