/**
 * The place the Nonprofits page searches first (#4353): "City, ST", or the state code alone. Read from the page's link
 * (`?state=GA&city=Athens`) or from the reader's saved place; '' when neither names a state.
 */
export function placeFromLink(from: URLSearchParams | { state?: string; city?: string } | null | undefined): string {
  if (!from) return ''
  const read = (key: 'state' | 'city') => (from instanceof URLSearchParams ? from.get(key) : from[key])?.trim() ?? ''
  const state = read('state').toUpperCase()
  if (!/^[A-Z]{2}$/.test(state)) return ''
  const city = read('city')
  return city ? `${city}, ${state}` : state
}

/** The API query for a typed place: a bare state code searches the whole state, anything else is "City, ST". */
export function nonprofitQuery(place: string): string {
  const wanted = place.trim()
  const query: Record<string, string> = /^[A-Za-z]{2}$/.test(wanted) ? { location: '', state: wanted.toUpperCase() } : { location: wanted }
  return new URLSearchParams(query).toString()
}
