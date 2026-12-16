import type { HelpResources } from '../api/homelessResources'

// "Book a health appointment" (#2375): the pure helpers, kept apart from the component for fast refresh.

/** A 5-digit ZIP from what the reader typed (spaces and a ZIP+4 tail allowed); null when it isn't one. */
export function parseZip(input: string): string | null {
  const m = input.trim().match(/^(\d{5})(?:[-\s]?\d{4})?$/)
  return m ? m[1] : null
}

/** "2.4 miles" / "0.3 miles" / "1 mile"; null without a distance. */
export function milesLabel(d: number | null | undefined): string | null {
  if (d == null || !Number.isFinite(d) || d < 0) return null
  const r = d < 10 ? Math.round(d * 10) / 10 : Math.round(d)
  return `${r.toLocaleString('en-US')} ${r === 1 ? 'mile' : 'miles'}`
}

export type BookHealthState = 'idle' | 'loading' | 'error' | 'unavailable' | 'none' | 'list'

export function bookHealthState(
  zip: string | null,
  load: { isPending: boolean; isError: boolean },
  data: HelpResources | undefined,
): BookHealthState {
  if (!zip) return 'idle'
  if (load.isPending) return 'loading'
  if (load.isError) return 'error'
  if (!data?.available) return 'unavailable'
  return data.items.length ? 'list' : 'none'
}
