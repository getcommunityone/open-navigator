/** What this reader searched for and opened from the search box. Kept in this browser only; never sent anywhere. */
export interface Recent {
  /** Words searched for, or the title of a record that was opened. */
  label: string
  /** Set for an opened record; absent for a search. */
  url?: string
  /** "Leader", "Meeting"… */
  kind?: string
}

const KEY = 'c1.search.recent'
const KEEP = 12

export function readRecent(): Recent[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(saved) ? saved.filter((r): r is Recent => typeof r?.label === 'string') : []
  } catch {
    return [] // private browsing, or nothing readable
  }
}

export function addRecent(entry: Recent): Recent[] {
  const label = entry.label.trim()
  if (!label) return readRecent()
  const same = (r: Recent) => r.url === entry.url && r.label.toLowerCase() === label.toLowerCase()
  const next = [{ ...entry, label }, ...readRecent().filter((r) => !same(r))].slice(0, KEEP)
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next))
  } catch {
    /* the list is a convenience */
  }
  return next
}

export function clearRecent(): void {
  try {
    window.localStorage.removeItem(KEY)
  } catch {
    /* nothing to clear */
  }
}
