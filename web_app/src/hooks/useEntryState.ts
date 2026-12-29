import { useCallback, useState } from 'react'
import { useLocation } from 'react-router-dom'

/** How many values are kept; the oldest is dropped first. */
export const ENTRY_VALUES = 200

const kept = new Map<string, unknown>()

/** Keep a value for a history entry. For this page's life only: a reload starts every list again. */
export function keepEntryValue(id: string, value: unknown): void {
  kept.delete(id)
  kept.set(id, value)
  while (kept.size > ENTRY_VALUES) kept.delete(kept.keys().next().value as string)
}

export function keptEntryValue<T>(id: string): T | undefined {
  return kept.get(id) as T | undefined
}

/**
 * A `useState` that belongs to the history entry (#5496): what the reader built up on a page, such as how many cards
 * "Show more" has loaded, is there again when Back or Forward returns them to it. A link to the same page is a new
 * entry and starts from `initial`. The value is read when the component mounts.
 */
export function useEntryState<T>(name: string, initial: T): [T, (next: T | ((previous: T) => T)) => void] {
  const { key } = useLocation()
  const id = `${key} ${name}`
  const [value, setValue] = useState<T>(() => (kept.has(id) ? (kept.get(id) as T) : initial))
  const set = useCallback(
    (next: T | ((previous: T) => T)) => {
      setValue((previous) => {
        const value = typeof next === 'function' ? (next as (previous: T) => T)(previous) : next
        keepEntryValue(id, value)
        return value
      })
    },
    [id],
  )
  return [value, set]
}
