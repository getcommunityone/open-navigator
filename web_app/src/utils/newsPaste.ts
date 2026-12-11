// Admin news refresh (#3199): the Google News search a person runs themselves, and how a pasted story's date reads.

/** The words searched: the topic's name and the state's name, lowercase ("data centers alabama"). */
export function newsQuery(topicName: string, stateName: string): string {
  return `${topicName} ${stateName}`.toLowerCase().replace(/\s+/g, ' ').trim()
}

/** The Google News results page for the words. The person opens it; our server never requests it. */
export function googleNewsUrl(query: string): string {
  const q = query.trim()
  return q ? `https://www.google.com/search?tbm=nws&q=${encodeURIComponent(q).replace(/%20/g, '+')}` : ''
}

const DAY = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

/** "about Dec 8, 2026" for a date counted back from a relative age, "Dec 3, 2025" for a printed one, null for none. */
export function storyDateLabel(iso: string | null | undefined, precision: string | null | undefined): string | null {
  if (!iso) return null
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return null
  const day = DAY.format(new Date(t))
  return precision === 'about' ? `about ${day}` : day
}

/** The rows ticked by default: every story not already saved. */
export function defaultSelection(stories: { position: number; duplicate: boolean }[]): Set<number> {
  return new Set(stories.filter((s) => !s.duplicate).map((s) => s.position))
}
